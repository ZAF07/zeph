from dataclasses import replace
from uuid import uuid4

import pytest

from companion.core.direction_rules import held_back_record
from companion.core.journey_judging import (
    JourneyAnswer,
    Judgement,
    casual_turn_messages,
    settled_before_judging,
    understand_answer_applied,
)
from companion.core.journey_rules import (
    reopen_from,
    start_step,
    step_of,
)
from companion.core.models import (
    ConversationMessage,
    Direction,
    JourneyStepName,
    MessageDirection,
    MessageKind,
)
from tests.test_direction_rules import record
from tests.test_formulation_rules import NOW
from tests.test_step_check_rules import FITS, YES, journey_at

GET_CONTEXT = JourneyStepName.GET_CONTEXT
SHARE = JourneyStepName.SHARE
EXPLORE_TOGETHER = JourneyStepName.EXPLORE_TOGETHER
AWARE = JourneyStepName.AWARE


def judged(answer: JourneyAnswer, outcome: str | None = None) -> Judgement:
    """A judgement with the given answer and outcome."""
    return Judgement(answer=answer, outcome=outcome)


@pytest.mark.parametrize(
    ("step", "answer", "outcome", "applied"),
    [
        (GET_CONTEXT, JourneyAnswer.NO, None, True),
        (GET_CONTEXT, JourneyAnswer.BRUSHED_OFF, None, False),
        (SHARE, JourneyAnswer.REACHED, YES, False),
        (SHARE, JourneyAnswer.NO, None, True),
        (SHARE, JourneyAnswer.RECOGNISED, YES, False),
        (EXPLORE_TOGETHER, JourneyAnswer.RECOGNISED, FITS, True),
        (EXPLORE_TOGETHER, JourneyAnswer.RECOGNISED, None, False),
        (EXPLORE_TOGETHER, JourneyAnswer.REACHED, FITS, False),
        (EXPLORE_TOGETHER, JourneyAnswer.NOT_REACHED, None, False),
        (EXPLORE_TOGETHER, JourneyAnswer.NO, None, True),
        (AWARE, JourneyAnswer.REACHED, FITS, False),
        (AWARE, JourneyAnswer.NO, None, True),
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
    assert not understand_answer_applied(EXPLORE_TOGETHER, None)


def test_an_understand_step_no_longer_next_was_settled_before_judging() -> None:
    at_explore = journey_at(EXPLORE_TOGETHER)
    explore = step_of(at_explore, EXPLORE_TOGETHER)
    started = start_step(at_explore, explore.id, NOW)
    revised = reopen_from(started, GET_CONTEXT, NOW)

    assert not settled_before_judging(started, step_of(started, EXPLORE_TOGETHER))
    assert not settled_before_judging(at_explore, explore)
    assert settled_before_judging(revised, step_of(revised, EXPLORE_TOGETHER))
    assert not settled_before_judging(revised, step_of(revised, GET_CONTEXT))


def text_from_them(content: str) -> ConversationMessage:
    """A text the User sent."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=uuid4(),
        direction=MessageDirection.INCOMING,
        kind=MessageKind.TEXT,
        content=content,
        sent_at=NOW,
    )


def test_only_texts_on_casual_turns_are_casual_turn_messages() -> None:
    hello, sick = text_from_them("morning"), text_from_them("I'm sick")
    on_journey = text_from_them("it fits, like with my girlfriend")
    held, unanswered = text_from_them("not now"), text_from_them("night")
    journey_id = uuid4()
    records = [
        replace(record(Direction.CASUAL, None), message_id=sick.id),
        replace(record(Direction.UNDERSTAND, journey_id), message_id=on_journey.id),
        replace(
            held_back_record(record(Direction.UNDERSTAND, journey_id), None, None),
            message_id=held.id,
        ),
    ]

    assert casual_turn_messages(
        [hello, sick, on_journey, held, unanswered], records
    ) == [hello, sick, unanswered]
