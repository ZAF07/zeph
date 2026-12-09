import logging
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import connect_telegram
from tests.test_curiosities import (
    casual_planner_sees,
    end_conversation,
    new_curiosity,
    stored_curiosities,
)
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import (
    publish_pleasing,
    seed_formulation,
)
from tests.test_learned_aims_kept import curiosities_from_aims, end_now, keeper_saw
from tests.test_learning_aim import MONEY_AIM

CALL_MUM = "Did you get to call your mum?"
SCHOOL_RUN = "How was the school run this morning?"
HOST = "Did you pick a host for the app in the end?"
SAYING_NO = "Did you try saying no to your boss this week?"
NO_PURPOSE = "Where did you get to with the move?"


def row_with(engine: Engine, question: str) -> dict[str, Any]:
    """Read the one saved Curiosity with this question."""
    [row] = [row for row in stored_curiosities(engine) if row["question"] == question]
    return row


def all_curiosities(engine: Engine) -> list[dict[str, Any]]:
    """Read every saved Curiosity, the Life Map ones included, oldest first."""
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text("SELECT * FROM curiosities ORDER BY position")
            ).mappings()
        ]


def test_a_look_back_without_an_area_or_any_curiosity_without_a_goal_is_not_saved(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
    caplog: pytest.LogCaptureFixture,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    with caplog.at_level(logging.WARNING):
        end_conversation(
            client,
            chat_model,
            clock,
            scheduler,
            seeded_settings,
            "big presentation on Thursday, and I said I'd call mum tonight",
            [
                new_curiosity(area=None),
                new_curiosity(ask=CALL_MUM, aim="commitment", goal=None),
                new_curiosity(ask=SCHOOL_RUN, area="family"),
            ],
        )

    assert [row["question"] for row in stored_curiosities(engine)] == [SCHOOL_RUN]
    assert "A new look_back Curiosity was not saved: it has no target" in caplog.text
    assert "A new commitment Curiosity was not saved: it has no goal" in caplog.text


def test_look_backs_commitments_and_guesses_are_saved_for_the_life_map(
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
        "back from the school run, then the presentation, will call mum later",
        [
            {**new_curiosity(), "purpose": "journey"},
            new_curiosity(ask=CALL_MUM, aim="commitment", area="family"),
            {
                **new_curiosity(ask=SCHOOL_RUN, not_before=None, area="family"),
                "aim": "guess",
                "guess": "they have a child at primary school",
                "guess_kind": "fact",
                "missing_point": "Who is in their family",
            },
        ],
    )

    saved = {row["question"]: row for row in stored_curiosities(engine)}
    assert {
        question: (row["aim"], row["purpose"], row["life_area"], row["missing_point"])
        for question, row in saved.items()
    } == {
        new_curiosity()["ask"]: ("look_back", "life_map", "work", None),
        CALL_MUM: ("commitment", "life_map", "family", None),
        SCHOOL_RUN: ("guess", "life_map", "family", "Who is in their family"),
    }


def test_curiosity_keeping_writes_no_journey_curiosity(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    version_id = publish_pleasing(engine, embedder)
    seed_formulation(
        engine,
        clock,
        version_id,
        status="exploring",
        hypothesis="They may rush.",
        shared_at=clock.now() - timedelta(days=3),
    )
    next_move = {"aim": "next_move", "area": None}

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "still stuck on deploying the app, and my boss asked me to stay late",
        [
            {**new_curiosity(ask=HOST), **next_move, "area": "work"},
            {
                **new_curiosity(ask=SAYING_NO),
                **next_move,
                "purpose": "journey",
                "journey": 1,
            },
            {**new_curiosity(ask=NO_PURPOSE), **next_move},
        ],
    )

    shown = keeper_saw(chat_model)
    assert "Journeys:" not in shown
    assert "They may rush." not in shown
    assert "- work (Work and career). Missing: " in shown
    host = row_with(engine, HOST)
    assert (host["purpose"], host["life_area"], host["formulation_id"]) == (
        "life_map",
        "work",
        None,
    )
    questions = {row["question"] for row in stored_curiosities(engine)}
    assert SAYING_NO not in questions
    assert NO_PURPOSE not in questions
    assert [
        row for row in stored_curiosities(engine) if row["purpose"] == "journey"
    ] == []


def test_a_life_map_curiosity_is_saved_with_its_purpose_and_target(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    seed_formulation(engine, clock, publish_pleasing(engine, embedder))

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )

    by_aim = {row["aim"]: row for row in all_curiosities(engine)}
    assert "share_formulation" not in by_aim
    life_map = by_aim["life_map"]
    assert (life_map["purpose"], life_map["life_area"]) == ("life_map", "work")


def test_a_natural_chat_aim_is_not_kept_but_a_life_map_aim_is(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chatty = {
        **MONEY_AIM,
        "aim": "keep the chat going about the match",
        "purpose": "natural_chat",
        "area": None,
    }

    send(client, chat_model, clock, "did you see the match", learning_aim=chatty)
    end_now(chat_model, clock, scheduler, seeded_settings)
    assert curiosities_from_aims(engine) == []

    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)
    end_now(chat_model, clock, scheduler, seeded_settings)
    [money] = curiosities_from_aims(engine)
    assert (money["purpose"], money["life_area"]) == ("life_map", "money")


def test_a_journey_aim_the_model_writes_has_no_purpose_and_is_not_kept(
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
    journey_aim = {
        **MONEY_AIM,
        "aim": "move the saying-yes Journey forward",
        "purpose": "journey",
        "area": None,
        "formulation": 1,
    }

    send(client, chat_model, clock, "I said yes again", learning_aim=journey_aim)
    end_now(chat_model, clock, scheduler, seeded_settings)

    with engine.connect() as connection:
        [aim] = connection.execute(
            text("SELECT form -> 'learning_aim' FROM casual_plans")
        ).scalars()
    assert aim["purpose"] is None
    assert "formulation_id" not in aim
    assert curiosities_from_aims(engine) == []


def test_a_life_map_aim_without_an_area_is_not_kept(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
    caplog: pytest.LogCaptureFixture,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    send(
        client,
        chat_model,
        clock,
        "they cut my salary",
        learning_aim={**MONEY_AIM, "area": "not an area"},
    )
    with caplog.at_level(logging.WARNING):
        end_now(chat_model, clock, scheduler, seeded_settings)

    assert curiosities_from_aims(engine) == []
    assert "A new learning_aim Curiosity was not saved: it has no target" in (
        caplog.text
    )


def test_the_casual_planner_sees_each_due_curiositys_purpose_and_target(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    seed_formulation(engine, clock, publish_pleasing(engine, embedder))
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "big presentation to the board on Thursday",
        [new_curiosity(not_before=None)],
    )
    clock.advance(timedelta(days=1))

    shown = casual_planner_sees(client, chat_model, "hey")

    assert "Purpose: Life Map (work: Work and career)." in shown
    assert "Life areas, by key, for a Life Map learning aim's area:" in shown
    assert "- money (Money)" in shown
