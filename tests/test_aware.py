from datetime import timedelta
from typing import Any

from companion.core.models import JourneyStatus, JourneyStepName, JourneyStepStatus
from tests.fakes import director_answer, journey_check_answer
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_formulation_sharing import PLEASING_HYPOTHESIS, stored_formulation
from tests.test_journeys import World, end_now, give_tier, rows, world
from tests.test_reflect_steps import home
from tests.test_understand_stage_planner import (
    at_explore_together,
    step_status,
    stored_journey,
)

__all__ = ["world"]

SEES_IT = (
    "ok yeah that does sound like me. like last week when my manager asked me "
    "to cover the weekend, I said yes before he even finished"
)
QUOTE = "like last week when my manager asked me to cover the weekend"
SUMMARY = "So it's his annoyance that feels worse than losing your weekend."


def become_aware(world: World) -> None:
    """Send a message the Journey check reads as Aware; code sums it up."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(director_answer("understand", 1, "They see it."))
    world.chat_model.script_journey_check(
        journey_check_answer("aware", QUOTE, "ties it to a real moment")
    )
    world.chat_model.script(SUMMARY)
    send_to_webhook(world.client, telegram_text_update(SEES_IT))


def invitations(world: World) -> list[dict[str, Any]]:
    """The User's Journey invitation Curiosities."""
    return rows(world, "SELECT * FROM curiosities WHERE aim = 'journey_invitation'")


def reflect_journeys(world: World) -> list[dict[str, Any]]:
    """The User's Reflect Journeys."""
    return rows(world, "SELECT * FROM journeys WHERE stage = 'reflect'")


def test_aware_with_one_observation_is_supported_and_summed_up_on_the_same_turn(
    world: World,
) -> None:
    formulation_id, journey_id = at_explore_together(world, supporting=1)
    planners = len(world.chat_model.understand_stage_planner_calls)

    become_aware(world)

    checked = world.chat_model.journey_check_calls[-1].history[0].text
    assert world.seeded_settings["exit_criteria_explore_together"] in checked
    assert world.seeded_settings["exit_criteria_aware"] in checked
    formulation = stored_formulation(world.engine, formulation_id)
    assert formulation["status"] == "supported_and_relevant"
    assert formulation["recognised_at"] is not None
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.AWARE) == JourneyStepStatus.REACHED
    assert journey.status == JourneyStatus.ENDED
    [recognised] = home(world)["recognised"]
    assert recognised["hypothesis"] == PLEASING_HYPOTHESIS
    assert len(world.chat_model.understand_stage_planner_calls) == planners
    told = world.chat_model.calls[-1].instructions
    assert "they are aware of it" in told
    assert QUOTE in told and "Dashboard" in told
    assert "Lead with: Conclude." in told
    summary_plan = rows(world, "SELECT form FROM stage_plans ORDER BY made_at")[-1]
    assert summary_plan["form"]["lead_move"] == "Conclude"
    assert formulation["recognition_summed_up_at"] == world.clock.now()


def test_the_summary_is_given_once(world: World) -> None:
    at_explore_together(world)
    become_aware(world)

    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director('{"direction": "casual", "journey": null}')
    world.chat_model.script("enjoy!")
    send_to_webhook(world.client, telegram_text_update("anyway, dinner time"))

    assert "they are aware of it" not in world.chat_model.calls[-1].instructions


def test_reflect_tier_gets_the_reflect_invitation_offered_in_the_summary(
    world: World,
) -> None:
    give_tier(world, "reflect")
    formulation_id, _ = at_explore_together(world)

    become_aware(world)

    [journey] = reflect_journeys(world)
    assert journey["formulation_id"] == formulation_id
    assert invitations(world) == []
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
    at_explore_together(world)

    become_aware(world)

    assert len(reflect_journeys(world)) == 1
    assert "(Reflect)" in world.chat_model.calls[-1].instructions
    assert invitations(world) == []


def test_understand_tier_ends_there_with_no_upsell(world: World) -> None:
    give_tier(world, "understand")
    at_explore_together(world)

    become_aware(world)

    assert reflect_journeys(world) == []
    assert invitations(world) == []
    told = world.chat_model.calls[-1].instructions
    assert "Don't suggest a next step" in told
    assert "(Reflect)" not in told
