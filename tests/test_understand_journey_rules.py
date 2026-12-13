from datetime import UTC, datetime
from uuid import uuid4

import pytest

from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STAGE_TIERS,
    STEPS_BY_STAGE,
    may_start_another,
    missing_understand_journeys,
    next_step,
    plain_name_from,
    understand_journey_for,
)
from companion.core.models import (
    Formulation,
    FormulationStatus,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
    Tier,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
USER_ID = uuid4()


def a_formulation(status: FormulationStatus) -> Formulation:
    return Formulation(
        id=uuid4(),
        user_id=USER_ID,
        pattern_id=uuid4(),
        observation_id=None,
        knowledge_version_id=uuid4(),
        hypothesis="They may say yes to everyone because displeasure feels worse.",
        reasoning="Each time someone asks, they agree before thinking.",
        missing_evidence=(),
        exploration_questions=(),
        status=status,
        created_at=NOW,
        updated_at=NOW,
        plain_name="saying yes to everyone",
    )


def test_understand_steps_are_explore_share_validate_recognise() -> None:
    assert STEPS_BY_STAGE[JourneyStage.UNDERSTAND] == (
        JourneyStepName.GET_CONTEXT,
        JourneyStepName.SHARE,
        JourneyStepName.EXPLORE_TOGETHER,
        JourneyStepName.AWARE,
    )


def test_the_understand_stage_belongs_to_the_understand_tier() -> None:
    assert STAGE_TIERS[JourneyStage.UNDERSTAND] == Tier.UNDERSTAND


def test_a_new_formulation_gets_an_understand_journey_at_explore() -> None:
    formulation = a_formulation(FormulationStatus.HYPOTHESISED)

    journey = understand_journey_for(formulation, NOW)

    assert journey is not None
    assert journey.stage == JourneyStage.UNDERSTAND
    assert journey.formulation_id == formulation.id
    assert journey.status == JourneyStatus.ACTIVE
    step = next_step(journey)
    assert step is not None and step.step == JourneyStepName.GET_CONTEXT
    assert all(step.status == JourneyStepStatus.PENDING for step in journey.steps)


@pytest.mark.parametrize(
    "status",
    [FormulationStatus.EXPLORING, FormulationStatus.SUPPORTED_AND_RELEVANT],
)
def test_a_shared_formulation_gets_an_understand_journey_at_explore_together(
    status: FormulationStatus,
) -> None:
    journey = understand_journey_for(a_formulation(status), NOW)

    assert journey is not None
    statuses = {step.step: step.status for step in journey.steps}
    assert statuses[JourneyStepName.GET_CONTEXT] == JourneyStepStatus.REACHED
    assert statuses[JourneyStepName.SHARE] == JourneyStepStatus.REACHED
    step = next_step(journey)
    assert step is not None and step.step == JourneyStepName.EXPLORE_TOGETHER


def test_a_set_aside_formulation_gets_no_understand_journey() -> None:
    assert (
        understand_journey_for(a_formulation(FormulationStatus.SET_ASIDE), NOW) is None
    )


def test_only_formulations_with_no_understand_journey_get_one() -> None:
    has_one = a_formulation(FormulationStatus.HYPOTHESISED)
    has_none = a_formulation(FormulationStatus.HYPOTHESISED)
    set_aside = a_formulation(FormulationStatus.SET_ASIDE)
    existing = understand_journey_for(has_one, NOW)
    assert existing is not None

    made = missing_understand_journeys([has_one, has_none, set_aside], [existing], NOW)

    assert [journey.formulation_id for journey in made] == [has_none.id]


def test_a_started_understand_journey_of_a_formulation_takes_up_room() -> None:
    journey = understand_journey_for(a_formulation(FormulationStatus.EXPLORING), NOW)
    assert journey is not None

    assert not may_start_another([journey], active_at_once=1)


def test_every_step_of_every_stage_has_exit_criteria() -> None:
    every_step = {step for steps in STEPS_BY_STAGE.values() for step in steps}

    assert set(EXIT_CRITERIA_SETTINGS) == every_step
    keys = [setting.key for setting in EXIT_CRITERIA_SETTINGS.values()]
    assert len(set(keys)) == len(keys)


@pytest.mark.parametrize(
    ("hypothesis", "plain_name"),
    [
        (
            "They may say yes to everyone because displeasure feels worse.",
            "say yes to everyone",
        ),
        (
            "You might avoid conflict at work, since it feels risky.",
            "avoid conflict at work",
        ),
        (
            "Putting others first protects them from rejection",
            "putting others first protects them from rejection",
        ),
    ],
)
def test_a_plain_name_is_the_hypothesis_subject(
    hypothesis: str, plain_name: str
) -> None:
    assert plain_name_from(hypothesis) == plain_name


@pytest.mark.parametrize(
    ("hypothesis", "plain_name"),
    [
        (
            "One way to see it: when they finish a run, they notice what was good.",
            "when they finish a run",
        ),
        (
            "One way to see it is that the freeze lands on tasks that stir up "
            "something unpleasant, such as feeling like a failure.",
            "the freeze lands on tasks that stir up",
        ),
        (
            "It may be that they come back lifted because they go out anyway.",
            "they come back lifted",
        ),
        (
            "Another possibility: because her children no longer need her, she "
            "may be on alert for signs of not being wanted.",
            "be on alert for signs of not being",
        ),
    ],
)
def test_a_plain_name_leaves_out_the_hypothesis_framing(
    hypothesis: str, plain_name: str
) -> None:
    assert plain_name_from(hypothesis) == plain_name


def test_a_plain_name_is_kept_short() -> None:
    name = plain_name_from(" ".join(["word"] * 30))

    assert len(name.split()) <= 8
