import json
from uuid import uuid4

import pytest

from companion.core.journey_judging import (
    JourneyAnswer,
    JourneyItem,
    Judgement,
    apply_validate_ending,
    list_items_raised,
    read_judgements,
    settled_before_judging,
    understand_answer_applied,
)
from companion.core.journey_rules import (
    new_journey,
    reopen_from,
    start_step,
    step_of,
)
from companion.core.models import (
    FormulationStatus,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
    RecognitionPoint,
)
from companion.core.validate_rules import PointVerdict
from tests.test_formulation_rules import NOW, formulation
from tests.test_step_check_rules import FITS, NOT_ME, NOT_QUITE, YES, journey_at

EXPLORE = JourneyStepName.EXPLORE
SHARE = JourneyStepName.SHARE
VALIDATE = JourneyStepName.VALIDATE
RECOGNISE = JourneyStepName.RECOGNISE


def judged(answer: JourneyAnswer, outcome: str | None = None) -> Judgement:
    """A judgement with the given answer and outcome."""
    return Judgement(answer=answer, outcome=outcome)


@pytest.mark.parametrize(
    ("step", "answer", "outcome", "applied"),
    [
        (EXPLORE, JourneyAnswer.NO, None, True),
        (EXPLORE, JourneyAnswer.TIME, None, True),
        (EXPLORE, JourneyAnswer.BRUSHED_OFF, None, False),
        (EXPLORE, JourneyAnswer.REACHED, "sure", False),
        (SHARE, JourneyAnswer.REACHED, YES, True),
        (SHARE, JourneyAnswer.BRUSHED_OFF, None, True),
        (SHARE, JourneyAnswer.RECOGNISED, YES, False),
        (VALIDATE, JourneyAnswer.RECOGNISED, FITS, True),
        (VALIDATE, JourneyAnswer.REVISED, NOT_QUITE, True),
        (VALIDATE, JourneyAnswer.REJECTED, NOT_ME, True),
        (VALIDATE, JourneyAnswer.RECOGNISED, None, False),
        (VALIDATE, JourneyAnswer.REVISED, None, False),
        (VALIDATE, JourneyAnswer.REJECTED, None, False),
        (VALIDATE, JourneyAnswer.REACHED, FITS, False),
        (VALIDATE, JourneyAnswer.NOT_REACHED, None, False),
        (VALIDATE, JourneyAnswer.NO, None, True),
        (VALIDATE, JourneyAnswer.TIME, None, True),
        (VALIDATE, JourneyAnswer.BRUSHED_OFF, None, True),
        (RECOGNISE, JourneyAnswer.REACHED, FITS, False),
        (RECOGNISE, JourneyAnswer.RECOGNISED, FITS, False),
        (RECOGNISE, JourneyAnswer.NO, None, True),
    ],
)
def test_which_conversation_end_answers_apply_to_which_understand_step(
    step: JourneyStepName,
    answer: JourneyAnswer,
    outcome: str | None,
    applied: bool,
) -> None:
    assert understand_answer_applied(step, judged(answer, outcome)) is applied


def test_nothing_applies_when_the_step_was_not_judged() -> None:
    assert not understand_answer_applied(VALIDATE, None)


def test_recognised_at_conversation_end_reaches_validate_on_their_words() -> None:
    journey = journey_at(VALIDATE)

    applied = apply_validate_ending(
        journey,
        formulation(id=journey.formulation_id),
        judged(JourneyAnswer.RECOGNISED, FITS),
        NOW,
    )

    assert applied.journey is not None
    validate = step_of(applied.journey, VALIDATE)
    assert (validate.status, validate.outcome) == (JourneyStepStatus.REACHED, FITS)
    assert applied.formulation is None
    assert not applied.revise


def test_rejected_at_conversation_end_sets_it_aside_and_ends_the_journey() -> None:
    journey = journey_at(VALIDATE)

    applied = apply_validate_ending(
        journey,
        formulation(id=journey.formulation_id),
        judged(JourneyAnswer.REJECTED, NOT_ME),
        NOW,
    )

    assert applied.journey is not None
    assert applied.journey.status == JourneyStatus.ENDED
    assert applied.formulation is not None
    assert applied.formulation.status == FormulationStatus.SET_ASIDE
    assert applied.formulation.rejected_at == NOW


def test_revised_at_conversation_end_leaves_the_rewrite_to_follow() -> None:
    journey = journey_at(VALIDATE)

    applied = apply_validate_ending(
        journey,
        formulation(id=journey.formulation_id),
        judged(JourneyAnswer.REVISED, NOT_QUITE),
        NOW,
    )

    assert applied.journey == journey
    assert applied.revise


def test_points_are_read_only_with_recognised() -> None:
    item = JourneyItem(
        journey=journey_at(VALIDATE),
        step=step_of(journey_at(VALIDATE), VALIDATE),
        formulation=None,
    )
    points = [{"point": "recognises", "quote": FITS, "note": "a real moment"}]

    def read(answer: str) -> Judgement:
        entry = {"item": 1, "answer": answer, "outcome": FITS, "points": points}
        return read_judgements(json.dumps({"journeys": [entry]}), {1: item}, None)[1]

    assert read("recognised").points == (
        PointVerdict(RecognitionPoint.RECOGNISES, FITS, "a real moment"),
    )
    assert read("not_reached").points == ()
    assert read("revised").points == ()


def test_an_understand_step_no_longer_next_was_settled_before_judging() -> None:
    at_validate = journey_at(VALIDATE)
    validate = step_of(at_validate, VALIDATE)
    started = start_step(at_validate, validate.id, NOW)
    revised = reopen_from(started, EXPLORE, NOW)

    assert not settled_before_judging(started, step_of(started, VALIDATE))
    assert not settled_before_judging(at_validate, validate)
    assert settled_before_judging(revised, step_of(revised, VALIDATE))
    assert not settled_before_judging(revised, step_of(revised, EXPLORE))


def test_a_reflect_step_reopened_is_still_judged() -> None:
    journey = new_journey(uuid4(), uuid4(), JourneyStage.REFLECT, NOW)
    origins = step_of(journey, JourneyStepName.ORIGINS)

    assert not settled_before_judging(journey, origins)


def test_a_validate_revised_mid_conversation_is_not_raised_again() -> None:
    journey = journey_at(VALIDATE)
    started = start_step(journey, step_of(journey, VALIDATE).id, NOW)
    revised = reopen_from(started, EXPLORE, NOW)
    owner = formulation(id=journey.formulation_id)

    items = list_items_raised(
        [revised],
        {owner.id: owner},
        [step_of(revised, VALIDATE).id, step_of(revised, EXPLORE).id],
    )

    assert [item.step.step for item in items.values()] == [EXPLORE]
