"""Journey rules: plain code, no model calls (ADR-0042, ADR-0045, GRILL D27).

A Journey is Zeph's path with one Formulation through a stage. Its steps are
fixed here, each with Admin-written Exit criteria. These functions decide
which step is next, how a step moves on, how brush-offs and a "no" pause or
end a Journey, which steps a reply may take and in what order, and the
weekly cap on asks Zeph raises itself.
"""

import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from companion.core.models import (
    EvidenceContext,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyNudge,
    JourneyStage,
    JourneyStatus,
    JourneyStep,
    JourneyStepName,
    JourneyStepStatus,
    NudgeState,
    PlatformSettings,
    Setting,
    Tier,
)
from companion.core.platform_settings import (
    EXIT_CRITERIA_CHOOSE_A_CHANGE,
    EXIT_CRITERIA_COSTS_AND_GAINS,
    EXIT_CRITERIA_EXPLORE,
    EXIT_CRITERIA_LINKS,
    EXIT_CRITERIA_MEANING,
    EXIT_CRITERIA_ORIGINS,
    EXIT_CRITERIA_PICK_A_PRACTICE,
    EXIT_CRITERIA_PLAN,
    EXIT_CRITERIA_RECOGNISE,
    EXIT_CRITERIA_REVIEW,
    EXIT_CRITERIA_SHARE,
    EXIT_CRITERIA_TRY_AND_FOLLOW_UP,
    EXIT_CRITERIA_VALIDATE,
    EXIT_CRITERIA_WHAT_I_SEE_NOW,
    JOURNEY_ASKS_PER_WEEK,
    JOURNEY_PAUSE_AFTER_NO,
    JOURNEY_REVIEW_AFTER,
    JOURNEYS_ACTIVE_AT_ONCE,
)

STEPS_BY_STAGE: Mapping[JourneyStage, tuple[JourneyStepName, ...]] = {
    JourneyStage.UNDERSTAND: (
        JourneyStepName.EXPLORE,
        JourneyStepName.SHARE,
        JourneyStepName.VALIDATE,
        JourneyStepName.RECOGNISE,
    ),
    JourneyStage.REFLECT: (
        JourneyStepName.MEANING,
        JourneyStepName.ORIGINS,
        JourneyStepName.COSTS_AND_GAINS,
        JourneyStepName.LINKS,
        JourneyStepName.WHAT_I_SEE_NOW,
    ),
    JourneyStage.ACT: (
        JourneyStepName.CHOOSE_A_CHANGE,
        JourneyStepName.PICK_A_PRACTICE,
        JourneyStepName.PLAN,
        JourneyStepName.TRY_AND_FOLLOW_UP,
        JourneyStepName.REVIEW,
    ),
}
STEP_GOALS: Mapping[JourneyStepName, str] = {
    JourneyStepName.EXPLORE: (
        "Enough evidence from their own life, for and against, to share this "
        "possible reason as a plausible idea."
    ),
    JourneyStepName.SHARE: (
        "They have heard this possible reason, offered as a possibility, "
        "after saying they want to."
    ),
    JourneyStepName.VALIDATE: (
        "Whether this possible reason explains their experiences: recognised, "
        "revised or rejected."
    ),
    JourneyStepName.RECOGNISE: (
        "They understand it, recognise it in their own experiences and can "
        "connect it to specific behaviours, thoughts or emotions, in their "
        "own words."
    ),
    JourneyStepName.MEANING: (
        "Where this pattern shows up in their life: the people, places and "
        "moments where they notice it, in their own words."
    ),
    JourneyStepName.ORIGINS: "Where it came from, if they want to go there.",
    JourneyStepName.COSTS_AND_GAINS: "What it gives them and what it costs them.",
    JourneyStepName.LINKS: "How it ties to the other patterns they recognised.",
    JourneyStepName.WHAT_I_SEE_NOW: "What they now see about it, in their own words.",
    JourneyStepName.CHOOSE_A_CHANGE: "What they want to be different, in their words.",
    JourneyStepName.PICK_A_PRACTICE: "One or two practices that fit; they choose.",
    JourneyStepName.PLAN: "When, where and how often they will try it.",
    JourneyStepName.TRY_AND_FOLLOW_UP: "How each try went.",
    JourneyStepName.REVIEW: "Whether it is working: keep, adjust or swap.",
}
STEP_NAMES: Mapping[JourneyStepName, str] = {
    JourneyStepName.EXPLORE: "Explore",
    JourneyStepName.SHARE: "Share",
    JourneyStepName.VALIDATE: "Validate",
    JourneyStepName.RECOGNISE: "Recognise",
    JourneyStepName.MEANING: "Meaning",
    JourneyStepName.ORIGINS: "Origins",
    JourneyStepName.COSTS_AND_GAINS: "Costs and gains",
    JourneyStepName.LINKS: "Links",
    JourneyStepName.WHAT_I_SEE_NOW: "What I see now",
    JourneyStepName.CHOOSE_A_CHANGE: "Choose a change",
    JourneyStepName.PICK_A_PRACTICE: "Pick a practice",
    JourneyStepName.PLAN: "Plan",
    JourneyStepName.TRY_AND_FOLLOW_UP: "Try and follow up",
    JourneyStepName.REVIEW: "Review",
}
EXIT_CRITERIA_SETTINGS: Mapping[JourneyStepName, Setting[str]] = {
    JourneyStepName.EXPLORE: EXIT_CRITERIA_EXPLORE,
    JourneyStepName.SHARE: EXIT_CRITERIA_SHARE,
    JourneyStepName.VALIDATE: EXIT_CRITERIA_VALIDATE,
    JourneyStepName.RECOGNISE: EXIT_CRITERIA_RECOGNISE,
    JourneyStepName.MEANING: EXIT_CRITERIA_MEANING,
    JourneyStepName.ORIGINS: EXIT_CRITERIA_ORIGINS,
    JourneyStepName.COSTS_AND_GAINS: EXIT_CRITERIA_COSTS_AND_GAINS,
    JourneyStepName.LINKS: EXIT_CRITERIA_LINKS,
    JourneyStepName.WHAT_I_SEE_NOW: EXIT_CRITERIA_WHAT_I_SEE_NOW,
    JourneyStepName.CHOOSE_A_CHANGE: EXIT_CRITERIA_CHOOSE_A_CHANGE,
    JourneyStepName.PICK_A_PRACTICE: EXIT_CRITERIA_PICK_A_PRACTICE,
    JourneyStepName.PLAN: EXIT_CRITERIA_PLAN,
    JourneyStepName.TRY_AND_FOLLOW_UP: EXIT_CRITERIA_TRY_AND_FOLLOW_UP,
    JourneyStepName.REVIEW: EXIT_CRITERIA_REVIEW,
}
STAGE_PLANNED = frozenset({JourneyStage.REFLECT, JourneyStage.ACT})
STAGE_TIERS: Mapping[JourneyStage, Tier] = {
    JourneyStage.UNDERSTAND: Tier.UNDERSTAND,
    JourneyStage.REFLECT: Tier.REFLECT,
    JourneyStage.ACT: Tier.ACT,
}
OFFERED_STEPS = frozenset(
    {
        JourneyStepName.EXPLORE,
        *STEPS_BY_STAGE[JourneyStage.REFLECT],
        *STEPS_BY_STAGE[JourneyStage.ACT],
    }
)
SHARED_STATUSES = frozenset(
    {FormulationStatus.EXPLORING, FormulationStatus.SUPPORTED_AND_RELEVANT}
)
FINAL_STEPS = frozenset({JourneyStepName.WHAT_I_SEE_NOW})
FEWEST_BRUSH_OFFS_TO_PAUSE = 2
WEEK = timedelta(days=7)
OPEN_STEP_STATUSES = frozenset(
    {JourneyStepStatus.PENDING, JourneyStepStatus.IN_PROGRESS}
)
MOST_WORDS_IN_PLAIN_NAME = 8
HYPOTHESIS_OPENING = re.compile(
    r"^(they|you|the user)\s+(may|might|could|can|seem to|tend to)\s+", re.IGNORECASE
)
HYPOTHESIS_REASON = re.compile(r"\s*(,|;|\bbecause\b|\bsince\b)\s*")


