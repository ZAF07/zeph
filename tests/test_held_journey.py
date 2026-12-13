from datetime import timedelta

from companion.core.direction_rules import OVERWHELMED_REASON
from tests.fakes import director_answer, stage_plan_answer, understanding_answer
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_conversation_director import directions, director_sees
from tests.test_journeys import World, world
from tests.test_understand_stage_planner import at_explore_together, say

__all__ = ["world"]

ASK = "Ask what they would want the catch-ups to give them."
ANSWER = "just to feel like I matter to them"


def upset(world: World, message: str) -> None:
    """Send a message the Understanding reads as overwhelmed, a minute later."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", distress="overwhelmed")
    )
    world.chat_model.script("That sounds really hard. I'm here.")
    send_to_webhook(world.client, telegram_text_update(message))


def casual_planner_sees(world: World) -> str:
    """What the latest Casual Planner call was given."""
    return world.chat_model.casual_planner_calls[-1].history[0].text


def test_being_upset_mid_validate_holds_the_journey_and_a_calm_message_goes_back(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    say(world, "they never check in after meetups", stage_plan_answer(ASK))
    say(world, ANSWER, stage_plan_answer("Check the point fits them."))
    director_calls = len(world.chat_model.director_calls)

    upset(world, "So fucked yo")

    assert len(world.chat_model.director_calls) == director_calls
    held = directions(world)[-1]
    assert held["direction"] == "casual"
    assert held["reason"] == OVERWHELMED_REASON
    assert held["journey_id"] is None
    assert held["held_journey_id"] == journey_id
    assert held["drift_count"] == 0
    planner_input = casual_planner_sees(world)
    assert "A Journey is held open" in planner_input
    assert "ask nothing about it" in planner_input
    assert "Explore it together" not in planner_input
    assert ASK not in planner_input

    upset(world, "I just can't with them")

    assert directions(world)[-1]["held_journey_id"] == journey_id

    say(
        world,
        "ok sorry, I'm alright now",
        stage_plan_answer("Pick up where the check left off."),
        director=director_answer("understand", 1, "Calm again: back to it."),
    )

    sees = director_sees(world)
    assert "Held Journey: [1]" in sees
    assert "Due Journey" in sees
    back = directions(world)[-1]
    assert back["direction"] == "understand"
    assert back["journey_id"] == journey_id
    assert back["due_journey_id"] == journey_id
    assert back["held_journey_id"] is None
    assert not back["drifted"]
    assert back["drift_count"] == 0


def test_a_calm_casual_reply_keeps_the_journey_held_and_due(world: World) -> None:
    _, journey_id = at_explore_together(world)
    say(world, "they never check in after meetups", stage_plan_answer(ASK))
    upset(world, "So fucked yo")

    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(director_answer("casual", None, "Still raw."))
    world.chat_model.script("yeah")
    send_to_webhook(world.client, telegram_text_update("thanks for listening"))

    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["held_journey_id"] == journey_id
    assert record["due_journey_id"] == journey_id
    assert "Held Journey: [1]" in director_sees(world)
