import json
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from companion.core.formulation_rules import formulation_status, ready_to_share
from companion.core.journey_rules import (
    missing_understand_journeys,
    next_step,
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
    JourneyStepStatus,
    MessageDirection,
    MessageKind,
    RecognitionPoint,
    StepCheckResult,
)
from companion.core.step_check_rules import (
    PointVerdict,
    StepVerdict,
    checked_points,
    evidence_for,
    explore_reached_if_ready,
    needs_model_call,
    read_step_verdict,
    rejected,
    revised_in_place,
    revised_into_new,
    share_reached,
    validate_recognised,
)
from tests.test_formulation_rules import (
    EXPLORING,
    HYPOTHESISED,
    LIMITS,
    NOW,
    SET_ASIDE,
    counts,
    formulation,
)

YES = "ok go on, tell me"
NOT_ME = "no, that isn't me"
FITS = "like last week when my manager asked me to cover the weekend"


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
        JourneyStepName.EXPLORE,
        JourneyStepName.SHARE,
        JourneyStepName.VALIDATE,
    ):
        if name == step:
            break
        journey = reach_step(journey, step_of(journey, name).id, NOW, None)
    return journey


def test_share_validate_and_recognise_need_the_step_check_model() -> None:
    assert needs_model_call(JourneyStepName.SHARE)
    assert needs_model_call(JourneyStepName.VALIDATE)
    assert needs_model_call(JourneyStepName.RECOGNISE)
    assert not needs_model_call(JourneyStepName.EXPLORE)


def test_a_verdict_is_read_only_with_a_result_the_step_allows() -> None:
    answer = json.dumps({"result": "recognised", "quote": FITS, "note": "a time"})

    assert read_step_verdict(answer, JourneyStepName.VALIDATE) == StepVerdict(
        StepCheckResult.RECOGNISED, FITS, "a time"
    )
    assert read_step_verdict(answer, JourneyStepName.SHARE) is None
    assert read_step_verdict("not json", JourneyStepName.VALIDATE) is None
    assert read_step_verdict(
        json.dumps({"result": "reached", "quote": YES}), JourneyStepName.SHARE
    ) == StepVerdict(StepCheckResult.REACHED, YES, None)


def test_a_quote_not_in_their_own_messages_is_refused() -> None:
    made_up = StepVerdict(StepCheckResult.RECOGNISED, "I always say yes", None)
    zephs_words = StepVerdict(StepCheckResult.REACHED, "want to hear a theory", None)
    no_quote = StepVerdict(StepCheckResult.REACHED, None, None)

    assert evidence_for(made_up, MESSAGES, 6) is None
    assert evidence_for(zephs_words, MESSAGES, 6) is None
    assert evidence_for(no_quote, MESSAGES, 6) is None


def test_a_quote_in_their_words_comes_with_its_exchange_and_note() -> None:
    verdict = StepVerdict(StepCheckResult.RECOGNISED, FITS, "names a real time")

    context = evidence_for(verdict, MESSAGES, 2)

    assert context is not None
    assert context.note == "names a real time"
    assert [line.text for line in context.exchange] == [
        "does that sound like you?",
        f"yeah, {FITS}, I said yes",
    ]


def test_share_reached_keeps_the_yes_and_makes_the_formulation_exploring() -> None:
    journey = journey_at(JourneyStepName.SHARE)
    hypothesised = formulation(id=journey.formulation_id)
    context = evidence_for(
        StepVerdict(StepCheckResult.REACHED, YES, "said yes"), MESSAGES, 6
    )

    shared_journey, shared = share_reached(journey, hypothesised, YES, context, NOW)

    share = step_of(shared_journey, JourneyStepName.SHARE)
    assert share.status == JourneyStepStatus.REACHED
    assert share.outcome == YES
    assert share.outcome_context == context
    assert next_step(shared_journey) == step_of(
        shared_journey, JourneyStepName.VALIDATE
    )
    assert shared.status == EXPLORING
    assert shared.shared_at == NOW


def test_recognised_reaches_validate_and_recognise_comes_next() -> None:
    journey = journey_at(JourneyStepName.VALIDATE)

    recognised = validate_recognised(journey, FITS, None, NOW)

    assert step_of(recognised, JourneyStepName.VALIDATE).outcome == FITS
    assert next_step(recognised) == step_of(recognised, JourneyStepName.RECOGNISE)
    assert recognised.status == JourneyStatus.ACTIVE


def test_rejected_sets_it_aside_for_good_and_ends_the_journey() -> None:
    journey = journey_at(JourneyStepName.VALIDATE)
    shared = formulation(status=EXPLORING, shared_at=NOW - timedelta(days=1))

    ended, set_aside = rejected(journey, shared, NOT_ME, None, NOW)

    assert ended.status == JourneyStatus.ENDED
    assert step_of(ended, JourneyStepName.VALIDATE).outcome == NOT_ME
    assert next_step(ended) is None
    assert set_aside.status == SET_ASIDE
    assert set_aside.rejected_at == NOW
    assert formulation_status(set_aside, counts(supporting=5)) == SET_ASIDE


