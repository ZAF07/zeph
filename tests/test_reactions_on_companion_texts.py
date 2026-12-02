from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.core.models import ConversationMessage, MessageDirection, MessageKind
from companion.core.observations import users_own_texts
from companion.core.reactions import reaction_line
from tests.conftest import CompanionTestClient
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    ScriptedChatModel,
    without_times,
)
from tests.telegram_helpers import (
    OWNER_TELEGRAM_USER_ID,
    connect_telegram,
    emoji_reaction,
    post_to_webhook,
    send_to_webhook,
    telegram_reaction_update,
    telegram_text_update,
)

ZEPHS_TEXT = "that sounds rough"
SAVED_REACTION = f'[reacted 😢 to your text "{ZEPHS_TEXT}"]'
CUSTOM_EMOJI = {"type": "custom_emoji", "custom_emoji_id": "5368324170671202286"}


def saved_rows(engine: Engine) -> list[tuple[str, str]]:
    """Read every saved message's direction and content, in order."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT direction, content FROM conversation_messages ORDER BY position"
            )
        ).all()
    return [(row.direction, row.content) for row in rows]


def chat_with_one_reply(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> int:
    """Connect the User, send one text and get Zeph's one-text reply.

    Returns the reply's chat message ID.
    """
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script(ZEPHS_TEXT)
    send_to_webhook(client, telegram_text_update("work was awful", message_id=101))
    assert chat_channel.sent[-1].text == ZEPHS_TEXT
    return chat_channel.sent_message_ids[-1]


def react(client: TestClient, update: dict[str, Any]) -> None:
    """Post a reaction update and end any Message wait, as if the User paused."""
    assert post_to_webhook(client, update) == 200
    assert isinstance(client, CompanionTestClient)
    client.timer.end_message_waits()


@pytest.mark.parametrize(
    ("emojis", "line"),
    [
        (("😢",), '[reacted 😢 to your text "hey"]'),
        (("❤", "😂"), '[reacted ❤😂 to your text "hey"]'),
        ((), '[reacted to your text "hey"]'),
    ],
)
def test_a_reaction_line_names_the_emojis_and_the_text(
    emojis: tuple[str, ...], line: str
) -> None:
    assert reaction_line(emojis, "hey") == line


def test_a_reaction_line_cuts_a_long_text_short() -> None:
    line = reaction_line(("😢",), "a" * 300)

    assert line == f'[reacted 😢 to your text "{"a" * 100}…"]'


def test_a_reaction_on_zephs_text_is_saved_and_gets_no_reply(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    calls_before = len(chat_model.calls)
    events_before = list(chat_channel.events)
    typing_before = list(chat_channel.typing_shown_in)

    react(
        client,
        telegram_reaction_update(reply_id, [emoji_reaction("😢")]),
    )

    assert saved_rows(engine)[-2:] == [
        ("outgoing", ZEPHS_TEXT),
        ("incoming", SAVED_REACTION),
    ]
    assert len(chat_model.calls) == calls_before
    assert chat_channel.events == events_before
    assert chat_channel.typing_shown_in == typing_before


def test_a_reaction_starts_no_message_wait(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    assert isinstance(client, CompanionTestClient)
    waits_before = list(client.timer.waits)

    post_to_webhook(
        client,
        telegram_reaction_update(reply_id, [emoji_reaction("😢")]),
    )

    assert client.timer.waits == waits_before


def test_a_custom_emoji_reaction_is_saved_without_its_emoji(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)

    react(client, telegram_reaction_update(reply_id, [CUSTOM_EMOJI]))

    assert saved_rows(engine)[-1] == (
        "incoming",
        f'[reacted to your text "{ZEPHS_TEXT}"]',
    )


def test_a_removed_reaction_is_ignored(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    rows_before = saved_rows(engine)

    react(
        client,
        telegram_reaction_update(reply_id, [], old_reaction=[emoji_reaction("😢")]),
    )

    assert saved_rows(engine) == rows_before


def test_a_reaction_on_a_text_from_an_ended_conversation_is_ignored(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    with engine.begin() as connection:
        connection.execute(text("UPDATE conversations SET ended_at = now()"))
    rows_before = saved_rows(engine)

    react(
        client,
        telegram_reaction_update(reply_id, [emoji_reaction("😢")]),
    )

    assert saved_rows(engine) == rows_before


def test_a_reaction_after_the_quiet_gap_is_ignored(
    client: TestClient,
    engine: Engine,
    clock: FakeClock,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    clock.advance(timedelta(days=1))
    rows_before = saved_rows(engine)

    react(
        client,
        telegram_reaction_update(reply_id, [emoji_reaction("😢")]),
    )

    assert saved_rows(engine) == rows_before


def test_a_reaction_on_the_users_own_text_is_ignored(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    rows_before = saved_rows(engine)

    react(client, telegram_reaction_update(101, [emoji_reaction("👍")]))

    assert saved_rows(engine) == rows_before


def test_a_reaction_from_someone_not_connected_is_ignored(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    rows_before = saved_rows(engine)
    sent_before = list(chat_channel.sent)

    react(
        client,
        telegram_reaction_update(
            reply_id,
            [emoji_reaction("😢")],
            telegram_user_id=OWNER_TELEGRAM_USER_ID,
        ),
    )

    assert saved_rows(engine) == rows_before
    assert chat_channel.sent == sent_before


def test_the_next_reply_sees_the_reaction_with_the_users_text(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    react(
        client,
        telegram_reaction_update(reply_id, [emoji_reaction("😢")]),
    )
    chat_model.script("want to talk about it?")

    send_to_webhook(client, telegram_text_update("yeah it was", message_id=103))

    assert without_times(chat_model.calls[-1].history[-1].text) == (
        f"[1] {SAVED_REACTION}\n[2] yeah it was"
    )


def test_a_reaction_is_not_the_users_own_words(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    reply_id = chat_with_one_reply(client, auth_verifier, chat_channel, chat_model)
    react(client, telegram_reaction_update(reply_id, [emoji_reaction("😢")]))
    with engine.connect() as connection:
        kind = connection.execute(
            text("SELECT kind FROM conversation_messages ORDER BY position DESC")
        ).first()
    assert kind is not None and kind.kind == MessageKind.REACTION.value

    reaction_row = ConversationMessage(
        id=uuid4(),
        conversation_id=uuid4(),
        direction=MessageDirection.INCOMING,
        kind=MessageKind.REACTION,
        content=SAVED_REACTION,
        sent_at=datetime(2026, 11, 11, 9, 0, tzinfo=UTC),
    )
    assert users_own_texts([reaction_row]) == []
