"""Journeys: stage invitations at Conversation end, and steering in each reply.

When a Formulation becomes Supported and relevant for a User whose Tier
includes Reflect, code makes its Reflect Journey (every step pending) and a
"start Reflect" invitation Curiosity targeting the first step. Before each
Casual reply, code lists the active Act Journeys' next steps in order for
the Casual Planner, which takes one at an opening or none; the step taken is
kept for the weekly cap and moves to in progress. Reflect steps are planned
by the Reflect Stage Planner instead. The rules are in `journey_rules`.
"""

import logging
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.act_steps import ActStepReader
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    is_held_back,
)
from companion.core.journey_follow_up_rules import new_follow_up
from companion.core.journey_rules import (
    STEP_NAMES,
    WEEK,
    JourneyLimits,
    OfferedStep,
    apply_user_raised,
    formulation_of,
    is_due_to_ask_again,
    is_paused_by_tier,
    is_woven_follow_up,
    limits_from,
    may_start_another,
    new_journey,
    next_step,
    order_steps,
    plain_name_from,
    raiser_for,
    skip_links_when_alone,
    start_step,
    steps_to_offer,
    weekly_cap_reached,
    zeph_asks_this_week,
)
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    CasualPlanForm,
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyAsk,
    JourneyStage,
    JourneyStepName,
    JourneyStepStatus,
    LearningAim,
    LearningAimPurpose,
    LearningAimSource,
    LearningAimStatus,
    TakenJourneyStep,
    Tier,
    UserSnapshot,
)
from companion.core.platform_settings import (
    INVITATION_LINES_FOLLOW_UP_TIME,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.reflect_steps import has_other_recognised
from companion.core.timing import local_now

logger = logging.getLogger(__name__)

INVITATION_WHY = "They recognised this possible reason about themselves."
ACT_INVITATION_WHY = "They put into words what they now see about this."
INVITATION_GOAL = (
    "Whether they want to look at what it means for their life: now, or at a "
    "day and time they pick."
)
ASK_AGAIN_GOAL = (
    "Whether they want to go on looking at what it means for their life, now "
    "or at a day and time they pick; asked once, gently, after they said no "
    "before."
)
ACT_INVITATION_GOAL = (
    "Whether they want to pick one change to try about it: now, or at a day "
    "and time they pick."
)
ACT_ASK_AGAIN_GOAL = (
    "Whether they want to go on with the change they were trying, now or at a "
    "day and time they pick; asked once, gently, after they said no before."
)
INVITATION_QUESTIONS: Mapping[tuple[JourneyStage, bool], str] = {
    (JourneyStage.REFLECT, False): (
        "Invite them to look at what this possible reason means for their "
        "life: where it shows up for them. Ask whether now or another day"
    ),
    (JourneyStage.REFLECT, True): (
        "Ask once more, gently, whether they'd like to go on looking at what "
        "this possible reason means for their life, now or another day; "
        "they said no before, so make it easy to say no again"
    ),
    (JourneyStage.ACT, False): (
        "Invite them to turn what they now see into one change they'd like to "
        "try, with a practice that fits. Ask whether now or another day"
    ),
    (JourneyStage.ACT, True): (
        "Ask once more, gently, whether they'd like to go on with a change "
        "about this, now or another day; they said no before, so make it easy "
        "to say no again"
    ),
}
INVITATION_GOALS: Mapping[tuple[JourneyStage, bool], str] = {
    (JourneyStage.REFLECT, False): INVITATION_GOAL,
    (JourneyStage.REFLECT, True): ASK_AGAIN_GOAL,
    (JourneyStage.ACT, False): ACT_INVITATION_GOAL,
    (JourneyStage.ACT, True): ACT_ASK_AGAIN_GOAL,
}
JOURNEY_STEPS_HEADER = (
    "Journey next steps: where Zeph is heading with each Journey, most to "
    "weigh first. Take one only at an opening: a pause, a topic winding down, "
    "a casual hello, or something they just said that leads there; never "
    "mid-story, upset, busy or leaving. Take at most one, or none. Ask "
    "toward its goal in your own words, one easy question, never a lecture. "
    "If their own latest message brings one up, even only to put it off, pick "
    "a day and time or move one, take it with raised_by_user true, so the "
    "time they pick is kept:"
)
ONLY_IF_THEY_RAISE = "Take it only if their own latest message raises this topic."
FOLLOW_UP_DUE = (
    "The time they agreed for this has come: they chose it, so take it in this "
    "reply, woven in naturally, unless they are upset, busy or leaving; if it "
    "doesn't fit, it goes on its own once this chat goes quiet."
)
ASK_NEW_TIME = (
    "The time they agreed for this came while their Check-ins were paused, so "
    "nothing was sent. Take it in this reply if it fits: say you held off, and "
    "ask, gently, what day and time would suit them now."
)


@dataclass(frozen=True)
class JourneySteps:
    """The Journey steps a reply may take, numbered as the Casual Planner reads them.

    Attributes:
        offered: The steps, by number, most to weigh first.
        descriptions: What the Casual Planner is shown for each, by number.
        details: What each step reads (its knowledge, a lens and the User's
            memory), by number; the reply is given it with the step taken.
        stage_by_step: The stage of each of the User's Journey steps, by
            step ID, so a stage invitation's lines can be picked.
    """

    offered: Mapping[int, OfferedStep] = field(default_factory=dict)
    descriptions: Mapping[int, str] = field(default_factory=dict)
    details: Mapping[int, str] = field(default_factory=dict)
    stage_by_step: Mapping[UUID, JourneyStage] = field(default_factory=dict)

    def stage_of(self, step_id: UUID | None) -> JourneyStage:
        """Say which stage a Journey step belongs to.

        Args:
            step_id: The Journey Step's ID; None for none.

        Returns:
            Its stage; Reflect when it isn't known.
        """
        if step_id is None:
            return JourneyStage.REFLECT
        return self.stage_by_step.get(step_id, JourneyStage.REFLECT)

    def number_of(self, step_id: UUID) -> int | None:
        """Find the number an offered step is listed by.

        Args:
            step_id: The Journey Step's ID.

        Returns:
            Its number; None if it wasn't offered.
        """
        return next(
            (
                number
                for number, item in self.offered.items()
                if item.step.id == step_id
            ),
            None,
        )

    def find(self, step_id: UUID) -> OfferedStep | None:
        """Find an offered step by its ID.

        Args:
            step_id: The Journey Step's ID.

        Returns:
            The offered step; None if it wasn't offered.
        """
        return next(
            (item for item in self.offered.values() if item.step.id == step_id),
            None,
        )


NO_JOURNEY_STEPS = JourneySteps()


def invitation_curiosity(
    journey: Journey, formulation: Formulation, now: datetime, ask_again: bool
) -> Curiosity | None:
    """Write the Curiosity that invites the User to start, or go on with, a stage.

    Args:
        journey: The Journey, with its steps.
        formulation: Its Formulation.
        now: When it is written.
        ask_again: Whether it asks once more after a first "no".

    Returns:
        A waiting Journey invitation for the Journey's stage, due at once
        with no last day, with purpose Journey and the Journey's next step
        its target; None when no step is left.
    """
    step = next_step(journey)
    if step is None:
        return None
    key = (journey.stage, ask_again)
    return Curiosity(
        id=uuid4(),
        user_id=journey.user_id,
        question=f"{INVITATION_QUESTIONS[key]}: {formulation.hypothesis}",
        why=ACT_INVITATION_WHY if journey.stage == JourneyStage.ACT else INVITATION_WHY,
        not_before=None,
        sensitivity=CuriositySensitivity.MEDIUM,
        state=CuriosityState.WAITING,
        created_at=now,
        aim=CuriosityAim.JOURNEY_INVITATION,
        goal=INVITATION_GOALS[key],
        formulation_id=formulation.id,
        knowledge_version_id=formulation.knowledge_version_id,
        purpose=CuriosityPurpose.JOURNEY,
        journey_step_id=step.id,
    )


@dataclass(frozen=True)
class PlannedInvitation:
    """A stage invitation to save, with the Journey it is for.

    Attributes:
        journey: The Journey, new or paused after a "no".
        curiosity: The invitation Curiosity.
        is_new_journey: Whether the Journey is new.
    """

    journey: Journey
    curiosity: Curiosity
    is_new_journey: bool


def plan_invitation(
    user_id: UUID,
    tier: Tier,
    journeys: Sequence[Journey],
    formulations: Sequence[Formulation],
    held_back_ids: frozenset[UUID],
    open_invitations: Sequence[Curiosity],
    limits: JourneyLimits,
    now: datetime,
    declined: Collection[tuple[UUID, JourneyStage]] = frozenset(),
) -> PlannedInvitation | None:
    """Plan the one stage invitation to write, if any.

    Only one waits at a time. First, a Journey whose pause after a first
    "no" has ended is asked about once more. Else, while the User has room
    for another active Journey: for an Act Tier User, the first Reflect
    Journey ended with its Reflection kept whose Formulation has no Act
    Journey and wasn't declined for Act gets one, with a "start Act"
    invitation; then the first Supported and relevant Formulation with no
    Reflect Journey, not held back by brush-offs and not declined for good,
    gets one, with a "start Reflect" invitation.

    Args:
        user_id: The User.
        tier: Their Tier; none is written unless it includes Reflect, and
            no "start Act" unless it includes Act.
        journeys: Their Journeys.
        formulations: Their Formulations, the first written first.
        held_back_ids: Their Formulations brush-offs hold back, by ID.
        open_invitations: Their invitation Curiosities still waiting or
            raised.
        limits: The Admin-set Journey limits.
        now: The current time.
        declined: The Formulations and stages the User declined for good
            (a second "no"); never offered again.

    Returns:
        The invitation and its Journey; None when none is due.
    """
    if not tier.includes(Tier.REFLECT) or open_invitations:
        return None
    by_id = {formulation.id: formulation for formulation in formulations}
    for journey in journeys:
        formulation = formulation_of(journey, by_id)
        if (
            formulation is not None
            and is_due_to_ask_again(journey, now)
            and not is_paused_by_tier(journey, tier)
        ):
            curiosity = invitation_curiosity(journey, formulation, now, ask_again=True)
            if curiosity is not None:
                return PlannedInvitation(journey, curiosity, is_new_journey=False)
    if not may_start_another(journeys, limits.active_at_once):
        return None
    if tier.includes(Tier.ACT):
        planned = plan_act_invitation(user_id, journeys, by_id, now, declined)
        if planned is not None:
            return planned
    with_journey = {
        journey.formulation_id
        for journey in journeys
        if journey.stage == JourneyStage.REFLECT
    }
    for formulation in formulations:
        if (
            formulation.status == FormulationStatus.SUPPORTED_AND_RELEVANT
            and formulation.id not in with_journey
            and formulation.id not in held_back_ids
            and (formulation.id, JourneyStage.REFLECT) not in declined
        ):
            journey = new_journey(user_id, formulation.id, JourneyStage.REFLECT, now)
            curiosity = invitation_curiosity(journey, formulation, now, ask_again=False)
            if curiosity is not None:
                return PlannedInvitation(journey, curiosity, is_new_journey=True)
    return None


def has_reflection(journey: Journey) -> bool:
    """Say whether a Reflect Journey ended with its Reflection kept.

    Args:
        journey: The Journey.

    Returns:
        True for a Reflect Journey whose "What I see now" step was reached.
    """
    return journey.stage == JourneyStage.REFLECT and any(
        step.step == JourneyStepName.WHAT_I_SEE_NOW
        and step.status == JourneyStepStatus.REACHED
        for step in journey.steps
    )


def plan_act_invitation(
    user_id: UUID,
    journeys: Sequence[Journey],
    formulations: Mapping[UUID, Formulation],
    now: datetime,
    declined: Collection[tuple[UUID, JourneyStage]],
) -> PlannedInvitation | None:
    """Plan a "start Act" invitation after a Reflection, if one is due.

    Args:
        user_id: The User, whose Tier includes Act.
        journeys: Their Journeys.
        formulations: Their Formulations, by ID.
        now: The current time.
        declined: The Formulations and stages they declined for good.

    Returns:
        A new Act Journey and its invitation for the first Formulation
        whose Reflect Journey ended with a Reflection and that has no Act
        Journey and wasn't declined for Act; None when there is none.
    """
    with_act = {
        journey.formulation_id
        for journey in journeys
        if journey.stage == JourneyStage.ACT
    }
    for journey in journeys:
        formulation = formulation_of(journey, formulations)
        if (
            formulation is None
            or not has_reflection(journey)
            or formulation.id in with_act
            or (formulation.id, JourneyStage.ACT) in declined
        ):
            continue
        act = new_journey(user_id, formulation.id, JourneyStage.ACT, now)
        curiosity = invitation_curiosity(act, formulation, now, ask_again=False)
        if curiosity is not None:
            return PlannedInvitation(act, curiosity, is_new_journey=True)
    return None


class JourneyInviter:
    """Writes the stage invitation due for a User, at Conversation end.

    It runs after the Curiosity step, once the Formulations' statuses are
    up to date.
    """

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the inviter.

        Args:
            repositories: Where Journeys, Formulations and Curiosities are
                stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def invite(self, snapshot: UserSnapshot) -> None:
        """Write the one stage invitation due for a User, if any.

        Args:
            snapshot: The User whose Conversation ended.
        """
        if not snapshot.tier.includes(Tier.REFLECT):
            return
        repositories = self._repositories
        user_id = snapshot.user.id
        store = repositories.formulations
        counts_by_id = count_evidence_by_formulation(store.list_assessed(user_id))
        formulations = store.list_for_user(user_id)
        planned = plan_invitation(
            user_id,
            snapshot.tier,
            repositories.journeys.list_for_user(user_id),
            formulations,
            frozenset(
                formulation.id
                for formulation in formulations
                if formulation.id in counts_by_id
                and is_held_back(formulation, counts_by_id[formulation.id])
            ),
            [
                curiosity
                for curiosity in repositories.curiosities.list_journey_invitations(
                    user_id
                )
                if curiosity.state != CuriosityState.CLOSED
            ],
            limits_from(snapshot.settings),
            self._clock.now(),
            repositories.journeys.list_declined(user_id),
        )
        if planned is None:
            return
        if planned.is_new_journey:
            repositories.journeys.save(planned.journey)
        repositories.curiosities.save_changes(
            CuriosityChanges(added=[planned.curiosity], updated=[], reactions={})
        )


def closeness(first: Sequence[float], second: Sequence[float]) -> float:
    """Say how close two embeddings are in meaning.

    Args:
        first: One embedding.
        second: The other.

    Returns:
        Their cosine similarity; 0 when either is all zeros.
    """
    dot = sum(a * b for a, b in zip(first, second, strict=True))
    norms = math.sqrt(sum(a * a for a in first)) * math.sqrt(sum(b * b for b in second))
    return dot / norms if norms else 0.0


def upcoming_note(upcoming_at: datetime, time_zone: str | None) -> str:
    """Write the note on a step whose agreed time is still to come.

    Args:
        upcoming_at: The time they agreed.
        time_zone: The User's IANA time zone.

    Returns:
        When they agreed to come back to it, and that it may be taken if
        they raise it, e.g. to move the time.
    """
    return (
        "They agreed to come back to this on "
        f"{format_local_time(local_now(time_zone, upcoming_at))}; Zeph will "
        "follow up then. Take it now only if they bring it up, e.g. to move "
        "that time or to start now."
    )


def step_notes(offered: OfferedStep, time_zone: str | None) -> list[str]:
    """Write the notes on when a reply may take a step.

    Args:
        offered: The step and its terms.
        time_zone: The User's IANA time zone, for an agreed time.

    Returns:
        Whether its agreed time has come (or came during a pause), is still
        to come, or it may be taken only if they raise it; empty for none.
    """
    if offered.upcoming_at is not None:
        return [upcoming_note(offered.upcoming_at, time_zone)]
    return [
        note
        for note, applies in (
            (ASK_NEW_TIME, offered.ask_new_time),
            (FOLLOW_UP_DUE, offered.follow_up_due and not offered.ask_new_time),
            (ONLY_IF_THEY_RAISE, offered.only_if_they_raise),
        )
        if applies
    ]


def describe_offered_step(
    number: int,
    offered: OfferedStep,
    formulation: Formulation | None,
    details: str,
    time_zone: str | None,
) -> str:
    """Write one Journey step as the Casual Planner reads it.

    Args:
        number: The number the Casual Plan takes it by.
        offered: The step.
        formulation: The Journey's Formulation; None for none.
        details: What the step reads (its knowledge and the User's
            memory), from `act_steps`; "" for nothing.
        time_zone: The User's IANA time zone, for an agreed time.

    Returns:
        E.g. "[1] Reflect, step Meaning, on the possible reason: ... Goal:
        ...", with whether its agreed time has come (or came during a
        pause), is still to come, or it may be taken only if they raise it,
        then the details.
    """
    about = f", on the possible reason: {formulation.hypothesis}" if formulation else ""
    line = (
        f"[{number}] {offered.journey.stage.value.capitalize()}, step "
        f"{STEP_NAMES[offered.step.step]}{about}. Goal: {offered.step.goal}"
        + "".join(f" {note}" for note in step_notes(offered, time_zone))
    )
    return f"{line}\n{details}" if details else line


def describe_journey_steps(
    steps: JourneySteps,
    settings_lines: Mapping[str, Sequence[str]],
    invited: Collection[JourneyStage],
) -> str:
    """Write the Journey section of the Casual Plan's input.

    Args:
        steps: The Journey steps offered.
        settings_lines: The invitation lines, by moment: "follow_up_time".
        invited: The stages of the stage invitations due or being followed
            up in this reply; none for none.

    Returns:
        The section with a blank line before it: the steps, then the
        example lines for picking a time (a stage invitation is worded from
        its Curiosity alone); "" when there is neither a step nor an
        invitation.
    """
    if not steps.offered and not invited:
        return ""
    parts: list[str] = []
    if steps.offered:
        parts.append(
            f"{JOURNEY_STEPS_HEADER}\n" + "\n\n".join(steps.descriptions.values())
        )
    parts.append(
        "If they say not now to a Journey, ask when would suit them, a day "
        "and time, in the spirit of:\n"
        + "\n".join(f"- {line}" for line in settings_lines["follow_up_time"])
    )
    return "\n\n" + "\n\n".join(parts)


def invitation_lines(snapshot: UserSnapshot) -> dict[str, list[str]]:
    """Read the invitation lines the Casual Planner is shown.

    Args:
        snapshot: The User being answered.

    Returns:
        The example lines, by moment.
    """
    return {
        "follow_up_time": snapshot.settings.get(INVITATION_LINES_FOLLOW_UP_TIME),
    }


def journey_aim(form_aim: LearningAim | None, offered: OfferedStep) -> LearningAim:
    """Make the Learning Aim of a Journey step the Casual Plan took.

    Args:
        form_aim: The aim the model wrote; kept when it is already a Journey
            aim, so what it learned so far stays.
        offered: The step taken.

    Returns:
        A Journey aim pointing at the step, the step's goal its aim unless
        the model gave a Journey aim of its own.
    """
    if form_aim is not None and form_aim.purpose == LearningAimPurpose.JOURNEY:
        base = form_aim
    else:
        base = LearningAim(
            aim=offered.step.goal,
            source=LearningAimSource.CONVERSATION,
            status=LearningAimStatus.LEARNING,
        )
    return replace(
        base,
        purpose=LearningAimPurpose.JOURNEY,
        life_area=None,
        formulation_id=None,
        curiosity_id=None,
        curiosity_question="",
        thread_id=None,
        thread_title="",
        journey_step_id=offered.step.id,
    )


def apply_taken_step(form: CasualPlanForm, steps: JourneySteps) -> CasualPlanForm:
    """Hold the form's Journey step to the steps shown, and make it the Learning Aim.

    Args:
        form: The form, as read.
        steps: The steps the Casual Planner was shown.

    Returns:
        The form with no Journey step when it took one it wasn't shown, or
        one it may take only if the User raises it when they didn't; else
        with the step's Learning Aim.
    """
    taken = form.journey_step
    if taken is None:
        return form
    offered = steps.find(taken.journey_step_id)
    if offered is None or (offered.only_if_they_raise and not taken.raised_by_user):
        return replace(form, journey_step=None)
    return replace(form, learning_aim=journey_aim(form.learning_aim, offered))


def format_journey_step_for_reply(
    taken: TakenJourneyStep | None, steps: JourneySteps
) -> str:
    """Write the Journey step the reply takes, for the reply's instructions.

    Args:
        taken: The step the Casual Plan took; None for none.
        steps: The steps it was shown.

    Returns:
        What to ask toward and how, as part of the plan, with what the step
        reads; "" for none.
    """
    if taken is None:
        return ""
    number = steps.number_of(taken.journey_step_id)
    if number is None:
        return ""
    offered = steps.offered[number]
    instruction = (
        "Move a Journey forward in this reply, gently, at this opening: ask "
        "toward this goal with one easy question tied to what they just said, "
        "the way a curious friend would, never a lecture or a label. If they are "
        "putting it off or picking a day and time, just agree the time warmly and "
        f"ask nothing more about it now. It is part of the plan: {offered.step.goal}"
    )
    details = steps.details.get(number, "")
    return f"{instruction}\n{details}" if details else instruction


def read_taken_step(value: object, steps: JourneySteps) -> TakenJourneyStep | None:
    """Read the form's `journey_step` field.

    Args:
        value: The field's value, e.g. {"number": 1, "raised_by_user":
            false}.
        steps: The steps the Casual Planner was shown, by number.

    Returns:
        The step taken; None for none, or a number not shown.
    """
    if not isinstance(value, dict):
        return None
    number = value.get("number")
    if isinstance(number, bool) or not isinstance(number, int):
        return None
    offered = steps.offered.get(number)
    if offered is None:
        return None
    return TakenJourneyStep(
        journey_step_id=offered.step.id,
        raised_by_user=value.get("raised_by_user") is True,
    )


def formulations_by_id(
    repositories: Repositories, user_id: UUID
) -> dict[UUID, Formulation]:
    """Read a User's Formulations, by ID.

    Args:
        repositories: Where Formulations are stored.
        user_id: The User.

    Returns:
        Their Formulations, by ID.
    """
    return {
        formulation.id: formulation
        for formulation in repositories.formulations.list_for_user(user_id)
    }


def journey_cap_reached(
    repositories: Repositories, snapshot: UserSnapshot, now: datetime
) -> bool:
    """Say whether Zeph has used up its Journey asks for the week.

    Args:
        repositories: Where Journey asks, invitations and nudges are stored.
        snapshot: The User.
        now: The current time.

    Returns:
        True at or over the Admin-set weekly cap.
    """
    store = repositories.journeys
    since = now - WEEK
    return weekly_cap_reached(
        zeph_asks_this_week(
            store.list_asks_since(snapshot.user.id, since),
            repositories.curiosities.list_invitations_raised_since(
                snapshot.user.id, since
            ),
            now,
            {
                step.id: journey.id
                for journey in store.list_for_user(snapshot.user.id)
                for step in journey.steps
            },
            repositories.journey_nudges.list_since(snapshot.user.id, since),
        ),
        limits_from(snapshot.settings).asks_per_week,
    )


def may_invite_now(
    repositories: Repositories, snapshot: UserSnapshot, now: datetime
) -> bool:
    """Say whether a reply may ask a stage invitation now.

    Args:
        repositories: Where Journey asks and invitations are stored.
        snapshot: The User being answered.
        now: The current time.

    Returns:
        False when their Tier doesn't include Reflect or Zeph has used up
        its Journey asks for the week.
    """
    return snapshot.tier.includes(Tier.REFLECT) and not journey_cap_reached(
        repositories, snapshot, now
    )


class JourneySteering:
    """Lists the Journey steps each reply may take, and keeps the one it took."""

    def __init__(
        self, repositories: Repositories, embedder: Embedder, clock: Clock
    ) -> None:
        """Set up the steering.

        Args:
            repositories: Where Journeys, Formulations, knowledge and the
                Life Map are stored.
            embedder: Embeds the latest message and each step, to order the
                steps by closeness in meaning.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._embedder = embedder
        self._clock = clock
        self._act_steps = ActStepReader(repositories, embedder)

    def next_steps(
        self, snapshot: UserSnapshot, struggling: bool, means: str
    ) -> JourneySteps:
        """List the Journey steps the Casual Planner may take now, in order.

        Args:
            snapshot: The User being answered.
            struggling: Whether the Understanding found them struggling:
                then none is offered.
            means: What the Understanding says their latest message means.

        Returns:
            The steps, numbered from 1, most to weigh first, each with what
            the Casual Planner is shown, and each of the User's steps' stage;
            no steps when there are none or they are struggling.
        """
        user_id = snapshot.user.id
        journeys = self._repositories.journeys.list_for_user(user_id)
        if not journeys:
            return NO_JOURNEY_STEPS
        stage_by_step = {
            step.id: journey.stage for journey in journeys for step in journey.steps
        }
        if struggling:
            return JourneySteps(stage_by_step=stage_by_step)
        now = self._clock.now()
        formulations = formulations_by_id(self._repositories, user_id)
        journeys = self._skip_links_when_alone(journeys, formulations, now)
        offered = steps_to_offer(
            journeys,
            snapshot.tier,
            now,
            struggling,
            journey_cap_reached(self._repositories, snapshot, now),
            snapshot.user.check_ins.is_paused_at(now),
        )
        if not offered:
            return JourneySteps(stage_by_step=stage_by_step)
        ordered = order_steps(offered, self._closeness(offered, formulations, means))
        numbered = dict(enumerate(ordered, start=1))
        details = {
            number: (
                self._act_steps.describe(
                    snapshot, item.journey, item.step.step, formulations
                )
                if item.journey.stage == JourneyStage.ACT
                else ""
            )
            for number, item in numbered.items()
        }
        return JourneySteps(
            offered=numbered,
            descriptions={
                number: describe_offered_step(
                    number,
                    item,
                    formulation_of(item.journey, formulations),
                    details[number],
                    snapshot.user.time_zone,
                )
                for number, item in numbered.items()
            },
            details=details,
            stage_by_step=stage_by_step,
        )

    def record_taken(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        taken: TakenJourneyStep | None,
        steps: JourneySteps,
    ) -> None:
        """Keep the step a reply took: the ask, the step in progress, a pause lifted.

        A step Zeph brought up because its agreed time had come is also kept
        as a Follow-up woven into the reply, so it isn't sent on its own and
        Check-ins don't ask it again. Both are saved only if the step's time
        is still the one read: if the scheduled job sent it meanwhile, that
        Follow-up stands and nothing more is saved.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            taken: The step the Casual Plan took; None for none.
            steps: The steps it was shown.
        """
        if taken is None:
            return
        offered = steps.find(taken.journey_step_id)
        if offered is None:
            return
        now = self._clock.now()
        self._repositories.journeys.record_ask(
            snapshot.user.id,
            JourneyAsk(
                journey_step_id=offered.step.id,
                conversation_id=conversation_id,
                asked_at=now,
                raised_by=raiser_for(offered, taken.raised_by_user),
            ),
        )
        journey = start_step(offered.journey, offered.step.id, now)
        if taken.raised_by_user:
            journey = apply_user_raised(journey, now)
        store = self._repositories.journeys
        if not is_woven_follow_up(offered, taken.raised_by_user):
            store.save(journey)
            return
        follow_up = new_follow_up(
            offered.journey,
            offered.step,
            formulation_of(
                offered.journey,
                formulations_by_id(self._repositories, snapshot.user.id),
            ),
            now,
            conversation_id=conversation_id,
        )
        if offered.step.scheduled_at is not None:
            store.add_follow_up(follow_up, journey, offered.step.scheduled_at)

    def _closeness(
        self,
        offered: Sequence[OfferedStep],
        formulations: Mapping[UUID, Formulation],
        means: str,
    ) -> dict[UUID, float]:
        """Work out how close each step is in meaning to the latest message.

        With one step, or nothing the message means, nothing is embedded. A
        failed embedding orders by the other rules alone.

        Args:
            offered: The steps.
            formulations: The User's Formulations, by ID.
            means: What the latest message means.

        Returns:
            Each step's closeness, by step ID; empty when not worked out.
        """
        if len(offered) < 2 or not means.strip():
            return {}
        texts = []
        for item in offered:
            formulation = formulation_of(item.journey, formulations)
            about = formulation.hypothesis if formulation else ""
            texts.append(f"{about} {item.step.goal}".strip())
        try:
            message = self._embedder.embed_query(means)
            passages = self._embedder.embed_passages(texts)
        except Exception:
            logger.exception("Could not embed the Journey steps; ordering without")
            return {}
        return {
            item.step.id: closeness(message, passage)
            for item, passage in zip(offered, passages, strict=True)
        }

    def _skip_links_when_alone(
        self,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        now: datetime,
    ) -> list[Journey]:
        """Skip the Links step of Journeys with no other Pattern to link to.

        Args:
            journeys: The User's Journeys.
            formulations: Their Formulations, by ID.
            now: The current time.

        Returns:
            The Journeys, with Links skipped and saved where it was next and
            the User recognised no other Formulation.
        """
        updated: list[Journey] = []
        for journey in journeys:
            changed = skip_links_when_alone(
                journey,
                has_other_recognised(journey, list(formulations.values())),
                now,
            )
            if changed != journey:
                self._repositories.journeys.save(changed)
            updated.append(changed)
        return updated


def journey_names(
    journeys: Sequence[Journey], formulations: Mapping[UUID, Formulation]
) -> dict[UUID, str]:
    """Name each Journey that has a Formulation, in the User's terms.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.

    Returns:
        Each named Journey's plain name, by Journey ID.
    """
    names = {}
    for journey in journeys:
        formulation = (
            formulations.get(journey.formulation_id) if journey.formulation_id else None
        )
        if formulation is not None:
            names[journey.id] = formulation.plain_name or plain_name_from(
                formulation.hypothesis
            )
    return names


def invited_journey_ids(
    repositories: Repositories, user_id: UUID, journeys: Sequence[Journey]
) -> set[UUID]:
    """Find the Journeys whose stage invitation is waiting or asked.

    Args:
        repositories: Where Curiosities are stored.
        user_id: The User.
        journeys: Their Journeys.

    Returns:
        Those Journeys' IDs.
    """
    journey_by_step = {
        step.id: journey.id for journey in journeys for step in journey.steps
    }
    return {
        journey_by_step[curiosity.journey_step_id]
        for curiosity in repositories.curiosities.list_journey_invitations(user_id)
        if curiosity.state != CuriosityState.CLOSED
        and curiosity.journey_step_id in journey_by_step
    }