def test_revised_with_the_same_knowledge_is_rewritten_and_goes_back_to_explore() -> (
    None
):
    journey = journey_at(JourneyStepName.VALIDATE)
    shared = formulation(
        status=EXPLORING,
        shared_at=NOW - timedelta(days=1),
        recognised_at=NOW - timedelta(hours=1),
    )
    rewritten = replace(shared, hypothesis="They may say yes to avoid conflict.")

    reopened, revised = revised_in_place(journey, rewritten, NOW)

    assert next_step(reopened) == step_of(reopened, JourneyStepName.EXPLORE)
    assert reopened.status == JourneyStatus.ACTIVE
    assert revised.id == shared.id
    assert revised.hypothesis == "They may say yes to avoid conflict."
    assert revised.status == HYPOTHESISED
    assert revised.shared_at is None
    assert revised.recognised_at is None
    assert revised.revised_at == NOW


def test_revised_with_other_knowledge_makes_a_new_one_and_sets_the_old_aside() -> None:
    journey = journey_at(JourneyStepName.VALIDATE)
    old = formulation(status=EXPLORING, shared_at=NOW - timedelta(days=1))
    new = formulation(pattern_id=old.pattern_id, created_at=NOW, updated_at=NOW)

    revision = revised_into_new(journey, old, new, NOW)

    assert revision.old_journey.status == JourneyStatus.ENDED
    assert revision.old.status == SET_ASIDE
    assert revision.old.set_aside_revised_at == NOW
    assert revision.old.rejected_at is None
    assert revision.new.revised_at == NOW
    assert revision.new.status == HYPOTHESISED
    assert revision.new_journey.formulation_id == new.id
    assert next_step(revision.new_journey) == step_of(
        revision.new_journey, JourneyStepName.EXPLORE
    )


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


def test_a_revised_formulation_waives_the_share_gap() -> None:
    shared_yesterday = formulation(
        status=SET_ASIDE,
        shared_at=NOW - timedelta(days=1),
        set_aside_revised_at=NOW,
    )
    new = formulation(revised_at=NOW)
    plain = formulation()
    published = {new.knowledge_version_id, plain.knowledge_version_id}

    assert ready_to_share(
        new, counts(supporting=2), [shared_yesterday, new], published, LIMITS, NOW
    )
    assert not ready_to_share(
        plain, counts(supporting=2), [shared_yesterday, plain], published, LIMITS, NOW
    )


def test_explore_is_reached_by_code_once_ready_to_share() -> None:
    journey = journey_at(JourneyStepName.EXPLORE)

    assert explore_reached_if_ready(journey, False, NOW) == journey
    reached = explore_reached_if_ready(journey, True, NOW)
    assert next_step(reached) == step_of(reached, JourneyStepName.SHARE)
    assert explore_reached_if_ready(reached, True, NOW) == reached


def test_a_reopened_formulation_gets_a_new_journey_but_a_recognised_one_does_not() -> (
    None
):
    reopened = formulation(status=HYPOTHESISED)
    recognised = formulation(status=FormulationStatus.SUPPORTED_AND_RELEVANT)
    ended = [
        replace(
            journey_at(JourneyStepName.EXPLORE),
            formulation_id=item.id,
            status=JourneyStatus.ENDED,
        )
        for item in (reopened, recognised)
    ]

    [made] = missing_understand_journeys([reopened, recognised], ended, NOW)

    assert made.formulation_id == reopened.id


def test_recognise_is_judged_by_a_model_call_and_its_points_are_read() -> None:
    answer = json.dumps(
        {
            "result": "reached",
            "quote": None,
            "note": None,
            "points": [
                {"point": "recognises", "quote": FITS, "note": "a real moment"},
                {"point": "guesses", "quote": FITS, "note": "unknown point"},
                {"point": "connects", "quote": "", "note": "no quote"},
                "not a point",
            ],
        }
    )

    verdict = read_step_verdict(answer, JourneyStepName.RECOGNISE)

    assert needs_model_call(JourneyStepName.RECOGNISE)
    assert verdict is not None
    assert verdict.result == StepCheckResult.NOT_REACHED
    assert verdict.points == (
        PointVerdict(RecognitionPoint.RECOGNISES, FITS, "a real moment"),
    )


def test_points_are_read_only_with_a_validate_recognised() -> None:
    def answer(result: str) -> str:
        return json.dumps(
            {
                "result": result,
                "quote": FITS,
                "note": "fits",
                "points": [{"point": "recognises", "quote": FITS, "note": "n"}],
            }
        )

    recognised = read_step_verdict(answer("recognised"), JourneyStepName.VALIDATE)
    rejected_one = read_step_verdict(answer("rejected"), JourneyStepName.VALIDATE)

    assert recognised is not None and len(recognised.points) == 1
    assert rejected_one is not None and rejected_one.points == ()


def test_a_points_quote_is_kept_only_when_it_is_their_own_words() -> None:
    kept = checked_points(
        (
            PointVerdict(RecognitionPoint.RECOGNISES, FITS, "a real moment"),
            PointVerdict(RecognitionPoint.UNDERSTANDS, "does that sound", "Zeph's"),
            PointVerdict(RecognitionPoint.CONNECTS, "never said this", "made up"),
        ),
        MESSAGES,
        6,
    )

    assert [(point, context.note) for point, _, context in kept] == [
        (RecognitionPoint.RECOGNISES, "a real moment")
    ]