@dataclass(frozen=True)
class JourneyLimits:
    """The Admin-set limits on Journeys.

    Attributes:
        active_at_once: The most started, active Journeys a User can have.
        asks_per_week: The most Journey asks Zeph raises on its own in a
            week.
        pause_after_no: How long a Journey pauses after a first "no".
        review_after: How long after a Change Plan is agreed its Review is
            due.
    """

    active_at_once: int
    asks_per_week: int
    pause_after_no: timedelta
    review_after: timedelta


@dataclass(frozen=True)
class OfferedStep:
    """A Journey's next step that a reply may take.

    Attributes:
        journey: The Journey.
        step: Its next step.
        only_if_they_raise: Whether the reply may take it only when the
            User's own latest message raises it: the Journey is paused by
            brush-offs, or Zeph has used up its weekly asks.
        follow_up_due: Whether the time the User agreed for it has come.
        ask_new_time: Whether that time came during a Check-in Pause, so
            the Follow-up was held and Zeph asks for a new time.
        upcoming_at: The time the User agreed for it, still to come; None
            for none. Taken only if they raise it, e.g. to move the time.
    """

    journey: Journey
    step: JourneyStep
    only_if_they_raise: bool
    follow_up_due: bool
    ask_new_time: bool = False
    upcoming_at: datetime | None = None


def formulation_of(
    journey: Journey, formulations: Mapping[UUID, Formulation]
) -> Formulation | None:
    """Find a Journey's Formulation.

    Args:
        journey: The Journey.
        formulations: The User's Formulations, by ID.

    Returns:
        Its Formulation; None for a Journey with none, or one gone.
    """
    if journey.formulation_id is None:
        return None
    return formulations.get(journey.formulation_id)


def limits_from(settings: PlatformSettings) -> JourneyLimits:
    """Read the Journey limits from the platform settings.

    Args:
        settings: The platform settings.

    Returns:
        The limits.
    """
    return JourneyLimits(
        active_at_once=settings.get(JOURNEYS_ACTIVE_AT_ONCE),
        asks_per_week=settings.get(JOURNEY_ASKS_PER_WEEK),
        pause_after_no=settings.get(JOURNEY_PAUSE_AFTER_NO),
        review_after=settings.get(JOURNEY_REVIEW_AFTER),
    )


