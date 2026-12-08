import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select

from companion.adapters.postgres.approved_knowledge import (
    KnowledgeLinkError,
    load_approved_knowledge,
)
from companion.adapters.postgres.knowledge_base import PostgresKnowledgeBaseRepository
from companion.adapters.postgres.tables import (
    knowledge_items,
    knowledge_links,
    knowledge_versions,
)
from companion.core.models import (
    KnowledgeLinkKind,
    KnowledgeMisreading,
    KnowledgeNotWhen,
    KnowledgeOrigin,
    KnowledgeType,
    PracticeDose,
    PracticeObstacle,
    PracticeStep,
    ReflectionQuestion,
)
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.knowledge_pipeline.helpers import (
    concept_item,
    example_item,
    practice_item,
)
from tests.telegram_helpers import connect_telegram
from tests.test_approved_knowledge import approved
from tests.test_formulations import have_two_conversations
from tests.test_knowledge_base import answer

MECHANISM = "catastrophising-example"
CONCEPT = "dichotomy-of-control-example"
PRACTICE = "body-scan-example"
GOING_ALONG = "goes along with it and says nothing"


def write_approved_folder(folder: Path, items: list[dict[str, Any]]) -> Path:
    """Write items as an approved knowledge folder, like the app's seed data."""
    (folder / "items").mkdir(exist_ok=True)
    (folder / "frameworks.json").write_text(
        json.dumps([example_item()["framework"]]), "utf-8"
    )
    for item in items:
        (folder / "items" / f"{item['item']['slug']}.json").write_text(
            json.dumps(approved(item)), "utf-8"
        )
    return folder


def stored_links(engine: Engine) -> set[tuple[str, str, str]]:
    """Read every link as (from slug, kind, to slug)."""
    from_item = knowledge_items.alias("from_item")
    to_item = knowledge_items.alias("to_item")
    with engine.connect() as connection:
        rows = connection.execute(
            select(from_item.c.slug, knowledge_links.c.kind, to_item.c.slug)
            .join(from_item, from_item.c.id == knowledge_links.c.from_item_id)
            .join(to_item, to_item.c.id == knowledge_links.c.to_item_id)
        ).all()
    return {(row[0], row[1], row[2]) for row in rows}


def load_all_three(engine: Engine, embedder: FakeEmbedder, folder: Path) -> None:
    write_approved_folder(folder, [example_item(), concept_item(), practice_item()])
    load_approved_knowledge(engine, folder, embedder)


