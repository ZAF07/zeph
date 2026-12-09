from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from companion.core.journey_rules import (
    follow_up_step_of,
    is_direct_ask_journey,
    is_paused_by_tier,
    may_start_another,
    next_step,
    practices_now_journey,
    reach_step,
    steps_to_offer,
    understand_journey,
)
from companion.core.models import (
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
    Tier,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
USER_ID = uuid4()
ABOUT = "They say yes to everyone, even when they don't want to."


def test_an_understand_journey_starts_at_explore_with_the_rest_skipped() -> None:
    observation_id = uuid4()

    journey = understand_journey(USER_ID, observation_id, ABOUT, NOW)

    assert journey.stage == JourneyStage.UNDERSTAND
    assert journey.formulation_id is None
    assert journey.observation_id == observation_id
    assert journey.status == JourneyStatus.ACTIVE
    statuses = {step.step: step.status for step in journey.steps}
    assert statuses == {
        JourneyStepName.EXPLORE: JourneyStepStatus.IN_PROGRESS,
        JourneyStepName.SHARE: JourneyStepStatus.SKIPPED,
        JourneyStepName.VALIDATE: JourneyStepStatus.SKIPPED,
        JourneyStepName.RECOGNISE: JourneyStepStatus.SKIPPED,
    }
    step = next_step(journey)
    assert step is not None and ABOUT in step.goal


def test_an_understand_journey_counts_as_active() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)

    assert not may_start_another([journey], active_at_once=1)


def test_an_understand_journey_is_in_every_tier() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)

    assert not is_paused_by_tier(journey, Tier.ACT)
    assert not is_paused_by_tier(journey, Tier.UNDERSTAND)


def test_a_direct_ask_journey_is_not_offered_to_the_casual_planner() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)

    assert steps_to_offer([journey], Tier.ACT, NOW, False, False, False) == []
    assert is_direct_ask_journey(journey)


def test_an_understand_step_with_a_time_come_is_due_its_follow_up() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)
    scheduled = replace(
        journey,
        steps=tuple(
            replace(step, scheduled_at=NOW + timedelta(days=1))
            if step.step == JourneyStepName.EXPLORE
            else step
            for step in journey.steps
        ),
    )

    assert follow_up_step_of(scheduled, Tier.ACT, NOW) is None
    assert follow_up_step_of(scheduled, Tier.ACT, NOW + timedelta(days=1)) is not None


def test_reaching_explore_ends_the_journey() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)
    step = next_step(journey)
    assert step is not None

    reached = reach_step(journey, step.id, NOW, None)

    assert reached.status == JourneyStatus.ENDED


def test_practices_now_starts_an_act_journey_at_pick_a_practice() -> None:
    formulation_id = uuid4()

    journey = practices_now_journey(USER_ID, formulation_id, NOW)

    assert journey.stage == JourneyStage.ACT
    assert journey.formulation_id == formulation_id
    statuses = {step.step: step.status for step in journey.steps}
    assert statuses[JourneyStepName.CHOOSE_A_CHANGE] == JourneyStepStatus.SKIPPED
    assert statuses[JourneyStepName.PICK_A_PRACTICE] == JourneyStepStatus.IN_PROGRESS
    step = next_step(journey)
    assert step is not None and step.step == JourneyStepName.PICK_A_PRACTICE


def test_practices_now_works_with_no_formulation() -> None:
    journey = practices_now_journey(USER_ID, None, NOW)

    assert journey.formulation_id is None
    assert journey.status == JourneyStatus.ACTIVE