def new_journey(
    user_id: UUID, formulation_id: UUID | None, stage: JourneyStage, now: datetime
) -> Journey:
    """Make a Journey with every step of its stage pending.

    Args:
        user_id: The User.
        formulation_id: The Formulation it is about; None for an Act goal
            with no Formulation.
        stage: Its stage.
        now: When it is made.

    Returns:
        An active Journey, not started yet, with its steps in order.
    """
    journey_id = uuid4()
    return Journey(
        id=journey_id,
        user_id=user_id,
        formulation_id=formulation_id,
        stage=stage,
        status=JourneyStatus.ACTIVE,
        created_at=now,
        updated_at=now,
        steps=tuple(
            JourneyStep(
                id=uuid4(),
                journey_id=journey_id,
                stage=stage,
                step=name,
                status=JourneyStepStatus.PENDING,
                goal=STEP_GOALS[name],
                updated_at=now,
            )
            for name in STEPS_BY_STAGE[stage]
        ),
    )


def understand_journey(
    user_id: UUID, observation_id: UUID, about: str, now: datetime
) -> Journey:
    """Make the Understand Journey of an Act Tier User who chose another time.

    It has no Formulation yet, so only Explore is open, in progress at once
    with a goal naming what they asked help with: the time they pick is
    judged and kept, and its Follow-up starts it then. Share, Validate and
    Recognise are skipped, so reaching Explore ends it.

    Args:
        user_id: The User.
        observation_id: The Observation kept from what they asked help with.
        about: What they asked help with, in one plain sentence about them.
        now: When they chose.

    Returns:
        An active Journey with no Formulation, Explore in progress and the
        other steps skipped.
    """
    journey = replace(
        new_journey(user_id, None, JourneyStage.UNDERSTAND, now),
        observation_id=observation_id,
    )
    explore = step_of(journey, JourneyStepName.EXPLORE)
    goal = (
        f"Whether they want to start looking at why, now or at a day and time "
        f"they pick, about what they asked help with: {about}"
    )
    return with_step(
        skip_open_steps_but(journey, explore.id, now),
        explore.id,
        now,
        lambda found: replace(found, goal=goal, status=JourneyStepStatus.IN_PROGRESS),
    )


def understand_journey_for(formulation: Formulation, now: datetime) -> Journey | None:
    """Make a Formulation's Understand Journey at the step its status matches.

    Hypothesised starts at Explore. Exploring or Supported and relevant was
    already shared, so Explore and Share are reached and it starts at
    Validate. Every step is pending: the Understand Stage Planner takes
    them.

    Args:
        formulation: The Formulation.
        now: When the Journey is made.

    Returns:
        An active Understand Journey about it; None for one Set aside.
    """
    if formulation.status == FormulationStatus.SET_ASIDE:
        return None
    journey = new_journey(
        formulation.user_id, formulation.id, JourneyStage.UNDERSTAND, now
    )
    if formulation.status not in SHARED_STATUSES:
        return journey
    for name in (JourneyStepName.EXPLORE, JourneyStepName.SHARE):
        journey = reach_step(journey, step_of(journey, name).id, now, None)
    return journey


def missing_understand_journeys(
    formulations: Sequence[Formulation], journeys: Collection[Journey], now: datetime
) -> list[Journey]:
    """Make the Understand Journeys that open Formulations don't have yet.

    Args:
        formulations: The User's Formulations.
        journeys: Their Journeys.
        now: The current time.

    Returns:
        One new Understand Journey per Formulation that is not Set aside
        and has none, or whose Understand Journeys all ended while it is
        back at Hypothesised (it reopened after being Set aside), in the
        Formulations' order.
    """
    understand = [
        journey for journey in journeys if journey.stage == JourneyStage.UNDERSTAND
    ]
    with_journey = {journey.formulation_id for journey in understand}
    with_open_journey = {
        journey.formulation_id
        for journey in understand
        if journey.status != JourneyStatus.ENDED
    }
    return [
        journey
        for formulation in formulations
        if (
            formulation.id not in with_journey
            or (
                formulation.id not in with_open_journey
                and formulation.status == FormulationStatus.HYPOTHESISED
            )
        )
        and (journey := understand_journey_for(formulation, now)) is not None
    ]


def is_formulation_understand_journey(journey: Journey) -> bool:
    """Say whether a Journey is the Understand Journey of a Formulation.

    Such a Journey is taken by the Understand Stage Planner, not offered to
    a reply as a step, and doesn't count toward the active-at-once limit:
    the Formulation limits already hold it.

    Args:
        journey: The Journey.

    Returns:
        True for an Understand Journey with a Formulation.
    """
    return (
        journey.stage == JourneyStage.UNDERSTAND and journey.formulation_id is not None
    )


def plain_name_from(hypothesis: str) -> str:
    """Write a plain name for a Formulation from its hypothesis, with no model.

    Used when the Formulation call gave none: the hypothesis's subject. The
    reason after the first "because", "since", comma or semicolon is cut,
    with any "They may" opening and the full stop.

    Args:
        hypothesis: The Formulation's hypothesis.

    Returns:
        Its subject in lower case, at most `MOST_WORDS_IN_PLAIN_NAME` words.
    """
    subject = HYPOTHESIS_REASON.split(hypothesis.strip(), maxsplit=1)[0]
    subject = HYPOTHESIS_OPENING.sub("", subject).strip().rstrip(".")
    return " ".join(subject.split()[:MOST_WORDS_IN_PLAIN_NAME]).lower()


