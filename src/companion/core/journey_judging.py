"""Journey judging: how the User answered Zeph about their Journeys.

At Conversation end, one model call judges each Journey item raised in the
Conversation: a stage invitation asked (now, a time, not now, no, brushed
off), which is a Journey ask on a Reflect or Act Journey still not started,
and each step taken (reached, not reached, brushed off, a time, no).
For Act steps it also gives the practice chosen, the plan agreed, how a try
went and the Review's result, judged by meaning. At an Understand Journey's
Validate it gives recognised, revised or rejected and the Recognition points
met, judged against the Admin-written Exit criteria from the whole
Conversation, Casual turns included (ADR-0050). Code then applies it with
the Journey, Change Plan and Validate rules, the same rules the Step Check
uses. With no Journey raised it makes no call.
"""

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from companion.core.act_steps import ActStepReader
from companion.core.change_plan_rules import (
    new_change_plan,
    with_plan,
    with_practice,
    with_review,
    with_try,
)
from companion.core.formulation_revision import FormulationReviser
from companion.core.formulation_rules import hypothesis_with_scope, mark_shared
from companion.core.formulations import FormulationKeeper
from companion.core.gap_notes import describe_gap_notes_for
from companion.core.journey_evidence import WITH_CONTEXT, evidence_context_for
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_NAMES,
    JourneyLimits,
    accept_invitation,
    apply_brush_off,
    apply_no,
    awaits_invitation,
    finish_change,
    formulation_of,
    keep_next_try,
    limits_from,
    next_step,
    plan_follow_ups,
    reach_step,
    record_try,
    reopen_from,
    rest_until,
    schedule_step,
    skip_step,
    step_of,
)
from companion.core.json_answer import read_text
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChangePlan,
    ChatLine,
    ChatRole,
    ConversationMessage,
    EvidenceContext,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStep,
    JourneyStepName,
    JourneyStepStatus,
    KnowledgeEntry,
    MessageDirection,
    ModelStep,
    PlatformSettings,
    RecognitionPointMet,
    Reflection,
    ReviewResult,
    UserSnapshot,
)
from companion.core.platform_settings import (
    JOURNEY_EVIDENCE_CONTEXT_MESSAGES,
    JOURNEY_JUDGING_MODEL,
    JOURNEY_JUDGING_PROMPT,
    JOURNEY_JUDGING_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.recognition import Recognition
from companion.core.recognition_rules import describe_points
from companion.core.timing import day_span, local_now
from companion.core.transcripts import to_transcript_lines
from companion.core.understanding import is_whole_number
from companion.core.usage import UsageRecordingChatModel
from companion.core.validate_rules import (
    PointVerdict,
    checked_points,
    read_points,
    rejected,
    validate_recognised,
)

logger = logging.getLogger(__name__)

TIME_FORMAT = "%Y-%m-%d %H:%M"

GAP_NOTES_TO_JUDGE = (
    "Gap notes: their words in casual chat in this Conversation that filled a "
    f"gap in one of these Journeys, {WITH_CONTEXT}"
)


class JourneyAnswer(StrEnum):
    """How the User answered a Journey item, judged by meaning."""

    NOW = "now"
    TIME = "time"
    NOT_NOW = "not_now"
    NO = "no"
    BRUSHED_OFF = "brushed_off"
    REACHED = "reached"
    NOT_REACHED = "not_reached"
    AVOIDED = "avoided"
    PART_OF_LIFE = "part_of_life"
    NEEDS_ADJUSTING = "needs_adjusting"
    NOT_WORKING = "not_working"
    UNSURE = "unsure"
    RECOGNISED = "recognised"
    REVISED = "revised"
    REJECTED = "rejected"


VALIDATE_ENDINGS = frozenset(
    {JourneyAnswer.RECOGNISED, JourneyAnswer.REVISED, JourneyAnswer.REJECTED}
)
NO_TIME_OR_BRUSH_OFF = frozenset(
    {JourneyAnswer.NO, JourneyAnswer.TIME, JourneyAnswer.BRUSHED_OFF}
)
UNDERSTAND_ANSWERS_APPLIED: Mapping[JourneyStepName, frozenset[JourneyAnswer]] = {
    JourneyStepName.EXPLORE: frozenset({JourneyAnswer.NO, JourneyAnswer.TIME}),
    JourneyStepName.SHARE: NO_TIME_OR_BRUSH_OFF | {JourneyAnswer.REACHED},
    JourneyStepName.VALIDATE: NO_TIME_OR_BRUSH_OFF | VALIDATE_ENDINGS,
    JourneyStepName.RECOGNISE: NO_TIME_OR_BRUSH_OFF,
}
EXIT_CRITERIA_SHOWN = frozenset({JourneyStepName.SHARE, JourneyStepName.VALIDATE})
REVIEW_ANSWERS: Mapping[JourneyAnswer, ReviewResult] = {
    JourneyAnswer.PART_OF_LIFE: ReviewResult.PART_OF_LIFE,
    JourneyAnswer.NEEDS_ADJUSTING: ReviewResult.NEEDS_ADJUSTING,
    JourneyAnswer.NOT_WORKING: ReviewResult.NOT_WORKING,
    JourneyAnswer.UNSURE: ReviewResult.UNSURE,
}
REVIEW_GOES_BACK_TO: Mapping[ReviewResult, JourneyStepName] = {
    ReviewResult.NEEDS_ADJUSTING: JourneyStepName.PLAN,
    ReviewResult.NOT_WORKING: JourneyStepName.PICK_A_PRACTICE,
}


@dataclass(frozen=True)
class AgreedPlan:
    """The plan a User agreed at the Plan step.

    Attributes:
        when: When they will do it.
        where: Where they will do it.
        how_often: How often they will do it.
        follow_up_times: The times Zeph follows up on each try, in UTC.
    """

    when: str
    where: str
    how_often: str
    follow_up_times: tuple[datetime, ...]


@dataclass(frozen=True)
class JourneyItem:
    """One Journey item raised in a Conversation, for the judging call.

    Attributes:
        journey: The Journey.
        step: The step it is about: the step taken, or the first step a
            stage invitation asks them to start.
        formulation: The Journey's Formulation; None for none.
        is_invitation: Whether it is the stage invitation of a Reflect or
            Act Journey still not started, rather than a step taken.
        change_plan: The Act Journey's Change Plan; None for none.
        practices: The practices Pick a practice could offer; none for
            other steps.
        points: The Recognition points kept for the Formulation, at an
            Understand Journey's Validate; none for other steps.
    """

    journey: Journey
    step: JourneyStep
    formulation: Formulation | None
    is_invitation: bool = False
    change_plan: ChangePlan | None = None
    practices: tuple[KnowledgeEntry, ...] = ()
    points: tuple[RecognitionPointMet, ...] = ()


@dataclass(frozen=True)
class Judgement:
    """How the judging call judged one Journey item.

    Attributes:
        answer: How the User answered.
        time: The time they agreed, in UTC; None unless they gave one.
        outcome: What they said at a step they reached, in their own
            words; None for nothing.
        practice: The name of the practice they chose at Pick a practice;
            None for none.
        plan: The plan they agreed at the Plan step; None for none.
        note: One line on what the outcome shows; None for none given.
        outcome_context: The exchange around the outcome and the note, kept
            once the outcome is found in their messages; None until then.
        points: The Recognition points it judged met, read only at Validate
            recognised, not yet checked against their messages.
    """

    answer: JourneyAnswer
    time: datetime | None = None
    outcome: str | None = None
    practice: str | None = None
    plan: AgreedPlan | None = None
    note: str | None = None
    outcome_context: EvidenceContext | None = None
    points: tuple[PointVerdict, ...] = ()


@dataclass(frozen=True)
class AppliedJudgement:
    """What judging one Journey item changes.

    Attributes:
        journey: The Journey as it should be stored; None to delete it.
        reflection: The Reflection to keep, when "What I see now" was
            reached; None otherwise.
        change_plan: The Change Plan as it should be stored, when an Act
            step changed it; None otherwise.
        formulation: The Formulation whose status changed, when Validate
            was rejected; None otherwise.
        needs_revision: Whether the Formulation is to be rewritten, when
            Validate was revised; the Journey is left as it is until then.
        keeps_points: Whether the Recognition points judged are kept, when
            Validate was recognised on their words.
    """

    journey: Journey | None
    reflection: Reflection | None = None
    change_plan: ChangePlan | None = None
    formulation: Formulation | None = None
    needs_revision: bool = False
    keeps_points: bool = False


def list_items_raised(
    journeys: Sequence[Journey],
    formulations: Mapping[UUID, Formulation],
    steps_asked: Sequence[UUID],
) -> dict[int, JourneyItem]:
    """List the Journey items raised in a Conversation, numbered.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.
        steps_asked: The Journey Steps raised in it, by ID, a stage
            invitation's first step among them.

    Returns:
        The items by number from 1, in the order asked. A step of a Reflect
        or Act Journey still not started is its stage invitation. A step
        whose Journey is gone or ended is left out, e.g. an Understand
        Journey ended when its Formulation was made, and so is a step
        already reached or skipped, e.g. by a Step Check mid-Conversation,
        and an Understand step no longer its Journey's next step, e.g. when
        a Step Check revised its Formulation mid-Conversation.
    """
    by_step: dict[UUID, Journey] = {
        step.id: journey
        for journey in journeys
        if journey.status != JourneyStatus.ENDED
        for step in journey.steps
    }
    steps = {step.id: step for journey in journeys for step in journey.steps}
    items: list[JourneyItem] = []
    for step_id in dict.fromkeys(steps_asked):
        if step_id in by_step and not settled_before_judging(
            by_step[step_id], steps[step_id]
        ):
            journey = by_step[step_id]
            items.append(
                JourneyItem(
                    journey=journey,
                    step=steps[step_id],
                    formulation=formulation_of(journey, formulations),
                    is_invitation=awaits_invitation(journey),
                )
            )
    return dict(enumerate(items, start=1))


def settled_before_judging(journey: Journey, step: JourneyStep) -> bool:
    """Say whether a step raised was settled before Conversation-end judging.

    Args:
        journey: The step's Journey.
        step: The step raised.

    Returns:
        True for a step reached or skipped, and for an Understand step that
        is no longer its Journey's next step, e.g. Validate after a revise
        mid-Conversation sent the Journey back to Explore; such a step is
        never judged or applied twice.
    """
    if step.status in (JourneyStepStatus.REACHED, JourneyStepStatus.SKIPPED):
        return True
    if journey.stage != JourneyStage.UNDERSTAND:
        return False
    upcoming = next_step(journey)
    return upcoming is None or upcoming.id != step.id


def describe_item(
    number: int, item: JourneyItem, time_zone: str | None, settings: PlatformSettings
) -> str:
    """Write one Journey item as the judging call reads it.

    Args:
        number: Its number.
        item: The item.
        time_zone: The User's IANA time zone, for a time agreed earlier.
        settings: The platform settings, for an Understand step's
            Admin-written Exit criteria.

    Returns:
        E.g. "[1] Stage invitation: start Reflect, on the possible reason:
        ..." or "[2] Step Meaning of Reflect, on the possible reason: ...
        Goal: ...", with any time still to come they agreed for the step
        and how to move it, and at Share and Validate the step's Exit
        criteria (at Validate with the Recognition points).
    """
    about = (
        f", on the possible reason: {hypothesis_with_scope(item.formulation)}"
        if item.formulation
        else ""
    )
    stage = item.journey.stage.value.capitalize()
    if item.is_invitation:
        kind = (
            f"asked once more whether they want to go on with {stage}"
            if item.journey.no_count
            else f"start {stage}"
        )
        return f"[{number}] Stage invitation: {kind}{about}."
    agreed = (
        " They agreed to come back to it on "
        f"{format_local_time(local_now(time_zone, item.step.scheduled_at))}; if "
        'they asked to move that, answer "time" with the new day and time.'
        if item.step.scheduled_at is not None
        else ""
    )
    return (
        f"[{number}] Step {STEP_NAMES[item.step.step]} of {stage}{about}. "
        f"Goal: {item.step.goal}{agreed}{describe_act_extras(item)}"
        f"{describe_understand_extras(item, settings)}"
    )


def describe_understand_extras(item: JourneyItem, settings: PlatformSettings) -> str:
    """Write what the judging call needs to judge Share or Validate.

    Args:
        item: The item.
        settings: The platform settings, for the Exit criteria.

    Returns:
        At an Understand Journey's Share or Validate, the step's
        Admin-written Exit criteria; at Validate also Recognise's Exit
        criteria (what counts for each Recognition point) and the points
        met and missing. "" for any other step.
    """
    step = item.step.step
    if item.journey.stage != JourneyStage.UNDERSTAND or step not in EXIT_CRITERIA_SHOWN:
        return ""
    criteria = f"\n  Its Exit criteria:\n{settings.get(EXIT_CRITERIA_SETTINGS[step])}"
    if step != JourneyStepName.VALIDATE or item.formulation is None:
        return criteria
    return (
        f"{criteria}\n  What counts for each Recognition point (Recognise's Exit "
        f"criteria):\n"
        f"{settings.get(EXIT_CRITERIA_SETTINGS[JourneyStepName.RECOGNISE])}\n"
        f"{describe_points(item.points, item.formulation)}"
    )


def describe_act_extras(item: JourneyItem) -> str:
    """Write what the judging call needs to judge an Act step.

    Args:
        item: The item.

    Returns:
        The practices Zeph could offer at Pick a practice, by name; how to
        give the plan at Plan, a try at Try and follow up, and the Review's
        result at Review; "" for other steps.
    """
    if item.step.step == JourneyStepName.PICK_A_PRACTICE:
        names = ", ".join(f'"{practice.name}"' for practice in item.practices)
        return (
            f" Practices Zeph could offer: {names or 'none'}. If they chose one, "
            'answer "reached" with "practice" its name exactly as written here.'
        )
    if item.step.step == JourneyStepName.PLAN:
        return (
            ' If they agreed when, where and how often, answer "reached" with "plan".'
        )
    if item.step.step == JourneyStepName.TRY_AND_FOLLOW_UP:
        return (
            ' If they said how a try went (even "didn\'t manage it"), answer '
            '"reached" with "outcome" their words about it.'
        )
    if item.step.step == JourneyStepName.REVIEW:
        return (
            ' Answer with the Review\'s result: "part_of_life", '
            '"needs_adjusting", "not_working" or "unsure".'
        )
    return ""


def describe_items_to_judge(
    items: Mapping[int, JourneyItem],
    messages: list[ConversationMessage],
    snapshot: UserSnapshot,
    now: datetime,
    gap_notes: str = "",
) -> str:
    """Write what the judging call is given.

    Args:
        items: The Journey items raised, by number.
        messages: The Conversation's messages, oldest first.
        snapshot: The User.
        now: The current time.
        gap_notes: The Gap notes kept in the Conversation on the items'
            Journeys, written out; "" for none.

    Returns:
        The time where they are, the items, any Gap notes, then the
        Conversation.
    """
    time_zone = snapshot.user.time_zone
    item_lines = "\n".join(
        describe_item(number, item, time_zone, snapshot.settings)
        for number, item in items.items()
    )
    gaps_section = f"{gap_notes}\n\n" if gap_notes else ""
    return (
        f"Time where they are: {format_local_time(local_now(time_zone, now))}\n\n"
        f"Journey items Zeph raised:\n{item_lines}\n\n"
        f"{gaps_section}"
        f"The Conversation:\n{to_transcript_lines(messages, time_zone)}"
    )


def read_time(value: object, time_zone: str | None) -> datetime | None:
    """Read a time the judging call gave, in the User's time zone.

    Args:
        value: E.g. "2026-12-10 19:00".
        time_zone: The User's IANA time zone; UTC if they have none.

    Returns:
        That moment, timezone-aware; None if it can't be read.
    """
    if not isinstance(value, str):
        return None
    try:
        written = datetime.strptime(value.strip(), TIME_FORMAT)
    except ValueError:
        return None
    return written.replace(tzinfo=ZoneInfo(time_zone or "UTC"))


def read_judgements(
    answer: str, items: Mapping[int, JourneyItem], time_zone: str | None
) -> dict[int, Judgement] | None:
    """Read the judging call's JSON answer.

    Args:
        answer: The answer; text around the JSON object is ignored.
        items: The items it was shown, by number.
        time_zone: The User's time zone, for the times it gives.

    Returns:
        A judgement per item it judged, by number: the first entry for an
        item counts, an unknown number or answer is skipped, and "time"
        without a readable time reads as "not_now". The Recognition points
        are read only with "recognised". None when the answer has no JSON
        object with a "journeys" list.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    entries = parsed.get("journeys") if isinstance(parsed, dict) else None
    if not isinstance(entries, list):
        return None
    known = {item.value for item in JourneyAnswer}
    judgements: dict[int, Judgement] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        number = entry.get("item")
        written = entry.get("answer")
        if (
            not is_whole_number(number)
            or number not in items
            or number in judgements
            or written not in known
        ):
            continue
        answer_given = JourneyAnswer(written)
        time = read_time(entry.get("time"), time_zone)
        if answer_given == JourneyAnswer.TIME and time is None:
            answer_given = JourneyAnswer.NOT_NOW
        judgements[number] = Judgement(
            answer=answer_given,
            time=time if answer_given == JourneyAnswer.TIME else None,
            outcome=read_text(entry.get("outcome")),
            practice=read_text(entry.get("practice")),
            plan=read_plan(entry.get("plan"), time_zone),
            note=read_text(entry.get("note")),
            points=(
                read_points(entry.get("points"))
                if answer_given == JourneyAnswer.RECOGNISED
                else ()
            ),
        )
    return judgements


def read_plan(value: object, time_zone: str | None) -> AgreedPlan | None:
    """Read the plan the judging call gave.

    Args:
        value: E.g. {"when": "...", "where": "...", "how_often": "...",
            "follow_up_times": ["2026-12-10 19:00"]}.
        time_zone: The User's time zone, for the times.

    Returns:
        The plan, times that can't be read left out; None when it isn't an
        object or says neither when nor how often.
    """
    if not isinstance(value, dict):
        return None
    when = read_text(value.get("when")) or ""
    how_often = read_text(value.get("how_often")) or ""
    if not when and not how_often:
        return None
    times = value.get("follow_up_times")
    read_times = (
        [read_time(time, time_zone) for time in times]
        if isinstance(times, list)
        else []
    )
    return AgreedPlan(
        when=when,
        where=read_text(value.get("where")) or "",
        how_often=how_often,
        follow_up_times=tuple(time for time in read_times if time is not None),
    )


def apply_to_invitation(
    journey: Journey,
    judgement: Judgement | None,
    now: datetime,
    limits: JourneyLimits,
    ask_again_at: datetime,
) -> AppliedJudgement:
    """Apply the User's answer to a stage invitation.

    Args:
        journey: The Reflect or Act Journey invited, not started yet.
        judgement: How they answered; None when it wasn't judged.
        now: The current time.
        limits: The Admin-set Journey limits.
        ask_again_at: When an invitation not answered yet may be asked
            again: the start of the User's next day.

    Returns:
        Yes now or at a time starts the Journey (at that time if they gave
        one). "No" rests it, or a second time ends it: None, to delete it.
        A brush-off counts, and two rest it. "Not now" without a time, or no
        answer, rests it until `ask_again_at`, so it is due again from then.
    """
    answer = judgement.answer if judgement else None
    if answer in (JourneyAnswer.NOW, JourneyAnswer.TIME):
        at = judgement.time if judgement else None
        return AppliedJudgement(journey=accept_invitation(journey, now, at))
    if answer == JourneyAnswer.NO:
        return AppliedJudgement(journey=apply_no(journey, now, limits.pause_after_no))
    if answer == JourneyAnswer.BRUSHED_OFF:
        return AppliedJudgement(
            journey=apply_brush_off(journey, now, limits.rest_after_brush_offs)
        )
    return AppliedJudgement(journey=rest_until(journey, ask_again_at, now))


def apply_to_step(
    journey: Journey,
    step: JourneyStep,
    judgement: Judgement | None,
    now: datetime,
    limits: JourneyLimits,
) -> AppliedJudgement:
    """Apply how the User took a Journey step Zeph raised.

    Args:
        journey: The Journey.
        step: The step taken.
        judgement: How they took it; None when it wasn't judged.
        now: The current time.
        limits: The Admin-set Journey limits.

    Returns:
        Reached marks it reached; "What I see now" reached in their own
        words also keeps their Reflection and ends the Journey, and with no
        words of theirs it stays as it is. At Origins, avoiding it or
        brushing it off skips it. Elsewhere a time stores it on the step, a
        brush-off counts (two rest the Journey) and "no" rests it, or a
        second time deletes it; anything else leaves it as it is.
    """
    answer = judgement.answer if judgement else None
    outcome = judgement.outcome if judgement else None
    context = judgement.outcome_context if judgement else None
    if answer == JourneyAnswer.REACHED and step.step == JourneyStepName.WHAT_I_SEE_NOW:
        if outcome is None:
            return AppliedJudgement(journey=journey)
        return AppliedJudgement(
            journey=reach_step(journey, step.id, now, outcome, context),
            reflection=Reflection(
                id=uuid4(),
                user_id=journey.user_id,
                journey_id=journey.id,
                text=outcome,
                created_at=now,
            ),
        )
    if answer == JourneyAnswer.REACHED:
        return AppliedJudgement(
            journey=reach_step(journey, step.id, now, outcome, context)
        )
    if step.step == JourneyStepName.ORIGINS and answer in (
        JourneyAnswer.AVOIDED,
        JourneyAnswer.BRUSHED_OFF,
    ):
        return AppliedJudgement(journey=skip_step(journey, step.id, now))
    if answer == JourneyAnswer.TIME and judgement and judgement.time:
        return AppliedJudgement(
            journey=schedule_step(journey, step.id, judgement.time, now)
        )
    if answer in (JourneyAnswer.BRUSHED_OFF, JourneyAnswer.AVOIDED):
        return AppliedJudgement(
            journey=apply_brush_off(journey, now, limits.rest_after_brush_offs)
        )
    if answer == JourneyAnswer.NO:
        return AppliedJudgement(journey=apply_no(journey, now, limits.pause_after_no))
    return AppliedJudgement(journey=journey)


def apply_validate_ending(
    journey: Journey,
    formulation: Formulation,
    judgement: Judgement,
    now: datetime,
) -> AppliedJudgement:
    """Apply recognised, revised or rejected at Validate, as the Step Check does.

    Args:
        journey: The Understand Journey at Validate.
        formulation: Its Formulation.
        judgement: The ending, its outcome their words found in their
            messages.
        now: The current time.

    Returns:
        Recognised: Validate reached on their words, so Recognise is next,
        its Recognition points to be kept.
        Rejected: Validate reached on their words, the Journey ended and
        the Formulation Set aside for good. Revised: the Journey as it is,
        marked to be rewritten. Anything else: the Journey as it is.
    """
    quote = judgement.outcome or ""
    context = judgement.outcome_context
    if judgement.answer == JourneyAnswer.RECOGNISED:
        return AppliedJudgement(
            journey=validate_recognised(journey, quote, context, now),
            keeps_points=True,
        )
    if judgement.answer == JourneyAnswer.REJECTED:
        ended, set_aside = rejected(journey, formulation, quote, context, now)
        return AppliedJudgement(journey=ended, formulation=set_aside)
    if judgement.answer == JourneyAnswer.REVISED:
        return AppliedJudgement(journey=journey, needs_revision=True)
    return AppliedJudgement(journey=journey)


def chosen_practice(
    practices: Sequence[KnowledgeEntry], name: str | None
) -> KnowledgeEntry | None:
    """Find the practice the User chose among those Zeph could offer.

    Args:
        practices: The practices Zeph could offer.
        name: The name the judging call gave; None for none.

    Returns:
        The practice with that name, ignoring case; None when none matches.
    """
    if name is None:
        return None
    return next(
        (item for item in practices if item.name.casefold() == name.casefold()),
        None,
    )


def apply_to_act_step(
    item: JourneyItem,
    journey: Journey,
    judgement: Judgement | None,
    now: datetime,
    limits: JourneyLimits,
) -> AppliedJudgement:
    """Apply how the User took an Act step Zeph raised.

    Args:
        item: The item judged, with the Change Plan and the practices shown.
        journey: The Journey as it stands.
        judgement: How they took it; None when it wasn't judged.
        now: The current time.
        limits: The Admin-set Journey limits.

    Returns:
        Choose a change reached in their words makes the Change Plan; Pick a
        practice reached with a practice shown keeps it; Plan reached with a
        plan keeps it and schedules the tries and the Review; a try is kept
        and moves on to the next time; a Review's result is kept, and part
        of life ends the Journey, needs adjusting goes back to Plan, not
        working back to Pick a practice, unsure stays open; a Review only
        "reached", with no result, stays as it is. Without what a step
        needs it isn't reached. Anything else is applied as for any step,
        and an open Try and follow up whose time passed moves on to the
        next agreed time, or is reached when none is left.
    """
    step = item.step
    answer = judgement.answer if judgement else None
    outcome = judgement.outcome if judgement else None
    context = judgement.outcome_context if judgement else None
    change_plan = item.change_plan
    reached = answer == JourneyAnswer.REACHED
    if step.step == JourneyStepName.CHOOSE_A_CHANGE and reached:
        if outcome is None:
            return AppliedJudgement(journey=journey)
        return AppliedJudgement(
            journey=reach_step(journey, step.id, now, outcome, context),
            change_plan=new_change_plan(
                journey.user_id, journey.id, outcome, now, context
            )
            if change_plan is None
            else replace(
                change_plan, goal=outcome, goal_context=context, updated_at=now
            ),
        )
    if step.step == JourneyStepName.PICK_A_PRACTICE and reached:
        practice = chosen_practice(
            item.practices, judgement.practice if judgement else None
        )
        if practice is None or change_plan is None:
            return AppliedJudgement(journey=journey)
        return AppliedJudgement(
            journey=reach_step(journey, step.id, now, outcome, context),
            change_plan=with_practice(change_plan, practice, now),
        )
    if step.step == JourneyStepName.PLAN and reached:
        plan = judgement.plan if judgement else None
        if plan is None or change_plan is None:
            return AppliedJudgement(journey=journey)
        review_at = now + limits.review_after
        return AppliedJudgement(
            journey=plan_follow_ups(journey, plan.follow_up_times, review_at, now),
            change_plan=with_plan(
                change_plan,
                plan.when,
                plan.where,
                plan.how_often,
                plan.follow_up_times,
                review_at,
                now,
            ),
        )
    if step.step == JourneyStepName.TRY_AND_FOLLOW_UP and reached and change_plan:
        return AppliedJudgement(
            journey=record_try(
                journey,
                change_plan.follow_up_times,
                change_plan.review_at,
                now,
                outcome,
                context,
            ),
            change_plan=with_try(change_plan, outcome or "", now, context),
        )
    result = REVIEW_ANSWERS.get(answer) if answer is not None else None
    if step.step == JourneyStepName.REVIEW and reached:
        return AppliedJudgement(journey=journey)
    if step.step == JourneyStepName.REVIEW and result is not None and change_plan:
        if result == ReviewResult.PART_OF_LIFE:
            moved = finish_change(journey, now)
        elif result in REVIEW_GOES_BACK_TO:
            moved = reopen_from(journey, REVIEW_GOES_BACK_TO[result], now)
        else:
            moved = journey
        return AppliedJudgement(
            journey=moved, change_plan=with_review(change_plan, result, now)
        )
    applied = apply_to_step(journey, step, judgement, now, limits)
    if (
        step.step == JourneyStepName.TRY_AND_FOLLOW_UP
        and applied.journey is not None
        and change_plan is not None
    ):
        return replace(
            applied,
            journey=keep_next_try(
                applied.journey,
                change_plan.follow_up_times,
                change_plan.review_at,
                now,
            ),
        )
    return applied


def understand_answer_applied(
    step: JourneyStepName, judgement: Judgement | None
) -> bool:
    """Say whether a judgement on an Understand step is applied.

    Explore is quiet: the User doesn't know about the Journey, so brushing
    it off means nothing and code reaches it once the Formulation is ready
    to share. Only a clear "I don't want to talk about this" (a "no"), or a
    time agreed after a drift ask to go on now or later, counts. Share is
    reached as any step is. Validate ends recognised, revised or rejected,
    as the Step Check's verdict does, and only on the User's own words.
    Recognise is reached only by its Recognition points, never by a
    "reached". Anywhere but Explore a time, "no" or a brush-off applies.

    Args:
        step: The Understand step judged.
        judgement: How it was judged, its outcome dropped when it isn't
            word for word in their messages; None when it wasn't judged.

    Returns:
        True when the answer is one the step takes, and for a Validate
        ending only with their words kept as its outcome.
    """
    if judgement is None:
        return False
    if judgement.answer not in UNDERSTAND_ANSWERS_APPLIED.get(step, frozenset()):
        return False
    return judgement.answer not in VALIDATE_ENDINGS or judgement.outcome is not None


def judged_by_step_check(item: JourneyItem, last_said_at: datetime) -> bool:
    """Say whether the Step Check already applied an Act step to all they said.

    A try or a Review result it kept leaves the step open (the next try
    time, or Plan or Pick a practice again), so the final sweep must not
    keep it a second time; a try they told after it is still judged.

    Args:
        item: The item, with its Change Plan.
        last_said_at: When the User's latest message in the Conversation
            was sent.

    Returns:
        True for Try and follow up whose latest try was kept after their
        latest message, and for Review whose result was kept after it.
    """
    change_plan = item.change_plan
    if change_plan is None or item.is_invitation:
        return False
    if item.step.step == JourneyStepName.TRY_AND_FOLLOW_UP:
        return bool(change_plan.tries) and change_plan.tries[-1].at >= last_said_at
    if item.step.step == JourneyStepName.REVIEW:
        return (
            change_plan.review_result is not None
            and change_plan.updated_at >= last_said_at
        )
    return False


def shared_by_step(
    item: JourneyItem, journey: Journey | None, now: datetime
) -> Formulation | None:
    """Mark a Formulation shared when its Understand Journey's Share was reached.

    Args:
        item: The step item judged.
        journey: Its Journey once the judgement is applied; None if deleted.
        now: The current time.

    Returns:
        The Formulation shared and Exploring; None for any other step, or
        one already shared.
    """
    if journey is None or item.formulation is None:
        return None
    if item.step.step != JourneyStepName.SHARE:
        return None
    share = step_of(journey, JourneyStepName.SHARE)
    if share.status != JourneyStepStatus.REACHED:
        return None
    return mark_shared(item.formulation, now)


def keep_outcome_in_their_words(
    judgement: Judgement,
    messages: Sequence[ConversationMessage],
    context_size: int,
) -> Judgement:
    """Keep a step's outcome only when it is the User's own words, in context.

    Args:
        judgement: How the judging call judged the item.
        messages: The Conversation's messages, oldest first.
        context_size: The most messages kept around the outcome (Admin-set).

    Returns:
        The judgement with its outcome's context (the exchange around it and
        the note) when the outcome appears word for word in one of their
        messages; as it was when it has none; otherwise the same judgement
        with no outcome, so a step can still be reached.
    """
    outcome = judgement.outcome
    if outcome is None:
        return judgement
    context = evidence_context_for(messages, outcome, judgement.note, context_size)
    if context is None:
        return replace(judgement, outcome=None)
    return replace(judgement, outcome_context=context)


def apply_to_understand_step(
    item: JourneyItem,
    journey: Journey,
    judgement: Judgement | None,
    now: datetime,
    limits: JourneyLimits,
) -> AppliedJudgement:
    """Apply how the User took an Understand step Zeph raised.

    Args:
        item: The step item judged, with its Formulation.
        journey: The Journey as it stands.
        judgement: How they took it; None when it wasn't judged.
        now: The current time.
        limits: The Admin-set Journey limits.

    Returns:
        The Journey as it is for an answer the step doesn't take (see
        `understand_answer_applied`); a Validate ending applied as the Step
        Check applies it; anything else applied as for any step.
    """
    if judgement is None or not understand_answer_applied(item.step.step, judgement):
        return AppliedJudgement(journey=journey)
    if judgement.answer in VALIDATE_ENDINGS and item.formulation is not None:
        return apply_validate_ending(journey, item.formulation, judgement, now)
    return apply_to_step(journey, item.step, judgement, now, limits)


@dataclass(frozen=True)
class ValidateFollowUp:
    """What is left to do for a Validate ending once the Journeys are saved.

    Attributes:
        journey: The Understand Journey, as saved.
        formulation: Its Formulation.
        judgement: The ending, its outcome their words found in their
            messages.
    """

    journey: Journey
    formulation: Formulation
    judgement: Judgement


class JourneyJudge:
    """Judges the Journeys raised in a Conversation, at its end, and applies it."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
        formulation_keeper: FormulationKeeper,
        recognition: Recognition,
    ) -> None:
        """Set up the judge.

        Args:
            repositories: Where Journeys, Formulations, Journey asks and
                Change Plans are stored.
            chat_model: Judges the answers and records the tokens used.
            embedder: Finds the practices Pick a practice could offer, by
                meaning.
            clock: Tells the current time.
            formulation_keeper: Rewrites a Formulation revised at Validate.
            recognition: Keeps the Recognition points met at Validate
                recognised and recognises a Formulation.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._act_steps = ActStepReader(repositories, embedder)
        self._reviser = FormulationReviser(repositories, formulation_keeper, clock)
        self._recognition = recognition

    def judge(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        messages: list[ConversationMessage],
    ) -> frozenset[UUID]:
        """Judge and apply the Journey items raised in an ended Conversation.

        No call is made when none was raised. An unreadable answer is asked
        again once; if it is still unreadable, stage invitations rest until the
        User's next day and steps stay as they are. A step's outcome is kept only
        when it is the User's words, word for word from their messages, and
        is kept with the exchange around it and the note on what it shows.
        The Gap notes kept in the Conversation on the Journeys judged are
        shown as evidence; they never make a step judged on their own. A
        Validate ending is applied only on their words; recognised keeps
        the Recognition points met in their words too, and revised rewrites
        the Formulation once the Journeys are saved.

        Args:
            snapshot: The User whose Conversation it was.
            conversation_id: The ended Conversation.
            messages: Its messages, oldest first.

        Returns:
            The Journeys whose Validate was recognised here: their Recognition
            points were judged over the whole Conversation, so the final sweep
            leaves them alone.
        """
        repositories = self._repositories
        user_id = snapshot.user.id
        asked = repositories.journeys.list_asked_in(conversation_id)
        if not asked:
            return frozenset()
        items = list_items_raised(
            repositories.journeys.list_for_user(user_id),
            {
                formulation.id: formulation
                for formulation in repositories.formulations.list_for_user(user_id)
            },
            [ask.journey_step_id for ask in asked],
        )
        if not items:
            return frozenset()
        now = self._clock.now()
        last_said_at = max(
            (
                message.sent_at
                for message in messages
                if message.direction == MessageDirection.INCOMING
            ),
            default=now,
        )
        detailed = [
            self._with_points(self._with_act_details(snapshot, item))
            for item in items.values()
        ]
        left = [
            item for item in detailed if not judged_by_step_check(item, last_said_at)
        ]
        items = dict(enumerate(left, start=1))
        if not items:
            return frozenset()
        judged_journey_ids = {item.journey.id for item in items.values()}
        gap_notes = describe_gap_notes_for(
            repositories,
            user_id,
            GAP_NOTES_TO_JUDGE,
            [
                note
                for note in repositories.gap_notes.list_for_conversation(
                    conversation_id
                )
                if note.journey_id in judged_journey_ids
            ],
        )
        judgements = self._ask(
            snapshot,
            describe_items_to_judge(items, messages, snapshot, now, gap_notes),
            items,
        )
        if judgements is None:
            logger.warning("Journey judging gave no readable answer")
            judgements = {}
        context_size = snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES)
        follow_ups = self._apply(
            snapshot,
            items,
            {
                number: keep_outcome_in_their_words(judgement, messages, context_size)
                for number, judgement in judgements.items()
            },
            now,
        )
        for follow_up in follow_ups:
            self._finish_validate(
                snapshot, conversation_id, messages, context_size, follow_up
            )
        return frozenset(
            follow_up.journey.id
            for follow_up in follow_ups
            if follow_up.judgement.answer == JourneyAnswer.RECOGNISED
        )

    def _with_points(self, item: JourneyItem) -> JourneyItem:
        """Add the Recognition points kept to an Understand Journey's Validate.

        Args:
            item: The item.

        Returns:
            The item with its Formulation's Recognition points at Validate;
            as it was for anything else.
        """
        if (
            item.journey.stage != JourneyStage.UNDERSTAND
            or item.step.step != JourneyStepName.VALIDATE
            or item.formulation is None
        ):
            return item
        points = self._repositories.recognition_points.list_for_formulation(
            item.formulation.id
        )
        return replace(item, points=tuple(points))

    def _finish_validate(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        messages: Sequence[ConversationMessage],
        context_size: int,
        follow_up: ValidateFollowUp,
    ) -> None:
        """Rewrite a revised Formulation, or keep the points of a recognised one.

        A failure is logged, not raised, so the other Journeys still move.

        Args:
            snapshot: The User.
            conversation_id: The ended Conversation.
            messages: Its messages, oldest first.
            context_size: The most messages kept around each quote.
            follow_up: The Validate ending applied.
        """
        judgement = follow_up.judgement
        try:
            if judgement.answer == JourneyAnswer.REVISED:
                self._reviser.revise(
                    snapshot,
                    follow_up.journey,
                    follow_up.formulation,
                    judgement.outcome or "",
                    judgement.outcome_context,
                )
            elif judgement.points:
                self._recognition.keep_points(
                    snapshot,
                    follow_up.formulation,
                    conversation_id,
                    checked_points(judgement.points, messages, context_size),
                )
        except Exception:
            logger.exception("Could not finish a Validate ending at Conversation end")

    def _with_act_details(
        self, snapshot: UserSnapshot, item: JourneyItem
    ) -> JourneyItem:
        """Add the Change Plan and the practices shown to an Act step item.

        Args:
            snapshot: The User whose Conversation it was.
            item: The item.

        Returns:
            The item with its Change Plan, and at Pick a practice the
            practices Zeph could offer; as it was for anything else.
        """
        if item.journey.stage != JourneyStage.ACT or item.is_invitation:
            return item
        change_plan = self._repositories.change_plans.get_for_journey(item.journey.id)
        practices = self._act_steps.practices_shown_at(
            snapshot, item.journey, item.step.step, item.formulation, change_plan
        )
        return replace(item, change_plan=change_plan, practices=practices)

    def _apply(
        self,
        snapshot: UserSnapshot,
        items: Mapping[int, JourneyItem],
        judgements: Mapping[int, Judgement],
        now: datetime,
    ) -> list[ValidateFollowUp]:
        """Apply each judgement, a Journey's items in order, and save the result.

        Everything is saved in one transaction, so a Journey ended by "What
        I see now" is never saved without its Reflection, nor an Act step
        moved on without its Change Plan, nor a rejected Validate without
        its Formulation Set aside.

        Args:
            snapshot: The User.
            items: The items judged, by number.
            judgements: How each was judged, by number.
            now: The current time.

        Returns:
            Each Validate ending recognised or revised, left to finish once the
            Journeys are saved.
        """
        limits = limits_from(snapshot.settings)
        ask_again_at = day_span(snapshot.today, snapshot.user.time_zone)[1]
        current: dict[UUID, Journey | None] = {}
        reflections: list[Reflection] = []
        change_plans: dict[UUID, ChangePlan] = {}
        formulations_changed: list[Formulation] = []
        follow_ups: list[ValidateFollowUp] = []
        for number, item in items.items():
            journey_id = item.journey.id
            journey = current.get(journey_id, item.journey)
            if journey is None:
                continue
            judgement = judgements.get(number)
            if item.is_invitation:
                applied = apply_to_invitation(
                    journey, judgement, now, limits, ask_again_at
                )
            elif item.journey.stage == JourneyStage.ACT:
                applied = apply_to_act_step(
                    replace(
                        item,
                        change_plan=change_plans.get(journey_id, item.change_plan),
                    ),
                    journey,
                    judgement,
                    now,
                    limits,
                )
                if applied.change_plan is not None:
                    change_plans[journey_id] = applied.change_plan
            elif item.journey.stage == JourneyStage.UNDERSTAND:
                applied = apply_to_understand_step(
                    item, journey, judgement, now, limits
                )
                shared = shared_by_step(item, applied.journey, now)
                if shared is not None:
                    formulations_changed.append(shared)
                if applied.formulation is not None:
                    formulations_changed.append(applied.formulation)
                if (
                    judgement is not None
                    and item.formulation is not None
                    and applied.journey is not None
                    and (applied.needs_revision or applied.keeps_points)
                ):
                    follow_ups.append(
                        ValidateFollowUp(applied.journey, item.formulation, judgement)
                    )
            else:
                applied = apply_to_step(journey, item.step, judgement, now, limits)
                if applied.reflection is not None:
                    reflections.append(applied.reflection)
            current[journey_id] = applied.journey
        originals = {item.journey.id: item.journey for item in items.values()}
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            for journey_id, journey in current.items():
                if journey is None:
                    repositories.journeys.delete_and_remember_decline(
                        originals[journey_id], now
                    )
                else:
                    repositories.journeys.save(journey)
            for reflection in reflections:
                repositories.reflections.add(reflection)
            for change_plan in change_plans.values():
                repositories.change_plans.save(change_plan)
            if formulations_changed:
                repositories.formulations.update_statuses(formulations_changed)
        return follow_ups

    def _ask(
        self,
        snapshot: UserSnapshot,
        description: str,
        items: Mapping[int, JourneyItem],
    ) -> dict[int, Judgement] | None:
        """Ask the model to judge the items, once more if it can't be read.

        Args:
            snapshot: The User.
            description: What it is given.
            items: The items, by number.

        Returns:
            The judgements, or None if both answers were unreadable.
        """
        settings = snapshot.settings
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.JOURNEY_JUDGING,
                model=settings.get(JOURNEY_JUDGING_MODEL),
                thinking=thinking_to_use(
                    settings, JOURNEY_JUDGING_MODEL, JOURNEY_JUDGING_THINKING
                ),
                instructions=settings.get(JOURNEY_JUDGING_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
            judgements = read_judgements(answer, items, snapshot.user.time_zone)
            if judgements is not None:
                return judgements
        return None
