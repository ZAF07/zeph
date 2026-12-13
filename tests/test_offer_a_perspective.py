from typing import Any

from fastapi.testclient import TestClient

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
    stage_plan_answer,
)
from tests.telegram_helpers import connect_telegram
from tests.test_journeys import World, end_now, rows, world
from tests.test_move_outcomes import (
    end_the_conversation,
    maya_headers,
    move_outcome,
    move_outcome_keeping_answer,
    move_outcomes,
    send_with_moves,
)
from tests.test_moves import when_it_fits
from tests.test_understand_stage_planner import planner_sees, say, understand_journey

__all__ = ["world"]

OFFER = "Offer a perspective"
EXPLAIN = "Explain"
EXPECTATIONS = (
    "I shouldn't be setting expectations on them. Gotta let them be who they are."
)
WISH = (
    "Say that letting them be who they are doesn't mean they have to stop "
    "wanting friends who show up: they can drop the expectation and keep the wish."
)


def test_on_a_journey_explain_takes_its_place_and_gets_an_outcome(
    world: World,
) -> None:
    understand_journey(world)

    say(world, EXPECTATIONS, stage_plan_answer(WISH, lead_move=EXPLAIN, knowledge=[1]))

    shown = planner_sees(world)
    assert f"- {EXPLAIN}: {when_it_fits(EXPLAIN)}" in shown
    assert f"- {OFFER}:" not in shown
    [plan] = rows(world, "SELECT form FROM stage_plans")
    assert plan["form"]["lead_move"] == EXPLAIN

    world.chat_model.script_move_outcome_keeping(
        move_outcome_keeping_answer([move_outcome(1)])
    )
    end_now(world)

    keeper_saw = world.chat_model.move_outcome_keeping_calls[-1].history[0].text
    assert f"[1] {EXPLAIN} (lead)" in keeper_saw
    assert f"Journey step Get context; lead {EXPLAIN};" in keeper_saw
    [outcome] = rows(world, "SELECT move, role FROM move_outcomes")
    assert (outcome["move"], outcome["role"]) == (EXPLAIN, "lead")


def test_the_casual_planner_may_offer_a_perspective_and_it_gets_an_outcome(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    send_with_moves(
        client, chat_model, EXPECTATIONS, need="Think it through", lead_move=OFFER
    )

    asked = chat_model.casual_planner_calls[-1].history[0].text
    assert f"- {OFFER}: {when_it_fits(OFFER)}" in asked
    allowed = asked.split("Moves each Need allows:")[1]
    think_it_through = next(
        line for line in allowed.splitlines() if line.startswith("- Think it through:")
    )
    be_heard = next(
        line for line in allowed.splitlines() if line.startswith("- Be heard:")
    )
    assert OFFER in think_it_through
    assert OFFER not in be_heard

    end_the_conversation(
        chat_model, clock, scheduler, seeded_settings, [move_outcome(1)]
    )

    keeper_saw = chat_model.move_outcome_keeping_calls[-1].history[0].text
    assert f"[1] {OFFER} (lead)" in keeper_saw
    [outcome] = move_outcomes(client, maya_headers(auth_verifier))
    assert (outcome["move"], outcome["role"]) == (OFFER, "lead")