def practices_now_journey(
    user_id: UUID, formulation_id: UUID | None, now: datetime
) -> Journey:
    """Make the Act Journey of an Act Tier User who wants practices now.

    It starts at "pick a practice": "choose a change" is skipped, since
    they already said what they want help with.

    Args:
        user_id: The User.
        formulation_id: The Formulation it is about; None for none.
        now: When they chose.

    Returns:
        An active Act Journey with "pick a practice" in progress.
    """
    journey = new_journey(user_id, formulation_id, JourneyStage.ACT, now)
    by_name = {step.step: step for step in journey.steps}
    skipped = skip_step(journey, by_name[JourneyStepName.CHOOSE_A_CHANGE].id, now)
    return start_step(skipped, by_name[JourneyStepName.PICK_A_PRACTICE].id, now)


def next_step(journey: Journey) -> JourneyStep | None:
    """Find a Journey's next step.

    Args:
        journey: The Journey.

    Returns:
        Its first step in order that is pending or in progress; None when
        every step is reached or skipped.
    """
    return next(
        (step for step in journey.steps if step.status in OPEN_STEP_STATUSES), None
    )


def is_started(journey: Journey) -> bool:
    """Say whether the User has started a Journey.

    Args:
        journey: The Journey.

    Returns:
        True once any of its steps is no longer pending.
    """
    return any(step.status != JourneyStepStatus.PENDING for step in journey.steps)


def with_step(
    journey: Journey,
    step_id: UUID,
    now: datetime,
    change: Callable[[JourneyStep], JourneyStep],
) -> Journey:
    """Change one step of a Journey; the Journey ends once no step is left open.

    Args:
        journey: The Journey.
        step_id: The step to change.
        now: When it changes.
        change: Gives the step as it should be.

    Returns:
        The Journey with that step changed and both `updated_at` set.
    """
    steps = tuple(
        replace(change(step), updated_at=now) if step.id == step_id else step
        for step in journey.steps
    )
    changed = replace(journey, steps=steps, updated_at=now)
    if next_step(changed) is None:
        return replace(changed, status=JourneyStatus.ENDED)
    return changed


def clear_follow_up(step: JourneyStep) -> JourneyStep:
    """Clear any hold or retry wait of a step's Follow-up.

    Args:
        step: The step.

    Returns:
        The step neither held nor waiting to retry.
    """
    return replace(step, follow_up_held=False, follow_up_retry_at=None)


def start_step(journey: Journey, step_id: UUID, now: datetime) -> Journey:
    """Mark a step in progress, as a reply or Follow-up takes it.

    An agreed time that has come is used up, with any hold or retry of its
    Follow-up; one still to come is kept, so its Follow-up still goes.

    Args:
        journey: The Journey.
        step_id: The step.
        now: When it starts.

    Returns:
        The Journey with that step in progress.
    """
    return with_step(
        journey,
        step_id,
        now,
        lambda step: clear_follow_up(
            replace(
                step,
                status=JourneyStepStatus.IN_PROGRESS,
                scheduled_at=(
                    step.scheduled_at
                    if step.scheduled_at is not None and step.scheduled_at > now
                    else None
                ),
            )
        ),
    )


def schedule_step(
    journey: Journey, step_id: UUID, at: datetime, now: datetime
) -> Journey:
    """Store the time the User agreed for a step, for its Follow-up.

    Args:
        journey: The Journey.
        step_id: The step.
        at: The time they agreed.
        now: When it was agreed.

    Returns:
        The Journey with that step in progress at that time, any hold or
        retry of an earlier Follow-up cleared.
    """
    return with_step(
        journey,
        step_id,
        now,
        lambda step: clear_follow_up(
            replace(step, status=JourneyStepStatus.IN_PROGRESS, scheduled_at=at)
        ),
    )


def hold_follow_up(journey: Journey, step_id: UUID, now: datetime) -> Journey:
    """Hold a step's Follow-up whose time came during a Check-in Pause.

    Args:
        journey: The Journey.
        step_id: The step.
        now: When it was held.

    Returns:
        The Journey with that step held: no Follow-up is sent for it, and
        the next reply is told to ask for a new time.
    """
    return with_step(
        journey, step_id, now, lambda step: replace(step, follow_up_held=True)
    )


def reach_step(
    journey: Journey,
    step_id: UUID,
    now: datetime,
    outcome: str | None,
    outcome_context: EvidenceContext | None = None,
) -> Journey:
    """Mark a step reached; the User may reach one early, before its turn.

    The next step isn't started: that waits for an opening. Reaching
    "What I see now" finishes the stage: the steps still open are skipped
    and the Journey ends as done.

    Args:
        journey: The Journey.
        step_id: The step reached.
        now: When it was reached.
        outcome: What came of it, in a short line; None for nothing said.
        outcome_context: The exchange around the outcome and a note on what
            it shows; None for none.

    Returns:
        The Journey with that step reached and its brush-offs cleared (they
        count per step), ended if nothing is left open.
    """
    if any(step.id == step_id and step.step in FINAL_STEPS for step in journey.steps):
        journey = skip_open_steps_but(journey, step_id, now)
    reached = with_step(
        journey,
        step_id,
        now,
        lambda step: clear_follow_up(
            replace(
                step,
                status=JourneyStepStatus.REACHED,
                reached_at=now,
                scheduled_at=None,
                outcome=outcome,
                outcome_context=outcome_context,
            )
        ),
    )
    return replace(reached, brush_offs=0)


