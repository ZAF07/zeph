from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import connect_telegram
from tests.test_curiosities import PRESENTATION, presentation_is_due, stored_curiosities
from tests.test_curiosity_pace_in_replies import send
from tests.test_life_threads import start_mei_thread
from tests.test_moves import reply_to
from tests.test_next_move import earlier_casual_plans_seen

MONEY_AIM = {
    "aim": "understand their money situation: savings, how long they can last",
    "from": "conversation",
    "curiosity": None,
    "thread": None,
    "status": "learning",
    "learned_so_far": ["about 3 months of savings", "mum may help"],
    "still_missing": ["any debts or fixed costs", "whether they'd take any job"],
    "changed_because": None,
    "purpose": "life_map",
    "area": "money",
    "formulation": None,
}


def saved_learning_aims(engine: Engine) -> list[dict[str, Any] | None]:
    """The learning aim saved in each Casual Plan's form, oldest first."""
    with engine.connect() as connection:
        return list(
            connection.execute(
                text(
                    "SELECT form -> 'learning_aim' FROM casual_plans ORDER BY position"
                )
            ).scalars()
        )


def test_a_learning_aim_is_saved_and_shown_to_the_next_casual_planner(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    reply_to(client, chat_model, "they cut my salary by 30%", learning_aim=MONEY_AIM)
    reply_to(client, chat_model, "yeah it sucks")

    [saved, _] = saved_learning_aims(engine)
    assert saved is not None
    assert saved["aim"] == MONEY_AIM["aim"]
    assert saved["source"] == "conversation"
    assert saved["status"] == "learning"
    assert saved["learned_so_far"] == MONEY_AIM["learned_so_far"]
    assert saved["still_missing"] == MONEY_AIM["still_missing"]
    earlier = earlier_casual_plans_seen(chat_model)
    assert (
        "Learning aim (learning, from the conversation, for the Life Map: money): "
        "understand their money "
        "situation: savings, how long they can last. Learned so far: about 3 "
        "months of savings; mum may help. Still missing: any debts or fixed "
        "costs; whether they'd take any job."
    ) in earlier


def test_a_set_aside_aim_keeps_why_it_changed(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    set_aside = {**MONEY_AIM, "status": "set_aside", "changed_because": "brushed_off"}

    reply_to(client, chat_model, "can we not talk money", learning_aim=set_aside)
    reply_to(client, chat_model, "anyway, the game last night")

    [saved, _] = saved_learning_aims(engine)
    assert saved is not None
    assert saved["status"] == "set_aside"
    assert saved["changed_because"] == "brushed_off"
    assert (
        "Learning aim (set aside, brushed off, from the conversation, for the Life "
        "Map: money)"
    ) in earlier_casual_plans_seen(chat_model)


@pytest.mark.parametrize(
    "odd_aim",
    [
        "understand their money situation",
        ["understand their money situation"],
        {**MONEY_AIM, "aim": ""},
        {**MONEY_AIM, "aim": None},
        {**MONEY_AIM, "from": "a hunch"},
        {**MONEY_AIM, "status": "done"},
    ],
)
def test_an_odd_learning_aim_reads_as_no_aim_and_the_reply_still_goes_out(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    engine: Engine,
    odd_aim: object,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    reply_to(client, chat_model, "they cut my salary by 30%", learning_aim=odd_aim)

    assert saved_learning_aims(engine) == [None]
    assert chat_channel.sent[-1].text == "ok"


def test_odd_learned_and_missing_lists_read_as_empty(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    odd_lists = {
        **MONEY_AIM,
        "learned_so_far": "about 3 months of savings",
        "still_missing": [4, "", " any debts "],
        "changed_because": 7,
    }

    reply_to(client, chat_model, "they cut my salary by 30%", learning_aim=odd_lists)

    [saved] = saved_learning_aims(engine)
    assert saved is not None
    assert saved["learned_so_far"] == []
    assert saved["still_missing"] == ["any debts"]
    assert saved["changed_because"] == ""


def test_an_aim_from_a_due_curiosity_points_at_it_and_an_unlisted_number_is_dropped(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)
    from_curiosity = {
        **MONEY_AIM,
        "aim": "how the board presentation went",
        "from": "curiosity",
    }

    send(
        client,
        chat_model,
        clock,
        "hey",
        learning_aim={**from_curiosity, "curiosity": 1, "thread": 1},
    )
    seen = send(
        client,
        chat_model,
        clock,
        "busy day",
        learning_aim={**from_curiosity, "curiosity": 7},
    )

    [presentation] = stored_curiosities(engine)
    [listed, unlisted] = saved_learning_aims(engine)[-2:]
    assert listed is not None and unlisted is not None
    assert listed["curiosity_id"] == str(presentation["id"])
    assert listed["curiosity_question"] == PRESENTATION
    assert listed["thread_id"] is None
    assert unlisted["curiosity_id"] is None
    assert unlisted["aim"] == "how the board presentation went"
    assert f'from the Curiosity "{PRESENTATION}"' in seen


def test_an_aim_from_a_reminded_thread_points_at_it_and_only_from_the_thread_list(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    start_mei_thread(client, chat_model, clock, scheduler, seeded_settings)
    from_thread = {**MONEY_AIM, "aim": "how things are with Mei now", "from": "thread"}

    send(
        client,
        chat_model,
        clock,
        "Mei called me today",
        learning_aim={**from_thread, "thread": 1, "curiosity": 1},
    )
    seen = send(
        client,
        chat_model,
        clock,
        "Mei again",
        learning_aim={**from_thread, "thread": 9},
    )

    [listed, unlisted] = saved_learning_aims(engine)[-2:]
    assert listed is not None and unlisted is not None
    assert listed["thread_title"] == "Falling-out with Mei"
    assert listed["thread_id"] is not None
    assert listed["curiosity_id"] is None
    assert unlisted["thread_id"] is None
    assert 'from the Life Thread "Falling-out with Mei"' in seen


def test_an_earlier_casual_planner_saved_without_a_learning_aim_still_reads(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    reply_to(client, chat_model, "they cut my salary by 30%", learning_aim=MONEY_AIM)
    with engine.begin() as connection:
        connection.execute(text("UPDATE casual_plans SET form = form - 'learning_aim'"))

    reply_to(client, chat_model, "yeah it sucks")

    assert "Learning aim" not in earlier_casual_plans_seen(chat_model)
    assert chat_channel.sent[-1].text == "ok"


@pytest.mark.parametrize("written", ["brushed off", "Brushed_Off", " brushed-off "])
def test_a_brush_off_written_another_way_is_saved_as_the_fixed_value(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    engine: Engine,
    written: str,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    set_aside = {**MONEY_AIM, "status": "set_aside", "changed_because": written}

    reply_to(client, chat_model, "can we not talk money", learning_aim=set_aside)

    [saved] = saved_learning_aims(engine)
    assert saved is not None
    assert saved["changed_because"] == "brushed_off"
