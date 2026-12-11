"""Conversation-end Journey judging ends Validate, Casual turns included (ADR-0050).

Times are UTC, the test User's own time zone.
"""

import json
from datetime import timedelta
from typing import Any

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.models import JourneyStatus, JourneyStepName, JourneyStepStatus
from tests.fakes import director_answer, stage_plan_answer, step_check_answer
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_curiosities import end_current_conversation
from tests.test_formulation_sharing import stored_formulation, the_user_id
from tests.test_formulations import formulation_answer, proposed
from tests.test_journeys import World, rows, world
from tests.test_recognition import (
    ALL_THREE,
    CONNECTS,
    FIRST,
    RECOGNISES,
    SECOND,
    UNDERSTANDS,
)
from tests.test_understand_stage_planner import (
    NOT_ME,
    NOT_QUITE,
    REVISED_HYPOTHESIS,
    at_validate,
    say,
    step_status,
    stored_journey,
)

__all__ = ["world"]

CASUAL = director_answer("casual", None, "They moved on.")
ANGRY = "And when they don't meet the expectations then yes I do get angry"
UNSURE = "hmm, not sure honestly"


def chat_casually(world: World, message: str) -> None:
    """Send a message the Director makes Casual, a minute after the last."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(CASUAL)
    world.chat_model.script("ha, fair enough")
    send_to_webhook(world.client, telegram_text_update(message))


def validate_then_casual(world: World, *casual_messages: str) -> None:
    """Take Validate once, then chat Casually; no Step Check runs."""
    say(world, "it's been a long week", stage_plan_answer("Ask if it fits."))
    for message in casual_messages:
        chat_casually(world, message)


def judging_answer(
    answer: str,
    outcome: str | None = None,
    note: str | None = None,
    points: tuple[tuple[str, str], ...] = (),
) -> str:
    """Write a Journey judging answer for item 1."""
    return json.dumps(
        {
            "journeys": [
                {
                    "item": 1,
                    "answer": answer,
                    "outcome": outcome,
                    "note": note,
                    "points": [
                        {"point": point, "quote": quote, "note": "shown"}
                        for point, quote in points
                    ],
                }
            ]
        }
    )


def end_with_judging(world: World, answer: str) -> None:
    """End the Conversation with the given Journey judging answer."""
    world.chat_model.script_journey_judging(answer)
    end_current_conversation(
        world.chat_model, world.clock, world.scheduler, world.seeded_settings, []
    )


def recognition_points(world: World) -> list[dict[str, Any]]:
    """The Recognition points kept."""
    return rows(world, "SELECT * FROM recognition_points ORDER BY point")


def test_validate_settled_on_casual_turns_is_recognised_at_conversation_end(
    world: World,
) -> None:
    formulation_id, journey_id = at_validate(world)
    validate_then_casual(world, FIRST, SECOND)

    end_with_judging(
        world, judging_answer("recognised", RECOGNISES, "a real moment", ALL_THREE)
    )

    assert len(world.chat_model.step_check_calls) == 0
    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert world.seeded_settings["exit_criteria_validate"] in judged
    assert world.seeded_settings["exit_criteria_recognise"] in judged
    assert "Recognition points still missing" in judged
    assert FIRST in judged and SECOND in judged
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.VALIDATE) == JourneyStepStatus.REACHED
    assert step_status(journey, JourneyStepName.RECOGNISE) == (
        JourneyStepStatus.REACHED
    )
    assert journey.status == JourneyStatus.ENDED
    assert stored_formulation(world.engine, formulation_id)["status"] == (
        "supported_and_relevant"
    )


def test_recognition_points_shown_on_casual_turns_are_kept_with_quote_and_context(
    world: World,
) -> None:
    at_validate(world)
    validate_then_casual(world, FIRST, SECOND)

    end_with_judging(
        world, judging_answer("recognised", RECOGNISES, "a real moment", ALL_THREE)
    )

    kept = {row["point"]: row for row in recognition_points(world)}
    assert {point: row["quote"] for point, row in kept.items()} == {
        "connects": CONNECTS,
        "recognises": RECOGNISES,
        "understands": UNDERSTANDS,
    }
    context = kept["recognises"]["context"]
    assert context["note"] == "shown"
    assert any(FIRST in line["text"] for line in context["exchange"])


def test_the_10_dec_case_said_on_a_casual_turn_is_applied(world: World) -> None:
    _, journey_id = at_validate(world)
    validate_then_casual(world, ANGRY)

    end_with_judging(
        world, judging_answer("recognised", ANGRY, "names the anger when let down")
    )

    validate = next(
        step
        for step in stored_journey(world, journey_id).steps
        if step.step == JourneyStepName.VALIDATE
    )
    assert (validate.status, validate.outcome) == (JourneyStepStatus.REACHED, ANGRY)
    assert validate.outcome_context is not None


def test_revised_at_conversation_end_rewrites_it_and_goes_back_to_explore(
    world: World,
) -> None:
    formulation_id, journey_id = at_validate(world)
    validate_then_casual(world, NOT_QUITE)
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
    assert revised["status"] == "hypothesised"
    assert revised["revised_because"] == NOT_QUITE
    journey = stored_journey(world, journey_id)
    assert journey.status == JourneyStatus.ACTIVE
    assert step_status(journey, JourneyStepName.EXPLORE) == JourneyStepStatus.PENDING
    assert step_status(journey, JourneyStepName.VALIDATE) == JourneyStepStatus.PENDING


def test_revised_with_other_knowledge_makes_a_new_one_with_its_own_journey(
    world: World,
) -> None:
    formulation_id, journey_id = at_validate(world)
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Conflict avoidance",
            "Giving in to stop an argument before it starts.",
            type="mechanism",
        ),
    )
    validate_then_casual(world, NOT_QUITE)
    world.chat_model.script_formulations(
        formulation_answer(proposed(knowledge=2, hypothesis=REVISED_HYPOTHESIS))
    )

    end_with_judging(world, judging_answer("revised", NOT_QUITE, "the fight"))

    old = stored_formulation(world.engine, formulation_id)
    assert old["status"] == "set_aside"
    assert old["set_aside_revised_at"] is not None
    assert stored_journey(world, journey_id).status == JourneyStatus.ENDED
    [new] = rows(world, f"SELECT * FROM formulations WHERE id != '{formulation_id}'")
    assert new["hypothesis"] == REVISED_HYPOTHESIS
    journeys = build_postgres_repositories(world.engine).journeys.list_for_user(
        the_user_id(world.engine)
    )
    assert any(journey.formulation_id == new["id"] for journey in journeys)


def test_rejected_at_conversation_end_sets_it_aside_and_ends_the_journey(
    world: World,
) -> None:
    formulation_id, journey_id = at_validate(world)
    validate_then_casual(world, NOT_ME)

    end_with_judging(world, judging_answer("rejected", NOT_ME, "says it isn't them"))

    rejected = stored_formulation(world.engine, formulation_id)
    assert rejected["status"] == "set_aside"
    assert rejected["rejected_at"] is not None
    journey = stored_journey(world, journey_id)
    assert journey.status == JourneyStatus.ENDED
    assert step_status(journey, JourneyStepName.VALIDATE) == JourneyStepStatus.REACHED


def test_an_ending_whose_quote_is_not_their_words_is_dropped(world: World) -> None:
    formulation_id, journey_id = at_validate(world)
    validate_then_casual(world, FIRST)

    end_with_judging(
        world,
        judging_answer("rejected", "that isn't me at all", "made up", ALL_THREE),
    )

    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.VALIDATE) == (
        JourneyStepStatus.IN_PROGRESS
    )
    assert recognition_points(world) == []


def test_not_sure_at_the_end_leaves_validate_open(world: World) -> None:
    formulation_id, journey_id = at_validate(world)
    validate_then_casual(world, UNSURE)

    end_with_judging(world, judging_answer("not_reached"))

    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.VALIDATE) == (
        JourneyStepStatus.IN_PROGRESS
    )
    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"


def test_validate_settled_mid_conversation_is_not_judged_again(world: World) -> None:
    _, journey_id = at_validate(world)
    say(
        world,
        FIRST,
        stage_plan_answer("Ask if it fits.", True),
        step_check_answer("recognised", RECOGNISES, "a real moment", ALL_THREE[:1]),
    )
    chat_casually(world, NOT_ME)
    reached_at = next(
        step.reached_at
        for step in stored_journey(world, journey_id).steps
        if step.step == JourneyStepName.VALIDATE
    )

    end_with_judging(world, judging_answer("rejected", NOT_ME, "says it isn't them"))

    judged = [
        call.history[0].text for call in world.chat_model.journey_judging_calls
    ]
    assert not any("Step Validate" in text for text in judged)
    journey = stored_journey(world, journey_id)
    validate = next(
        step for step in journey.steps if step.step == JourneyStepName.VALIDATE
    )
    assert (validate.status, validate.reached_at) == (
        JourneyStepStatus.REACHED,
        reached_at,
    )
    assert journey.status == JourneyStatus.ACTIVE
    assert [row["point"] for row in recognition_points(world)] == ["recognises"]