def skip_open_steps_but(
    journey: Journey, step_id: UUID | None, now: datetime
) -> Journey:
    """Skip every step still open except one.

    Args:
        journey: The Journey.
        step_id: The step to leave as it is; None to skip every open one.
        now: When they are skipped.

    Returns:
        The Journey with its other open steps skipped.
    """
    steps = tuple(
        replace(
            step,
            status=JourneyStepStatus.SKIPPED,
            scheduled_at=None,
            updated_at=now,
        )
        if step.id != step_id and step.status in OPEN_STEP_STATUSES
        else step
        for step in journey.steps
    )
    return replace(journey, steps=steps, updated_at=now)


def end_journey(journey: Journey, now: datetime) -> Journey:
    """End a Journey early: every step still open is skipped.

    Args:
        journey: The Journey.
        now: When it ends.

    Returns:
        The Journey ended, its open steps skipped.
    """
    skipped = skip_open_steps_but(journey, None, now)
    return replace(skipped, status=JourneyStatus.ENDED)


def step_of(journey: Journey, name: JourneyStepName) -> JourneyStep:
    """Find a Journey's step by name.

    Args:
        journey: The Journey.
        name: The step's name; it must be one of the Journey's stage.

    Returns:
        The step.
    """
    return next(step for step in journey.steps if step.step == name)


def next_try_time(
    times: Collection[datetime], review_at: datetime | None, now: datetime
) -> datetime | None:
    """Find the next agreed try time still to come, before the Review.

    Args:
        times: The Follow-up times agreed in the plan.
        review_at: When the Review is due; None for no limit.
        now: The current time.

    Returns:
        The earliest time after now and before the Review; None for none.
    """
    return min(
        (
            time
            for time in times
            if time > now and (review_at is None or time < review_at)
        ),
        default=None,
    )


def plan_follow_ups(
    journey: Journey,
    times: Collection[datetime],
    review_at: datetime,
    now: datetime,
) -> Journey:
    """Reach the Plan step and schedule the Follow-ups it agreed.

    Args:
        journey: The Act Journey, at its Plan step.
        times: The Follow-up times agreed, one per try.
        review_at: When the Review is due.
        now: When the plan was agreed.

    Returns:
        The Journey with Plan reached, Try and follow up scheduled at the
        first time to come before the Review (left for an opening with
        none), and the Review scheduled at its time.
    """
    planned = reach_step(journey, step_of(journey, JourneyStepName.PLAN).id, now, None)
    review = step_of(planned, JourneyStepName.REVIEW)
    planned = with_step(
        planned, review.id, now, lambda step: replace(step, scheduled_at=review_at)
    )
    first = next_try_time(times, review_at, now)
    if first is None:
        return planned
    trying = step_of(planned, JourneyStepName.TRY_AND_FOLLOW_UP)
    return schedule_step(planned, trying.id, first, now)


def keep_next_try(
    journey: Journey,
    times: Collection[datetime],
    review_at: datetime | None,
    now: datetime,
) -> Journey:
    """Move Try and follow up on when a try time passed with no try said.

    Args:
        journey: The Act Journey.
        times: The Follow-up times agreed in the plan.
        review_at: When the Review is due; None for no limit.
        now: The current time.

    Returns:
        The Journey with an open Try and follow up step that has no time to
        come scheduled at the next agreed time; with agreed times but none
        left before the Review, the step reached, so the Review comes at its
        time; else as it was (no times agreed: it waits for an opening).
    """
    trying = step_of(journey, JourneyStepName.TRY_AND_FOLLOW_UP)
    upcoming = trying.scheduled_at is not None and trying.scheduled_at > now
    if trying.status not in OPEN_STEP_STATUSES or upcoming or not times:
        return journey
    later = next_try_time(times, review_at, now)
    if later is None:
        return reach_step(journey, trying.id, now, None)
    return schedule_step(journey, trying.id, later, now)


def finish_change(journey: Journey, now: datetime) -> Journey:
    """End an Act Journey whose practice became part of the User's life.

    Args:
        journey: The Act Journey.
        now: When the Review found it.

    Returns:
        The Journey with the Review reached, any step left open skipped,
        and so ended.
    """
    review = step_of(journey, JourneyStepName.REVIEW)
    return reach_step(
        skip_open_steps_but(journey, review.id, now), review.id, now, None
    )


def record_try(
    journey: Journey,
    times: Collection[datetime],
    review_at: datetime | None,
    now: datetime,
    how_it_went: str | None = None,
    how_it_went_context: EvidenceContext | None = None,
) -> Journey:
    """Move Try and follow up on after the User said how a try went.

    Args:
        journey: The Act Journey.
        times: The Follow-up times agreed in the plan.
        review_at: When the Review is due; None for no limit.
        now: When they said it.
        how_it_went: What they said, in their words; None for nothing.
        how_it_went_context: The exchange around what they said and a note
            on what it shows; None for none.

    Returns:
        The Journey with the step scheduled at the next agreed time before
        the Review; with none left, the step reached, so the Review comes
        next and waits for its time.
    """
    trying = step_of(journey, JourneyStepName.TRY_AND_FOLLOW_UP)
    later = next_try_time(times, review_at, now)
    if later is not None:
        return schedule_step(journey, trying.id, later, now)
    return reach_step(journey, trying.id, now, how_it_went, how_it_went_context)


