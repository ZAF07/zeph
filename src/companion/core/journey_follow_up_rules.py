"""Journey Follow-up rules: plain code, no model calls (GRILL D18).

A Journey Follow-up is Zeph coming back to a step at the exact time the User
agreed. It is not a Check-in: it goes first, counts toward no Check-in
limit, ignores Quiet Hours and goes out with the Check-ins Feature off. A
Check-in Pause holds it, and the next reply asks for a new time.
Mid-Conversation it waits to be woven into a reply.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from companion.core.check_in_decision import REFUSED_CHECK_IN_RETRY_GAP
from companion.core.formulation_rules import hypothesis_with_scope
from companion.core.journey_rules import STEP_NAMES
from companion.core.models import (
    CheckInSettings,
    Conversation,
    Formulation,
    Journey,
    JourneyFollowUp,
    JourneyStep,
)
from companion.core.timing import is_open


@dataclass(frozen=True)
class HoldForPause:
    """The User paused Check-ins: hold it; the next reply asks for a new time."""


@dataclass(frozen=True)
class WaitForTelegram:
    """The User has no Telegram Connection: send nothing, try on the next tick."""


@dataclass(frozen=True)
class WaitToWeaveIn:
    """The User is mid-Conversation: a reply may weave it in.

    Attributes:
        until: When the Conversation could end; then it goes on its own.
    """

    until: datetime


@dataclass(frozen=True)
class SendFollowUp:
    """Write the Follow-up and send it on its own.

    Attributes:
        telegram_chat_id: The User's Telegram chat.
    """

    telegram_chat_id: int


FollowUpPlan = HoldForPause | WaitForTelegram | WaitToWeaveIn | SendFollowUp


def decide_follow_up(
    check_ins: CheckInSettings,
    telegram_chat_id: int | None,
    latest_conversation: Conversation | None,
    now: datetime,
    quiet_gap: timedelta,
) -> FollowUpPlan:
    """Decide what to do with a Follow-up whose agreed time has come.

    Checked in this order: a Check-in Pause, no Telegram Connection,
    mid-Conversation. Quiet Hours, the Check-ins Feature and the User's own
    Check-ins switch are not looked at: they chose this time.

    Args:
        check_ins: The User's Check-in settings, for their pause.
        telegram_chat_id: Their Telegram chat; None without a Connection.
        latest_conversation: Their newest Conversation, if any.
        now: The current time.
        quiet_gap: How long with no message ends a Conversation.

    Returns:
        Hold for the pause, wait for Telegram, wait to be woven in, or send.
    """
    if check_ins.is_paused_at(now):
        return HoldForPause()
    if telegram_chat_id is None:
        return WaitForTelegram()
    if latest_conversation is not None and is_open(latest_conversation, now, quiet_gap):
        return WaitToWeaveIn(until=latest_conversation.last_message_at + quiet_gap)
    return SendFollowUp(telegram_chat_id=telegram_chat_id)


def retry_after_refusal(decided_at: datetime) -> datetime:
    """Work out when to try again after the chat channel refused a Follow-up.

    Args:
        decided_at: When the refused Follow-up was decided.

    Returns:
        The same retry gap as a refused Check-in, later.
    """
    return decided_at + REFUSED_CHECK_IN_RETRY_GAP


def describe_covered(
    journey: Journey, step: JourneyStep, hypothesis: str | None
) -> str:
    """Write what a Follow-up covered, for later Check-in decisions.

    Args:
        journey: Its Journey.
        step: Its step.
        hypothesis: The Journey's possible reason; None for none.

    Returns:
        E.g. "Reflect, step Meaning, on the possible reason: ...".
    """
    about = f", on the possible reason: {hypothesis}" if hypothesis else ""
    return f"{journey.stage.value.capitalize()}, step {STEP_NAMES[step.step]}{about}"


def new_follow_up(
    journey: Journey,
    step: JourneyStep,
    formulation: Formulation | None,
    decided_at: datetime,
    message: str | None = None,
    conversation_id: UUID | None = None,
) -> JourneyFollowUp:
    """Make a Journey Follow-up, sent on its own or woven into a reply.

    Args:
        journey: Its Journey.
        step: Its step.
        formulation: The Journey's Formulation; None for none.
        decided_at: When it was sent, or woven in.
        message: The message sent on its own; None when woven in.
        conversation_id: The Conversation it was woven into; None for one
            sent on its own.

    Returns:
        The Follow-up, with what it covered; woven in when it has no
        message.
    """
    return JourneyFollowUp(
        id=uuid4(),
        user_id=journey.user_id,
        journey_step_id=step.id,
        covered=describe_covered(
            journey,
            step,
            hypothesis_with_scope(formulation) if formulation else None,
        ),
        decided_at=decided_at,
        message=message,
        woven_in=message is None,
        conversation_id=conversation_id,
    )
