from datetime import timedelta
from typing import Any

from sqlalchemy import text

from companion.core.models import JourneyStatus, JourneyStepName, JourneyStepStatus
from tests.fakes import stage_plan_answer, step_check_answer
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_curiosities import end_current_conversation
from tests.test_formulation_sharing import PLEASING_HYPOTHESIS, stored_formulation
from tests.test_journeys import World, end_now, give_tier, rows, world
from tests.test_reflect_steps import home
from tests.test_understand_stage_planner import (
    at_validate,
    say,
    step_status,
    stored_journey,
    understand_journey,
)

__all__ = ["world"]

FIRST = (
    "ok yeah that does sound like me. like last week when my manager asked me "
    "to cover the weekend, I said yes before he even finished, and I'd already "
    "promised my sister"
)
SECOND = (
    "honestly just that he'd be annoyed with me, and I couldn't stand that "
    "feeling. so I'd rather lose my weekend"
)
RECOGNISES = "like last week when my manager asked me to cover the weekend"
CONNECTS = "I said yes before he even finished"
UNDERSTANDS = (
    "honestly just that he'd be annoyed with me, and I couldn't stand that feeling"
)
ALL_THREE = (
    ("recognises", RECOGNISES),
    ("connects", CONNECTS),
    ("understands", UNDERSTANDS),
)
SUMMARY = "So it's his annoyance that feels worse than losing your weekend."


def recognised_at_validate(world: World, points: Any = ALL_THREE) -> None:
    """Play the worked example: the Step Check at Validate finds the points."""
    say(world, FIRST, stage_plan_answer("Ask what goes through their head."))
    say(
        world,
        SECOND,
        stage_plan_answer("Reflect it back and ask if that's it.", True),
        step_check_answer("recognised", RECOGNISES, "names a real moment", points),
    )


def answer_after(world: World, message: str, reply: str = SUMMARY) -> None:
    """Send a message whose reply needs no Director or planner call."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script(reply)
    send_to_webhook(world.client, telegram_text_update(message))


def invitations(world: World) -> list[dict[str, Any]]:
    """The User's Journey invitation Curiosities."""
    return rows(world, "SELECT * FROM curiosities WHERE aim = 'journey_invitation'")


def reflect_journeys(world: World) -> list[dict[str, Any]]:
    """The User's Reflect Journeys."""
    return rows(world, "SELECT * FROM journeys WHERE stage = 'reflect'")


def test_the_worked_example_is_recognised_mid_conversation_and_summed_up_next(
    world: World,
) -> None:
    formulation_id, journey_id = at_validate(world)

    recognised_at_validate(world)

    formulation = stored_formulation(world.engine, formulation_id)
    assert formulation["status"] == "supported_and_relevant"
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.VALIDATE) == JourneyStepStatus.REACHED
    assert step_status(journey, JourneyStepName.RECOGNISE) == (
        JourneyStepStatus.REACHED
    )
    assert journey.status == JourneyStatus.ENDED
    assert {
        row["point"] for row in rows(world, "SELECT * FROM recognition_points")
    } == {
        "understands",
        "recognises",
        "connects",
    }
    [recognised] = home(world)["recognised"]
    assert recognised["hypothesis"] == PLEASING_HYPOTHESIS
    judged = world.chat_model.step_check_calls[-1].history[0].text
    assert "What counts for each Recognition point" in judged
    assert world.seeded_settings["exit_criteria_recognise"] in judged

    directors = len(world.chat_model.director_calls)
    planners = len(world.chat_model.understand_stage_planner_calls)
    answer_after(world, "yeah, that's exactly it")

    assert len(world.chat_model.director_calls) == directors
    assert len(world.chat_model.understand_stage_planner_calls) == planners
    told = world.chat_model.calls[-1].instructions
    assert "they recognised it" in told
    assert RECOGNISES in told and UNDERSTANDS in told and CONNECTS in told
    assert "Dashboard" in told
    [direction] = rows(world, "SELECT * FROM directions ORDER BY made_at DESC LIMIT 1")
    assert (direction["direction"], direction["journey_id"]) == (
        "understand",
        journey_id,
    )
    assert direction["asked_director"] is False
    assert (
        stored_formulation(world.engine, formulation_id)["recognition_summed_up_at"]
        is not None
    )


def test_the_summary_is_given_once(world: World) -> None:
    at_validate(world)
    recognised_at_validate(world)
    answer_after(world, "yeah, that's exactly it")

    world.chat_model.script_director('{"direction": "casual", "journey": null}')
    answer_after(world, "anyway, dinner time", "enjoy!")

    told = world.chat_model.calls[-1].instructions
    assert "they recognised it" not in told


def test_two_points_dont_recognise_it(world: World) -> None:
    formulation_id, journey_id = at_validate(world)

    recognised_at_validate(world, ALL_THREE[:2])

    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.VALIDATE) == JourneyStepStatus.REACHED
    assert next(
        step.status for step in journey.steps if step.step == JourneyStepName.RECOGNISE
    ) in (JourneyStepStatus.PENDING, JourneyStepStatus.IN_PROGRESS)
    assert home(world)["recognised"] == []


