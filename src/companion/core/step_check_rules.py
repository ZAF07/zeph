"""Step Check rules: plain code, no model calls (ADR-0045).

The Step Check model judges a step against its Admin-written Exit criteria.
These functions read its verdict, keep it only when its quote is the User's
own words, and apply it: Explore by code's "ready to share" rule, Share once
the possible reason was sent, Validate as recognised, revised or rejected,
and each Reflect step reached or, for Origins and Links, skipped. At
Validate recognised and at Recognise it also reads the Recognition points
met, each with its own quote. An Act step is reached or not (Pick a
practice with the practice chosen, Plan with the plan agreed), and a Review
gives its result; Conversation-end judging's own rules apply it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import uuid4

from companion.core.formulation_rules import mark_shared
from companion.core.journey_evidence import evidence_context_for
from companion.core.journey_judging import (
    AgreedPlan,
    JourneyAnswer,
    Judgement,
    read_plan,
    read_text,
)
from companion.core.journey_rules import (
    end_journey,
    reach_step,
    reopen_from,
    skip_step,
    step_of,
    understand_journey_for,
)
from companion.core.json_answer import read_json_object
from companion.core.models import (
    ChangePlan,
    ConversationMessage,
    EvidenceContext,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyStepName,
    JourneyStepStatus,
    RecognitionPoint,
    Reflection,
    StepCheckResult,
)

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
class PointVerdict:
    """A Recognition point the Step Check model judged met, not yet checked.

    Attributes:
        point: Which point.
        quote: The User's words showing it.
        note: One line on what the quote shows; None for none given.
    """

    point: RecognitionPoint
    quote: str
    note: str | None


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


@dataclass(frozen=True)
class RevisionIntoNew:
    """What a revision into a new Formulation changes.

    Attributes:
        old_journey: The old Formulation's Understand Journey, ended.
        old: The old Formulation, Set aside as revised.
        new: The new Formulation, marked revised.
        new_journey: The new Formulation's Understand Journey, at Explore.
    """

    old_journey: Journey
    old: Formulation
    new: Formulation
    new_journey: Journey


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


def read_points(value: object) -> tuple[PointVerdict, ...]:
    """Read the Recognition points the Step Check model judged met.

    Args:
        value: The answer's "points" list.

    Returns:
        Each point with a known name and a quote; others are skipped.
    """
    if not isinstance(value, list):
        return ()
    known = {point.value: point for point in RecognitionPoint}
    points: list[PointVerdict] = []
    for entry in value:
        if not isinstance(entry, dict):
            continue
        point = known.get(str(entry.get("point")))
        quote = read_text(entry.get("quote"))
        if point is None or quote is None:
            continue
        points.append(PointVerdict(point, quote, read_text(entry.get("note"))))
    return tuple(points)


def checked_points(
    points: Sequence[PointVerdict],
    messages: Sequence[ConversationMessage],
    size: int,
) -> list[tuple[RecognitionPoint, str, EvidenceContext]]:
    """Keep the Recognition points whose quote is the User's own words.

    Args:
        points: The points the model judged met.
        messages: The Conversation's messages, oldest first.
        size: The most messages kept around each quote (Admin-set).

    Returns:
        Each point kept, with its quote and context; a point whose quote
        none of their messages holds word for word is refused.
    """
    kept: list[tuple[RecognitionPoint, str, EvidenceContext]] = []
    for point in points:
        context = evidence_context_for(messages, point.quote, point.note, size)
        if context is not None:
            kept.append((point.point, point.quote, context))
    return kept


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


def validate_recognised(
    journey: Journey, quote: str, context: EvidenceContext | None, now: datetime
) -> Journey:
    """Apply Validate recognised: the possible reason fits them.

    Args:
        journey: The Understand Journey.
        quote: Their words showing it fits.
        context: The exchange around it and the note.
        now: The current time.

    Returns:
        The Journey with Validate reached, so Recognise is next.
    """
    validate = step_of(journey, JourneyStepName.VALIDATE)
    return reach_step(journey, validate.id, now, quote, context)


def rejected(
    journey: Journey,
    formulation: Formulation,
    quote: str,
    context: EvidenceContext | None,
    now: datetime,
) -> tuple[Journey, Formulation]:
    """Apply Validate rejected: it isn't them.

    Args:
        journey: The Understand Journey.
        formulation: Its Formulation.
        quote: Their words saying it isn't them.
        context: The exchange around it and the note.
        now: The current time.

    Returns:
        The Journey with Validate reached on their words, then ended, and
        the Formulation rejected and Set aside for good.
    """
    set_aside = replace(
        formulation,
        status=FormulationStatus.SET_ASIDE,
        rejected_at=formulation.rejected_at or now,
        reacted_at=now,
        updated_at=now,
    )
    validate = step_of(journey, JourneyStepName.VALIDATE)
    reached = reach_step(journey, validate.id, now, quote, context)
    return end_journey(reached, now), set_aside


def revised_in_place(
    journey: Journey, rewritten: Formulation, doesnt_fit: str, now: datetime
) -> tuple[Journey, Formulation]:
    """Apply Validate revised when the same knowledge still fits.

    Args:
        journey: The Understand Journey.
        rewritten: The Formulation as the Formulation call rewrote it.
        doesnt_fit: What didn't fit, in their own words.
        now: The current time.

    Returns:
        The Journey back at Explore, and the Formulation Hypothesised and
        no longer shared or recognised, marked revised (with what didn't
        fit) so the gap between shares is waived once it is ready again.
    """
    revised = replace(
        rewritten,
        status=FormulationStatus.HYPOTHESISED,
        shared_at=None,
        recognised_at=None,
        reacted_at=None,
        brush_offs=0,
        brushed_off_at=None,
        revised_at=now,
        revised_because=doesnt_fit,
        updated_at=now,
    )
    return reopen_from(journey, JourneyStepName.EXPLORE, now), revised


def revised_into_new(
    journey: Journey,
    old: Formulation,
    new: Formulation,
    doesnt_fit: str,
    now: datetime,
) -> RevisionIntoNew:
    """Apply Validate revised when other knowledge fits: a new Formulation.

    Args:
        journey: The old Formulation's Understand Journey.
        old: The old Formulation.
        new: The new Formulation the Formulation call wrote.
        doesnt_fit: What didn't fit the old one, in their own words.
        now: The current time.

    Returns:
        The old Journey ended and the old Formulation Set aside as revised
        (not rejected, so it can reopen), and the new Formulation marked
        revised, with what didn't fit, and its own Understand Journey at
        Explore.
    """
    set_aside = replace(
        old,
        status=FormulationStatus.SET_ASIDE,
        set_aside_revised_at=now,
        updated_at=now,
    )
    revised_new = replace(
        new,
        status=FormulationStatus.HYPOTHESISED,
        revised_at=now,
        revised_because=doesnt_fit,
        updated_at=now,
    )
    new_journey = understand_journey_for(revised_new, now)
    assert new_journey is not None
    return RevisionIntoNew(
        old_journey=end_journey(journey, now),
        old=set_aside,
        new=revised_new,
        new_journey=new_journey,
    )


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
