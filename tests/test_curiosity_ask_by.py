from datetime import timedelta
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
from tests.telegram_helpers import connect_telegram
from tests.test_curiosities import (
    PRESENTATION,
    casual_planner_sees,
    end_conversation,
    new_curiosity,
    stored_curiosities,
)
from tests.test_older_summaries import set_settings

INTERVIEW = "How did the interview go?"


def ask_by_day_per_question(engine: Engine) -> dict[str, str]:
    """Read each saved Curiosity's "ask by" day, by its question."""
    return {
        row["question"]: str(row["not_after"]) for row in stored_curiosities(engine)
    }


def test_a_new_curiosity_without_an_ask_by_day_gets_the_default_and_one_with_keeps_it(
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
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "presentation Thursday, interview Friday, and the cat is poorly",
        [
            new_curiosity(),
            {**new_curiosity(ask=INTERVIEW), "not_after": "2026-11-16"},
            new_curiosity(ask="How is the cat?", not_before=None),
            {**new_curiosity(ask="Odd day?"), "not_after": "2026-11-12"},
        ],
    )

    assert ask_by_day_per_question(engine) == {
        PRESENTATION: "2026-11-20",
        INTERVIEW: "2026-11-16",
        "How is the cat?": "2026-11-18",
        "Odd day?": "2026-11-20",
    }


def test_the_admin_set_number_of_days_changes_the_default_ask_by_day(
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
    set_settings(client, auth_verifier, {"curiosity_ask_by_days": 3})
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "big presentation to the board on Thursday, so nervous",
        [new_curiosity()],
    )

    assert ask_by_day_per_question(engine) == {PRESENTATION: "2026-11-16"}


def test_a_curiosity_past_its_ask_by_day_is_not_offered(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "interview on Friday, wish me luck",
        [{**new_curiosity(ask=INTERVIEW), "not_after": "2026-11-16"}],
    )

    clock.advance(timedelta(days=5))
    on_the_last_day = casual_planner_sees(client, chat_model, "hey you")
    clock.advance(timedelta(days=1))
    the_day_after = casual_planner_sees(client, chat_model, "morning")

    assert f"[1] {INTERVIEW}" in on_the_last_day
    assert INTERVIEW not in the_day_after


def test_moving_not_before_moves_the_ask_by_day_and_other_changes_keep_it(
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
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "presentation Thursday, and the cat is poorly",
        [new_curiosity(), new_curiosity(ask="How is the cat?", not_before=None)],
    )

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "presentation moved to the 25th; the cat saw the vet",
        [
            {"curiosity": 1, "not_before": "2026-11-26", "not_after": None},
            {"curiosity": 2, "why": "The cat saw the vet.", "not_after": None},
        ],
    )
    keeper_saw = chat_model.curiosity_keeping_calls[-1].history[0].text

    assert (
        f"(waiting; not before 13 Nov 2026; ask by 20 Nov 2026; sensitivity low) "
        f"{PRESENTATION}"
    ) in keeper_saw
    assert ask_by_day_per_question(engine) == {
        PRESENTATION: "2026-12-03",
        "How is the cat?": "2026-11-18",
    }
