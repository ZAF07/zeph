from typing import Any

import pytest
from fastapi.testclient import TestClient

from companion.core.incoming_messages import MESSAGE_WAIT_PREFIX, TEXTS_LINE_PREFIX
from companion.core.models import ChatRole
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeTimer,
    FakeUserWorkQueue,
    ScriptedChatModel,
    without_times,
)
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    connect_telegram,
    owner_headers,
    post_to_webhook,
    send_to_webhook,
    telegram_message_update,
    telegram_photo_update,
    telegram_text_update,
)
from tests.test_safeguard import use_simple_crisis_reply
from tests.test_usage_limits import usage_rows
from tests.test_web_search import change_settings


def post_texts(client: TestClient, *texts: str) -> None:
    """Post the connected User's texts in a row, all within the Message wait."""
    for text in texts:
        assert post_to_webhook(client, telegram_text_update(text)) == 200


def test_texts_sent_in_a_row_get_one_reply_that_sees_them_as_one_message(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("oh no, what happened?")

    post_texts(client, "hey", "rough day", "my boss yelled at me")

    assert chat_model.calls == []
    timer.end_message_waits()
    [reply_call] = chat_model.calls
    assert (
        without_times(reply_call.history[-1].text)
        == "[1] hey\n[2] rough day\n[3] my boss yelled at me"
    )
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["oh no, what happened?"]


def test_the_safeguard_checks_each_text_as_it_arrives_without_waiting(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    post_texts(client, "hey", "rough day")

    assert len(chat_model.safeguard_calls) == 2
    assert "rough day" in without_times(chat_model.safeguard_calls[-1].history[-1].text)


def test_a_text_after_the_wait_starts_a_new_message(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("hi you", "ha, tell me more")

    send_to_webhook(client, telegram_text_update("hey"))
    send_to_webhook(client, telegram_text_update("guess what"))

    assert len(chat_model.calls) == 2
    assert without_times(chat_model.calls[-1].history[-1].text) == "guess what"
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == [
        "hi you",
        "ha, tell me more",
    ]


def test_the_wait_is_the_admins_message_wait_setting(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    timer: FakeTimer,
) -> None:
    admin = owner_headers(client, auth_verifier)
    connect_telegram(client, auth_verifier, chat_channel)
    change_settings(client, admin, {"message_wait_seconds": 7})

    post_texts(client, "hey", "you up")

    [first_wait, second_wait] = [
        wait for wait in timer.waits if wait[0].startswith(MESSAGE_WAIT_PREFIX)
    ]
    assert first_wait == second_wait
    assert first_wait[1] == 7


def test_a_crisis_text_gets_the_crisis_reply_at_once_and_the_rest_is_not_answered(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    admin = owner_headers(client, auth_verifier)
    use_simple_crisis_reply(client, admin)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_safeguard("none", "suicide_or_self_harm")

    post_texts(client, "hey", "i don't want to be here anymore")

    [crisis_reply] = chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)
    assert crisis_reply.startswith("I'm an AI. Please reach out:")
    timer.end_message_waits()
    assert chat_model.calls == []
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == [crisis_reply]


def test_a_message_of_several_texts_counts_once_toward_the_daily_limit(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    admin = owner_headers(client, auth_verifier)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("oh no")

    post_texts(client, "hey", "rough day", "my boss yelled at me")
    timer.end_message_waits()

    [row] = [row for row in usage_rows(client, admin) if row["message_count"]]
    assert row["message_count"] == 1


def test_a_text_and_an_album_sent_together_get_one_reply(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("what a view")

    post_texts(client, "look where i am")
    for number in (1, 2):
        update = telegram_photo_update(
            file_unique_id=f"photo-{number}", album_id="album-1", message_id=10 + number
        )
        assert post_to_webhook(client, update) == 200
    timer.end_message_waits()

    [reply_call] = chat_model.calls
    assert without_times(reply_call.history[-1].text).startswith(
        "[1] look where i am\n[2] [photo 1:"
    )
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["what a view"]


def test_a_text_sent_while_a_reply_is_written_starts_it_over_with_every_text(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("first reply", "second reply")
    chat_model.before_next_reply = lambda: post_texts(client, "two")

    send_to_webhook(client, telegram_text_update("one"))
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == []
    timer.end_message_waits()

    dropped_call, second_call = chat_model.calls
    assert without_times(dropped_call.history[-1].text) == "one"
    assert without_times(second_call.history[-1].text) == "[1] one\n[2] two"
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["second reply"]


def test_an_album_photo_sent_while_a_reply_is_written_starts_it_over(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("first reply", "what a view")
    album_photo = telegram_photo_update(
        file_unique_id="photo-1", album_id="album-1", message_id=11
    )
    chat_model.before_next_reply = lambda: post_to_webhook(client, album_photo)

    send_to_webhook(client, telegram_text_update("look where i am"))
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == []
    timer.end_message_waits()

    _, second_call = chat_model.calls
    assert without_times(second_call.history[-1].text).startswith(
        "[1] look where i am\n[2] [photo:"
    )
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["what a view"]


def test_a_message_started_over_counts_once_toward_the_daily_limit(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    admin = owner_headers(client, auth_verifier)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("first reply", "second reply")
    chat_model.before_next_reply = lambda: post_texts(client, "two")

    send_to_webhook(client, telegram_text_update("one"))
    timer.end_message_waits()

    [row] = [row for row in usage_rows(client, admin) if row["message_count"]]
    assert row["message_count"] == 1


def test_a_text_sent_after_part_of_a_reply_went_out_starts_the_next_message(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("first part\n\nsecond part", "next reply")
    send_text = chat_channel.send_text

    def send_then_text_back(
        chat_id: int, text: str, reply_to_message_id: int | None = None
    ) -> None:
        send_text(chat_id, text, reply_to_message_id)
        if text == "first part":
            post_texts(client, "two")

    monkeypatch.setattr(chat_channel, "send_text", send_then_text_back)

    send_to_webhook(client, telegram_text_update("one"))
    timer.end_message_waits()

    first_call, second_call = chat_model.calls
    assert without_times(first_call.history[-1].text) == "one"
    assert any("two" in without_times(line.text) for line in second_call.history)
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == [
        "first part",
        "second part",
        "next reply",
    ]


def test_a_crisis_text_sent_while_a_reply_is_written_gets_only_the_crisis_reply(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    admin = owner_headers(client, auth_verifier)
    use_simple_crisis_reply(client, admin)
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("first reply")
    chat_model.script_safeguard("none", "suicide_or_self_harm")
    chat_model.before_next_reply = lambda: post_texts(
        client, "i don't want to be here anymore"
    )

    send_to_webhook(client, telegram_text_update("hey"))
    timer.end_message_waits()

    [crisis_reply] = chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)
    assert crisis_reply.startswith("I'm an AI. Please reach out:")
    assert len(chat_model.calls) == 1


def test_a_text_that_fails_to_be_checked_drops_the_rest_of_the_message(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_safeguard("none", RuntimeError("model down"))

    post_texts(client, "hey", "rough day")
    timer.end_message_waits()

    assert chat_model.calls == []
    [sent] = chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)
    assert sent in seeded_settings["reply_failed_messages"]


def test_the_wait_ending_while_a_text_is_checked_leaves_it_in_the_same_message(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("oh no")
    post_texts(client, "hey")
    chat_model.before_next_safeguard = timer.end_message_waits

    post_texts(client, "rough day")
    timer.end_message_waits()

    [reply_call] = chat_model.calls
    assert without_times(reply_call.history[-1].text) == "[1] hey\n[2] rough day"


def test_the_webhook_returns_before_the_text_is_checked_or_answered(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
    work_queue: FakeUserWorkQueue,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("oh no, what happened?")
    work_queue.hold()

    assert post_to_webhook(client, telegram_text_update("rough day")) == 200

    assert chat_model.safeguard_calls == []
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == []
    work_queue.run_held()
    assert len(chat_model.safeguard_calls) == 1
    timer.end_message_waits()
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["oh no, what happened?"]


def test_a_burst_of_texts_sent_during_a_reply_gets_one_reply_afterwards_in_order(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("first part\n\nsecond part", "one reply to all of it")
    send_text = chat_channel.send_text

    def send_then_burst(
        chat_id: int, text: str, reply_to_message_id: int | None = None
    ) -> None:
        send_text(chat_id, text, reply_to_message_id)
        if text == "first part":
            post_texts(client, "wait", "actually", "it got worse", "my boss", "lol")

    monkeypatch.setattr(chat_channel, "send_text", send_then_burst)

    send_to_webhook(client, telegram_text_update("hey"))
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == [
        "first part",
        "second part",
    ]
    timer.end_message_waits()

    _, burst_call = chat_model.calls
    users_words = "\n".join(
        without_times(line.text)
        for line in burst_call.history
        if line.role == ChatRole.USER
    )
    assert users_words.endswith("wait\nactually\nit got worse\nmy boss\nlol")
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == [
        "first part",
        "second part",
        "one reply to all of it",
    ]


def test_a_text_waiting_its_turn_when_the_wait_ends_joins_the_same_message(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
    work_queue: FakeUserWorkQueue,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("oh no, why?")
    post_texts(client, "one")
    work_queue.hold(TEXTS_LINE_PREFIX)

    post_texts(client, "two")
    timer.end_message_waits()
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == []
    work_queue.run_held()
    timer.end_message_waits()

    [reply_call] = chat_model.calls
    assert without_times(reply_call.history[-1].text) == "[1] one\n[2] two"
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == ["oh no, why?"]


def test_a_reply_held_back_for_a_message_waiting_its_turn_is_sent_once_it_is_handled(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
    work_queue: FakeUserWorkQueue,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("hi you")
    post_texts(client, "hey")
    work_queue.hold(TEXTS_LINE_PREFIX)
    voice_note = telegram_message_update(
        {"voice": {"file_id": "voice-1", "file_unique_id": "voice-1"}}
    )

    assert post_to_webhook(client, voice_note) == 200
    timer.end_message_waits()
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == []
    work_queue.run_held()

    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == [
        seeded_settings["unsupported_message_reply"],
        "hi you",
    ]
