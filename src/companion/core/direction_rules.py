"""Conversation Director rules: plain code, no model calls (ADR-0044).

These functions decide which Journeys the Director may pick from, when code
picks the Direction without asking it, how its answer is read and checked,
what happens when it fails, how long a Direction has been held, how a Drift
is counted and when it pulls the User back or asks whether to go on
(PRD "Drift"), the Direction a sent Journey Follow-up sets, the one Due
Journey Zeph should start or carry on at the next Opening, when it is
overdue, when a commitment follow-up goes before it, the Held Journey:
the Journey kept open while code goes Casual because they are upset, and
when a reply to Zeph's Journey talk stays on its Journey.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from companion.core.journey_rules import (
    awaits_invitation,
    is_direct_ask_journey,
    is_out_of_reach,
    is_started,
    may_start_another,
    next_step,
)
from companion.core.leads import LEAD_FIRST_REASON
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityState,
    DirectAskRecord,
    Direction,
    DirectionRecord,
    Journey,
    JourneyFollowUp,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    LeaveReason,
    NotNowReason,
    Tier,
)
from companion.core.promised_topics import PROMISED_TOPIC_FIRST_REASON

OVERWHELMED_REASON = "They are overwhelmed: Casual, to listen."
SAFEGUARD_REASON = "The Safeguard was set off in this Conversation: Casual."
NO_JOURNEY_REASON = "No Journey could be picked: Casual."
FAILED_KEEP_REASON = "The Director's call failed: the current Direction is kept."
SUMMARY_REASON = "They just recognised a possible reason: Understand, to sum it up."
FAILED_CASUAL_REASON = "The Director's call failed: Casual."
FOLLOW_UP_REASON = (
    "Zeph sent a Follow-up on this step at the time they agreed: start here."
)
CHECK_IN_REASON = (
    "Zeph sent a Check-in to start or carry on this Due Journey: start here."
)
ASK_TO_GO_ON_REASON = (
    "They drifted off the Journey {count} times, past the limit of {limit}: "
    "ask whether they want to go on now or come back another time."
)
KEPT_DRIFTING_REASON = (
    "They drifted again instead of answering whether to go on: Casual."
)
PULL_BACK_REASON = "Drift {count} of {limit}: pull them back. {reason}"
PULL_BACK_NOTE = (
    "They drifted off this step. Pull them back, firm but warm: say one line "
    "on what they just said, then bring them back to the step's work."
)
CHOICE_REASON = "They chose on their Direct ask: {direction}."
AWAITS_INVITATION_NOTE = (
    "not started yet: its first reply opens with the stage invitation"
)
DUE_NOTE = "Due Journey: Zeph should start or carry this on at the next Opening"
COMMITMENT_FIRST_REASON = (
    "A commitment follow-up to ask by today goes first: Casual, so it is "
    "asked; the Journey waits for the next Opening."
)
OVERDUE_AFTER = 2
OVERDUE_NOTE = (
    f"Overdue: it was due for {OVERDUE_AFTER} Conversations and not taken, so "
    "take it at the first calm message (a topic winding down is enough)"
)
NATURAL_STOP_NOTE = (
    "A Journey reached a natural stop in this Conversation (a step reached, "
    "or they were asked whether to go on): no Journey is due for the rest of "
    "it, so the chat stays Casual unless their latest message carries on that "
    "Journey's work themselves or answers what Zeph just asked on it."
)
HELD_NOTE = (
    "Held Journey: {item} was under way when Zeph went Casual for a while "
    "(they got upset, or something more pressing came up). It is still "
    "open. Go back to it at a calm message, where it left off, when it is "
    "the Due Journey; while they are still upset, stay Casual. Going back "
    "to it is not a Drift."
)
NO_FORMULATION_NAMES: Mapping[JourneyStage, str] = {
    JourneyStage.UNDERSTAND: "What they asked help with",
    JourneyStage.REFLECT: "A pattern of theirs",
    JourneyStage.ACT: "A change they want to make",
}
DIRECT_ASK_JOURNEY_DIRECTIONS = frozenset({Direction.UNDERSTAND, Direction.ACT})
JOURNEY_ANSWER = "journey"
TAKEN_BACK_DRIFT_REASON = "Not a Drift: the Journey check kept their words from it."
KEPT_ON_JOURNEY_REASON = (
    "Their message carries on the Journey's talk and no reason to leave it "
    "was named: the Journey is kept."
)
STAGE_DIRECTIONS: Mapping[JourneyStage, Direction] = {
    JourneyStage.UNDERSTAND: Direction.UNDERSTAND,
    JourneyStage.REFLECT: Direction.REFLECT,
    JourneyStage.ACT: Direction.ACT,
}


@dataclass(frozen=True)
class ListingFacts:
    """What code knows about a User's Journeys, beyond the Journeys themselves.

    Attributes:
        names: Each Journey's short plain name, by Journey ID.
    """

    names: Mapping[UUID, str]


@dataclass(frozen=True)
class ListedJourney:
    """A Journey the Director may pick, as it is shown, with no step details.

    Attributes:
        number: The number the Director picks it by.
        journey_id: The Journey's ID.
        name: Its short plain name.
        stage: Its stage.
        step: Its next step.
        status: Active or paused (by brush-offs).
        awaits_invitation: Whether it is a Reflect or Act Journey not
            started yet, waiting for its stage invitation, which its Stage
            Planner asks.
        follow_up_due: Whether its step's agreed time has come, so a
            Follow-up is due.
        direct_ask: Whether it is the Understand Journey of a Direct ask
            they chose to look at another time, which the Act Stage Planner
            takes up.
        due: Whether it is the Due Journey: Zeph should start or carry it
            on at the next Opening.
        overdue: Whether, as the Due Journey, it is overdue: Zeph takes it
            at the first calm message.
    """

    number: int
    journey_id: UUID
    name: str
    stage: JourneyStage
    step: JourneyStepName
    status: JourneyStatus
    awaits_invitation: bool
    follow_up_due: bool = False
    direct_ask: bool = False
    due: bool = False
    overdue: bool = False


@dataclass(frozen=True)
class DueFacts:
    """What code knows when it picks the Due Journey.

    Attributes:
        supporting: How many supporting Observations each Journey's
            Formulation has, by Journey ID; a Journey not in it has none.
        active_at_once: The Admin-set limit on started, active Journeys.
        natural_stop: Whether a Journey worked on in this Conversation reached a
            natural stop, so no Journey is due for the rest of it.
        commitment_first: Whether a commitment follow-up to ask by today
            goes first, so no Journey is due until it is raised.
        held_journey_id: The Held Journey: one under way when code went
            Casual because they were upset; None for none.
        faded_journey_ids: The Journeys whose Pattern has Faded; one not
            started yet is never started.
        promised_journey_ids: The Journeys of a waiting Promised Topic
            whose time has come; one not started yet starts first.
        lead_born_journey_ids: The Journeys whose Pattern code made from a
            Lead; one not started yet starts before those with more
            supporting Observations.
    """

    supporting: Mapping[UUID, int]
    active_at_once: int
    natural_stop: bool = False
    commitment_first: bool = False
    held_journey_id: UUID | None = None
    faded_journey_ids: frozenset[UUID] = frozenset()
    promised_journey_ids: frozenset[UUID] = frozenset()
    lead_born_journey_ids: frozenset[UUID] = frozenset()


@dataclass(frozen=True)
class DirectionChoice:
    """The Direction picked for a reply, and why.

    Attributes:
        direction: What the reply is for.
        journey_id: The Journey a stage Direction works on; None for Casual
            or a Direct ask with no Journey.
        reason: One line on why.
        drift: Whether the Director said the latest message drifted from the
            current Journey's stage.
        direct_ask: Whether it answers an Act Tier User's Direct ask.
        leave_reason: For Casual, the reason the Director named for leaving
            the Journey under way; None for none.
    """

    direction: Direction
    journey_id: UUID | None
    reason: str
    drift: bool = False
    direct_ask: bool = False
    leave_reason: LeaveReason | None = None


@dataclass(frozen=True)
class DriftDecision:
    """The Direction once code has counted a Drift.

    Attributes:
        choice: The Direction for the reply: the Director's, the current
            Journey held to pull them back or to ask whether to go on, or
            Casual when they drift again instead of answering.
        drift_count: The Conversation's drift count for the choice's
            Journey; past the limit, the reply asks whether to go on.
        counted: Whether a Drift was counted.
    """

    choice: DirectionChoice
    drift_count: int
    counted: bool


class DriftAction(StrEnum):
    """What a Stage Planner does about a Drift in the reply it plans."""

    NONE = "none"
    PULL_BACK = "pull_back"
    ASK_TO_GO_ON = "ask_to_go_on"


def journey_name(stage: JourneyStage, plain_name: str | None) -> str:
    """Name a Journey for the Director.

    Args:
        stage: The Journey's stage.
        plain_name: Its Formulation's plain name; None when it has no
            Formulation.

    Returns:
        The plain name, or a stand-in for the stage when there is none.
    """
    return plain_name or NO_FORMULATION_NAMES[stage]


def may_list(
    journey: Journey,
    tier: Tier,
    now: datetime,
    cap_reached: bool,
    current_journey_id: UUID | None,
) -> bool:
    """Say whether the Director may pick a Journey now.

    Args:
        journey: The Journey.
        tier: The User's Tier.
        now: The current time.
        cap_reached: Whether Zeph used up its Journey asks for the week.
        current_journey_id: The Journey the current Direction works on;
            None for Casual.

    Returns:
        False for a Journey ended, resting after a "no", above the Tier or
        with no step left; for the Understand Journey of a Direct ask when
        the User isn't on the Act Tier; and, with the weekly cap reached,
        for one not started yet that is neither the current Direction's
        nor has an agreed time come. The cap counts only starts, so a
        started Journey can always be carried on.
    """
    step = next_step(journey)
    if step is None or is_out_of_reach(journey, tier):
        return False
    if not cap_reached or is_started(journey) or journey.id == current_journey_id:
        return True
    return step.scheduled_at is not None and step.scheduled_at <= now


def journeys_to_list(
    journeys: Sequence[Journey],
    facts: ListingFacts,
    tier: Tier,
    now: datetime,
    cap_reached: bool,
    current_journey_id: UUID | None,
) -> list[ListedJourney]:
    """List the Journeys the Director may pick, numbered from 1.

    Args:
        journeys: The User's Journeys.
        facts: Their names.
        tier: The User's Tier.
        now: The current time.
        cap_reached: Whether Zeph used up its Journey asks for the week.
        current_journey_id: The Journey the current Direction works on;
            None for Casual.

    Returns:
        One entry per Journey code allows, in the Journeys' order.
    """
    allowed = [
        (journey, step)
        for journey in journeys
        if (step := next_step(journey)) is not None
        and may_list(journey, tier, now, cap_reached, current_journey_id)
    ]
    return [
        ListedJourney(
            number=number,
            journey_id=journey.id,
            name=journey_name(journey.stage, facts.names.get(journey.id)),
            stage=journey.stage,
            step=step.step,
            status=journey.status,
            awaits_invitation=awaits_invitation(journey),
            follow_up_due=step.scheduled_at is not None and step.scheduled_at <= now,
            direct_ask=is_direct_ask_journey(journey),
        )
        for number, (journey, step) in enumerate(allowed, start=1)
    ]


def due_journey(
    journeys: Sequence[Journey],
    listed: Sequence[ListedJourney],
    facts: DueFacts,
    now: datetime,
) -> UUID | None:
    """Pick the one Due Journey: the Journey Zeph should start or carry on.

    Only a Journey the Director may pick can be due, so it is never above
    the Tier, ended or paused after a "no". The order is: a started, active
    Journey whose next step is waiting (carrying on), oldest first; then a
    Reflect or Act Journey not started, waiting for its invitation, oldest
    first; then a Formulation's Understand Journey not started, picked by
    `understand_journey_to_start` (whose Pattern hasn't Faded). An agreed
    Follow-up time wins over everything, so none is due while one has come,
    and a commitment follow-up to ask by today goes first. Next comes the
    Held Journey, while it may be picked, is active and doesn't wait for an
    agreed time still to come, even after a natural stop: it was left
    mid-step only because they were upset.

    Args:
        journeys: The User's Journeys.
        listed: The Journeys the Director may pick.
        facts: Supporting Observations per Journey, the active limit and
            whether a Journey reached a natural stop in this Conversation.
        now: The current time.

    Returns:
        The Due Journey's ID; None when a Journey reached a natural stop
        in this Conversation (unless one is held), a commitment follow-up
        goes first, or none fits. A paused Journey
        (resting) is never due, nor one whose step waits for an agreed time
        still to come, nor one not started while the active limit is full.
    """
    if facts.commitment_first or any(item.follow_up_due for item in listed):
        return None
    shown = {item.journey_id for item in listed}
    held = next(
        (
            journey
            for journey in journeys
            if journey.id == facts.held_journey_id
            and journey.id in shown
            and journey.status == JourneyStatus.ACTIVE
            and not waits_for_agreed_time(journey, now)
        ),
        None,
    )
    if held is not None:
        return held.id
    if facts.natural_stop:
        return None
    room = may_start_another(journeys, facts.active_at_once)
    candidates = [
        journey
        for journey in journeys
        if journey.id in shown
        and journey.status == JourneyStatus.ACTIVE
        and not waits_for_agreed_time(journey, now)
        and (room or is_started(journey))
    ]
    carrying_on = [journey for journey in candidates if is_started(journey)]
    awaiting_invitation = [
        journey for journey in candidates if awaits_invitation(journey)
    ]
    for group in (carrying_on, awaiting_invitation):
        if group:
            return min(group, key=lambda journey: journey.created_at).id
    return understand_journey_to_start(candidates, facts)


def understand_journey_to_start(
    candidates: Sequence[Journey], facts: DueFacts
) -> UUID | None:
    """Pick the Formulation's Understand Journey to start next.

    This is the sliding window: started Journeys are limited by
    `journeys_active_at_once`, and when a slot is free this one starts.

    Args:
        candidates: The Journeys that may be due now.
        facts: Supporting Observations per Journey and the Faded ones.

    Returns:
        The not-started Understand Journey of a Formulation whose Pattern
        hasn't Faded: a Promised Topic's first, then one whose Pattern was
        made from a Lead, then the one with the most supporting
        Observations, oldest first on a tie; None when there is none.
    """
    waiting = [
        journey
        for journey in candidates
        if not is_started(journey)
        and journey.stage == JourneyStage.UNDERSTAND
        and journey.formulation_id is not None
        and journey.id not in facts.faded_journey_ids
    ]
    if not waiting:
        return None
    return min(
        waiting,
        key=lambda journey: (
            journey.id not in facts.promised_journey_ids,
            journey.id not in facts.lead_born_journey_ids,
            -facts.supporting.get(journey.id, 0),
            journey.created_at,
        ),
    ).id


def waits_for_agreed_time(journey: Journey, now: datetime) -> bool:
    """Say whether a Journey's next step waits for a time the User agreed.

    Args:
        journey: The Journey.
        now: The current time.

    Returns:
        True when its next step has an agreed time still to come.
    """
    step = next_step(journey)
    return (
        step is not None and step.scheduled_at is not None and step.scheduled_at > now
    )


def mark_due(
    listed: Sequence[ListedJourney], due_id: UUID | None, overdue: bool = False
) -> list[ListedJourney]:
    """Mark the Due Journey in the list the Director is shown.

    Args:
        listed: The Journeys the Director may pick.
        due_id: The Due Journey's ID; None for none.
        overdue: Whether the Due Journey is overdue.

    Returns:
        The same list, with the Due Journey marked due, and overdue when it
        is.
    """
    return [
        replace(item, due=True, overdue=overdue) if item.journey_id == due_id else item
        for item in listed
    ]


def marked_due_id(listed: Sequence[ListedJourney]) -> UUID | None:
    """Find the Journey marked due in the list the Director is shown.

    Args:
        listed: The Journeys the Director may pick.

    Returns:
        The marked Due Journey's ID; None when none is marked.
    """
    return next((item.journey_id for item in listed if item.due), None)


def due_is_overdue(journeys: Sequence[Journey], due_id: UUID | None) -> bool:
    """Say whether the Due Journey is overdue.

    Args:
        journeys: The User's Journeys.
        due_id: The Due Journey's ID; None for none.

    Returns:
        True when there is a Due Journey and it is overdue.
    """
    return any(journey.id == due_id and is_overdue(journey) for journey in journeys)


def worked_on(journey_id: UUID, records: Sequence[DirectionRecord]) -> bool:
    """Say whether a Conversation's replies worked on a Journey.

    Args:
        journey_id: The Journey's ID.
        records: The Conversation's Direction records.

    Returns:
        True when a reply's Direction was that Journey's stage.
    """
    return any(
        record.journey_id == journey_id and record.direction != Direction.CASUAL
        for record in records
    )


def next_due_count(journey: Journey, records: Sequence[DirectionRecord]) -> int:
    """Count the Conversations a Journey was due in, once one has ended.

    Args:
        journey: The Journey, with its count so far.
        records: The ended Conversation's Direction records.

    Returns:
        0 when the Conversation worked on it or it rests (paused); one
        more when it was the Due Journey of a reply and not worked on; the
        same count otherwise.
    """
    if journey.status == JourneyStatus.PAUSED or worked_on(journey.id, records):
        return 0
    if any(record.due_journey_id == journey.id for record in records):
        return journey.due_conversations + 1
    return journey.due_conversations


def is_overdue(journey: Journey) -> bool:
    """Say whether a Journey is overdue: Zeph takes it at the first calm message.

    Args:
        journey: The Journey.

    Returns:
        True once it was due for `OVERDUE_AFTER` Conversations without
        being started or carried on.
    """
    return journey.due_conversations >= OVERDUE_AFTER


def hold_for_commitment(
    choice: DirectionChoice,
    current: DirectionRecord | None,
    commitment_first: bool,
) -> DirectionChoice:
    """Keep the reply Casual while a commitment follow-up goes first.

    Args:
        choice: The Direction the Director picked.
        current: The Conversation's latest Direction record; None for none.
        commitment_first: Whether a commitment follow-up to ask by today
            goes first.

    Returns:
        Casual when it goes first and the choice would start or move to a
        Journey other than the ongoing one, so the Casual reply asks it;
        the choice otherwise. A Direct ask, and holding or going back to
        the Journey under way (the Held Journey too), are never changed.
    """
    if (
        not commitment_first
        or choice.direct_ask
        or choice.journey_id is None
        or ongoing_journey_id(current) == choice.journey_id
    ):
        return choice
    return DirectionChoice(Direction.CASUAL, None, COMMITMENT_FIRST_REASON)


def hold_for_promised_topic(
    choice: DirectionChoice,
    current: DirectionRecord | None,
    promised_first: bool,
) -> DirectionChoice:
    """Keep the reply Casual while a Promised Topic comes first.

    Args:
        choice: The Direction the Director picked.
        current: The Conversation's latest Direction record; None for none.
        promised_first: Whether a Promised Topic waits to be raised in
            this reply.

    Returns:
        Casual when one waits and the choice would start or move to a
        Journey other than the ongoing one, so the Casual reply raises it;
        the choice otherwise. A Direct ask, and holding or going back to
        the Journey under way, are never changed: its Stage Planner may
        hold it back for the topic at an Opening.
    """
    if (
        not promised_first
        or choice.direct_ask
        or choice.journey_id is None
        or ongoing_journey_id(current) == choice.journey_id
    ):
        return choice
    return DirectionChoice(Direction.CASUAL, None, PROMISED_TOPIC_FIRST_REASON)


def hold_for_lead(
    choice: DirectionChoice,
    current: DirectionRecord | None,
    lead_first: bool,
    listed: Sequence[ListedJourney],
) -> DirectionChoice:
    """Keep the reply Casual while a Lead comes before the Due Journey.

    Args:
        choice: The Direction the Director picked.
        current: The Conversation's latest Direction record; None for none.
        lead_first: Whether a Lead waits to be asked in this chat.
        listed: The Journeys the Director may pick, the Due Journey marked.

    Returns:
        Casual when one waits and the choice would start or move to a
        Journey other than the ongoing one, so the Casual reply asks about
        the Lead; the choice otherwise. A Direct ask, holding or going back
        to the Journey under way, the Due Journey still marked (an Overdue
        one) and a Journey whose agreed time has come are never changed:
        they come before a Lead.
    """
    goes_before_a_lead = {
        item.journey_id for item in listed if item.due or item.follow_up_due
    }
    if (
        not lead_first
        or choice.direct_ask
        or choice.journey_id is None
        or ongoing_journey_id(current) == choice.journey_id
        or choice.journey_id in goes_before_a_lead
    ):
        return choice
    return DirectionChoice(Direction.CASUAL, None, LEAD_FIRST_REASON)


def commitment_goes_first(waiting: Sequence[Curiosity], today: date) -> bool:
    """Say whether a commitment follow-up goes before the Due Journey.

    A commitment follow-up ("did you call your mum?") whose "ask by" day is
    today and that is still waiting (not raised) goes first; the Due Journey
    waits until the next Opening after it is raised. Every other Curiosity
    loses to the Due Journey.

    Args:
        waiting: The Curiosities the Casual reply may ask now; only a
            waiting one counts.
        today: Today, in the User's time zone.

    Returns:
        True when one such commitment follow-up may be asked now.
    """
    return any(
        curiosity.aim == CuriosityAim.COMMITMENT
        and curiosity.state == CuriosityState.WAITING
        and curiosity.not_after == today
        and (curiosity.not_before is None or curiosity.not_before <= today)
        for curiosity in waiting
    )


def reached_natural_stop(
    journeys: Sequence[Journey],
    earlier: Sequence[DirectionRecord],
    limit: int,
) -> bool:
    """Say whether a Journey worked on in this Conversation reached a stop.

    One Journey per Conversation: once a Journey the Conversation worked on
    had a step reached in the User's words since it was first picked in it,
    or they went Casual after the reply asked whether to go on (Drift past
    the limit), no Journey is due for the rest of it. A step code reaches
    with no words of theirs (Explore when the Formulation is ready to
    share) is no stop.

    Args:
        journeys: The User's Journeys.
        earlier: This Conversation's Direction records, oldest first.
        limit: How many Drifts are pulled back (an Admin setting).

    Returns:
        True when a natural stop was reached in this Conversation.
    """
    first_picked: dict[UUID, datetime] = {}
    asked_to_go_on = False
    for record in earlier:
        if record.direction == Direction.CASUAL:
            if asked_to_go_on:
                return True
            continue
        asked_to_go_on = record.drifted and is_past_limit(record.drift_count, limit)
        if record.journey_id is not None:
            first_picked.setdefault(record.journey_id, record.made_at)
    return any(
        step.reached_at is not None
        and step.outcome is not None
        and step.reached_at >= first_picked[journey.id]
        for journey in journeys
        if journey.id in first_picked
        for step in journey.steps
    )


def hold_on_journey_talk(
    choice: DirectionChoice,
    current: DirectionRecord | None,
    listed: Sequence[ListedJourney],
    natural_stop: bool,
) -> DirectionChoice:
    """Keep the Journey under way when the Director goes Casual with no reason to leave.

    While the current Direction is a Journey, their message replies to or
    carries on Zeph's Journey talk unless the Director names a reason to
    leave it (`LeaveReason`): asking what Zeph meant or adding to the
    same story is never a reason to go Casual (grill Q16, ADR-0051).

    Args:
        choice: The Direction the Director picked.
        current: The Conversation's latest Direction record; None for none.
        listed: The Journeys the Director may pick.
        natural_stop: Whether a Journey reached a natural stop in this
            Conversation, after which the chat may go Casual.

    Returns:
        The current Journey's Direction when the choice is Casual with no
        reason to leave, the current Direction is a Journey still listed
        and no natural stop was reached; the choice otherwise. A Direct
        ask is never changed.
    """
    if (
        choice.direction != Direction.CASUAL
        or choice.leave_reason is not None
        or natural_stop
        or current is None
        or current.direct_ask
        or current.journey_id is None
        or current.journey_id not in {item.journey_id for item in listed}
    ):
        return choice
    return DirectionChoice(
        current.direction, current.journey_id, KEPT_ON_JOURNEY_REASON, choice.drift
    )


def ongoing_journey_id(current: DirectionRecord | None) -> UUID | None:
    """Find the Journey under way: the current Direction's, or the one it holds.

    Args:
        current: The Conversation's latest Direction record; None for none.

    Returns:
        The current record's Journey, else its Held Journey; None for none.
    """
    if current is None:
        return None
    return current.journey_id or current.held_journey_id


def pick_held_journey_id(
    choice: DirectionChoice,
    current: DirectionRecord | None,
    listed: Sequence[ListedJourney],
    upset: bool,
) -> UUID | None:
    """Pick the Held Journey a reply's Direction record keeps.

    When code goes Casual because they are upset (overwhelmed, or the
    Safeguard set off), the Journey under way is held, not dropped. A
    calm Casual reply keeps the hold while that Journey may still be picked,
    so the Director can go back to it at the next calm message. Any
    Journey Direction ends it; a Casual the Director picks off a Journey
    holds nothing, as before. A Direct ask is never held: it has no step to
    come back to, and the Director spots a new ask anyway.

    Args:
        choice: The Direction picked for this reply.
        current: The Conversation's latest Direction record; None for none.
        listed: The Journeys the Director may pick; empty while upset.
        upset: Whether code went Casual because they are overwhelmed or the
            Safeguard was set off.

    Returns:
        The Held Journey's ID; None for none.
    """
    if choice.direction != Direction.CASUAL or current is None:
        return None
    if upset and not current.direct_ask:
        return ongoing_journey_id(current)
    if any(item.journey_id == current.held_journey_id for item in listed):
        return current.held_journey_id
    return None


def describe_held_journey_for_director(
    held_id: UUID | None, listed: Sequence[ListedJourney]
) -> str:
    """Tell the Director a Journey was held because they were upset.

    Args:
        held_id: The current record's Held Journey; None for none.
        listed: The Journeys it may pick.

    Returns:
        The note, naming the Journey by its number; "" when none is held or
        it isn't listed.
    """
    item = next((item for item in listed if item.journey_id == held_id), None)
    if item is None:
        return ""
    return HELD_NOTE.format(item=f"[{item.number}] {item.name}")


def skip_reason(
    overwhelmed: bool,
    safeguard_set_off: bool,
    listed: Sequence[ListedJourney],
    may_direct_ask: bool = False,
) -> str | None:
    """Say why code picks Casual without asking the Director, if it does.

    Args:
        overwhelmed: Whether the Understanding found them overwhelmed.
        safeguard_set_off: Whether the Safeguard was set off in this
            Conversation.
        listed: The Journeys the Director may pick.
        may_direct_ask: Whether the Director may pick a Direct ask: an Act
            Tier User's.

    Returns:
        The reason Casual is picked without a call; None when the Director
        is asked. With no Journey to pick and no Direct ask possible,
        Casual is the only choice, so a Direction that was on a Journey now
        gone goes Casual too.
    """
    if overwhelmed:
        return OVERWHELMED_REASON
    if safeguard_set_off:
        return SAFEGUARD_REASON
    if not listed and not may_direct_ask:
        return NO_JOURNEY_REASON
    return None


def handoff_choice(
    current: DirectionRecord | None, direct_ask: DirectAskRecord | None
) -> DirectionChoice | None:
    """Pick the Direction a Direct ask choice leads to, with no Director call.

    Args:
        current: The Conversation's latest Direction record; None for none.
        direct_ask: The Conversation's latest Direct ask record; None for
            none.

    Returns:
        The Direction code worked out from their choice, when the latest
        reply was that Direct ask and they chose; None otherwise, so it
        leads only the very next reply.
    """
    if (
        current is None
        or direct_ask is None
        or not current.direct_ask
        or current.message_id != direct_ask.message_id
        or direct_ask.next_direction is None
    ):
        return None
    direction = direct_ask.next_direction
    return DirectionChoice(
        direction,
        direct_ask.next_journey_id if direction != Direction.CASUAL else None,
        CHOICE_REASON.format(direction=direction.value.capitalize()),
    )


def fallback_choice(
    current: DirectionRecord | None,
    listed: Sequence[ListedJourney],
    may_direct_ask: bool = False,
) -> DirectionChoice:
    """Pick the Direction when the Director's call fails or can't be read.

    Args:
        current: The Conversation's latest Direction record; None for none.
        listed: The Journeys the Director may pick.
        may_direct_ask: Whether a Direct ask may be picked.

    Returns:
        The current Direction while its Journey may still be picked, or a
        Direct ask while one may be; Casual otherwise.
    """
    if (
        current is not None
        and current.direct_ask
        and may_direct_ask
        and (
            current.journey_id is None
            or any(item.journey_id == current.journey_id for item in listed)
        )
    ):
        return DirectionChoice(
            Direction.ACT, current.journey_id, FAILED_KEEP_REASON, direct_ask=True
        )
    if (
        current is not None
        and not current.direct_ask
        and current.direction != Direction.CASUAL
        and any(item.journey_id == current.journey_id for item in listed)
    ):
        return DirectionChoice(
            current.direction, current.journey_id, FAILED_KEEP_REASON
        )
    return DirectionChoice(Direction.CASUAL, None, FAILED_CASUAL_REASON)


def read_object(answer: str) -> dict[str, Any] | None:
    """Read the JSON object in a model's answer.

    Args:
        answer: The model's answer; text around the object is ignored.

    Returns:
        The object; None when there is none.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def read_director_choice(
    answer: str, listed: Sequence[ListedJourney], may_direct_ask: bool = False
) -> DirectionChoice | None:
    """Read and check the Director's answer.

    The Director picks Casual or a Journey; the Journey's stage is code's
    to know. An answer that names the stage instead of "journey" (the
    prompt before the Journey Manager, ADR-0051) still reads.

    Args:
        answer: The model's answer, e.g. {"direction": "journey",
            "journey": 1, "reason": "..."}, or {"direction": "act",
            "direct_ask": true, "journey": null, "reason": "..."}.
        listed: The Journeys it was shown.
        may_direct_ask: Whether it was offered the Direct ask: only an Act
            Tier User's.

    Returns:
        The choice, with "drift" true only when the answer says so and, for
        Casual, the reason to leave a Journey when it is a known one; None
        when it can't be read, names no known Direction, picks a Direct ask
        it wasn't offered, picks a Journey it wasn't shown, or names a
        stage other than the Journey's. A Direct ask answered with
        "journey" reads as one answered with "act". The Understand Journey of a Direct
        ask put off is a Direct ask on that Journey.
    """
    parsed = read_object(answer)
    if parsed is None:
        return None
    raw_reason = parsed.get("reason")
    reason = raw_reason.strip() if isinstance(raw_reason, str) else ""
    raw_direction = parsed.get("direction")
    drift = parsed.get("drift") is True
    number = parsed.get("journey")
    if raw_direction == JOURNEY_ANSWER and parsed.get("direct_ask") is not True:
        return journey_choice(number, listed, reason, drift)
    if raw_direction == JOURNEY_ANSWER:
        raw_direction = Direction.ACT.value
    if raw_direction not in {direction.value for direction in Direction}:
        return None
    direction = Direction(raw_direction)
    if direction == Direction.CASUAL:
        leave_reason = parsed.get("leave_reason")
        return DirectionChoice(
            Direction.CASUAL,
            None,
            reason,
            drift,
            leave_reason=(
                LeaveReason(leave_reason)
                if leave_reason in {item.value for item in LeaveReason}
                else None
            ),
        )
    if parsed.get("direct_ask") is True:
        if not may_direct_ask or direction != Direction.ACT:
            return None
        taken = next(
            (item for item in listed if item.number == number and item.direct_ask),
            None,
        )
        return DirectionChoice(
            Direction.ACT,
            taken.journey_id if taken is not None else None,
            reason,
            direct_ask=True,
        )
    picked = journey_choice(number, listed, reason, drift)
    if picked is None:
        return None
    if picked.direct_ask:
        return picked if direction in DIRECT_ASK_JOURNEY_DIRECTIONS else None
    return picked if picked.direction == direction else None


def journey_choice(
    number: object, listed: Sequence[ListedJourney], reason: str, drift: bool
) -> DirectionChoice | None:
    """Make the choice of one listed Journey, on its stage.

    Args:
        number: The Journey's number, as the Director gave it.
        listed: The Journeys it was shown.
        reason: Its one-line reason.
        drift: Whether it said the latest message drifted.

    Returns:
        The Journey's stage Direction; for the Understand Journey of a
        Direct ask put off, a Direct ask on it. None when the number isn't
        a listed Journey's.
    """
    if isinstance(number, bool) or not isinstance(number, int):
        return None
    picked = next((item for item in listed if item.number == number), None)
    if picked is None:
        return None
    if picked.direct_ask:
        return DirectionChoice(
            Direction.ACT, picked.journey_id, reason, direct_ask=True
        )
    return DirectionChoice(
        STAGE_DIRECTIONS[picked.stage], picked.journey_id, reason, drift
    )


def turns_held(current: DirectionRecord | None, choice: DirectionChoice) -> int:
    """Count how many replies in a row a Direction has been held.

    Args:
        current: The Conversation's latest Direction record; None for none.
        choice: The Direction picked for this reply.

    Returns:
        One more than the current record's count when it is the same
        Direction on the same Journey (and both a Direct ask or both not);
        1 otherwise.
    """
    if (
        current is not None
        and current.direction == choice.direction
        and current.journey_id == choice.journey_id
        and current.direct_ask == choice.direct_ask
    ):
        return current.turns_held + 1
    return 1


def held_back_record(
    record: DirectionRecord,
    previous: DirectionRecord | None,
    not_now_reason: NotNowReason | None,
) -> DirectionRecord:
    """Turn a reply's stage Direction into Casual once its Stage Planner held back.

    The Journey stays held, so the Director goes back to it at the next
    Opening, except when they asked to stop. A valid "not now" doesn't count
    toward the drift limit or the Due Journey's timing (the reply was
    neither due-and-missed nor worked on); a hold-back without a valid
    reason still counts as due.

    Args:
        record: The reply's Direction record, on a Journey's stage.
        previous: The Conversation's record before it; None for none.
        not_now_reason: The valid reason the planner gave; None when it held
            back without one.

    Returns:
        The record as Casual, marked held back, its reason naming the
        hold-back and the Director's reason.
    """
    reason = (
        f"Stage Planner held back ({not_now_reason.value})"
        if not_now_reason is not None
        else "Stage Planner held back without a valid reason"
    )
    choice = DirectionChoice(
        Direction.CASUAL, None, f"{reason}. Director: {record.reason}"
    )
    return replace(
        record,
        direction=choice.direction,
        journey_id=None,
        reason=choice.reason,
        turns_held=turns_held(previous, choice),
        drift_count=0,
        drifted=False,
        due_journey_id=record.due_journey_id if not_now_reason is None else None,
        held_journey_id=(
            None if not_now_reason == NotNowReason.ASKED_TO_STOP else record.journey_id
        ),
        held_back=True,
    )


def describe_listed_journey(item: ListedJourney) -> str:
    """Write one Journey as the Director reads it.

    Args:
        item: The listed Journey.

    Returns:
        E.g. "[1] Saying yes before checking: Reflect, active, not started
        yet: ...", never its step: the Journey Manager keeps where a
        Journey is.
    """
    notes = [
        note
        for note, applies in (
            (AWAITS_INVITATION_NOTE, item.awaits_invitation),
            (
                "Follow-up due at the time they agreed (switch to it at the "
                "next opening)",
                item.follow_up_due,
            ),
            (
                "their Direct ask, put off to look at why another time",
                item.direct_ask,
            ),
            (DUE_NOTE, item.due),
            (OVERDUE_NOTE, item.overdue),
        )
        if applies
    ]
    status = (
        "resting, only if they raise it"
        if item.status == JourneyStatus.PAUSED
        else item.status.value
    )
    return (
        f"[{item.number}] {item.name}: {item.stage.value.capitalize()}, "
        f"{', '.join([status, *notes])}."
    )


def describe_direction_record(
    record: DirectionRecord, names: Mapping[UUID, str]
) -> str:
    """Write one earlier Direction record as the Director reads it.

    Args:
        record: The record.
        names: The Journeys' plain names, by ID.

    Returns:
        E.g. "- Reflect on Saying yes before checking (held 2 turns): ...".
    """
    return (
        f"- {name_direction(record, names)} (held {count_turns(record.turns_held)}): "
        f"{record.reason}"
    )


def count_turns(turns: int) -> str:
    """Write a number of turns in words.

    Args:
        turns: How many turns.

    Returns:
        E.g. "1 turn" or "3 turns".
    """
    return f"{turns} turn" if turns == 1 else f"{turns} turns"


def name_direction(record: DirectionRecord, names: Mapping[UUID, str]) -> str:
    """Name a record's Direction, with its Journey's plain name.

    Args:
        record: The record.
        names: The Journeys' plain names, by ID.

    Returns:
        E.g. "Casual" or "Reflect on Saying yes first".
    """
    if record.direction == Direction.CASUAL:
        return "Casual"
    if record.direct_ask:
        return "Act on their Direct ask"
    name = names.get(record.journey_id) if record.journey_id else None
    return f"{record.direction.value.capitalize()} on {name or 'a Journey now gone'}"


def drift_count_on(
    journey_id: UUID, earlier: Sequence[DirectionRecord], limit: int
) -> int:
    """Read the Conversation's drift count for a Journey.

    Args:
        journey_id: The Journey.
        earlier: The Conversation's earlier Direction records, oldest first.
        limit: How many Drifts are pulled back (an Admin setting).

    Returns:
        The drift count on the latest record on that Journey; 0 for none,
        and 0 again once a count past the limit asked whether to go on, so
        a User who chose to go on gets fresh pull-backs.
    """
    count = next(
        (
            record.drift_count
            for record in reversed(earlier)
            if record.journey_id == journey_id
        ),
        0,
    )
    return 0 if is_past_limit(count, limit) else count


def decide_drift(
    choice: DirectionChoice,
    current: DirectionRecord | None,
    earlier: Sequence[DirectionRecord],
    listed: Sequence[ListedJourney],
    limit: int,
) -> DriftDecision:
    """Count a Drift and decide whether to pull the User back or ask.

    A Drift counts only when the current Direction is a stage on a Journey
    that can still be picked. Up to the limit, the current Journey is held
    so its Stage Planner pulls them back; the next Drift holds it once more
    so the reply asks whether they want to go on now or come back another
    time. A Drift instead of answering that goes Casual; Conversation-end
    Journey judging then applies their answer, a brush-off included.
    Overwhelmed never reaches here: code goes Casual without asking the
    Director.

    Args:
        choice: The Director's pick, saying whether it was a Drift.
        current: The Conversation's latest Direction record; None for none.
        earlier: The Conversation's earlier Direction records, oldest first.
        listed: The Journeys the Director may pick.
        limit: How many Drifts are pulled back (an Admin setting).

    Returns:
        The Direction with its drift count; the Director's pick, its count
        carried on, when no Drift is counted.
    """
    drifted_from = journey_drifted_from(current, listed) if choice.drift else None
    if current is None or drifted_from is None:
        carried = (
            drift_count_on(choice.journey_id, earlier, limit)
            if choice.journey_id is not None
            else 0
        )
        return DriftDecision(choice, carried, counted=False)
    if drift_action(current, limit) == DriftAction.ASK_TO_GO_ON:
        return DriftDecision(
            DirectionChoice(Direction.CASUAL, None, KEPT_DRIFTING_REASON),
            0,
            counted=False,
        )
    count = drift_count_on(drifted_from, earlier, limit) + 1
    reason = (
        ASK_TO_GO_ON_REASON.format(count=count, limit=limit)
        if is_past_limit(count, limit)
        else PULL_BACK_REASON.format(count=count, limit=limit, reason=choice.reason)
    )
    return DriftDecision(
        DirectionChoice(current.direction, drifted_from, reason, drift=True),
        count,
        counted=True,
    )


def journey_drifted_from(
    current: DirectionRecord | None, listed: Sequence[ListedJourney]
) -> UUID | None:
    """Find the Journey a Drift would be counted against.

    Args:
        current: The Conversation's latest Direction record; None for none.
        listed: The Journeys the Director may pick.

    Returns:
        The current Direction's Journey when it is a stage on a Journey that
        can still be picked; None otherwise, and for a Direct ask, which has
        no step to pull them back to.
    """
    if current is None or current.direction == Direction.CASUAL:
        return None
    if current.direct_ask:
        return None
    if not any(item.journey_id == current.journey_id for item in listed):
        return None
    return current.journey_id


def drift_action(record: DirectionRecord, limit: int) -> DriftAction:
    """Say what a reply's Stage Planner does about a Drift.

    Args:
        record: The reply's Direction record.
        limit: How many Drifts are pulled back (an Admin setting).

    Returns:
        Pull back for a stage Direction held on a counted Drift up to the
        limit; ask whether to go on past it; nothing otherwise.
    """
    if not record.drifted or record.direction == Direction.CASUAL:
        return DriftAction.NONE
    if is_past_limit(record.drift_count, limit):
        return DriftAction.ASK_TO_GO_ON
    return DriftAction.PULL_BACK


def drift_taken_back(record: DirectionRecord) -> DirectionRecord:
    """Take back a Drift the Director counted on a message that spoke to the Journey.

    The Journey check kept their words or an answer from it, so it was on
    the Journey, not a Drift (grill Q16).

    Args:
        record: The reply's Direction record.

    Returns:
        The record with no Drift and its count one lower; as it was when it
        counted none.
    """
    if not record.drifted:
        return record
    return replace(
        record,
        drifted=False,
        drift_count=max(record.drift_count - 1, 0),
        reason=f"{TAKEN_BACK_DRIFT_REASON} {record.reason}",
    )


def is_past_limit(drift_count: int, limit: int) -> bool:
    """Say whether a drift count is past the limit, so the reply asks.

    Args:
        drift_count: The Conversation's drift count for a Journey.
        limit: How many Drifts are pulled back (an Admin setting).

    Returns:
        True once the count is past the limit: Zeph asks whether they want
        to go on now or come back another time.
    """
    return drift_count > limit


def describe_drift_for_planner(action: DriftAction) -> str:
    """Write a Drift as a Stage Planner reads it: only a pull-back is shown.

    The ask whether to go on makes no planner call, so it is never shown.

    Args:
        action: What the reply does about a Drift.

    Returns:
        The pull-back note and a blank line; "" for anything else.
    """
    return f"{PULL_BACK_NOTE}\n\n" if action == DriftAction.PULL_BACK else ""


def follow_up_direction(
    journeys: Sequence[Journey],
    follow_up: JourneyFollowUp,
    conversation_id: UUID,
    message_id: UUID,
    now: datetime,
) -> DirectionRecord | None:
    """Make the Direction record a Journey Follow-up sets when it is answered.

    It sets the Direction to the Follow-up's Journey and stage before any
    reply, so the User's reply starts there.

    Args:
        journeys: The User's Journeys.
        follow_up: The Follow-up their reply answers.
        conversation_id: The Conversation their reply opened.
        message_id: The Follow-up's text, saved in that Conversation.
        now: The current time.

    Returns:
        The record, held 0 turns; None when its step's Journey is gone.
    """
    journey = next(
        (
            journey
            for journey in journeys
            if any(step.id == follow_up.journey_step_id for step in journey.steps)
        ),
        None,
    )
    if journey is None:
        return None
    return opening_direction(
        journey, conversation_id, message_id, FOLLOW_UP_REASON, now
    )


def answers_check_in(journey: Journey) -> bool:
    """Say whether a reply to a Due Journey Check-in may start on its Journey.

    Args:
        journey: The Journey the Check-in was about, as it is now.

    Returns:
        True while it is active (not resting or ended) with a step left.
    """
    return journey.status == JourneyStatus.ACTIVE and next_step(journey) is not None


def check_in_direction(
    journey: Journey, conversation_id: UUID, message_id: UUID, now: datetime
) -> DirectionRecord:
    """Make the Direction record a Due Journey Check-in sets when it is answered.

    It sets the Direction to the Check-in's Journey and stage before any
    reply, so the User's reply starts there, as for a Journey Follow-up.

    Args:
        journey: The Due Journey the Check-in started or carried on.
        conversation_id: The Conversation their reply opened.
        message_id: The Check-in's text, saved in that Conversation.
        now: The current time.

    Returns:
        The record, held 0 turns.
    """
    return opening_direction(journey, conversation_id, message_id, CHECK_IN_REASON, now)


def opening_direction(
    journey: Journey,
    conversation_id: UUID,
    message_id: UUID,
    reason: str,
    now: datetime,
) -> DirectionRecord:
    """Make the Direction record a message Zeph sent first sets on a Journey.

    Args:
        journey: The Journey the message was about.
        conversation_id: The Conversation the User's reply opened.
        message_id: Zeph's message, saved in that Conversation.
        reason: Why the Direction starts there.
        now: The current time.

    Returns:
        The record on the Journey's stage, held 0 turns, the Director not
        asked.
    """
    return DirectionRecord(
        id=uuid4(),
        user_id=journey.user_id,
        conversation_id=conversation_id,
        message_id=message_id,
        direction=STAGE_DIRECTIONS[journey.stage],
        journey_id=journey.id,
        reason=reason,
        turns_held=0,
        drift_count=0,
        asked_director=False,
        made_at=now,
    )
