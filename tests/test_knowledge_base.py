from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, insert, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError

from companion.adapters.postgres.knowledge_base import PostgresKnowledgeBaseRepository
from companion.adapters.postgres.knowledge_base_seed import (
    VersionStatus,
    seed_knowledge_base,
)
from companion.adapters.postgres.tables import (
    claim_evidence,
    knowledge_claims,
    knowledge_items,
    knowledge_versions,
)
from companion.core.casual_planner import KNOWLEDGE_HEADING
from companion.core.knowledge_retrieval import (
    REPLY_KNOWLEDGE_LINE,
    fuse_rankings,
)
from companion.core.models import KnowledgeEntry, KnowledgeType
from tests.conftest import KNOWLEDGE_BASE_SEED_FILE
from tests.fakes import (
    ChatModelCall,
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    ScriptedChatModel,
    casual_planner_answer,
    understanding_answer,
)
from tests.knowledge_base_helpers import (
    add_knowledge,
    fit_check_picks,
    knowledge_version,
    published_names,
)
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    connect_telegram,
    post_to_webhook,
    send_to_webhook,
    telegram_text_update,
)

SEED_CLOCK = FakeClock(datetime(2026, 12, 1, tzinfo=UTC))
NO_KNOWLEDGE = f"{KNOWLEDGE_HEADING}\nNone."
POINT = "Ask what finished would look like to them."


def seed(engine: Engine, embedder: FakeEmbedder) -> None:
    """Load the dev knowledge seed with the fake embedder."""
    seed_knowledge_base(engine, KNOWLEDGE_BASE_SEED_FILE, embedder, SEED_CLOCK)


def lantern(definition: str) -> dict[str, Any]:
    """A version of a made-up practice, the Lantern Breath."""
    return knowledge_version("Lantern Breath", definition)


def answer(
    client: TestClient,
    chat_model: ScriptedChatModel,
    message: str,
    knowledge: object = None,
    knowledge_point: str = POINT,
) -> tuple[str, ChatModelCall]:
    """Send a message with the Casual Plan choosing `knowledge` and its point.

    Returns:
        What the Casual Planner was shown, and the reply call.
    """
    chat_model.calls.clear()
    chat_model.casual_planner_calls.clear()
    chat_model.script_casual_planner(
        casual_planner_answer(knowledge=knowledge, knowledge_point=knowledge_point)
    )
    chat_model.script("mm, I see")
    assert send_to_webhook(client, telegram_text_update(message)) == 200
    [reply_call] = chat_model.calls
    return chat_model.casual_planner_calls[-1].history[0].text, reply_call


def version_row(engine: Engine, version_id: UUID) -> Any:
    with engine.connect() as connection:
        return connection.execute(
            select(knowledge_versions).where(knowledge_versions.c.id == version_id)
        ).one()


def test_a_second_published_version_of_an_item_is_refused(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    first_id = add_knowledge(engine, embedder, lantern("Seven counts."))
    first = version_row(engine, first_id)

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            insert(knowledge_versions).values(
                knowledge_item_id=first.knowledge_item_id,
                version=2,
                definition="Four counts.",
                explanation="Red lantern.",
                search_text="Lantern Breath four counts",
                embedding=first.embedding,
                embedding_model="BAAI/bge-small-en-v1.5",
                status="published",
                reviewed_by="owner",
                reviewed_at=datetime(2026, 12, 2, tzinfo=UTC),
            )
        )


