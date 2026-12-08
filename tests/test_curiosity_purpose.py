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
    PLEASING_HYPOTHESIS,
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


def test_a_next_move_is_saved_with_the_purpose_and_target_it_names_or_not_at_all(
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
    formulation_id = seed_formulation(engine, clock, version_id, status="set_aside")
    open_id = seed_formulation(
        engine,
        clock,
        version_id,
        status="exploring",
        hypothesis="They may rush.",
        shared_at=clock.now() - timedelta(days=3),
    )
    seed_formulation(engine, clock, version_id, hypothesis="Not told yet.")
    next_move = {"aim": "next_move", "area": None}

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "still stuck on deploying the app, and my boss asked me to stay late",
        [
            {
                **new_curiosity(ask=HOST),
                **next_move,
                "purpose": "life_map",
                "area": "work",
            },
            {
                **new_curiosity(ask=SAYING_NO),
                **next_move,
                "purpose": "journey",
                "journey": 1,
            },
            {**new_curiosity(ask=NO_PURPOSE), **next_move, "area": "home"},
        ],
    )

    shown = keeper_saw(chat_model)
    assert "Journeys: possible reasons Zeph told them and is exploring" in shown
    assert "[1] They may rush." in shown
    assert PLEASING_HYPOTHESIS not in shown
    assert "Not told yet." not in shown
    assert "- work (Work and career). Missing: " in shown
    host, saying_no = row_with(engine, HOST), row_with(engine, SAYING_NO)
    assert (host["purpose"], host["life_area"], host["formulation_id"]) == (
        "life_map",
        "work",
        None,
    )
    assert (saying_no["purpose"], saying_no["life_area"]) == ("journey", None)
    assert saying_no["formulation_id"] == open_id != formulation_id
    assert NO_PURPOSE not in {row["question"] for row in stored_curiosities(engine)}


def test_share_and_life_map_curiosities_are_saved_with_their_purpose_and_target(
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
    formulation_id = seed_formulation(engine, clock, publish_pleasing(engine, embedder))

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )

    by_aim = {row["aim"]: row for row in all_curiosities(engine)}
    share, life_map = by_aim["share_formulation"], by_aim["life_map"]
    assert (share["purpose"], share["formulation_id"]) == ("journey", formulation_id)
    assert (life_map["purpose"], life_map["life_area"]) == ("life_map", "work")


def test_a_natural_chat_aim_is_not_kept_but_life_map_and_journey_aims_are(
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
    formulation_id = seed_formulation(
        engine,
        clock,
        publish_pleasing(engine, embedder),
        status="exploring",
        shared_at=clock.now() - timedelta(days=3),
    )
    chatty = {
        **MONEY_AIM,
        "aim": "keep the chat going about the match",
        "purpose": "natural_chat",
        "area": None,
    }
    saying_yes = {
        **MONEY_AIM,
        "aim": "what happens just before they say yes",
        "purpose": "journey",
        "area": None,
        "formulation": 1,
    }

    send(client, chat_model, clock, "did you see the match", learning_aim=chatty)
    end_now(chat_model, clock, scheduler, seeded_settings)
    assert curiosities_from_aims(engine) == []

    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)
    end_now(chat_model, clock, scheduler, seeded_settings)
    [money] = curiosities_from_aims(engine)
    assert (money["purpose"], money["life_area"]) == ("life_map", "money")

    shown = send(client, chat_model, clock, "said yes again", learning_aim=saying_yes)
    end_now(chat_model, clock, scheduler, seeded_settings)
    assert f"[1] (exploring) {PLEASING_HYPOTHESIS}" in shown
    [_, journey] = curiosities_from_aims(engine)
    assert (journey["purpose"], journey["formulation_id"]) == (
        "journey",
        formulation_id,
    )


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
    assert "Purpose: Journey (a possible reason not told yet)." in shown
    assert "Life areas, by key, for a Life Map learning aim's area:" in shown
    assert "- money (Money)" in shown