def reopen_from(journey: Journey, name: JourneyStepName, now: datetime) -> Journey:
    """Go back to a step: it and every later step are pending again.

    Args:
        journey: The Journey.
        name: The step to go back to, e.g. Plan after "needs adjusting".
        now: When it goes back.

    Returns:
        The Journey active with that step and the ones after it pending,
        their times, outcomes and reached times cleared.
    """
    names = STEPS_BY_STAGE[journey.stage]
    reopened = frozenset(names[names.index(name) :])
    steps = tuple(
        clear_follow_up(
            replace(
                step,
                status=JourneyStepStatus.PENDING,
                scheduled_at=None,
                reached_at=None,
                outcome=None,
                outcome_context=None,
                updated_at=now,
            )
        )
        if step.step in reopened
        else step
        for step in journey.steps
    )
    return replace(
        journey,
        steps=steps,
        status=JourneyStatus.ACTIVE,
        brush_offs=0,
        updated_at=now,
    )


def skip_links_when_alone(
    journey: Journey, has_other_recognised: bool, now: datetime
) -> Journey:
    """Skip Links when it is next and there is no other Pattern to link to.

    Args:
        journey: The Journey.
        has_other_recognised: Whether the User recognised another
            Formulation.
        now: The current time.

    Returns:
        The Journey with Links skipped when it is the next step and the User
        has no other recognised Formulation; else as it was.
    """
    step = next_step(journey)
    if has_other_recognised or step is None or step.step != JourneyStepName.LINKS:
        return journey
    return skip_step(journey, step.id, now)


def skip_step(journey: Journey, step_id: UUID, now: datetime) -> Journey:
    """Skip a step, e.g. Origins when the User avoids it.

    Args:
        journey: The Journey.
        step_id: The step.
        now: When it is skipped.

    Returns:
        The Journey with that step skipped, ended if nothing is left open.
    """
    return with_step(
        journey,
        step_id,
        now,
        lambda step: clear_follow_up(
            replace(step, status=JourneyStepStatus.SKIPPED, scheduled_at=None)
        ),
    )


def accept_invitation(journey: Journey, now: datetime, at: datetime | None) -> Journey:
    """Start, or carry on, a Journey the User said yes to.

    Args:
        journey: The Journey invited, or asked about once more after a
            pause.
        now: When they said yes.
        at: The time they want to start; None for now.

    Returns:
        The Journey active with no pause, its next step in progress, at that
        time if they gave one.
    """
    active = replace(
        journey,
        status=JourneyStatus.ACTIVE,
        pause_until=None,
        paused_at=None,
        updated_at=now,
    )
    step = next_step(active)
    if step is None:
        return active
    if at is not None:
        return schedule_step(active, step.id, at, now)
    return start_step(active, step.id, now)


def apply_brush_off(journey: Journey, now: datetime) -> Journey:
    """Count a brush-off; two pause the Journey until the User raises it.

    Args:
        journey: The Journey.
        now: When it was brushed off.

    Returns:
        The Journey with one more brush-off, paused with no end time at two.
    """
    brush_offs = journey.brush_offs + 1
    if brush_offs < FEWEST_BRUSH_OFFS_TO_PAUSE:
        return replace(journey, brush_offs=brush_offs, updated_at=now)
    return replace(
        journey,
        brush_offs=brush_offs,
        status=JourneyStatus.PAUSED,
        pause_until=None,
        paused_at=now,
        updated_at=now,
    )


def is_paused_by_no(journey: Journey) -> bool:
    """Say whether a Journey is paused after a first "no".

    Args:
        journey: The Journey.

    Returns:
        True when it is paused with a time the pause ends.
    """
    return journey.status == JourneyStatus.PAUSED and journey.pause_until is not None


def is_held_by_brush_offs(journey: Journey) -> bool:
    """Say whether brush-offs pause a Journey until the User raises it.

    Args:
        journey: The Journey.

    Returns:
        True when it is paused with no time the pause ends.
    """
    return journey.status == JourneyStatus.PAUSED and journey.pause_until is None


def apply_user_raised(journey: Journey, now: datetime) -> Journey:
    """Record that the User raised a Journey's topic themselves.

    Their brush-offs are forgiven and a pause by brush-offs ends; a pause
    after a "no" stays.

    Args:
        journey: The Journey.
        now: When they raised it.

    Returns:
        The Journey with no brush-offs, active again if brush-offs paused it.
    """
    if is_paused_by_no(journey):
        return journey
    return replace(
        journey,
        brush_offs=0,
        status=JourneyStatus.ACTIVE,
        paused_at=None,
        updated_at=now,
    )


def apply_no(journey: Journey, now: datetime, pause_for: timedelta) -> Journey | None:
    """Record that the User doesn't want to go on.

    Args:
        journey: The Journey.
        now: When they said it.
        pause_for: The Admin-set pause after a first "no".

    Returns:
        After a first "no", the Journey paused until the pause ends; after a
        second, None: the Journey and its steps are to be deleted.
    """
    if journey.no_count >= 1:
        return None
    return replace(
        journey,
        status=JourneyStatus.PAUSED,
        no_count=1,
        brush_offs=0,
        pause_until=now + pause_for,
        paused_at=now,
        updated_at=now,
    )


def is_due_to_ask_again(journey: Journey, now: datetime) -> bool:
    """Say whether Zeph should ask once more about a Journey paused by a "no".

    Args:
        journey: The Journey.
        now: The current time.

    Returns:
        True when the pause after a first "no" has ended.
    """
    return (
        is_paused_by_no(journey)
        and journey.pause_until is not None
        and journey.pause_until <= now
    )


