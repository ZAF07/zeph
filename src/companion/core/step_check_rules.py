"""Step Check rules: plain code, no model calls (ADR-0045).

The Step Check model judges a step against its Admin-written Exit criteria.
These functions read its verdict, keep it only when its quote is the User's
own words, and apply it: Explore by code's "ready to share" rule, Share once
the possible reason was sent, Validate as recognised, revised or rejected,
and each Reflect step reached or, for Origins and Links, skipped. At
Validate recognised and at Recognise it also reads the Recognition points
met, each with its own quote. An Act step is reached or not (Pick a
practice with the practice chosen, Plan with the plan agreed), and a Review
gives its result; Conversation-end judging's own rules apply it. The
Validate endings and the Recognition points are applied with
`core/validate_rules.py`, as Conversation-end judging applies them too.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

from companion.core.formulation_rules import mark_shared
from companion.core.journey_evidence import evidence_context_for
from companion.core.journey_judging import (
    AgreedPlan,
    JourneyAnswer,
    Judgement,
    read_plan,
)
from companion.core.journey_rules import reach_step, skip_step, step_of
from companion.core.json_answer import read_json_object, read_text
from companion.core.models import (
    ChangePlan,
    ConversationMessage,
    EvidenceContext,
    Formulation,
    Journey,
    JourneyStepName,
    JourneyStepStatus,
    Reflection,
    StepCheckResult,
)
from companion.core.validate_rules import PointVerdict, read_points

REACHED_OR_NOT = frozenset({StepCheckResult.REACHED, StepCheckResult.NOT_REACHED})
REACHED_SKIPPED_OR_NOT = frozenset({*REACHED_OR_NOT, StepCheckResult.SKIPPED})
REVIEW_RESULTS = frozenset(
    {
        StepCheckResult.PART_OF_LIFE,
        StepCheckResult.NEEDS_ADJUSTING,
        StepCheckResult.NOT_WORKING,
        StepCheckResult.UNSURE,
        StepCheckResult.NOT_REACHED,
    }
)
ACT_ANSWERS: Mapping[StepCheckResult, JourneyAnswer] = {
    StepCheckResult.REACHED: JourneyAnswer.REACHED,
    StepCheckResult.PART_OF_LIFE: JourneyAnswer.PART_OF_LIFE,
    StepCheckResult.NEEDS_ADJUSTING: JourneyAnswer.NEEDS_ADJUSTING,
    StepCheckResult.NOT_WORKING: JourneyAnswer.NOT_WORKING,
    StepCheckResult.UNSURE: JourneyAnswer.UNSURE,
}
RESULTS_BY_STEP: Mapping[JourneyStepName, frozenset[StepCheckResult]] = {
    JourneyStepName.SHARE: frozenset(
        {StepCheckResult.REACHED, StepCheckResult.NOT_REACHED}
    ),
    JourneyStepName.VALIDATE: frozenset(
        {
            StepCheckResult.RECOGNISED,
            StepCheckResult.REVISED,
            StepCheckResult.REJECTED,
            StepCheckResult.NOT_REACHED,
        }
    ),
    JourneyStepName.RECOGNISE: frozenset({StepCheckResult.NOT_REACHED}),
    JourneyStepName.MEANING: REACHED_OR_NOT,
    JourneyStepName.ORIGINS: REACHED_SKIPPED_OR_NOT,
    JourneyStepName.COSTS_AND_GAINS: REACHED_OR_NOT,
    JourneyStepName.LINKS: REACHED_SKIPPED_OR_NOT,
    JourneyStepName.WHAT_I_SEE_NOW: REACHED_OR_NOT,
    JourneyStepName.CHOOSE_A_CHANGE: REACHED_OR_NOT,
    JourneyStepName.PICK_A_PRACTICE: REACHED_OR_NOT,
    JourneyStepName.PLAN: REACHED_OR_NOT,
    JourneyStepName.TRY_AND_FOLLOW_UP: REACHED_OR_NOT,
    JourneyStepName.REVIEW: REVIEW_RESULTS,
}


@dataclass(frozen=True)
class StepVerdict:
    """What the Step Check model judged, read but not yet checked.

    Attributes:
        result: Whether the step was reached, and for Validate how.
        quote: The User's words it rests on; None for none given.
        note: One line on what the quote shows; None for none given.
        points: The Recognition points it judged met in this
            Conversation; read only at Validate recognised and at Recognise.
        practice: The name of the practice chosen, at Pick a practice; None
            for none.
        plan: The plan agreed, at Plan; None for none.
    """

    result: StepCheckResult
    quote: str | None
    note: str | None
    points: tuple[PointVerdict, ...] = ()
    practice: str | None = None
    plan: AgreedPlan | None = None


def needs_model_call(step: JourneyStepName) -> bool:
    """Say whether the Step Check model judges a step.

    Explore is judged by code's "ready to share" rule.

    Args:
        step: The step.

    Returns:
        True for Share, Validate, Recognise and every Reflect and Act step.
    """
    return step in RESULTS_BY_STEP


def read_step_verdict(
    answer: str, step: JourneyStepName, time_zone: str | None = None
) -> StepVerdict | None:
    """Read the Step Check model's answer.

    At Recognise the result isn't read: the points alone decide it, so it
    is always "not reached".

    Args:
        answer: The model's answer: JSON, maybe with prose or ```json marks
            around it, with "result", "quote", "note", "points" and, for
            Act steps, "practice" and "plan".
        step: The step it judged.
        time_zone: The User's IANA time zone, for the plan's times.

    Returns:
        The verdict, with the points read at Validate recognised and at
        Recognise, the practice at Pick a practice and the plan at Plan;
        None when it can't be read or gives a result the step doesn't
        allow.
    """
    parsed = read_json_object(answer)
    if parsed is None:
        return None
    if step == JourneyStepName.RECOGNISE:
        result = StepCheckResult.NOT_REACHED
    else:
        try:
            result = StepCheckResult(str(parsed.get("result")))
        except ValueError:
            return None
    if result not in RESULTS_BY_STEP.get(step, frozenset()):
        return None
    reads_points = (
        step == JourneyStepName.RECOGNISE or result == StepCheckResult.RECOGNISED
    )
    return StepVerdict(
        result=result,
        quote=read_text(parsed.get("quote")),
        note=read_text(parsed.get("note")),
        points=read_points(parsed.get("points")) if reads_points else (),
        practice=(
            read_text(parsed.get("practice"))
            if step == JourneyStepName.PICK_A_PRACTICE
            else None
        ),
        plan=(
            read_plan(parsed.get("plan"), time_zone)
            if step == JourneyStepName.PLAN
            else None
        ),
    )


def try_already_kept(
    step: JourneyStepName, quote: str | None, change_plan: ChangePlan | None
) -> bool:
    """Say whether a try the Step Check found is one the Change Plan holds already.

    The Step Check reads the whole Conversation, so it may find a try told
    earlier in it again; that one is never kept twice.

    Args:
        step: The step judged.
        quote: The verdict's quote; None for none.
        change_plan: The Journey's Change Plan; None for none.

    Returns:
        True at Try and follow up when a kept try has the same words.
    """
    return (
        step == JourneyStepName.TRY_AND_FOLLOW_UP
        and quote is not None
        and change_plan is not None
        and any(item.how_it_went == quote for item in change_plan.tries)
    )


def act_judgement(verdict: StepVerdict, context: EvidenceContext | None) -> Judgement:
    """Turn a checked verdict on an Act step into a Conversation-end judgement.

    Code applies it with Conversation-end judging's own rules, so an Act
    step moves the same way whichever judged it.

    Args:
        verdict: The verdict, its quote found in their messages.
        context: The quote's exchange and note.

    Returns:
        The judgement: the result as the answer, their words as the
        outcome, with the practice, the plan, the note and the context.
    """
    return Judgement(
        answer=ACT_ANSWERS[verdict.result],
        outcome=verdict.quote,
        practice=verdict.practice,
        plan=verdict.plan,
        note=verdict.note,
        outcome_context=context,
    )


def evidence_for(
    verdict: StepVerdict, messages: Sequence[ConversationMessage], size: int
) -> EvidenceContext | None:
    """Keep a verdict's quote only when it is the User's own words.

    Args:
        verdict: The verdict.
        messages: The Conversation's messages, oldest first.
        size: The most messages kept around the quote (Admin-set).

    Returns:
        The quote's context (the exchange around it and the note); None
        when there is no quote or none of their messages holds it word for
        word, so the verdict is refused.
    """
    return evidence_context_for(messages, verdict.quote, verdict.note, size)


def explore_reached_if_ready(journey: Journey, ready: bool, now: datetime) -> Journey:
    """Reach Explore once its Formulation is ready to share (code's rule).

    Args:
        journey: The Understand Journey.
        ready: Whether its Formulation is ready to share now.
        now: The current time.

    Returns:
        The Journey with Explore reached when it was open and the
        Formulation is ready; as it was otherwise.
    """
    explore = step_of(journey, JourneyStepName.EXPLORE)
    if not ready or explore.status in (
        JourneyStepStatus.REACHED,
        JourneyStepStatus.SKIPPED,
    ):
        return journey
    return reach_step(journey, explore.id, now, None)


def share_reached(
    journey: Journey,
    formulation: Formulation,
    quote: str,
    context: EvidenceContext | None,
    now: datetime,
) -> tuple[Journey, Formulation]:
    """Apply Share reached: the possible reason was sent after they said yes.

    Args:
        journey: The Understand Journey.
        formulation: Its Formulation.
        quote: Their yes, in their own words.
        context: The exchange around it and the note.
        now: The current time.

    Returns:
        The Journey with Share reached, so Validate is next, and the
        Formulation shared and Exploring (as it was if already shared).
    """
    share = step_of(journey, JourneyStepName.SHARE)
    shared = mark_shared(formulation, now) or formulation
    return reach_step(journey, share.id, now, quote, context), shared


def apply_reflect_verdict(
    journey: Journey,
    step: JourneyStepName,
    result: StepCheckResult,
    quote: str,
    context: EvidenceContext | None,
    now: datetime,
) -> tuple[Journey, Reflection | None]:
    """Apply a checked verdict on a Reflect step.

    Args:
        journey: The Reflect Journey.
        step: The step judged.
        result: Reached or skipped (any other result changes nothing).
        quote: Their words it rests on, found in their messages.
        context: The exchange around the quote and the note.
        now: The current time.

    Returns:
        Reached: the step reached with their words and context; at What I
        see now their words are also kept as the Reflection, word for word,
        and the Journey ends. Skipped: the step skipped, keeping nothing of
        what they said. The Reflection is None but at What I see now.
    """
    target = step_of(journey, step)
    if result == StepCheckResult.SKIPPED:
        return skip_step(journey, target.id, now), None
    if result != StepCheckResult.REACHED:
        return journey, None
    reached = reach_step(journey, target.id, now, quote, context)
    if step != JourneyStepName.WHAT_I_SEE_NOW:
        return reached, None
    return reached, Reflection(
        id=uuid4(),
        user_id=journey.user_id,
        journey_id=journey.id,
        text=quote,
        created_at=now,
    )
