"""Check-in openers: a due Check-in picks a topic up on its own.

Moment-to-journey issue 07 (grill Q5, Q14). A due Check-in opens with a
Promised Topic whose time has come, else with a Lead from the chat of the
day before, feeling-first. These are the plain rules; no I/O.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from companion.core.curiosity_pace import BRUSH_OFFS
from companion.core.leads import LEAD_CHATS_TO_TRY, is_lead, settle_raised_lead
from companion.core.models import Curiosity, CuriosityState, OpenerKind
from companion.core.promised_topics import promised_topics_due, settle_raised_promise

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
    'e.g. "Morning Sam. Been thinking about what you said yesterday about '
    'your sister. How are you feeling about it today?" '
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


@dataclass(frozen=True)
class CheckInOpener:
    """The topic a due Check-in opens with.

    Attributes:
        curiosity: The Promised Topic or Lead Curiosity.
        kind: Which of the two it is.
    """

    curiosity: Curiosity
    kind: OpenerKind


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


def opener_before_due_journey(
    opener: CheckInOpener | None, due_journey_overdue: bool
) -> CheckInOpener | None:
    """Keep the opener unless an Overdue Due Journey comes before it.

    Grill Q5 order: a Promised Topic, then an Overdue Journey, then a
    Lead, then the Due Journey.

    Args:
        opener: The topic `check_in_opener` picked; None for none.
        due_journey_overdue: Whether the Check-in could carry on a Due
            Journey that is Overdue.

    Returns:
        The opener; None for a Lead while the Due Journey is Overdue.
    """
    if opener is not None and opener.kind == OpenerKind.LEAD and due_journey_overdue:
        return None
    return opener


def settle_unanswered(curiosity: Curiosity, wait_until: date) -> Curiosity:
    """Settle a Promised Topic or Lead a Check-in or named-time send raised, unanswered.

    No reply came in the reply window, so no Conversation will judge it.

    Args:
        curiosity: The raised Curiosity, linked to no Conversation.
        wait_until: The day an ordinary Curiosity may be asked again.

    Returns:
        A Promised Topic put off, as with no answer in a chat
        (`settle_raised_promise`); a Lead waiting for the next chat, or
        closed once tried in 2 (`settle_raised_lead`); any other Curiosity
        unchanged.
    """
    if curiosity.promised:
        return settle_raised_promise(curiosity, None, wait_until)
    if is_lead(curiosity):
        return settle_raised_lead(curiosity, None)
    return curiosity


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