def is_direct_ask_journey(journey: Journey) -> bool:
    """Say whether a Journey is the Understand Journey of a Direct ask.

    It is made when an Act Tier User chose to look at why another time:
    it has their words as an Observation and no Formulation yet.

    Args:
        journey: The Journey.

    Returns:
        True for an Understand Journey with an Observation and no
        Formulation.
    """
    return (
        journey.stage == JourneyStage.UNDERSTAND
        and journey.formulation_id is None
        and journey.observation_id is not None
    )


def is_paused_by_tier(journey: Journey, tier: Tier) -> bool:
    """Say whether a Journey's stage is above the User's Tier.

    Worked out when read, so an upgrade carries it on where it was.

    Args:
        journey: The Journey.
        tier: The User's Tier.

    Returns:
        True when the Tier doesn't include the Journey's stage.
    """
    return not tier.includes(STAGE_TIERS[journey.stage])


def is_out_of_reach(journey: Journey, tier: Tier) -> bool:
    """Say whether Zeph may never bring a Journey up now, by pick or nudge.

    Args:
        journey: The Journey.
        tier: The User's Tier.

    Returns:
        True for a Journey ended, paused after a "no", above the Tier or
        with no step left, and for the Understand Journey of a Direct ask
        when the User isn't on the Act Tier.
    """
    return (
        journey.status == JourneyStatus.ENDED
        or is_paused_by_no(journey)
        or is_paused_by_tier(journey, tier)
        or next_step(journey) is None
        or (is_direct_ask_journey(journey) and not tier.includes(Tier.ACT))
    )


def counts_toward_active(journey: Journey) -> bool:
    """Say whether a Journey counts toward the active-at-once limit.

    Args:
        journey: The Journey.

    Returns:
        True when it is started and active, and not a Formulation's
        Understand Journey.
    """
    return (
        journey.status == JourneyStatus.ACTIVE
        and is_started(journey)
        and not is_formulation_understand_journey(journey)
    )


def may_start_another(journeys: Collection[Journey], active_at_once: int) -> bool:
    """Say whether a User has room for one more active Journey.

    Args:
        journeys: The User's Journeys.
        active_at_once: The Admin-set limit.

    Returns:
        True while fewer than the limit are started and active.
    """
    return sum(counts_toward_active(journey) for journey in journeys) < active_at_once


def zeph_asks_this_week(
    asks: Sequence[JourneyAsk],
    invitations_raised: Sequence[datetime],
    now: datetime,
    journey_by_step: Mapping[UUID, UUID] | None = None,
    nudges: Sequence[JourneyNudge] = (),
) -> int:
    """Count the Journey asks Zeph raised on its own in the last 7 days.

    Steps the User raised and agreed Follow-ups don't count. Steps of one
    Journey asked in one Conversation count once, e.g. a Stage Planner
    working through several Reflect steps in one chat. A Journey nudge
    counts once, unless the User said "not now"; once they pick a Journey
    it counts with that Journey's asks in its Conversation.

    Args:
        asks: The User's recent Journey asks.
        invitations_raised: When each recent stage invitation was asked.
        now: The current time.
        journey_by_step: Each step's Journey, by step ID; a step not in it
            counts as a Journey of its own.
        nudges: The User's recent Journey nudges.

    Returns:
        How many count toward the weekly cap.
    """
    week_ago = now - WEEK
    journeys = journey_by_step or {}
    asked = {
        (
            ask.conversation_id,
            journeys.get(ask.journey_step_id, ask.journey_step_id),
        )
        for ask in asks
        if ask.raised_by == JourneyAskRaiser.ZEPH and ask.asked_at > week_ago
    }
    nudged = {
        (nudge.conversation_id, nudge.picked_journey_id or nudge.id)
        for nudge in nudges
        if nudge.state != NudgeState.NOT_NOW and nudge.offered_at > week_ago
    }
    steps = len(asked | nudged)
    invitations = sum(raised_at > week_ago for raised_at in invitations_raised)
    return steps + invitations


def weekly_cap_reached(asks_this_week: int, asks_per_week: int) -> bool:
    """Say whether Zeph has used up its Journey asks for the week.

    Args:
        asks_this_week: The asks Zeph raised itself in the last 7 days.
        asks_per_week: The Admin-set cap.

    Returns:
        True at or over the cap.
    """
    return asks_this_week >= asks_per_week


def offered_step_of(
    journey: Journey,
    tier: Tier,
    now: datetime,
    cap_reached: bool,
    check_ins_paused: bool,
) -> OfferedStep | None:
    """Say whether the Casual Planner may take a Journey's next step, and how.

    Args:
        journey: The Journey.
        tier: The User's Tier.
        now: The current time.
        cap_reached: Whether Zeph used up its weekly asks.
        check_ins_paused: Whether the User paused Check-ins.

    Returns:
        The step on the terms `step_terms_of` gives; None for a Reflect or
        Act Journey, which its Stage Planner plans, for the Understand
        Journey of a Direct ask, which the Act Stage Planner takes up, and
        wherever `step_terms_of` gives none.
    """
    if journey.stage in STAGE_PLANNED or is_direct_ask_journey(journey):
        return None
    return step_terms_of(journey, tier, now, cap_reached, check_ins_paused)


