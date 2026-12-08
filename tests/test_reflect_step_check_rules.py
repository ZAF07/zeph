import json

from companion.core.journey_rules import new_journey, reach_step, step_of
from companion.core.models import (
    EvidenceContext,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
    StepCheckResult,
)
from companion.core.step_check_rules import (
    StepVerdict,
    apply_reflect_verdict,
    needs_model_call,
    read_step_verdict,
)
from tests.test_formulation_rules import NOW, formulation

SEE_NOW = "I think I say yes so nobody is ever disappointed in me, and that's tiring"
CONTEXT = EvidenceContext(exchange=(), note="names what they now see")
REFLECT_STEPS = (
    JourneyStepName.MEANING,
    JourneyStepName.ORIGINS,
    JourneyStepName.COSTS_AND_GAINS,
    JourneyStepName.LINKS,
)


def reflect_journey_at(step: JourneyStepName) -> Journey:
    """Build a Reflect Journey with every step before `step` reached."""
    journey = new_journey(
        formulation().user_id, formulation().id, JourneyStage.REFLECT, NOW
    )
    for name in REFLECT_STEPS:
        if name == step:
            break
        journey = reach_step(journey, step_of(journey, name).id, NOW, None)
    return journey


def test_every_reflect_step_needs_the_step_check_model() -> None:
    for step in (*REFLECT_STEPS, JourneyStepName.WHAT_I_SEE_NOW):
        assert needs_model_call(step)


def test_only_origins_and_links_may_be_skipped() -> None:
    skipped = json.dumps({"result": "skipped", "quote": "rather not", "note": "no"})

    assert read_step_verdict(skipped, JourneyStepName.ORIGINS) == StepVerdict(
        StepCheckResult.SKIPPED, "rather not", "no"
    )
    assert read_step_verdict(skipped, JourneyStepName.LINKS) is not None
    assert read_step_verdict(skipped, JourneyStepName.MEANING) is None
    assert read_step_verdict(skipped, JourneyStepName.WHAT_I_SEE_NOW) is None


def test_a_reflect_step_reached_keeps_their_words_and_moves_on() -> None:
    journey = reflect_journey_at(JourneyStepName.MEANING)

    moved, reflection = apply_reflect_verdict(
        journey,
        JourneyStepName.MEANING,
        StepCheckResult.REACHED,
        "mostly at work with my manager",
        CONTEXT,
        NOW,
    )

    meaning = step_of(moved, JourneyStepName.MEANING)
    assert meaning.status == JourneyStepStatus.REACHED
    assert meaning.outcome == "mostly at work with my manager"
    assert meaning.outcome_context == CONTEXT
    assert reflection is None
    assert moved.status == JourneyStatus.ACTIVE


def test_origins_skipped_moves_on_without_their_history() -> None:
    journey = reflect_journey_at(JourneyStepName.ORIGINS)

    moved, reflection = apply_reflect_verdict(
        journey,
        JourneyStepName.ORIGINS,
        StepCheckResult.SKIPPED,
        "I'd rather not get into my childhood",
        CONTEXT,
        NOW,
    )

    origins = step_of(moved, JourneyStepName.ORIGINS)
    assert origins.status == JourneyStepStatus.SKIPPED
    assert origins.outcome is None
    assert reflection is None
    assert moved.status == JourneyStatus.ACTIVE


def test_what_i_see_now_keeps_the_reflection_word_for_word_and_ends() -> None:
    journey = reflect_journey_at(JourneyStepName.WHAT_I_SEE_NOW)

    moved, reflection = apply_reflect_verdict(
        journey,
        JourneyStepName.WHAT_I_SEE_NOW,
        StepCheckResult.REACHED,
        SEE_NOW,
        CONTEXT,
        NOW,
    )

    assert reflection is not None
    assert reflection.text == SEE_NOW
    assert reflection.journey_id == journey.id
    assert reflection.user_id == journey.user_id
    assert reflection.created_at == NOW
    assert step_of(moved, JourneyStepName.WHAT_I_SEE_NOW).outcome == SEE_NOW
    assert moved.status == JourneyStatus.ENDED
