"""Promised Topics: a topic the User asked to come back to is raised first.

A Promised Topic is a Curiosity marked `promised` (moment-to-journey issue
03, grill Q5 and Q6). The Curiosity keeping step marks it when a
Conversation ends, with the date and time to raise it from, as the clock
reads where the User is. While it waits and its time has come, it goes
before every Journey: the Director is told so, and code puts it in the
Casual plan, which may only say they raised it themselves, said not today,
or have something urgent. It is pushed once per chat and skips the
Curiosity pace. These are the plain rules; no I/O.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import Any

from companion.core.models import (
    BringUpWay,
    Curiosity,
    CuriosityPurpose,
    CuriosityState,
    CuriosityToRaise,
    PromisedTopicChoice,
    ThreadReaction,
)
from companion.core.timing import local_now

ONE_DAY = timedelta(days=1)
STILL_YESTERDAY_BEFORE_HOUR = 4
PUT_OFFS_TO_STOP_PUSHING = 2
URGENT_REPLIES_BEFORE_RAISING = 2
PROMISE_KEPT_REACTIONS = frozenset(
    {
        ThreadReaction.ENGAGED,
        ThreadReaction.CHANGED_SUBJECT,
        ThreadReaction.ASKED_TO_DROP,
    }
)
PROMISED_TOPIC_FIRST_REASON = (
    "A Promised Topic comes first: Casual, so it is raised before a Journey."
)
PROMISED_TOPIC_NOTE_FOR_DIRECTOR = (
    'A Promised Topic is waiting: "{question}". They asked to come back to '
    "it, or Zeph agreed to, so it comes before every Journey, the Due Journey "
    "too. At an Opening, pick Casual so Zeph raises it. Stay on the current "
    "Journey only while they are mid-answer on it."
)
PROMISED_TOPIC_NOTE_FOR_STAGE_PLANNER = (
    'A Promised Topic is waiting: "{question}". They asked to come back to '
    "it, or Zeph agreed to, so it comes before this Journey. If their latest "
    "message is an Opening (they are not mid-answer on this step), hold this "
    'Journey back with "not_now_reason": "promised_topic_first", and the '
    "reply raises the topic instead."
)
PROMISED_TOPIC_FOR_CASUAL_PLANNER = (
    "A Promised Topic is waiting. They asked to come back to it, or Zeph "
    "agreed to, so Zeph keeps its word: code puts it in this reply, before "
    "anything else Zeph wants to ask.\n"
    "- {topic}\n"
    "Plan the reply around raising it: answer what they just said in a line, "
    'then a gentle bridge, e.g. "Can I go back to something from yesterday, '
    'about ...?". Ask no other Curiosity in this reply. Say what the reply '
    'does with it in "promised_topic":\n'
    '- "raise": the reply raises it. This is the default. A light or happy '
    'mood, a short or closing reply, a late hour or "keep it light" are '
    "never reasons to wait.\n"
    '- "they_raised_it": their latest message already brought the topic up '
    "themselves, so the reply goes on with it and doesn't ask to go back to "
    "it.\n"
    '- "not_today": their latest message says not today or not now to this '
    "topic.\n"
    '- "urgent_new_topic": their latest message raises something urgent or '
    "new that matters to them and they want to talk about it now, or they "
    "are in the middle of telling something unfinished. Zeph answers that "
    "first and raises this at the next calm moment. After two replies in a "
    "row held for this, code raises it anyway, so bridge to it gently."
)
PROMISED_TOPIC_FOR_REPLY = (
    "They asked to come back to this, and you said you would. Raise it in "
    "this reply: answer what they just said in a line, then bridge to it "
    'gently, e.g. "Can I go back to something from yesterday, about ...?". '
    "It is part of the plan, not an extra to leave out"
)


def wall_clock(moment: datetime, time_zone: str | None) -> datetime:
    """Read a moment as the clock shows it where a User is.

    Args:
        moment: The moment.
        time_zone: The User's IANA time zone; None reads as UTC.

    Returns:
        The date and time there, with no time zone.
    """
    return local_now(time_zone, moment).replace(tzinfo=None)


def read_raise_day(value: Any, said_at: datetime) -> date | None:
    """Read the day the User named to come back to a topic.

    "Tomorrow" said before 4 am means the same date: they mean after they
    sleep.

    Args:
        value: "today", "tomorrow" or a day as YYYY-MM-DD; anything else
            for a vague time ("some other time").
        said_at: When they said it, as their clock read.

    Returns:
        The day; None for a vague time, or a day already past.
    """
    if not isinstance(value, str):
        return None
    word = value.strip().lower()
    said_on = said_at.date()
    if word == "today":
        return said_on
    if word == "tomorrow":
        still_yesterday = said_at.hour < STILL_YESTERDAY_BEFORE_HOUR
        return said_on if still_yesterday else said_on + ONE_DAY
    try:
        given = date.fromisoformat(word)
    except ValueError:
        return None
    return given if given >= said_on else None


def read_raise_time(value: Any) -> time | None:
    """Read the time of day the User named, written as HH:MM.

    Args:
        value: The value, e.g. "09:00".

    Returns:
        The time; None if it isn't one.
    """
    if not isinstance(value, str):
        return None
    try:
        return time.fromisoformat(value.strip()).replace(second=0, microsecond=0)
    except ValueError:
        return None


def plan_raise_from(day: Any, time_of_day: Any, said_at: datetime) -> datetime | None:
    """Work out the date and time a Promised Topic is raised from.

    Args:
        day: The day they named: "today", "tomorrow" or YYYY-MM-DD; anything
            else for a vague time.
        time_of_day: The time they named, as HH:MM ("tomorrow morning" is
            given as a morning time); anything else for none.
        said_at: When they said it, as their clock read.

    Returns:
        That day at that time, or at its start when they named no time, as
        their clock reads; None for a vague time, which means the next
        chat.
    """
    raise_day = read_raise_day(day, said_at)
    if raise_day is None:
        return None
    return datetime.combine(raise_day, read_raise_time(time_of_day) or time.min)


def keep_promise(
    curiosity: Curiosity, entry: dict[str, Any], said_at: datetime
) -> Curiosity:
    """Mark a Curiosity as a Promised Topic when the keeping model says so.

    Args:
        curiosity: The Curiosity, new or changed.
        entry: What the keeping model wrote for it, e.g. {"promised": true,
            "raise_day": "tomorrow", "raise_time": "09:00"}.
        said_at: When the User last wrote in the Conversation, as their
            clock read: "tomorrow" is counted from it.

    Returns:
        It waiting as a Promised Topic with its time to raise from, marked
        with a named time when they named a time of day, free of any first
        or last day to ask and with no put-offs counted; unchanged when
        the entry doesn't say promised.
    """
    if entry.get("promised") is not True:
        return curiosity
    raise_from = plan_raise_from(
        entry.get("raise_day"), entry.get("raise_time"), said_at
    )
    return replace(
        curiosity,
        state=CuriosityState.WAITING,
        promised=True,
        raise_from=raise_from,
        named_time=raise_from is not None
        and read_raise_time(entry.get("raise_time")) is not None,
        not_before=None,
        not_after=None,
        promise_put_offs=0,
    )


def without_promise(curiosity: Curiosity) -> Curiosity:
    """Make a Promised Topic an ordinary Curiosity.

    Args:
        curiosity: The Curiosity.

    Returns:
        It, no longer promised.
    """
    return replace(
        curiosity,
        promised=False,
        raise_from=None,
        named_time=False,
        promise_put_offs=0,
    )


def settle_raised_promise(
    curiosity: Curiosity, reaction: ThreadReaction | None, wait_until: date
) -> Curiosity:
    """Decide where a Promised Topic raised in an ended Conversation stands.

    Args:
        curiosity: The Promised Topic, as judged so far.
        reaction: How the User took it; None if not known.
        wait_until: The day an ordinary Curiosity may be asked again.

    Returns:
        Talked about, asked to drop or learned, it is no longer promised:
        the promise was kept, or they don't want it. Put off (they said
        "not today", or never answered), it waits as a Promised Topic for
        the next chat; put off a second chat in a row, it becomes an
        ordinary Curiosity that waits until the given day.
    """
    kept = (
        reaction in PROMISE_KEPT_REACTIONS or curiosity.state == CuriosityState.CLOSED
    )
    if kept:
        return without_promise(curiosity)
    put_offs = curiosity.promise_put_offs + 1
    if put_offs < PUT_OFFS_TO_STOP_PUSHING:
        return replace(
            curiosity,
            state=CuriosityState.WAITING,
            raise_from=None,
            named_time=False,
            not_before=None,
            not_after=None,
            promise_put_offs=put_offs,
        )
    return replace(
        without_promise(curiosity),
        state=CuriosityState.WAITING,
        not_before=wait_until,
        not_after=None,
    )


def is_waiting_promise(curiosity: Curiosity) -> bool:
    """Say whether a Curiosity is a Promised Topic not raised yet.

    Args:
        curiosity: The Curiosity.

    Returns:
        True for a waiting, promised one.
    """
    return curiosity.promised and curiosity.state == CuriosityState.WAITING


def time_has_come(curiosity: Curiosity, now: datetime) -> bool:
    """Say whether a Promised Topic may be raised now.

    Args:
        curiosity: The Promised Topic.
        now: The time where the User is, with or without its time zone.

    Returns:
        True when it has no time to raise from (the next chat), or that
        time has come on their clock.
    """
    return curiosity.raise_from is None or curiosity.raise_from <= now.replace(
        tzinfo=None
    )


def promised_topics_due(waiting: Sequence[Curiosity], now: datetime) -> list[Curiosity]:
    """List the waiting Promised Topics whose time has come.

    Args:
        waiting: A User's waiting Curiosities.
        now: The time where the User is.

    Returns:
        Them, the one due longest first; one with no time to raise from
        counts from when it was saved.
    """
    due = [
        curiosity
        for curiosity in waiting
        if is_waiting_promise(curiosity) and time_has_come(curiosity, now)
    ]
    return sorted(
        due,
        key=lambda curiosity: (
            curiosity.raise_from or datetime.min,
            curiosity.created_at,
        ),
    )


def promised_topic_to_raise(
    waiting: Sequence[Curiosity], raised_here: Sequence[Curiosity], now: datetime
) -> Curiosity | None:
    """Pick the Promised Topic a chat raises first, if any.

    Args:
        waiting: The User's waiting Curiosities.
        raised_here: The Curiosities already raised in this Conversation.
        now: The time where the User is.

    Returns:
        The waiting Promised Topic due longest; None when none is due, or
        this Conversation already raised one or a Lead (also one a
        Check-in opened): one push per chat.
    """
    if any(
        curiosity.promised or curiosity.purpose == CuriosityPurpose.LEAD
        for curiosity in raised_here
    ):
        return None
    due = promised_topics_due(waiting, now)
    return due[0] if due else None


def read_promised_topic_choice(
    value: Any, promised: Curiosity | None
) -> PromisedTopicChoice | None:
    """Read what a Casual Plan does with the waiting Promised Topic.

    Args:
        value: The form's "promised_topic" value.
        promised: The Promised Topic the plan was shown; None for none.

    Returns:
        None when none waits. Otherwise the choice, where anything but
        "they_raised_it", "not_today" or "urgent_new_topic" reads as
        raising it, so a plan can't drop it by leaving the field out.
    """
    if promised is None:
        return None
    if isinstance(value, str):
        try:
            return PromisedTopicChoice(value.strip().lower())
        except ValueError:
            return PromisedTopicChoice.RAISE
    return PromisedTopicChoice.RAISE


def held_too_long_for_something_urgent(
    earlier_choices: Sequence[PromisedTopicChoice | None],
) -> bool:
    """Say whether a Promised Topic has waited long enough behind something urgent.

    Args:
        earlier_choices: What each earlier Casual Plan of the Conversation
            did with the Promised Topic, oldest first.

    Returns:
        True when the last two plans in a row held it for something
        urgent: Zeph then makes the opening itself.
    """
    latest = list(earlier_choices)[-URGENT_REPLIES_BEFORE_RAISING:]
    return len(latest) == URGENT_REPLIES_BEFORE_RAISING and all(
        choice == PromisedTopicChoice.URGENT_NEW_TOPIC for choice in latest
    )


def promised_topic_in_plan(promised: Curiosity) -> CuriosityToRaise:
    """Write the Promised Topic as the Curiosity a reply raises.

    Args:
        promised: The Promised Topic.

    Returns:
        It, woven in after the reply answers what they said, marked
        promised.
    """
    return CuriosityToRaise(
        curiosity_id=promised.id,
        question=promised.question,
        why=promised.why,
        how=BringUpWay.WEAVE,
        guess=promised.guess,
        how_sure=promised.how_sure,
        goal=promised.goal,
        guess_kind=promised.guess_kind,
        outcome=promised.outcome,
        promised=True,
    )


def describe_promised_topic_for_director(promised: Curiosity | None) -> str:
    """Write the waiting Promised Topic as the Director reads it.

    Args:
        promised: The Promised Topic a Casual reply would raise now; None
            for none.

    Returns:
        The note; "" for none.
    """
    if promised is None:
        return ""
    return PROMISED_TOPIC_NOTE_FOR_DIRECTOR.format(question=promised.question)


def describe_promised_topic_for_stage_planner(promised: Curiosity | None) -> str:
    """Write the waiting Promised Topic as a Stage Planner reads it.

    Args:
        promised: The Promised Topic a Casual reply would raise now; None
            for none.

    Returns:
        The note, with the one reason it adds to hold the Journey back;
        "" for none.
    """
    if promised is None:
        return ""
    return PROMISED_TOPIC_NOTE_FOR_STAGE_PLANNER.format(question=promised.question)