def test_a_published_version_is_never_edited_only_retired(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    version_id = add_knowledge(engine, embedder, lantern("Seven counts."))
    published = knowledge_versions.c.id == version_id

    with pytest.raises(DBAPIError, match="never edited"), engine.begin() as c:
        c.execute(update(knowledge_versions).where(published).values(version=9))
    with pytest.raises(DBAPIError, match="never edited"), engine.begin() as c:
        c.execute(
            update(knowledge_versions)
            .where(published)
            .values(status=VersionStatus.DRAFT)
        )
    with engine.begin() as connection:
        connection.execute(
            update(knowledge_versions).where(published).values(status="retired")
        )

    assert version_row(engine, version_id).status == "retired"
    assert version_row(engine, version_id).definition == "Seven counts."


def test_publishing_needs_a_review_and_values_must_be_the_notes_enums(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    draft_id = add_knowledge(
        engine, embedder, lantern("Seven counts."), VersionStatus.DRAFT
    )
    draft = knowledge_versions.c.id == draft_id

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            update(knowledge_versions)
            .where(draft)
            .values(status="published", reviewed_by=None, reviewed_at=None)
        )
    with pytest.raises(DBAPIError), engine.begin() as connection:
        connection.execute(
            insert(knowledge_items).values(
                slug="low-mood", name="Low mood", type="diagnosis"
            )
        )
    with pytest.raises(DBAPIError), engine.begin() as connection:
        connection.execute(update(knowledge_versions).where(draft).values(status="old"))


def test_the_search_vector_is_made_from_the_search_text(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    version_id = add_knowledge(engine, embedder, lantern("Picture a blue lantern."))

    with engine.connect() as connection:
        matches = connection.execute(
            select(func.count())
            .select_from(knowledge_versions)
            .where(
                knowledge_versions.c.id == version_id,
                knowledge_versions.c.search_vector.bool_op("@@")(
                    func.to_tsquery("english", "lanterns")
                ),
            )
        ).scalar_one()

    assert matches == 1


def test_the_dev_seed_loads_published_entries_ready_for_matching(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    seed(engine, embedder)
    seed(engine, embedder)

    with engine.connect() as connection:
        versions = connection.execute(
            select(knowledge_versions, knowledge_items.c.slug).join(
                knowledge_items,
                knowledge_items.c.id == knowledge_versions.c.knowledge_item_id,
            )
        ).all()
        claim_types = connection.execute(
            select(knowledge_claims.c.knowledge_version_id, knowledge_claims.c.type)
        ).all()
        claims_without_support = connection.execute(
            text(
                "SELECT count(*) FROM knowledge_claims c WHERE NOT EXISTS ("
                "SELECT 1 FROM claim_evidence e WHERE e.claim_id = c.id "
                "AND e.stance = 'supports')"
            )
        ).scalar_one()
        evidence_count = connection.execute(
            select(func.count()).select_from(claim_evidence)
        ).scalar_one()

    slugs = [version.slug for version in versions]
    assert 8 <= len(slugs) <= 12
    assert len(set(slugs)) == len(slugs)
    assert {"perfectionism", "people-pleasing", "rumination", "self-compassion"} <= (
        set(slugs)
    )
    for version in versions:
        assert version.status == "published"
        assert version.version == 1
        assert len(version.embedding) == 384
        assert version.embedding_model == "BAAI/bge-small-en-v1.5"
        assert len(version.indicators) >= 3
        assert version.limitations
        assert version.reviewed_at is not None
        types = {kind for owner, kind in claim_types if owner == version.id}
        assert {"definition", "limitation"} <= types
    assert claims_without_support == 0
    assert evidence_count >= len(claim_types)


def test_a_seeded_idea_is_offered_and_the_chosen_entry_reaches_the_reply(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    seeded_settings: dict[str, Any],
) -> None:
    seed(engine, embedder)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_knowledge_fit_check(fit_check_picks(engine, "Perfectionism"))

    shown, reply_call = answer(
        client, chat_model, "why do I keep redoing finished work?", knowledge=[1]
    )

    with engine.connect() as connection:
        perfectionism = connection.execute(
            select(knowledge_versions.c.id, knowledge_versions.c.mechanism)
            .join(
                knowledge_items,
                knowledge_items.c.id == knowledge_versions.c.knowledge_item_id,
            )
            .where(knowledge_items.c.slug == "perfectionism")
        ).one()
    assert (
        f"[1] Perfectionism (construct, knowledge version {perfectionism.id}, v1, "
        in shown
    )
    assert f"How it works: {perfectionism.mechanism}" in shown
    for understand_only in ("More about it:", "Everyday signs:", "Its parts:"):
        assert understand_only not in shown
    assert seeded_settings["knowledge_entries_per_reply"] == 3
    listed = shown.split(f"{KNOWLEDGE_HEADING}\n")[1].split("\n\nEarlier Casual")[0]
    assert listed.count(", knowledge version ") == 1
    instructions = reply_call.instructions
    assert REPLY_KNOWLEDGE_LINE in instructions
    assert POINT in instructions
    assert seeded_settings["reply_knowledge_intro"] not in instructions
    assert perfectionism.mechanism not in instructions
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["mm, I see"]


def test_only_the_published_version_is_offered_never_a_retired_one_or_a_draft(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
) -> None:
    add_knowledge(engine, embedder, lantern("Breathe in for seven counts."))
    second_id = add_knowledge(engine, embedder, lantern("Breathe in for four counts."))
    add_knowledge(
        engine, embedder, lantern("Breathe in for nine counts."), VersionStatus.DRAFT
    )
    connect_telegram(client, auth_verifier, chat_channel)

    shown, reply_call = answer(
        client, chat_model, "how does the lantern breath go?", knowledge=[1]
    )

    assert f"[1] Lantern Breath (mechanism, knowledge version {second_id}, v2" in shown
    assert "What it is: Breathe in for four counts." in shown
    assert "seven counts" not in shown + reply_call.instructions
    assert "nine counts" not in shown + reply_call.instructions
    assert POINT in reply_call.instructions


def test_a_chosen_entry_retired_or_made_inactive_since_is_no_longer_read(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    retired_id = add_knowledge(engine, embedder, lantern("Seven counts."))
    published_id = add_knowledge(engine, embedder, lantern("Four counts."))
    other_id = add_knowledge(
        engine, embedder, knowledge_version("Pebble Practice", "Hold three pebbles.")
    )
    knowledge_base = PostgresKnowledgeBaseRepository(engine)

    before = knowledge_base.published([other_id, retired_id, published_id])
    with engine.begin() as connection:
        connection.execute(
            update(knowledge_items)
            .where(knowledge_items.c.slug == "pebble-practice")
            .values(is_active=False)
        )
    after = knowledge_base.published([other_id, retired_id, published_id])

    assert [entry.version_id for entry in before] == [other_id, published_id]
    assert [entry.version_id for entry in after] == [published_id]


@pytest.mark.parametrize("knowledge", [[7], ["Lantern Breath"], {"entries": [1]}])
def test_a_number_not_listed_or_an_odd_answer_puts_no_knowledge_in_the_reply(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    seeded_settings: dict[str, Any],
    knowledge: object,
) -> None:
    add_knowledge(engine, embedder, lantern("Seven counts."))
    connect_telegram(client, auth_verifier, chat_channel)

    _, reply_call = answer(
        client, chat_model, "how does the lantern breath go?", knowledge=knowledge
    )

    assert REPLY_KNOWLEDGE_LINE not in reply_call.instructions
    assert POINT not in reply_call.instructions
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["mm, I see"]


def test_a_question_the_knowledge_base_does_not_cover_still_has_web_search(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    seeded_settings: dict[str, Any],
) -> None:
    seed(engine, embedder)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_knowledge_fit_check('{"fits": []}')

    shown, reply_call = answer(
        client, chat_model, "what year did Pluto stop counting as a planet?"
    )

    assert NO_KNOWLEDGE in shown
    assert REPLY_KNOWLEDGE_LINE not in reply_call.instructions
    assert "web_search" in [tool.name for tool in reply_call.tools]


def test_search_is_needed_only_past_the_trim_setting_and_a_failed_one_picks_none(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
) -> None:
    add_knowledge(engine, embedder, FRIENDSHIP)
    add_knowledge(engine, embedder, SHOULD_STATEMENTS)
    add_knowledge(engine, embedder, lantern("Seven counts."))
    connect_telegram(client, auth_verifier, chat_channel)
    embedder.failure = RuntimeError("model gone")
    answer_meaning(client, chat_model, "i hold my friends to a standard", "A standard.")
    below_the_setting = chat_model.knowledge_fit_check_calls[-1].history[-1].text
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE platform_settings SET value = '2' "
                "WHERE key = 'knowledge_cards_trim_past'"
            )
        )
    calls_before = len(chat_model.knowledge_fit_check_calls)

    shown = answer_meaning(client, chat_model, "they should show up", "A rule.")

    assert "] Lantern Breath (mechanism): Seven counts." in below_the_setting
    assert len(chat_model.knowledge_fit_check_calls) == calls_before
    assert NO_KNOWLEDGE in shown
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)[-1] == "mm, I see"


def entry(version_id: UUID, name: str) -> KnowledgeEntry:
    return KnowledgeEntry(
        version_id=version_id,
        slug=name.lower(),
        name=name,
        type=KnowledgeType.MECHANISM,
        version=1,
        framework=None,
        definition=f"{name} defined.",
        explanation="",
        mechanism=None,
    )


def test_entries_high_in_both_searches_come_first_each_once() -> None:
    a, b, c = (entry(uuid4(), name) for name in ("A", "B", "C"))

    fused = fuse_rankings([[a, b], [c, b]], limit=3)

    assert [item.name for item in fused] == ["B", "A", "C"]
    assert fuse_rankings([[a, b], [c, b]], limit=1) == [b]
    assert fuse_rankings([[], []], limit=3) == []


def test_words_with_query_symbols_never_break_the_keyword_search(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    version_id = add_knowledge(engine, embedder, lantern("Seven counts."))
    knowledge_base = PostgresKnowledgeBaseRepository(engine)

    found = knowledge_base.matching_words(
        "the lantern breath from https://x.io/a:b?c=d&e it's 'odd' (really) | !",
        limit=3,
    )

    assert [entry.version_id for entry in found] == [version_id]


FRIENDSHIP = knowledge_version(
    "Three kinds of friendship",
    "Friends of use, friends of pleasure and friends of character: most friends "
    "are the first two kinds, and that is fine.",
    type="concept",
)
SHOULD_STATEMENTS = knowledge_version(
    '"Should" statements',
    "When you hold someone to a rigid standard of how they should act, one you "
    "don't meet.",
)
FRIENDS_CHAT = [
    "my friends never text me first",
    "i always have to make the plans with my friends",
    "maybe my friends just don't care that much",
    "friends are supposed to show up for each other",
    "i don't know if they're real friends",
]


def answer_meaning(
    client: TestClient, chat_model: ScriptedChatModel, message: str, means: str
) -> str:
    """Send a message the Understanding reads as `means`.

    Args:
        client: The app.
        chat_model: The scripted model.
        message: The User's text.
        means: The Understanding's "They mean" line.

    Returns:
        What the Casual Planner was shown.
    """
    chat_model.script_understanding(understanding_answer(means=means))
    shown, _ = answer(client, chat_model, message)
    return shown


def test_small_talk_gets_every_card_and_none_leaves_the_planner_with_no_items(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
) -> None:
    add_knowledge(engine, embedder, FRIENDSHIP)
    add_knowledge(engine, embedder, SHOULD_STATEMENTS)
    connect_telegram(client, auth_verifier, chat_channel)
    shown_for_chat = [
        answer_meaning(client, chat_model, text, "They feel their friends don't care.")
        for text in FRIENDS_CHAT
    ]
    chat_model.script_knowledge_fit_check('{"fits": []}')

    shown = answer_meaning(
        client,
        chat_model,
        "the 'i' was just a typo 😁",
        "They're saying the 'i' was a typo.",
    )

    seen = chat_model.knowledge_fit_check_calls[-1].history[-1].text
    assert "Three kinds of friendship" in shown_for_chat[0]
    assert "Three kinds of friendship (concept)" in seen
    assert '"Should" statements (mechanism)' in seen
    assert NO_KNOWLEDGE in shown


def test_the_fit_check_reads_a_message_of_several_texts_and_the_texts_before(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
) -> None:
    add_knowledge(engine, embedder, FRIENDSHIP)
    connect_telegram(client, auth_verifier, chat_channel)
    answer_meaning(client, chat_model, "hey", "They're saying hello.")
    means = "They feel they're always the one reaching out."
    chat_model.script_understanding(understanding_answer(means=means))
    chat_model.script_casual_planner(casual_planner_answer())
    chat_model.script("mm, I see")
    chat_model.casual_planner_calls.clear()

    assert post_to_webhook(client, telegram_text_update("my friends never ask")) == 200
    assert post_to_webhook(client, telegram_text_update("always me first")) == 200
    assert send_to_webhook(client, telegram_text_update("anyway lol")) == 200

    seen = chat_model.knowledge_fit_check_calls[-1].history[-1].text
    assert f"What they seem to mean: {means}" in seen
    assert "Their texts just before, oldest first:\nhey\n\n" in seen
    assert (
        "Their latest message:\nmy friends never ask\nalways me first\nanyway lol"
    ) in seen
    assert "Three kinds of friendship" in (
        chat_model.casual_planner_calls[-1].history[0].text
    )


def test_the_fit_check_reads_every_card_and_only_what_it_picks_is_shown(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
) -> None:
    add_knowledge(engine, embedder, FRIENDSHIP)
    add_knowledge(engine, embedder, SHOULD_STATEMENTS)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_knowledge_fit_check(
        fit_check_picks(engine, '"Should" statements')
    )

    shown = answer_meaning(
        client,
        chat_model,
        "my friends are friends of use and i hold them to a rigid standard",
        "They hold their friends to a standard.",
    )

    [fit_check_call] = chat_model.knowledge_fit_check_calls
    description = fit_check_call.history[-1].text
    assert "Their latest message:\nmy friends are friends of use" in description
    for number, name in enumerate(published_names(engine), start=1):
        assert f"[{number}] {name} (" in description
    assert '"Should" statements (' in shown
    assert "Three kinds of friendship (" not in shown


def test_when_the_fit_check_fails_no_knowledge_is_shown_and_the_reply_goes_out(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
) -> None:
    add_knowledge(engine, embedder, FRIENDSHIP)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_knowledge_fit_check(RuntimeError("model down"))

    shown = answer_meaning(
        client, chat_model, "my friends never text first", "They feel let down."
    )

    assert NO_KNOWLEDGE in shown
    assert chat_channel.sent[-1].text == "mm, I see"