def test_the_loader_writes_each_types_fields_and_the_links(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    folder = write_approved_folder(
        tmp_path, [example_item(), concept_item(), practice_item()]
    )

    outcomes = load_approved_knowledge(engine, folder, embedder)

    assert [(outcome.slug, outcome.action) for outcome in outcomes] == [
        (PRACTICE, "added"),
        (MECHANISM, "added"),
        (CONCEPT, "added"),
    ]
    assert stored_links(engine) == {
        (CONCEPT, "pairs_with", MECHANISM),
        (PRACTICE, "targets", MECHANISM),
    }
    knowledge_base = PostgresKnowledgeBaseRepository(engine)
    [concept] = knowledge_base.linked_to(MECHANISM, KnowledgeLinkKind.PAIRS_WITH)
    [practice] = knowledge_base.linked_to(MECHANISM, KnowledgeLinkKind.TARGETS)
    [mechanism] = knowledge_base.matching_words("worst", 5, [KnowledgeType.MECHANISM])
    assert (mechanism.slug, mechanism.type) == (MECHANISM, KnowledgeType.MECHANISM)
    assert mechanism.origins[0] == KnowledgeOrigin(
        route="Growing up around a lot of worry",
        looked_like=example_item()["version"]["origins"][0]["looked_like"],
        fact_check_id="FC-004",
    )
    assert len(mechanism.origins) == 2
    [origins_claim] = [
        claim for claim in mechanism.claims if claim.fact_check_id == "FC-004"
    ]
    assert origins_claim.statement.startswith(
        "Catastrophic thinking is thought to grow out of earlier experiences"
    )
    assert mechanism.applicability == tuple(example_item()["version"]["applicability"])
    assert (mechanism.steps, mechanism.dose, mechanism.not_when) == ((), None, ())
    assert (concept.slug, concept.type) == (CONCEPT, KnowledgeType.CONCEPT)
    assert concept.reflection_questions[0] == ReflectionQuestion(
        question="What part of this situation is actually yours to decide?",
        about="Sorting what is up to you from what is not.",
    )
    assert len(concept.reflection_questions) == 4
    assert concept.misreadings[0] == KnowledgeMisreading(
        misreading="It means you should stop caring how things turn out.",
        correction=concept_item()["version"]["misreadings"][0]["correction"],
    )
    assert concept.not_when == (
        KnowledgeNotWhen(
            situation=concept_item()["version"]["not_when"][0]["situation"],
            why=concept_item()["version"]["not_when"][0]["why"],
        ),
    )
    assert concept.origins == ()
    assert (practice.slug, practice.type) == (PRACTICE, KnowledgeType.PRACTICE)
    assert practice.steps[0] == PracticeStep(
        do="Sit or lie down somewhere you won't be disturbed and close your eyes.",
        how_long="about 1 minute",
        notice="Where your body touches the chair or the floor.",
    )
    assert len(practice.steps) == 3
    assert practice.dose == PracticeDose(
        how_long="10 minutes", how_often="once a day", try_for="2 weeks"
    )
    assert practice.signs_its_working == tuple(
        practice_item()["version"]["signs_its_working"]
    )
    assert practice.obstacles[0] == PracticeObstacle(
        obstacle="Falling asleep",
        feels_like=practice_item()["version"]["obstacles"][0]["feels_like"],
        way_through=practice_item()["version"]["obstacles"][0]["way_through"],
    )
    assert len(practice.not_when) == 1


def test_loading_unchanged_items_again_adds_no_version_and_rewrites_no_link(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    load_all_three(engine, embedder, tmp_path)
    with engine.connect() as connection:
        links_before = set(connection.execute(select(knowledge_links.c.id)).scalars())
        versions_before = set(
            connection.execute(select(knowledge_versions.c.id)).scalars()
        )

    outcomes = load_approved_knowledge(engine, tmp_path, embedder)

    assert {outcome.action for outcome in outcomes} == {"unchanged"}
    with engine.connect() as connection:
        assert (
            set(connection.execute(select(knowledge_links.c.id)).scalars())
            == links_before
        )
        assert (
            set(connection.execute(select(knowledge_versions.c.id)).scalars())
            == versions_before
        )


def test_a_link_to_a_slug_that_does_not_exist_is_refused_and_nothing_loads(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    concept = concept_item()
    concept["links"]["pairs_with"] = ["no-such-item"]
    folder = write_approved_folder(tmp_path, [example_item(), concept])

    with pytest.raises(KnowledgeLinkError) as refused:
        load_approved_knowledge(engine, folder, embedder)

    assert f"'{CONCEPT}' links 'no-such-item' (pairs_with), which doesn't exist" in (
        str(refused.value)
    )
    with engine.connect() as connection:
        assert connection.execute(select(knowledge_items.c.slug)).all() == []


def test_a_link_between_types_it_cannot_join_is_refused(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    practice = practice_item()
    practice["links"] = {"targets": [CONCEPT]}
    folder = write_approved_folder(tmp_path, [concept_item(), example_item(), practice])

    with pytest.raises(KnowledgeLinkError) as refused:
        load_approved_knowledge(engine, folder, embedder)

    assert "only to a construct or mechanism" in str(refused.value)
    with engine.connect() as connection:
        assert connection.execute(select(knowledge_items.c.slug)).all() == []


def test_a_new_version_with_other_links_replaces_the_items_links(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    load_all_three(engine, embedder, tmp_path)
    unlinked = practice_item()
    unlinked["links"] = {}
    write_approved_folder(tmp_path, [unlinked])

    load_approved_knowledge(engine, tmp_path, embedder)

    assert stored_links(engine) == {(CONCEPT, "pairs_with", MECHANISM)}


def test_linked_items_are_only_published_versions_of_active_items(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    load_all_three(engine, embedder, tmp_path)
    knowledge_base = PostgresKnowledgeBaseRepository(engine)
    with engine.begin() as connection:
        connection.execute(
            knowledge_items.update()
            .where(knowledge_items.c.slug == PRACTICE)
            .values(is_active=False)
        )

    assert knowledge_base.linked_to(MECHANISM, KnowledgeLinkKind.TARGETS) == []
    assert knowledge_base.linked_to(CONCEPT, KnowledgeLinkKind.PAIRS_WITH) == []


def publish_one_of_each_type_about_going_along(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    """Publish a practice and a concept that match going along best, and two others."""
    for name, item_type, indicators in [
        ("Saying nothing practice", "practice", (GOING_ALONG, "said nothing")),
        ("Going along lens", "concept", (GOING_ALONG, "said nothing")),
        ("People-pleasing", "mechanism", (GOING_ALONG,)),
        ("Agreeableness", "construct", ("goes along with others",)),
    ]:
        add_knowledge(
            engine,
            embedder,
            knowledge_version(
                name,
                "Going along with what someone asks and saying nothing.",
                indicators=indicators,
                type=item_type,
            ),
        )


def test_a_search_can_be_kept_to_some_types(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    publish_one_of_each_type_about_going_along(engine, embedder)
    knowledge_base = PostgresKnowledgeBaseRepository(engine)
    embedding = embedder.embed_query("goes along and says nothing")
    understand = (KnowledgeType.CONSTRUCT, KnowledgeType.MECHANISM)

    every_type = knowledge_base.closest_in_meaning(embedding, 0.0, 10)
    by_meaning = knowledge_base.closest_in_meaning(embedding, 0.0, 10, understand)
    by_words = knowledge_base.matching_words("goes along says nothing", 10, understand)
    practices = knowledge_base.matching_words(
        "goes along says nothing", 10, [KnowledgeType.PRACTICE]
    )

    assert {entry.type for entry in every_type} == set(KnowledgeType)
    assert {entry.name for entry in by_meaning} == {"People-pleasing", "Agreeableness"}
    assert {entry.name for entry in by_words} == {"People-pleasing", "Agreeableness"}
    assert [entry.name for entry in practices] == ["Saying nothing practice"]


def test_the_formulation_call_is_shown_only_constructs_and_mechanisms(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_one_of_each_type_about_going_along(engine, embedder)

    have_two_conversations(client, chat_model, clock, scheduler, seeded_settings)

    [call] = chat_model.formulation_calls
    shown = call.history[0].text
    closest = PostgresKnowledgeBaseRepository(engine).closest_in_meaning(
        embedder.embed_query(embedder.queries[-1]), 0.0, 2
    )
    assert {entry.type for entry in closest} == {
        KnowledgeType.PRACTICE,
        KnowledgeType.CONCEPT,
    }
    assert "People-pleasing (mechanism, knowledge version" in shown
    assert "Agreeableness (construct, knowledge version" in shown
    assert "Saying nothing practice" not in shown
    assert "Going along lens" not in shown


def test_the_casual_planner_and_the_reply_are_told_each_entrys_type_and_its_rule(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    seeded_settings: dict[str, Any],
) -> None:
    publish_one_of_each_type_about_going_along(engine, embedder)
    connect_telegram(client, auth_verifier, chat_channel)

    shown, reply_call = answer(
        client,
        chat_model,
        "I keep going along with what someone asks and saying nothing",
        knowledge=[1, 2, 3],
    )

    listed = shown.split("with what each is:\n")[1].split("\n\n")[0].splitlines()
    assert len(listed) == 3
    for line in listed:
        assert any(f" ({item_type.value}): " in line for item_type in KnowledgeType)
    instructions = reply_call.instructions
    intro = seeded_settings["reply_knowledge_intro"]
    assert intro in instructions
    for rule in (
        "A construct says what a person can be like: never use it as a label",
        "unless it is a Formulation you have already told them",
        "A mechanism is a possible why: offer it as a question",
        "A concept is a way of seeing: share it as one way to look at things, "
        "never preach it",
        'A practice is something to try: offer it as an invitation ("want to try...?")',
    ):
        assert rule in intro
    entries = instructions.split(intro)[1]
    assert entries.count(", knowledge version ") == 3
    for line in entries.splitlines():
        if ", knowledge version " in line:
            assert line.split(" (")[1].split(",")[0] in set(KnowledgeType)
    for field in ("Steps:", "Dose:", "Origins:", "Reflection questions:"):
        assert field not in entries


def test_an_approved_file_with_another_type_retypes_the_item(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    concept = concept_item()
    concept["links"] = {}
    write_approved_folder(tmp_path, [concept])
    load_approved_knowledge(engine, tmp_path, embedder)
    as_mechanism = example_item()
    as_mechanism["item"] = {**concept["item"], "type": "mechanism"}
    write_approved_folder(tmp_path, [as_mechanism])

    [outcome] = load_approved_knowledge(engine, tmp_path, embedder)

    assert (outcome.action, outcome.version) == ("added", 2)
    [entry] = PostgresKnowledgeBaseRepository(engine).matching_words("worst", 5)
    assert (entry.slug, entry.type, entry.version) == (
        CONCEPT,
        KnowledgeType.MECHANISM,
        2,
    )
    assert len(entry.origins) == 2
    assert entry.reflection_questions == ()
