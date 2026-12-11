import json

import pytest

from companion.core.journey_judging import (
    JourneyAnswer,
    JourneyItem,
    Judgement,
    read_judgements,
    settled_before_judging,
    understand_answer_applied,
)
from companion.core.journey_rules import (
    reopen_from,
    start_step,
    step_of,
)
from companion.core.models import (
    JourneyStepName,
    RecognitionPoint,
)
from companion.core.validate_rules import PointVerdict
from tests.test_formulation_rules import NOW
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
