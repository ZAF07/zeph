import json
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from companion.core.formulation_rules import formulation_status
from companion.core.journey_rules import (
    missing_understand_journeys,
    reach_step,
    step_of,
    understand_journey_for,
)
from companion.core.models import (
    ConversationMessage,
    FormulationStatus,
    Journey,
    JourneyStatus,
    JourneyStepName,
    MessageDirection,
    MessageKind,
    StepCheckResult,
)
from companion.core.step_check_rules import (
    StepVerdict,
    evidence_for,
    read_step_verdict,
)
from tests.test_formulation_rules import (
    HYPOTHESISED,
    NOW,
    SET_ASIDE,
    counts,
    formulation,
)

YES = "ok go on, tell me"
NOT_ME = "no, that isn't me"
FITS = "like last week when my manager asked me to cover the weekend"
NOT_QUITE = "I held it I guess. I never said anything to them."


def message(direction: MessageDirection, content: str) -> ConversationMessage:
    """Build a saved text message."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=uuid4(),
        direction=direction,
        kind=MessageKind.TEXT,
        content=content,
        sent_at=NOW,
    )


MESSAGES = [
    message(MessageDirection.OUTGOING, "want to hear a theory I have?"),
    message(MessageDirection.INCOMING, f"{YES}!"),
    message(MessageDirection.OUTGOING, "does that sound like you?"),
    message(MessageDirection.INCOMING, f"yeah, {FITS}, I said yes"),
]


def journey_at(step: JourneyStepName) -> Journey:
    """Build an Understand Journey with every step before `step` reached."""
    journey = understand_journey_for(formulation(), NOW - timedelta(days=1))
    assert journey is not None
    for name in (
        JourneyStepName.GET_CONTEXT,
        JourneyStepName.SHARE,
        JourneyStepName.EXPLORE_TOGETHER,
    ):
        if name == step:
            break
        journey = reach_step(journey, step_of(journey, name).id, NOW, None)
    return journey


def test_a_verdict_is_read_only_with_a_result_the_step_allows() -> None:
    reached = json.dumps({"result": "reached", "quote": FITS, "note": "a place"})

    assert read_step_verdict(reached, JourneyStepName.MEANING) == StepVerdict(
        StepCheckResult.REACHED, FITS, "a place"
    )
    assert read_step_verdict(reached, JourneyStepName.EXPLORE_TOGETHER) is None
    assert read_step_verdict("not json", JourneyStepName.MEANING) is None


def test_a_quote_not_in_their_own_messages_is_refused() -> None:
    made_up = StepVerdict(StepCheckResult.REACHED, "I always say yes", None)
    zephs_words = StepVerdict(StepCheckResult.REACHED, "want to hear a theory", None)
    no_quote = StepVerdict(StepCheckResult.REACHED, None, None)

    assert evidence_for(made_up, MESSAGES, 6) is None
    assert evidence_for(zephs_words, MESSAGES, 6) is None
    assert evidence_for(no_quote, MESSAGES, 6) is None


def test_a_quote_in_their_words_comes_with_its_exchange_and_note() -> None:
    verdict = StepVerdict(StepCheckResult.REACHED, FITS, "names a real time")

    context = evidence_for(verdict, MESSAGES, 2)

    assert context is not None
    assert context.note == "names a real time"
    assert [line.text for line in context.exchange] == [
        "does that sound like you?",
        f"yeah, {FITS}, I said yes",
    ]


def test_set_aside_as_revised_reopens_only_on_newer_support() -> None:
    old = formulation(status=SET_ASIDE, set_aside_revised_at=NOW - timedelta(days=1))

    assert (
        formulation_status(old, counts(supporting=3, newest_supporting_days_ago=2))
        == SET_ASIDE
    )
    assert (
        formulation_status(old, counts(supporting=3, newest_supporting_days_ago=0))
        == HYPOTHESISED
    )


def test_a_reopened_formulation_gets_a_new_journey_but_a_recognised_one_does_not() -> (
    None
):
    reopened = formulation(status=HYPOTHESISED)
    recognised = formulation(status=FormulationStatus.SUPPORTED_AND_RELEVANT)
    ended = [
        replace(
            journey_at(JourneyStepName.GET_CONTEXT),
            formulation_id=item.id,
            status=JourneyStatus.ENDED,
        )
        for item in (reopened, recognised)
    ]

    [made] = missing_understand_journeys([reopened, recognised], ended, NOW)

    assert made.formulation_id == reopened.id
