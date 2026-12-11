"""Check-in openers and named-time sends: Zeph picks a topic up on its own.

Moment-to-journey issue 07 (grill Q5, Q6, Q14). A due Check-in opens with
a Promised Topic whose time has come, else with a Lead from the chat of the
day before, feeling-first. A Promised Topic with a time of day the User
named ("tomorrow morning") is sent at that time if no chat came by then,
like a Journey Follow-up: past Check-in limits and inside Quiet Hours, as
their clock reads where they are now. These are the plain rules; no I/O.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from companion.core.curiosity_pace import BRUSH_OFFS
from companion.core.leads import LEAD_CHATS_TO_TRY, is_lead
from companion.core.models import (
    CheckInSettings,
    Conversation,
    Curiosity,
    CuriosityState,
)
from companion.core.promised_topics import (
    is_waiting_promise,
    promised_topics_due,
    wall_clock,
)
from companion.core.timing import is_open

ONE_DAY = timedelta(days=1)
PROMISED_TOPIC_OPENER_FOR_CHECK_IN = (
    "A Promised Topic is due: they asked to come back to this, or Zeph "
    'agreed to: "{question}" Why: {why}\n'
    "This Check-in opens with it, gently, the way a friend who said "
    '"let\'s talk tomorrow" remembers: e.g. "Morning! You wanted to come '
    'back to ... today. How are you feeling about it?" Keep it light and '
    "easy to answer or put off. Zeph keeps its word, so send it: a light "
    'or quiet mood, the hour or "keep it light" are never reasons to skip. '
    'Choose {kind_names} and add "curiosity": 1 to your answer.'
)
LEAD_OPENER_FOR_CHECK_IN = (
    "Yesterday they shared a moment that matters to them: {moment}\n"
    "This Check-in opens with it, feeling-first: say Zeph has been thinking "
    "about what they said, then ask only how they feel about it today, "
    'e.g. "Morning Fauziah. Been thinking about what you said yesterday '
    'about your daughter and twin. How are you feeling about it today?" '
    "Never a probing question in this message: don't ask whether it "
    "happened before, with whom, why or what they did. That comes in the "
    "chat, after they reply. Send it: a light or quiet mood, the hour or "
    '"keep it light" are never reasons to skip. Choose {kind_names} and add '
    '"curiosity": 1 to your answer.'
)
OPENER_ASK_ONCE_MORE_NOTE = (
    "Your answer didn't open the Check-in with the topic above (it skipped, "
    "or chose another Kind or Curiosity). That is not allowed: Zeph keeps "
    "its word and picks this up on its own. Answer again: send, choosing "
    '{kind_names} with "curiosity": 1.'
)
OPENER_NOT_TAKEN_WARNING = "Check-in held back its opener"


class OpenerKind(StrEnum):
    """What opens a Check-in."""

    PROMISED_TOPIC = "promised_topic"
    LEAD = "lead"


@dataclass(frozen=True)
class CheckInOpener:
    """The topic a due Check-in opens with.

    Attributes:
        curiosity: The Promised Topic or Lead Curiosity.
        kind: Which of the two it is.
    """

    curiosity: Curiosity
    kind: OpenerKind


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


def opens_check_in_as_lead(curiosity: Curiosity, today: datetime) -> bool:
    """Say whether a Lead Curiosity may open today's Check-in.

    Args:
        curiosity: The Curiosity.
        today: The time where the User is.

    Returns:
        True for a waiting Lead, not promised, from the chat of the day
        before, tried fewer than 2 times and not last brushed off.
    """
    return (
        is_lead(curiosity)
        and not curiosity.promised
        and curiosity.state == CuriosityState.WAITING
        and curiosity.lead_chat_day == today.date() - ONE_DAY
        and curiosity.times_raised < LEAD_CHATS_TO_TRY
        and curiosity.reaction not in BRUSH_OFFS
    )


def check_in_opener(
    waiting: Sequence[Curiosity], local_now: datetime, overwhelmed: bool
) -> CheckInOpener | None:
    """Pick the topic a due Check-in opens with, if any.

    Args:
        waiting: The User's waiting Curiosities.
        local_now: The time where the User is.
        overwhelmed: Whether their latest state is Overwhelmed.

    Returns:
        The Promised Topic due longest, else the oldest Lead from
        yesterday's chat; None for neither, or while Overwhelmed.
    """
    if overwhelmed:
        return None
    promised = promised_topics_due(waiting, local_now)
    if promised:
        return CheckInOpener(promised[0], OpenerKind.PROMISED_TOPIC)
    leads = [
        curiosity
        for curiosity in waiting
        if opens_check_in_as_lead(curiosity, local_now)
    ]
    if not leads:
        return None
    oldest = min(leads, key=lambda curiosity: curiosity.created_at)
    return CheckInOpener(oldest, OpenerKind.LEAD)


def quoted_kind_names(kind_names: Sequence[str]) -> str:
    """Write the Kinds the opener may be sent as, for the Check-in model.

    Args:
        kind_names: The names of the Kinds that ask a Curiosity.

    Returns:
        Each name in double quotes, joined by "or".
    """
    return " or ".join(f'"{name}"' for name in kind_names)


def describe_opener_for_check_in(
    opener: CheckInOpener, kind_names: Sequence[str]
) -> str:
    """Write what the Check-in model is told about the topic it opens with.

    Args:
        opener: The topic.
        kind_names: The names of the Kinds that ask a Curiosity.

    Returns:
        For a Promised Topic, to open with it gently; for a Lead, to open
        feeling-first and never with a probing question.
    """
    names = quoted_kind_names(kind_names)
    curiosity = opener.curiosity
    if opener.kind == OpenerKind.PROMISED_TOPIC:
        return PROMISED_TOPIC_OPENER_FOR_CHECK_IN.format(
            question=curiosity.question, why=curiosity.why, kind_names=names
        )
    return LEAD_OPENER_FOR_CHECK_IN.format(
        moment=curiosity.moment or curiosity.question, kind_names=names
    )


def opener_was_taken(asked: Curiosity | None, opener: CheckInOpener) -> bool:
    """Say whether a Check-in decision opens with the opener.

    Args:
        asked: The Curiosity the decision asks; None for none or a skip.
        opener: The topic it should open with.

    Returns:
        True when it asks the opener's Curiosity.
    """
    return asked is not None and asked.id == opener.curiosity.id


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
