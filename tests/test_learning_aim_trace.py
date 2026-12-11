from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import connect_telegram, owner_headers
from tests.test_curiosity_pace_in_replies import send
from tests.test_learned_aims_kept import COOKING_AIM, MEI_AIM, end_now
from tests.test_learning_aim import MONEY_AIM
from tests.test_life_threads import start_mei_thread
from tests.test_model_call_log import (
    list_traces,
    newest_call,
    open_trace,
    stored_model_calls,
)


def newest_curiosity_keeping_call(
    client: TestClient, admin: dict[str, str]
) -> dict[str, Any]:
    """Open the newest Conversation-end trace and return its Curiosity keeping call."""
    newest = next(
        trace
        for trace in list_traces(client, admin)
        if trace["kind"] == "conversation_end"
    )
    calls = open_trace(client, admin, newest["trace_id"])["calls"]
    return next(call for call in calls if call["step"] == "curiosities")


def test_a_plain_users_casual_planner_shape_holds_the_aims_facts_and_never_words(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)

    casual_plan = newest_call(
        client, owner_headers(client, auth_verifier), "casual_planner"
    )
    assert casual_plan["content"] is None
    assert casual_plan["casual_plan_shape"]["learning_aim"] == {
        "source": "conversation",
        "status": "learning",
        "changed": False,
        "brushed_off": False,
        "learned": 2,
        "missing": 2,
        "purpose": "life_map",
    }
    for words in (MONEY_AIM["aim"], "about 3 months of savings", "any debts"):
        assert words not in str(casual_plan)
        assert not any(words in row for row in stored_model_calls(engine))


def test_a_brushed_off_aim_shows_it_changed_and_was_brushed_off(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    brushed_off = {**MONEY_AIM, "status": "set_aside", "changed_because": "brushed_off"}

    send(client, chat_model, clock, "can we not talk money", learning_aim=brushed_off)

    shape = newest_call(client, owner_headers(client, auth_verifier), "casual_planner")[
        "casual_plan_shape"
    ]["learning_aim"]
    assert (shape["status"], shape["changed"], shape["brushed_off"]) == (
        "set_aside",
        True,
        True,
    )


def test_an_aim_changed_for_another_reason_shows_changed_but_not_brushed_off(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    richer = {**COOKING_AIM, "changed_because": "something richer came up"}

    send(client, chat_model, clock, "oh my sister got engaged", learning_aim=richer)

    shape = newest_call(client, owner_headers(client, auth_verifier), "casual_planner")[
        "casual_plan_shape"
    ]["learning_aim"]
    assert shape == {
        "source": "engaging",
        "status": "learning",
        "changed": True,
        "brushed_off": False,
        "learned": 0,
        "missing": 0,
        "purpose": "life_map",
    }


def test_a_casual_planner_without_an_aim_has_no_aim_in_its_shape(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    send(client, chat_model, clock, "hey")

    shape = newest_call(client, owner_headers(client, auth_verifier), "casual_planner")[
        "casual_plan_shape"
    ]
    assert shape["learning_aim"] is None


def test_the_conversation_end_trace_counts_curiosities_from_aims_and_brush_offs(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    start_mei_thread(client, chat_model, clock, scheduler, seeded_settings)
    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)
    send(
        client,
        chat_model,
        clock,
        "can we not talk money",
        learning_aim={
            **MONEY_AIM,
            "status": "set_aside",
            "changed_because": "brushed_off",
        },
    )
    send(client, chat_model, clock, "mei called me", learning_aim=MEI_AIM)
    send(client, chat_model, clock, "anyway, dinner", learning_aim=COOKING_AIM)

    end_now(chat_model, clock, scheduler, seeded_settings)

    call = newest_curiosity_keeping_call(client, owner_headers(client, auth_verifier))
    assert call["curiosity_keeping_shape"] == {
        "written_from_aims": 1,
        "skipped_as_brushed_off": 1,
    }
    assert call["content"] is None


def test_a_conversation_end_without_aims_counts_none(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    send(client, chat_model, clock, "hey")

    end_now(chat_model, clock, scheduler, seeded_settings)

    call = newest_curiosity_keeping_call(client, owner_headers(client, auth_verifier))
    assert call["curiosity_keeping_shape"] == {
        "written_from_aims": 0,
        "skipped_as_brushed_off": 0,
    }


def test_a_learned_aim_brushed_off_afterwards_is_not_counted_as_skipped(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    learned = {**MONEY_AIM, "status": "learned", "still_missing": []}
    send(client, chat_model, clock, "savings are fine, 6 months", learning_aim=learned)
    send(
        client,
        chat_model,
        clock,
        "anyway enough about that",
        learning_aim={**COOKING_AIM, "changed_because": "brushed_off"},
    )

    end_now(chat_model, clock, scheduler, seeded_settings)

    call = newest_curiosity_keeping_call(client, owner_headers(client, auth_verifier))
    assert call["curiosity_keeping_shape"] == {
        "written_from_aims": 0,
        "skipped_as_brushed_off": 0,
    }