def step_terms_of(
    journey: Journey,
    tier: Tier,
    now: datetime,
    cap_reached: bool,
    check_ins_paused: bool,
) -> OfferedStep | None:
    """Say whether a reply may take a Journey's next step, and on what terms.

    Args:
        journey: The Journey.
        tier: The User's Tier.
        now: The current time.
        cap_reached: Whether Zeph used up its weekly asks.
        check_ins_paused: Whether the User paused Check-ins: then a time
            come is held, and the reply asks for a new one instead.

    Returns:
        The step and its terms; None for a Journey ended, paused after a
        "no", above the Tier, a Formulation's Understand Journey, not
        started (unless brush-offs pause it), or with a next step not wired
        to prompts yet. A step whose agreed time is still to come is taken
        only if they raise it, e.g. to move the time.
    """
    if journey.status == JourneyStatus.ENDED or is_paused_by_no(journey):
        return None
    if is_paused_by_tier(journey, tier) or is_formulation_understand_journey(journey):
        return None
    held = is_held_by_brush_offs(journey)
    if not is_started(journey) and not held:
        return None
    step = next_step(journey)
    if step is None or step.step not in OFFERED_STEPS:
        return None
    if step.scheduled_at is not None and step.scheduled_at > now:
        return OfferedStep(
            journey=journey,
            step=step,
            only_if_they_raise=True,
            follow_up_due=False,
            upcoming_at=step.scheduled_at,
        )
    follow_up_due = step.scheduled_at is not None
    return OfferedStep(
        journey=journey,
        step=step,
        only_if_they_raise=held or (cap_reached and not follow_up_due),
        follow_up_due=follow_up_due,
        ask_new_time=follow_up_due and (step.follow_up_held or check_ins_paused),
    )


def steps_to_offer(
    journeys: Sequence[Journey],
    tier: Tier,
    now: datetime,
    struggling: bool,
    cap_reached: bool,
    check_ins_paused: bool,
) -> list[OfferedStep]:
    """List the Journey steps a reply may take.

    Args:
        journeys: The User's Journeys.
        tier: The User's Tier.
        now: The current time.
        struggling: Whether the User is struggling: then none is offered.
        cap_reached: Whether Zeph used up its weekly asks.
        check_ins_paused: Whether the User paused Check-ins.

    Returns:
        One offered step per Journey that has one, in the Journeys' order.
    """
    if struggling:
        return []
    return [
        offered
        for journey in journeys
        if (
            offered := offered_step_of(
                journey, tier, now, cap_reached, check_ins_paused
            )
        )
        is not None
    ]


def order_steps(
    offered: Sequence[OfferedStep], closeness: Mapping[UUID, float]
) -> list[OfferedStep]:
    """Order the offered steps for a reply.

    Args:
        offered: The offered steps.
        closeness: How close each step is in meaning to the latest message,
            by step ID; a step with none counts as not close.

    Returns:
        Those whose agreed time has come first, then the closest in meaning
        to the latest message, then the one waiting longest.
    """
    return sorted(
        offered,
        key=lambda item: (
            not item.follow_up_due,
            -closeness.get(item.step.id, 0.0),
            item.step.updated_at,
        ),
    )


def raiser_for(offered: OfferedStep, raised_by_user: bool) -> JourneyAskRaiser:
    """Say who raised a step a reply took, for the weekly cap.

    Args:
        offered: The step taken.
        raised_by_user: Whether the User's own latest message raised it.

    Returns:
        The User if they raised it, else a Follow-up if its agreed time had
        come, else Zeph.
    """
    if raised_by_user:
        return JourneyAskRaiser.USER
    if offered.follow_up_due:
        return JourneyAskRaiser.FOLLOW_UP
    return JourneyAskRaiser.ZEPH


def wait_to_retry_follow_up(
    journey: Journey, step_id: UUID, retry_at: datetime, now: datetime
) -> Journey:
    """Keep a step's agreed time after the chat channel refused its Follow-up.

    Args:
        journey: The Journey as it was before the Follow-up.
        step_id: The step.
        retry_at: When to try the Follow-up again.
        now: When it was refused.

    Returns:
        The Journey with that step waiting until `retry_at`.
    """
    return with_step(
        journey, step_id, now, lambda step: replace(step, follow_up_retry_at=retry_at)
    )


def is_woven_follow_up(offered: OfferedStep, raised_by_user: bool) -> bool:
    """Say whether a step a reply took was its Follow-up, woven into the reply.

    Args:
        offered: The step taken.
        raised_by_user: Whether the User's own latest message raised it.

    Returns:
        True when Zeph brought it up because its agreed time had come; not
        when the User raised it, nor when it only asks for a new time.
    """
    return (
        raiser_for(offered, raised_by_user) == JourneyAskRaiser.FOLLOW_UP
        and not offered.ask_new_time
    )


def follow_up_step_of(
    journey: Journey, tier: Tier, now: datetime
) -> JourneyStep | None:
    """Find the step of a Journey due a Follow-up now, if any.

    Args:
        journey: The Journey.
        tier: The User's Tier.
        now: The current time.

    Returns:
        Its next step when the Journey is active, its stage is in the Tier,
        it isn't a Formulation's Understand Journey, the step is wired to
        prompts, its agreed time has come, it isn't
        held for a Check-in Pause and any retry wait has passed; else None.
    """
    if (
        journey.status != JourneyStatus.ACTIVE
        or is_paused_by_tier(journey, tier)
        or is_formulation_understand_journey(journey)
    ):
        return None
    step = next_step(journey)
    if (
        step is None
        or step.step not in OFFERED_STEPS
        or step.scheduled_at is None
        or step.scheduled_at > now
        or step.follow_up_held
    ):
        return None
    if step.follow_up_retry_at is not None and step.follow_up_retry_at > now:
        return None
    return step
