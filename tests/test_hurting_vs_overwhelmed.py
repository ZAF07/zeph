"""Pain alone never holds Zeph back: Hurting carries on, Overwhelmed holds."""

from datetime import timedelta

from companion.core.direction_rules import OVERWHELMED_REASON
from companion.core.stage_planner import HELD_BACK_WITHOUT_VALID_REASON
from tests.fakes import director_answer, stage_plan_answer, understanding_answer
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_conversation_director import directions, director_sees
from tests.test_journeys import World, rows
from tests.test_understand_stage_planner import (
    at_explore_together,
    latest_turn,
    planner_sees,
    reply_told,
    say,
    world,
)

__all__ = ["world"]

ASK = "Ask what they would want the catch-ups to give them."
ACKNOWLEDGE_AND_ASK = (
    "That's a lot to carry, giving that much and getting nothing back. Is it "
    "mostly them, or has it happened with other people as well?"
)
HURTING_MESSAGE = "honestly it hurts. I gave them so much and get nothing back"


def feeling(world: World, distress: str) -> None:
    """Script the next Understanding to read the given distress level."""
    world.chat_model.script_understanding(
        understanding_answer(mood="hurt", intensity="high", distress=distress)
    )


def overwhelmed(world: World, message: str) -> None:
    """Send a message the Understanding reads as Overwhelmed, a minute later."""
    world.clock.advance(timedelta(minutes=1))
    feeling(world, "overwhelmed")
    world.chat_model.script("That sounds really hard. I'm here.")
    send_to_webhook(world.client, telegram_text_update(message))


def test_hurting_mid_journey_keeps_the_stage_and_the_planner_moves_the_step(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    say(world, "they never check in after meetups", stage_plan_answer(ASK))
    director_calls = len(world.chat_model.director_calls)

    feeling(world, "hurting")
    say(world, HURTING_MESSAGE, stage_plan_answer(ACKNOWLEDGE_AND_ASK))

    assert len(world.chat_model.director_calls) == director_calls + 1
    assert "Distress: Hurting" in director_sees(world)
    assert "Distress: Hurting" in planner_sees(world)
    record = directions(world)[-1]
    assert record["direction"] == "understand"
    assert record["journey_id"] == journey_id
    assert record["held_journey_id"] is None
    [latest_plan] = rows(
        world, "SELECT form FROM stage_plans ORDER BY made_at DESC LIMIT 1"
    )
    assert latest_plan["form"]["step_aim"] == ACKNOWLEDGE_AND_ASK
    assert latest_plan["form"]["lead_move"] == "Get curious"
    assert ACKNOWLEDGE_AND_ASK in reply_told(world)


def test_hurting_then_overwhelmed_holds_at_once_and_a_calm_message_goes_back(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    feeling(world, "hurting")
    say(world, HURTING_MESSAGE, stage_plan_answer(ACKNOWLEDGE_AND_ASK))
    director_calls = len(world.chat_model.director_calls)

    overwhelmed(world, "I can't stop crying, this is too much")

    assert len(world.chat_model.director_calls) == director_calls
    held = directions(world)[-1]
    assert (held["direction"], held["reason"]) == ("casual", OVERWHELMED_REASON)
    assert held["held_journey_id"] == journey_id

    say(
        world,
        "ok. I'm a bit better now",
        stage_plan_answer("Pick up where the check left off."),
        director=director_answer("understand", 1, "Calm again: back to it."),
    )

    assert "Held Journey: [1]" in director_sees(world)
    back = directions(world)[-1]
    assert (back["direction"], back["journey_id"]) == ("understand", journey_id)
    assert back["held_journey_id"] is None


def test_overwhelmed_as_a_reason_while_only_hurting_is_no_valid_reason(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    say(world, "they never check in after meetups", stage_plan_answer(ASK))
    not_now = stage_plan_answer(
        "Be with them.", lead_move=None, not_now_reason="overwhelmed"
    )
    world.chat_model.script_understand_stage_planner(not_now)

    feeling(world, "hurting")
    say(world, HURTING_MESSAGE, not_now)

    assert latest_turn(world).count("understand_stage_planner") == 2
    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["held_journey_id"] == journey_id
    assert str(record["reason"]).startswith(
        "Stage Planner held back without a valid reason."
    )
    assert HELD_BACK_WITHOUT_VALID_REASON in (
        world.chat_model.casual_planner_calls[-1].history[0].text
    )
