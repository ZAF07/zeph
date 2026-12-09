"""Journey nudge rules: plain code, no model calls (PRD "Journey nudge").

The Casual Planner may invite the User, at an opening, to start or carry on
a Journey, so none sits forgotten. These functions decide which Journeys can
be nudged, when a nudge may be offered, which answers the Casual Planner may
give, how a nudge moves on, and what a pick does to its Journey.
"""

from collections.abc import Collection, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from companion.core.journey_rules import (
    apply_user_raised,
    is_direct_ask_journey,
    is_held_by_brush_offs,
    is_paused_by_no,
    is_paused_by_tier,
    is_started,
    next_step,
)
from companion.core.models import (
    Journey,
    JourneyNudge,
    JourneyStatus,
    NudgeAction,
    NudgeState,
    Tier,
)

PENDING_STATES = frozenset({NudgeState.OFFERED, NudgeState.LISTED})
NEXT_STATES = {
    NudgeAction.OFFER: NudgeState.OFFERED,
    NudgeAction.LIST: NudgeState.LISTED,
    NudgeAction.NOT_NOW: NudgeState.NOT_NOW,
}


def may_nudge(
    journey: Journey, invited: bool, tier: Tier, now: datetime, wait: timedelta
) -> bool:
    """Say whether the Casual Planner may nudge a Journey now.

    Args:
        journey: The Journey.
        invited: Whether its stage invitation is waiting or asked.
        tier: The User's Tier.
        now: The current time.
        wait: How long a Journey paused by brush-offs rests before it can be
            nudged (an Admin setting).

    Returns:
        True for a started Journey that is active, or paused by brush-offs
        at least `wait` ago, and for a waiting invitation; never for one
        ended, paused by a "no", above the Tier, with no step left, or the
        Understand Journey of a Direct ask when they aren't on the Act Tier.
    """
    if journey.status == JourneyStatus.ENDED or is_paused_by_no(journey):
        return False
    if is_paused_by_tier(journey, tier) or next_step(journey) is None:
        return False
    if is_direct_ask_journey(journey) and not tier.includes(Tier.ACT):
        return False
    if is_held_by_brush_offs(journey):
        paused_at = journey.paused_at or journey.updated_at
        return paused_at + wait <= now
    return invited or is_started(journey)


def nudgeable_journeys(
    journeys: Sequence[Journey],
    invited_ids: Collection[UUID],
    tier: Tier,
    now: datetime,
    wait: timedelta,
) -> list[Journey]:
    """List the Journeys the Casual Planner may nudge now.

    Args:
        journeys: The User's Journeys.
        invited_ids: The Journeys with a stage invitation waiting or asked.
        tier: The User's Tier.
        now: The current time.
        wait: How long a Journey paused by brush-offs rests first.

    Returns:
        Those `may_nudge` allows, in the Journeys' order.
    """
    return [
        journey
        for journey in journeys
        if may_nudge(journey, journey.id in invited_ids, tier, now, wait)
    ]


def may_offer_nudge(
    struggling: bool,
    nudge: JourneyNudge | None,
    cap_reached: bool,
    nudgeable_count: int,
) -> bool:
    """Say whether a Casual reply may offer a Journey nudge.

    Args:
        struggling: Whether the Understanding found them struggling.
        nudge: The Conversation's nudge; None for none yet.
        cap_reached: Whether Zeph used up its Journey asks for the week.
        nudgeable_count: How many Journeys may be nudged.

    Returns:
        True only when they aren't struggling, no nudge was made in the
        Conversation, the weekly cap isn't reached and there is a Journey
        to nudge.
    """
    return not struggling and nudge is None and not cap_reached and nudgeable_count > 0


def pending_nudge(
    nudge: JourneyNudge | None, previous_direction_id: UUID | None
) -> JourneyNudge | None:
    """Find the nudge the User's latest message answers, if any.

    Args:
        nudge: The Conversation's nudge; None for none.
        previous_direction_id: The Direction record of the reply before
            their latest message; None for none.

    Returns:
        The nudge when that reply offered or listed it; None otherwise, so
        a nudge they talked past is let go.
    """
    if (
        nudge is None
        or nudge.state not in PENDING_STATES
        or nudge.direction_id != previous_direction_id
    ):
        return None
    return nudge


def nudge_actions(
    may_offer: bool, pending: JourneyNudge | None
) -> frozenset[NudgeAction]:
    """Say what the Casual Planner may do about a nudge in this reply.

    Args:
        may_offer: Whether it may offer a nudge.
        pending: The nudge their latest message answers; None for none.

    Returns:
        Offer when it may; list or "not now" when a nudge is pending;
        nothing otherwise.
    """
    if pending is not None:
        return frozenset({NudgeAction.LIST, NudgeAction.NOT_NOW})
    if may_offer:
        return frozenset({NudgeAction.OFFER})
    return frozenset()


def read_nudge_action(value: Any, allowed: Collection[NudgeAction]) -> NudgeAction:
    """Read the Casual Planner's answer on the nudge.

    Args:
        value: What it wrote, e.g. "offer".
        allowed: What it may do in this reply.

    Returns:
        The action; none when it can't be read or isn't allowed.
    """
    if not isinstance(value, str):
        return NudgeAction.NONE
    try:
        action = NudgeAction(value.strip().lower())
    except ValueError:
        return NudgeAction.NONE
    return action if action in allowed else NudgeAction.NONE


def record_nudge_action(
    nudge: JourneyNudge | None,
    action: NudgeAction,
    user_id: UUID,
    conversation_id: UUID,
    direction_id: UUID,
    journey_ids: Sequence[UUID],
    now: datetime,
) -> JourneyNudge | None:
    """Make or move the Conversation's nudge after a reply.

    Args:
        nudge: The Conversation's nudge; None for none yet.
        action: What the reply did about it.
        user_id: The User.
        conversation_id: The Conversation.
        direction_id: The reply's Direction record.
        journey_ids: The Journeys that may be nudged now.
        now: The current time.

    Returns:
        A new offered nudge, or the nudge listed or let go; None when there
        is nothing to keep.
    """
    if action == NudgeAction.NONE:
        return None
    state = NEXT_STATES[action]
    if nudge is None:
        if action != NudgeAction.OFFER:
            return None
        return JourneyNudge(
            id=uuid4(),
            user_id=user_id,
            conversation_id=conversation_id,
            direction_id=direction_id,
            state=state,
            journey_ids=tuple(journey_ids),
            picked_journey_id=None,
            offered_at=now,
            updated_at=now,
        )
    return replace(
        nudge,
        state=state,
        direction_id=direction_id,
        journey_ids=tuple(journey_ids) or nudge.journey_ids,
        updated_at=now,
    )


def accept_nudge(nudge: JourneyNudge, journey_id: UUID, now: datetime) -> JourneyNudge:
    """Keep the Journey the User picked after a nudge.

    Args:
        nudge: The nudge.
        journey_id: The Journey they picked.
        now: When they picked it.

    Returns:
        The nudge accepted, with the pick.
    """
    return replace(
        nudge,
        state=NudgeState.ACCEPTED,
        picked_journey_id=journey_id,
        updated_at=now,
    )


def unpause_picked(journey: Journey, now: datetime) -> Journey:
    """Carry on a Journey the User picked after a nudge.

    Args:
        journey: The Journey picked.
        now: When they picked it.

    Returns:
        The Journey active again with its brush-offs forgiven when
        brush-offs paused it; unchanged otherwise.
    """
    if not is_held_by_brush_offs(journey):
        return journey
    return apply_user_raised(journey, now)
