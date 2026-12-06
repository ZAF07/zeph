from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from companion.core.journey_rules import (
    follow_up_step_of,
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


def test_an_understand_journey_starts_with_its_one_step_in_progress() -> None:
    observation_id = uuid4()

    journey = understand_journey(USER_ID, observation_id, ABOUT, NOW)

    assert journey.stage == JourneyStage.UNDERSTAND
    assert journey.formulation_id is None
    assert journey.observation_id == observation_id
    assert journey.status == JourneyStatus.ACTIVE
    [step] = journey.steps
    assert step.step == JourneyStepName.START_UNDERSTANDING
    assert step.status == JourneyStepStatus.IN_PROGRESS
    assert ABOUT in step.goal


def test_an_understand_journey_counts_as_active() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)

    assert not may_start_another([journey], active_at_once=1)


def test_an_understand_journey_is_only_for_the_act_tier() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)

    assert not is_paused_by_tier(journey, Tier.ACT)
    assert is_paused_by_tier(journey, Tier.REFLECT)


def test_an_understand_step_is_offered_to_a_reply() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)

    [offered] = steps_to_offer([journey], Tier.ACT, NOW, False, False, False)

    assert offered.step.step == JourneyStepName.START_UNDERSTANDING
    assert steps_to_offer([journey], Tier.REFLECT, NOW, False, False, False) == []


def test_an_understand_step_with_a_time_come_is_due_its_follow_up() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)
    step = journey.steps[0]

    scheduled = replace(
        journey, steps=(replace(step, scheduled_at=NOW + timedelta(days=1)),)
    )

    assert follow_up_step_of(scheduled, Tier.ACT, NOW) is None
    assert follow_up_step_of(scheduled, Tier.ACT, NOW + timedelta(days=1)) is not None


def test_reaching_the_understand_step_ends_the_journey() -> None:
    journey = understand_journey(USER_ID, uuid4(), ABOUT, NOW)

    reached = reach_step(journey, journey.steps[0].id, NOW, None)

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
