"""Journeys: stage invitations at Conversation end, and the steps replies take.

When a Formulation becomes Supported and relevant for a User whose Tier
includes Reflect, code makes its Reflect Journey (every step pending) and a
"start Reflect" invitation Curiosity targeting the first step. Each Journey
step is planned by its Stage Planner; the step a reply takes is kept for the
weekly cap and moves to in progress. The Casual Planner sees Journeys only
at a high level, through the Journey nudge. The rules are in
`journey_rules`.
"""

import logging
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.direction_rules import next_due_count
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    is_held_back,
)
from companion.core.journey_follow_up_rules import new_follow_up
from companion.core.journey_rules import (
    WEEK,
    JourneyLimits,
    OfferedStep,
    apply_user_raised,
    ask_for,
    formulation_of,
    is_due_to_invite_again,
    is_paused_by_tier,
    is_woven_follow_up,
    limits_from,
    may_start_another,
    new_journey,
    next_step,
    plain_name_from,
    raiser_for,
    start_step,
    weekly_cap_reached,
    zeph_asks_this_week,
)
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyStage,
    JourneyStepName,
    JourneyStepStatus,
    Tier,
    UserSnapshot,
)
from companion.core.platform_settings import (
    INVITATION_LINES_FOLLOW_UP_TIME,
)
from companion.core.ports import Clock, Repositories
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

    Only one waits at a time, and only while the User has room for another
    active Journey. First, a Reflect or Act Journey not started whose rest
    after a first "no" or two brush-offs is over is invited again; after a
    "no" the invitation asks once more. Else: for an Act Tier User, the
    first Reflect Journey ended with its Reflection kept whose Formulation has no Act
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
    if not may_start_another(journeys, limits.active_at_once):
        return None
    by_id = {formulation.id: formulation for formulation in formulations}
    for journey in journeys:
        formulation = formulation_of(journey, by_id)
        if (
            formulation is not None
            and is_due_to_invite_again(journey)
            and not is_paused_by_tier(journey, tier)
        ):
            curiosity = invitation_curiosity(
                journey, formulation, now, ask_again=journey.no_count > 0
            )
            if curiosity is not None:
                return PlannedInvitation(journey, curiosity, is_new_journey=False)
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


def describe_invitation_time_lines(snapshot: UserSnapshot, invited: bool) -> str:
    """Write the lines for picking a time, for a reply with a stage invitation.

    Args:
        snapshot: The User being answered, for the Admin-set example lines.
        invited: Whether a stage invitation is due or being followed up in
            this reply.

    Returns:
        With a blank line before it, how to ask when would suit them if they
        say not now, with the example lines; "" when there is no invitation.
    """
    if not invited:
        return ""
    lines = snapshot.settings.get(INVITATION_LINES_FOLLOW_UP_TIME)
    return (
        "\n\nIf they say not now to a Journey, ask when would suit them, a day "
        "and time, in the spirit of:\n" + "\n".join(f"- {line}" for line in lines)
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


def count_due_conversations(
    repositories: Repositories, user_id: UUID, conversation_id: UUID
) -> None:
    """Keep each Journey's due count once a Conversation has ended.

    A Journey due in the Conversation and not worked on counts one more; one
    worked on or resting goes back to 0 (`next_due_count`). Only changed
    counts are saved.

    Args:
        repositories: Where Journeys and Direction records are stored.
        user_id: The User whose Conversation it was.
        conversation_id: The ended Conversation.
    """
    records = repositories.directions.list_for_conversation(conversation_id)
    changed = {
        journey.id: count
        for journey in repositories.journeys.list_for_user(user_id)
        if (count := next_due_count(journey, records)) != journey.due_conversations
    }
    repositories.journeys.set_due_conversations(changed)


def journey_cap_reached(
    repositories: Repositories, snapshot: UserSnapshot, now: datetime
) -> bool:
    """Say whether Zeph has used up its Journey asks for the week.

    Args:
        repositories: Where Journey asks and invitations are stored.
        snapshot: The User.
        now: The current time.

    Returns:
        True at or over the Admin-set weekly cap.
    """
    since = now - WEEK
    return weekly_cap_reached(
        zeph_asks_this_week(
            repositories.journeys.list_asks_since(snapshot.user.id, since),
            repositories.curiosities.list_invitations_raised_since(
                snapshot.user.id, since
            ),
            now,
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
    """Keeps the Journey step a Stage Planner's reply took."""

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the steering.

        Args:
            repositories: Where Journeys, their asks, Follow-ups and Formulations
                are stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def record_taken(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        offered: OfferedStep,
        raised_by_user: bool,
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
            offered: The step taken, on the terms it was taken.
            raised_by_user: Whether the User's own latest message raised it.
        """
        now = self._clock.now()
        self._repositories.journeys.record_ask(
            snapshot.user.id,
            ask_for(
                offered.journey,
                offered.step,
                conversation_id,
                now,
                raiser_for(offered, raised_by_user),
            ),
        )
        journey = start_step(offered.journey, offered.step.id, now)
        if raised_by_user:
            journey = apply_user_raised(journey, now)
        store = self._repositories.journeys
        if not is_woven_follow_up(offered, raised_by_user):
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