def test_three_points_with_two_observations_dont_recognise_it(world: World) -> None:
    formulation_id, journey_id = understand_journey(
        world,
        status="exploring",
        supporting=2,
        shared_at=world.clock.now() - timedelta(days=2),
    )

    recognised_at_validate(world)

    formulation = stored_formulation(world.engine, formulation_id)
    assert formulation["status"] == "exploring"
    assert formulation["recognised_at"] is not None
    assert stored_journey(world, journey_id).status != JourneyStatus.ENDED
    assert home(world)["recognised"] == []


def test_a_bare_yes_meets_no_point(world: World) -> None:
    formulation_id, _ = at_validate(world)

    say(
        world,
        "yes, that's me",
        stage_plan_answer("Check it fits.", True),
        step_check_answer("not_reached", None, None, (("understands", "yes"),)),
    )

    assert rows(world, "SELECT * FROM recognition_points") == []
    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"


def test_points_met_at_recognise_over_two_messages_recognise_it(
    world: World,
) -> None:
    formulation_id, journey_id = at_validate(world)
    say(
        world,
        FIRST,
        stage_plan_answer("Ask for a real moment.", True),
        step_check_answer("recognised", RECOGNISES, "a real moment", ALL_THREE[:2]),
    )
    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"

    say(
        world,
        SECOND,
        stage_plan_answer("Ask what it means to them.", True),
        step_check_answer("not_reached", None, None, ALL_THREE[2:]),
    )

    assert "- Recognition point not yet shown: Understands it" in (
        world.chat_model.understand_stage_planner_calls[-1].history[0].text
    )
    assert stored_formulation(world.engine, formulation_id)["status"] == (
        "supported_and_relevant"
    )
    assert stored_journey(world, journey_id).status == JourneyStatus.ENDED


def test_the_final_sweep_checks_the_points_at_recognise(world: World) -> None:
    formulation_id, journey_id = at_validate(world)
    say(
        world,
        FIRST,
        stage_plan_answer("Ask for a real moment.", True),
        step_check_answer("recognised", RECOGNISES, "a real moment", ALL_THREE[:2]),
    )
    say(world, SECOND, stage_plan_answer("Ask what it means to them."))
    assert len(world.chat_model.step_check_calls) == 1

    world.chat_model.script_step_check(
        step_check_answer("not_reached", None, None, ALL_THREE[2:])
    )
    end_current_conversation(
        world.chat_model, world.clock, world.scheduler, world.seeded_settings, []
    )

    assert len(world.chat_model.step_check_calls) == 2
    assert "step: Understand, Recognise" in (
        world.chat_model.step_check_calls[-1].history[0].text
    )
    assert stored_formulation(world.engine, formulation_id)["status"] == (
        "supported_and_relevant"
    )
    assert stored_journey(world, journey_id).status == JourneyStatus.ENDED


def test_reflect_tier_gets_the_reflect_invitation_offered_in_the_summary(
    world: World,
) -> None:
    give_tier(world, "reflect")
    formulation_id, _ = at_validate(world)

    recognised_at_validate(world)

    [journey] = reflect_journeys(world)
    assert journey["formulation_id"] == formulation_id
    assert invitations(world) == []

    answer_after(world, "yeah, that's exactly it")

    assert "(Reflect)" in world.chat_model.calls[-1].instructions
    meaning = rows(
        world,
        "SELECT * FROM journey_steps WHERE journey_id = "
        f"'{journey['id']}' AND step = 'meaning'",
    )[0]
    asked = rows(
        world,
        f"SELECT * FROM journey_asks WHERE journey_step_id = '{meaning['id']}'",
    )
    assert (len(asked), meaning["status"]) == (1, "pending")

    end_now(world, {"item": 1, "answer": "now", "time": None, "outcome": None})

    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "[1] Stage invitation: start Reflect" in judged
    assert rows(
        world, f"SELECT status FROM journey_steps WHERE id = '{meaning['id']}'"
    ) == [{"status": "in_progress"}]


def test_act_tier_gets_the_reflect_invitation_too(world: World) -> None:
    give_tier(world, "act")
    at_validate(world)

    recognised_at_validate(world)
    answer_after(world, "yeah, that's exactly it")

    assert len(reflect_journeys(world)) == 1
    assert "(Reflect)" in world.chat_model.calls[-1].instructions
    assert invitations(world) == []


def test_understand_tier_ends_there_with_no_upsell(world: World) -> None:
    give_tier(world, "understand")
    at_validate(world)

    recognised_at_validate(world)
    answer_after(world, "yeah, that's exactly it")

    assert reflect_journeys(world) == []
    assert invitations(world) == []
    told = world.chat_model.calls[-1].instructions
    assert "Don't suggest a next step" in told
    assert "(Reflect)" not in told


def test_a_deleted_formulation_takes_its_points_with_it(world: World) -> None:
    formulation_id, _ = at_validate(world)
    recognised_at_validate(world)
    assert len(rows(world, "SELECT * FROM recognition_points")) == 3

    with world.engine.begin() as connection:
        connection.execute(
            text("DELETE FROM formulations WHERE id = :id"), {"id": formulation_id}
        )

    assert rows(world, "SELECT * FROM recognition_points") == []
