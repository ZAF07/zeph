"""Named-time rules: when a Promised Topic is sent at the time the User named.

Moment-to-journey issue 07 (grill Q6). A Promised Topic with a time of day
the User named ("tomorrow morning", "tonight after work") that no chat
raised by then is sent at that time, like a Journey Follow-up: past every
Check-in limit, inside Quiet Hours (they chose it), as their clock reads
where they are now. These are the plain rules; no I/O.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from companion.core.models import CheckInSettings, Conversation, Curiosity
from companion.core.promised_topics import is_waiting_promise, wall_clock
from companion.core.timing import is_open


class NamedTimeHold(StrEnum):
    """Why a Promised Topic with a named time is not sent now."""

    NOT_DUE = "not_due"
    DAY_PASSED = "day_passed"
    PAUSED = "paused"
    NO_TELEGRAM = "no_telegram"
    MID_CHAT = "mid_chat"
    CHATTED_SINCE = "chatted_since"
    OVERWHELMED = "overwhelmed"


@dataclass(frozen=True)
class SendNamedTime:
    """Write the Promised Topic's message and send it on its own.

    Attributes:
        telegram_chat_id: The User's Telegram chat.
    """

    telegram_chat_id: int


def decide_named_time_send(
    promise: Curiosity,
    time_zone: str | None,
    check_ins: CheckInSettings,
    telegram_chat_id: int | None,
    latest_conversation: Conversation | None,
    overwhelmed: bool,
    now: datetime,
    quiet_gap: timedelta,
) -> SendNamedTime | NamedTimeHold:
    """Decide whether a Promised Topic with a named time is sent now.

    Quiet Hours, the Check-ins Feature, the User's own Check-ins switch and
    every Check-in limit are not looked at: they chose this time.

    Args:
        promise: The Promised Topic.
        time_zone: The User's time zone now, so it follows them when they
            travel.
        check_ins: The User's Check-in settings, for their pause.
        telegram_chat_id: Their Telegram chat; None without a Connection.
        latest_conversation: Their newest Conversation, if any.
        overwhelmed: Whether their latest state is Overwhelmed.
        now: The current time.
        quiet_gap: How long with no message ends a Conversation.

    Returns:
        Send, or why not: not a waiting one with a named time that has
        come; its day has passed (it waits for the next chat); paused; no
        Telegram; mid-chat (the reply raises it); they chatted since the
        named time (that chat had it); Overwhelmed.
    """
    local_now = wall_clock(now, time_zone)
    raise_from = promise.raise_from
    if (
        not is_waiting_promise(promise)
        or not promise.named_time
        or raise_from is None
        or raise_from > local_now
    ):
        return NamedTimeHold.NOT_DUE
    if raise_from.date() != local_now.date():
        return NamedTimeHold.DAY_PASSED
    if check_ins.is_paused_at(now):
        return NamedTimeHold.PAUSED
    if telegram_chat_id is None:
        return NamedTimeHold.NO_TELEGRAM
    if latest_conversation is not None:
        if is_open(latest_conversation, now, quiet_gap):
            return NamedTimeHold.MID_CHAT
        if wall_clock(latest_conversation.last_message_at, time_zone) >= raise_from:
            return NamedTimeHold.CHATTED_SINCE
    if overwhelmed:
        return NamedTimeHold.OVERWHELMED
    return SendNamedTime(telegram_chat_id=telegram_chat_id)
