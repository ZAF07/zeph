import logging
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.companion_reactions import (
    ALLOWED_REACTIONS,
    FRIENDLY_REACTIONS,
    REACTION_TOOL,
    Reaction,
    reaction_message_text,
    reaction_offer,
)
from companion.core.conversations import ConversationService
from companion.core.models import ConversationMessage, MessageDirection, MessageKind
from companion.core.ports import Repositories
from companion.core.recent_messages import RecentMessages
from tests.conftest import SEED_FILE
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    ScriptedChatModel,
    SentReaction,
    ToolCall,
    without_times,
)
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    connect_telegram,
    telegram_text_update,
)
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_reply_tools import (
    NOW,
    FakeProvider,
    add_user,
    build_composer,
    snapshot_for,
)
from tests.test_stickers import reply_call
from tests.test_understanding_migrations import downgrade_to

SEED_RESPONSE_PROMPT_BEFORE_0130 = (
    Path(__file__).parent / "seed_prompts_before_0130" / "response_prompt.txt"
)
NEVER_OFFERED = ("🖕", "🤮", "💩", "🤬", "🤡")


@pytest.fixture
def repositories(engine: Engine) -> Repositories:
    """The real repositories on the freshly seeded test database."""
    return build_postgres_repositories(engine)


def test_the_friendly_set_is_part_of_telegrams_list_and_leaves_out_rude_ones() -> None:
    assert set(FRIENDLY_REACTIONS) <= set(ALLOWED_REACTIONS)
    for emoji in NEVER_OFFERED:
        assert emoji in ALLOWED_REACTIONS
        assert emoji not in FRIENDLY_REACTIONS


def test_the_reaction_tool_lists_the_friendly_set_and_picks_only_one() -> None:
    offer = reaction_offer()
    [tool] = offer.tools

    assert tool.name == REACTION_TOOL
    assert " ".join(FRIENDLY_REACTIONS) in tool.description
    assert "🖕" not in tool.description
    tool.run({"emoji": "🎉"})
    second = tool.run({"emoji": "❤"})

    assert offer.reaction == "🎉"
    assert "already" in second


def test_the_reaction_tool_refuses_an_emoji_outside_the_friendly_set() -> None:
    offer = reaction_offer()
    [tool] = offer.tools

    for emoji in ("🖕", "🤡", "🍕", "", "hi", None):
        assert "not one you can react with" in tool.run({"emoji": emoji})
    assert offer.reaction is None


def test_the_reaction_tool_takes_a_heart_with_or_without_the_emoji_style_mark() -> None:
    offer = reaction_offer()
    [tool] = offer.tools

    tool.run({"emoji": "❤️"})

    assert offer.reaction == "❤"


def test_a_reaction_is_saved_as_a_note_of_what_zeph_did() -> None:
    assert reaction_message_text("❤") == "[reacted ❤ to their text]"


