"""Conversation-end Journey judging ends Explore it together from Casual turns only.

ADR-0050, ADR-0051: "recognised" applies Aware as the Journey check does; a
turn the Journey check already judged is never judged again.

Times are UTC, the test User's own time zone.
"""

import json
from datetime import timedelta

from companion.core.journey_judging import CASUAL_TURNS_HEADING
from companion.core.models import JourneyStatus, JourneyStepName, JourneyStepStatus
from tests.fakes import director_answer, journey_check_answer, stage_plan_answer
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_aware import QUOTE, SEES_IT
from tests.test_curiosities import end_current_conversation
from tests.test_formulation_sharing import stored_formulation
from tests.test_formulations import formulation_answer, proposed
from tests.test_journeys import World, world
from tests.test_understand_stage_planner import (
    NOT_ME,
    NOT_QUITE,
    REVISED_HYPOTHESIS,
    at_explore_together,
    say,
    step_status,
    stored_journey,
)

__all__ = ["world"]

CASUAL = director_answer("casual", None, "They moved on.", leave_reason="not_now")
UNSURE = "hmm, not sure honestly"


def chat_casually(world: World, message: str) -> None:
    """Send a message the Director makes Casual, a minute after the last."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(CASUAL)
    world.chat_model.script("ha, fair enough")
    send_to_webhook(world.client, telegram_text_update(message))


def explore_then_casual(world: World, *casual_messages: str) -> None:
    """Take Explore it together once, then chat Casually."""
    say(world, "it's been a long week", stage_plan_answer("Ask if it fits."))
    for message in casual_messages:
        chat_casually(world, message)


def judging_answer(
    answer: str, outcome: str | None = None, note: str | None = None
) -> str:
    """Write a Journey judging answer for item 1."""
    return json.dumps(
        {"journeys": [{"item": 1, "answer": answer, "outcome": outcome, "note": note}]}
    )


def casual_turns_shown(world: World) -> str:
    """The Casual-turn messages the latest judging call was shown."""
    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    return judged.split(CASUAL_TURNS_HEADING)[1].split("The Conversation:")[0]


def end_with_judging(world: World, answer: str) -> None:
    """End the Conversation with the given Journey judging answer."""
    world.chat_model.script_journey_judging(answer)
    end_current_conversation(
        world.chat_model, world.clock, world.scheduler, world.seeded_settings, []
    )


def test_recognised_on_casual_turns_applies_aware_at_the_end(world: World) -> None:
    formulation_id, journey_id = at_explore_together(world, supporting=1)
    explore_then_casual(world, SEES_IT)

    end_with_judging(world, judging_answer("recognised", QUOTE, "a real moment"))

    assert len(world.chat_model.step_check_calls) == 0
    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert world.seeded_settings["exit_criteria_explore_together"] in judged
    assert world.seeded_settings["exit_criteria_aware"] in judged
    assert SEES_IT in casual_turns_shown(world)
    journey = stored_journey(world, journey_id)
    aware = next(step for step in journey.steps if step.step == JourneyStepName.AWARE)
    assert (aware.status, aware.outcome) == (JourneyStepStatus.REACHED, QUOTE)
    assert journey.status == JourneyStatus.ENDED
    assert stored_formulation(world.engine, formulation_id)["status"] == (
        "supported_and_relevant"
    )


def test_revised_at_conversation_end_rewrites_it_and_stays_in_explore_together(
    world: World,
) -> None:
    formulation_id, journey_id = at_explore_together(world)
    explore_then_casual(world, NOT_QUITE)
    world.chat_model.script_formulations(
        formulation_answer(
            proposed(
                knowledge=1,
                hypothesis=REVISED_HYPOTHESIS,
                evidence={1: "contradicts", 2: "supports", 3: "supports"},
            )
        )
    )

    end_with_judging(
        world, judging_answer("revised", NOT_QUITE, "the fight, not pleasing them")
    )

    shown = world.chat_model.formulation_calls[-1].history[0].text
    assert f'"{NOT_QUITE}"' in shown
    revised = stored_formulation(world.engine, formulation_id)
    assert revised["hypothesis"] == REVISED_HYPOTHESIS
    assert revised["status"] == "exploring"
    assert revised["revised_because"] == NOT_QUITE
    journey = stored_journey(world, journey_id)
    assert journey.status == JourneyStatus.ACTIVE
    assert step_status(journey, JourneyStepName.GET_CONTEXT) == (
        JourneyStepStatus.REACHED
    )
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )


def test_rejected_at_conversation_end_sets_it_aside_and_ends_the_journey(
    world: World,
) -> None:
    formulation_id, journey_id = at_explore_together(world)
    explore_then_casual(world, NOT_ME)

    end_with_judging(world, judging_answer("rejected", NOT_ME, "says it isn't them"))

    rejected = stored_formulation(world.engine, formulation_id)
    assert rejected["status"] == "set_aside"
    assert rejected["rejected_at"] is not None
    journey = stored_journey(world, journey_id)
    assert journey.status == JourneyStatus.ENDED
    assert (
        step_status(journey, JourneyStepName.EXPLORE_TOGETHER)
        == JourneyStepStatus.REACHED
    )


def test_an_ending_whose_quote_is_not_their_words_is_dropped(world: World) -> None:
    formulation_id, journey_id = at_explore_together(world)
    explore_then_casual(world, SEES_IT)

    end_with_judging(
        world, judging_answer("rejected", "that isn't me at all", "made up")
    )

    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )


def test_not_sure_at_the_end_leaves_explore_together_open(world: World) -> None:
    formulation_id, journey_id = at_explore_together(world)
    explore_then_casual(world, UNSURE)

    end_with_judging(world, judging_answer("not_reached"))

    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )
    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"


def test_aware_mid_conversation_is_not_undone_at_the_end(world: World) -> None:
    formulation_id, journey_id = at_explore_together(world)
    say(
        world,
        SEES_IT,
        stage_plan_answer("Not asked: code sums it up."),
        journey_check_answer("aware", QUOTE, "a real moment"),
    )
    chat_casually(world, NOT_ME)

    end_with_judging(world, judging_answer("rejected", NOT_ME, "says it isn't them"))

    judged = [call.history[0].text for call in world.chat_model.journey_judging_calls]
    assert not any("Step Explore it together" in text for text in judged)
    journey = stored_journey(world, journey_id)
    assert journey.status == JourneyStatus.ENDED
    assert step_status(journey, JourneyStepName.AWARE) == JourneyStepStatus.REACHED
    kept = stored_formulation(world.engine, formulation_id)
    assert (kept["status"], kept["rejected_at"]) == ("supported_and_relevant", None)


def test_words_the_journey_check_already_judged_are_not_judged_again(
    world: World,
) -> None:
    formulation_id, journey_id = at_explore_together(world, supporting=1)
    say(world, SEES_IT, stage_plan_answer("Ask what that weekend cost them."))
    chat_casually(world, "anyway, dinner time")

    end_with_judging(world, judging_answer("recognised", QUOTE, "a real moment"))

    shown = casual_turns_shown(world)
    assert "anyway, dinner time" in shown
    assert SEES_IT not in shown
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )
    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"