def incoming_text(
    conversation_id: UUID, text: str, message_id: int | None
) -> ConversationMessage:
    """A User's text in a Conversation, with its chat channel ID."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=conversation_id,
        direction=MessageDirection.INCOMING,
        kind=MessageKind.TEXT,
        content=text,
        sent_at=NOW,
        chat_message_id=message_id,
    )


def test_the_reaction_goes_on_the_newest_text_of_the_message(
    repositories: Repositories,
) -> None:
    user = add_user(repositories)
    conversation_id = uuid4()
    recent = RecentMessages(
        conversation_id,
        [
            incoming_text(conversation_id, "guess what", 41),
            incoming_text(conversation_id, "just got the job!!", 42),
        ],
    )
    chat_model = ScriptedChatModel()
    chat_model.script(ToolCall(REACTION_TOOL, {"emoji": "🎉"}), "")
    composer = build_composer(
        repositories, chat_model, [FakeProvider(reaction_offer())]
    )

    reply = composer.compose(recent, snapshot_for(user))

    assert reply.texts == []
    assert reply.reaction is not None
    assert reply.reaction.emoji == "🎉"
    assert reply.reaction.message_id == 42


def test_a_reaction_with_no_known_text_to_go_on_is_dropped(
    repositories: Repositories,
) -> None:
    user = add_user(repositories)
    conversation_id = uuid4()
    recent = RecentMessages(
        conversation_id, [incoming_text(conversation_id, "hey", None)]
    )
    chat_model = ScriptedChatModel()
    chat_model.script(ToolCall(REACTION_TOOL, {"emoji": "❤"}), "hey you")
    composer = build_composer(
        repositories, chat_model, [FakeProvider(reaction_offer())]
    )

    reply = composer.compose(recent, snapshot_for(user))

    assert reply.texts == ["hey you"]
    assert reply.reaction is None


def test_a_reaction_lands_on_the_users_text_before_the_reply_texts(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_channel.events.clear()

    call = reply_call(
        client,
        chat_model,
        telegram_text_update("just got the job!!", message_id=77),
        ToolCall(REACTION_TOOL, {"emoji": "🎉"}),
        "no way!! congrats",
    )

    assert REACTION_TOOL in [tool.name for tool in call.tools]
    assert chat_channel.reactions == [SentReaction(TELEGRAM_CHAT_ID, 77, "🎉")]
    sent = [event for event in chat_channel.events if not event.startswith("typing")]
    assert sent == ["reaction: 🎉", "text: no way!! congrats"]
    next_call = reply_call(
        client, chat_model, telegram_text_update("thanks!", message_id=78), "ok"
    )
    assert [without_times(line.text) for line in next_call.history[-4:-1]] == [
        "just got the job!!",
        "[reacted 🎉 to their text]",
        "no way!! congrats",
    ]


def test_a_reaction_only_reply_sends_no_text_and_is_saved(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    sent_before = chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)

    reply_call(
        client,
        chat_model,
        telegram_text_update("ok cool 👍", message_id=90),
        ToolCall(REACTION_TOOL, {"emoji": "👍"}),
        "",
    )

    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == sent_before
    assert chat_channel.reactions == [SentReaction(TELEGRAM_CHAT_ID, 90, "👍")]
    next_call = reply_call(
        client, chat_model, telegram_text_update("anyway", message_id=91), "so?"
    )
    assert without_times(next_call.history[-2].text) == "[reacted 👍 to their text]"


def test_a_refused_reaction_is_logged_and_the_texts_still_go_out(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_channel.reaction_failure = RuntimeError("REACTION_INVALID")

    with caplog.at_level(logging.ERROR):
        reply_call(
            client,
            chat_model,
            telegram_text_update("just got the job!!", message_id=77),
            ToolCall(REACTION_TOOL, {"emoji": "🎉"}),
            "congrats!!",
        )

    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)[-1] == "congrats!!"
    assert chat_channel.reactions == []
    assert "Could not react" in caplog.text
    next_call = reply_call(
        client, chat_model, telegram_text_update("thanks", message_id=78), "ok"
    )
    assert "[reacted" not in " ".join(line.text for line in next_call.history)


def test_the_response_prompt_says_when_to_react(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["response_prompt"].split())

    assert "You can react to their text with an emoji" in prompt
    assert "A reaction often works better than an emoji in your text" in prompt
    assert "react and write no text" in prompt
    assert "Don't react more than once every few replies" in prompt
    assert "Never react to a serious or sad text with a playful emoji" in prompt


def test_the_migration_reloads_the_response_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0129")
    try:
        store_prompts(
            engine,
            {"response_prompt": SEED_RESPONSE_PROMPT_BEFORE_0130.read_text()},
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "response_prompt")
        == (seeded_settings["response_prompt"])
    )


def test_the_migration_keeps_a_response_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0129")
    try:
        store_prompts(engine, {"response_prompt": "Our own prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "response_prompt") == "Our own prompt."


@pytest.mark.parametrize("lone_text", ["👍", " ❤️ ", "🤣"])
def test_a_reply_of_just_one_friendly_emoji_becomes_a_reaction(
    repositories: Repositories, lone_text: str
) -> None:
    user = add_user(repositories)
    conversation_id = uuid4()
    recent = RecentMessages(
        conversation_id, [incoming_text(conversation_id, "ok cool 👍", 50)]
    )
    chat_model = ScriptedChatModel()
    chat_model.script(lone_text)
    composer = build_composer(
        repositories, chat_model, [FakeProvider(reaction_offer())]
    )

    reply = composer.compose(recent, snapshot_for(user))

    assert reply.texts == []
    assert reply.reaction is not None
    assert reply.reaction.emoji == lone_text.strip().replace(
        "\N{VARIATION SELECTOR-16}", ""
    )
    assert reply.reaction.message_id == 50


@pytest.mark.parametrize("text", ["🍕", "👍👍", "ok 👍"])
def test_other_short_replies_stay_texts(repositories: Repositories, text: str) -> None:
    user = add_user(repositories)
    conversation_id = uuid4()
    recent = RecentMessages(
        conversation_id, [incoming_text(conversation_id, "ok cool 👍", 50)]
    )
    chat_model = ScriptedChatModel()
    chat_model.script(text)
    composer = build_composer(
        repositories, chat_model, [FakeProvider(reaction_offer())]
    )

    reply = composer.compose(recent, snapshot_for(user))

    assert reply.texts == [text]
    assert reply.reaction is None


def test_a_lone_emoji_stays_a_text_when_a_reaction_was_already_picked(
    repositories: Repositories,
) -> None:
    user = add_user(repositories)
    conversation_id = uuid4()
    recent = RecentMessages(
        conversation_id, [incoming_text(conversation_id, "ok cool 👍", 50)]
    )
    chat_model = ScriptedChatModel()
    chat_model.script(ToolCall(REACTION_TOOL, {"emoji": "❤"}), "😎")
    composer = build_composer(
        repositories, chat_model, [FakeProvider(reaction_offer())]
    )

    reply = composer.compose(recent, snapshot_for(user))

    assert reply.texts == ["😎"]
    assert reply.reaction is not None
    assert reply.reaction.emoji == "❤"


def test_a_refused_reaction_only_reply_sends_the_emoji_as_a_text(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_channel.reaction_failure = RuntimeError("REACTION_INVALID")

    reply_call(
        client,
        chat_model,
        telegram_text_update("ok cool 👍", message_id=90),
        ToolCall(REACTION_TOOL, {"emoji": "👍"}),
        "",
    )

    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)[-1] == "👍"
    next_call = reply_call(
        client, chat_model, telegram_text_update("anyway", message_id=91), "so?"
    )
    assert without_times(next_call.history[-2].text) == "👍"


def test_a_reaction_is_saved_as_a_reaction_row_not_as_the_companions_words(
    repositories: Repositories,
) -> None:
    user = add_user(repositories)
    settings = repositories.platform_settings.load()
    service = ConversationService(repositories, FakeChatChannel(), FakeClock(NOW))
    conversation_id = service.record_incoming(
        user.id, TELEGRAM_CHAT_ID, "ok cool 👍", settings, chat_message_id=90
    )

    service.deliver_reply(
        user.id,
        conversation_id,
        TELEGRAM_CHAT_ID,
        [],
        settings,
        reaction=Reaction(emoji="👍", message_id=90),
    )

    saved = repositories.conversations.list_messages(conversation_id)[-1]
    assert saved.direction == MessageDirection.OUTGOING
    assert saved.kind == MessageKind.REACTION
    assert saved.content == "[reacted 👍 to their text]"
