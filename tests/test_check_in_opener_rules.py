"""The plain rules of Check-in openers and named-time sends (issue 07).

Times are in Singapore (UTC+8) unless a test says London.
"""

from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import uuid4

from companion.core.check_in_openers import (
    LEAD_OPENER_FOR_CHECK_IN,
    PROMISED_TOPIC_OPENER_FOR_CHECK_IN,
    CheckInOpener,
    check_in_opener,
    describe_opener_for_check_in,
    opener_before_due_journey,
    opener_was_taken,
    settle_unanswered,
)
from companion.core.models import (
    CheckInFrequency,
    CheckInSettings,
    Conversation,
    Curiosity,
    CuriosityAim,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    OpenerKind,
    ThreadReaction,
)
from companion.core.named_time_rules import (
    NamedTimeHold,
    SendNamedTime,
    decide_named_time_send,
)
from companion.core.promised_topics import (
    keep_promise,
    promised_topic_to_raise,
    settle_raised_promise,
)

SINGAPORE = "Asia/Singapore"
LONDON = "Europe/London"
LOCAL_NOW = datetime(2026, 12, 12, 7, 30)
TODAY = LOCAL_NOW.date()
YESTERDAY = TODAY - timedelta(days=1)
NOW = datetime(2026, 12, 11, 23, 30, tzinfo=UTC)
CHAT_ID = 42
QUIET_GAP = timedelta(minutes=30)
USER_ID = uuid4()
FAMILY = "How are you feeling about your daughter and your twin?"
WONDERING = "Something I've been wondering"
MOMENT = "her daughter and twin weren't there for her → she is giving up on them"


def curiosity(**fields: Any) -> Curiosity:
    """A waiting Curiosity with the given fields set."""
    return Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question=fields.pop("question", FAMILY),
        why="Zeph wonders.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=fields.pop("state", CuriosityState.WAITING),
        created_at=fields.pop("created_at", NOW - timedelta(hours=8)),
        aim=CuriosityAim.LOOK_BACK,
        **fields,
    )


def promise(raise_from: datetime | None, **fields: Any) -> Curiosity:
    """A waiting Promised Topic to raise from a time on the User's clock."""
    return curiosity(promised=True, raise_from=raise_from, **fields)


def lead(chat_day: date | None = YESTERDAY, **fields: Any) -> Curiosity:
    """A waiting Lead Curiosity from the chat of a given day."""
    return curiosity(
        purpose=CuriosityPurpose.LEAD,
        moment=MOMENT,
        lead_chat_day=chat_day,
        **fields,
    )


def test_a_promised_topic_whose_day_has_come_opens_the_check_in() -> None:
    topic = promise(datetime(2026, 12, 12, 0, 0))

    assert check_in_opener([topic], LOCAL_NOW, overwhelmed=False) == CheckInOpener(
        topic, OpenerKind.PROMISED_TOPIC
    )


def test_a_promised_topic_with_a_time_still_to_come_does_not_open_it() -> None:
    topic = promise(datetime(2026, 12, 12, 9, 0), named_time=True)

    assert check_in_opener([topic], LOCAL_NOW, overwhelmed=False) is None


def test_a_promised_topic_goes_before_a_lead() -> None:
    topic = promise(None)

    opener = check_in_opener([lead(), topic], LOCAL_NOW, overwhelmed=False)

    assert opener == CheckInOpener(topic, OpenerKind.PROMISED_TOPIC)


def test_a_lead_from_yesterdays_chat_opens_the_check_in() -> None:
    carried = lead()

    assert check_in_opener([carried], LOCAL_NOW, overwhelmed=False) == CheckInOpener(
        carried, OpenerKind.LEAD
    )


def test_a_lead_two_days_later_waits_for_a_chat() -> None:
    old = lead(chat_day=TODAY - timedelta(days=2))

    assert check_in_opener([old], LOCAL_NOW, overwhelmed=False) is None


def test_a_lead_from_todays_chat_waits_for_a_chat() -> None:
    assert check_in_opener([lead(chat_day=TODAY)], LOCAL_NOW, overwhelmed=False) is None


def test_a_lead_saved_before_its_chat_day_was_kept_never_opens_it() -> None:
    assert check_in_opener([lead(chat_day=None)], LOCAL_NOW, overwhelmed=False) is None


def test_a_lead_last_brushed_off_does_not_open_it() -> None:
    brushed = lead(reaction=ThreadReaction.BRUSHED_OFF)

    assert check_in_opener([brushed], LOCAL_NOW, overwhelmed=False) is None


def test_a_lead_tried_twice_does_not_open_it() -> None:
    assert check_in_opener([lead(times_raised=2)], LOCAL_NOW, overwhelmed=False) is None


def test_a_lead_that_is_also_promised_opens_it_as_the_promised_topic() -> None:
    both = lead(promised=True, raise_from=None)

    assert check_in_opener([both], LOCAL_NOW, overwhelmed=False) == CheckInOpener(
        both, OpenerKind.PROMISED_TOPIC
    )


def test_nothing_opens_it_while_overwhelmed() -> None:
    assert check_in_opener([promise(None), lead()], LOCAL_NOW, overwhelmed=True) is None


def test_a_raised_or_ordinary_curiosity_never_opens_it() -> None:
    raised = promise(None, state=CuriosityState.RAISED)

    assert check_in_opener([raised, curiosity()], LOCAL_NOW, overwhelmed=False) is None


def test_the_promised_topic_note_says_to_open_with_it_and_names_the_kind() -> None:
    topic = promise(None)

    note = describe_opener_for_check_in(
        CheckInOpener(topic, OpenerKind.PROMISED_TOPIC),
        [WONDERING],
    )

    assert PROMISED_TOPIC_OPENER_FOR_CHECK_IN.split("{")[0] in note
    assert FAMILY in note
    assert '"Something I\'ve been wondering"' in note
    assert '"curiosity": 1' in note


def test_the_lead_note_is_feeling_first_never_probing() -> None:
    note = describe_opener_for_check_in(
        CheckInOpener(lead(), OpenerKind.LEAD), [WONDERING]
    )

    assert LEAD_OPENER_FOR_CHECK_IN.split("{")[0] in note
    assert MOMENT in note
    assert "How are you feeling about it today?" in note
    assert "never" in note.lower()


def test_the_opener_counts_as_taken_only_when_the_check_in_asks_it() -> None:
    topic = promise(None)
    opener = CheckInOpener(topic, OpenerKind.PROMISED_TOPIC)

    assert opener_was_taken(topic, opener)
    assert not opener_was_taken(None, opener)
    assert not opener_was_taken(curiosity(), opener)


def check_ins(**changes: object) -> CheckInSettings:
    """Check-in settings: off, with Quiet Hours over every time."""
    settings = CheckInSettings(
        enabled=False,
        frequency=CheckInFrequency.MOST_DAYS,
        quiet_hours_start=time(0),
        quiet_hours_end=time(23, 59),
    )
    return replace(settings, **changes)  # type: ignore[arg-type]


def conversation(last_message_at: datetime) -> Conversation:
    """A Conversation whose newest message was at a given time."""
    return Conversation(
        id=uuid4(),
        user_id=USER_ID,
        started_at=last_message_at - timedelta(minutes=5),
        last_message_at=last_message_at,
    )


NINE_AM_SINGAPORE = datetime(2026, 12, 12, 1, 0, tzinfo=UTC)
MORNING_PROMISE = promise(datetime(2026, 12, 12, 9, 0), named_time=True)


def decide(
    topic: Curiosity = MORNING_PROMISE,
    now: datetime = NINE_AM_SINGAPORE,
    time_zone: str = SINGAPORE,
    settings: CheckInSettings | None = None,
    chat_id: int | None = CHAT_ID,
    latest: Conversation | None = None,
    overwhelmed: bool = False,
) -> SendNamedTime | NamedTimeHold:
    """Decide on a named-time send with the given facts."""
    return decide_named_time_send(
        topic,
        time_zone,
        settings or check_ins(),
        chat_id,
        latest,
        overwhelmed,
        now,
        QUIET_GAP,
    )


def test_at_the_named_time_with_no_chat_it_is_sent_inside_quiet_hours() -> None:
    assert decide() == SendNamedTime(telegram_chat_id=CHAT_ID)


def test_before_the_named_time_it_is_not_due() -> None:
    assert decide(now=NINE_AM_SINGAPORE - timedelta(minutes=1)) == (
        NamedTimeHold.NOT_DUE
    )


def test_a_user_who_moved_to_london_gets_it_at_londons_morning() -> None:
    nine_am_london = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)

    assert decide(now=NINE_AM_SINGAPORE, time_zone=LONDON) == NamedTimeHold.NOT_DUE
    assert decide(now=nine_am_london, time_zone=LONDON) == SendNamedTime(
        telegram_chat_id=CHAT_ID
    )


def test_a_day_without_a_time_is_never_sent_on_its_own() -> None:
    day_only = promise(datetime(2026, 12, 12, 0, 0))

    assert decide(day_only) == NamedTimeHold.NOT_DUE


def test_once_its_day_has_passed_it_waits_for_the_next_chat() -> None:
    next_day = NINE_AM_SINGAPORE + timedelta(days=1)

    assert decide(now=next_day) == NamedTimeHold.DAY_PASSED


def test_a_chat_since_the_named_time_had_it_so_nothing_is_sent() -> None:
    chatted = conversation(NINE_AM_SINGAPORE + timedelta(minutes=5))

    assert decide(now=NINE_AM_SINGAPORE + timedelta(hours=2), latest=chatted) == (
        NamedTimeHold.CHATTED_SINCE
    )


def test_mid_chat_the_reply_raises_it() -> None:
    open_chat = conversation(NINE_AM_SINGAPORE - timedelta(minutes=10))

    assert decide(latest=open_chat) == NamedTimeHold.MID_CHAT


def test_a_chat_that_ended_before_the_named_time_does_not_stop_it() -> None:
    earlier = conversation(NINE_AM_SINGAPORE - timedelta(hours=2))

    assert decide(latest=earlier) == SendNamedTime(telegram_chat_id=CHAT_ID)


def test_a_check_in_pause_holds_it() -> None:
    paused = check_ins(paused=True)

    assert decide(settings=paused) == NamedTimeHold.PAUSED


def test_overwhelmed_holds_it() -> None:
    assert decide(overwhelmed=True) == NamedTimeHold.OVERWHELMED


def test_without_telegram_it_waits() -> None:
    assert decide(chat_id=None) == NamedTimeHold.NO_TELEGRAM


def test_one_no_longer_waiting_is_not_sent() -> None:
    raised = replace(MORNING_PROMISE, state=CuriosityState.RAISED)

    assert decide(raised) == NamedTimeHold.NOT_DUE


def test_a_promise_with_a_time_of_day_has_a_named_time() -> None:
    said_at = datetime(2026, 12, 11, 22, 0)
    entry = {"promised": True, "raise_day": "tomorrow", "raise_time": "09:00"}

    kept = keep_promise(curiosity(), entry, said_at)

    assert (kept.raise_from, kept.named_time) == (datetime(2026, 12, 12, 9, 0), True)


def test_a_promise_with_only_a_day_or_vague_has_no_named_time() -> None:
    said_at = datetime(2026, 12, 11, 22, 0)
    day_only = {"promised": True, "raise_day": "tomorrow", "raise_time": None}
    vague = {"promised": True, "raise_day": None, "raise_time": "09:00"}

    assert not keep_promise(curiosity(), day_only, said_at).named_time
    assert not keep_promise(curiosity(), vague, said_at).named_time


def test_a_promise_put_off_loses_its_named_time() -> None:
    raised = replace(MORNING_PROMISE, state=CuriosityState.RAISED)

    put_off = settle_raised_promise(raised, ThreadReaction.BRUSHED_OFF, TODAY)

    assert (put_off.promised, put_off.raise_from, put_off.named_time) == (
        True,
        None,
        False,
    )


def test_an_overdue_due_journey_goes_before_a_lead_but_not_a_promised_topic() -> None:
    lead_opener = CheckInOpener(lead(), OpenerKind.LEAD)
    promise_opener = CheckInOpener(promise(None), OpenerKind.PROMISED_TOPIC)

    assert opener_before_due_journey(lead_opener, due_journey_overdue=True) is None
    assert opener_before_due_journey(lead_opener, due_journey_overdue=False) == (
        lead_opener
    )
    assert opener_before_due_journey(promise_opener, due_journey_overdue=True) == (
        promise_opener
    )


def test_an_unanswered_promised_topic_counts_as_put_off() -> None:
    raised = promise(datetime(2026, 12, 12, 9, 0), state=CuriosityState.RAISED)

    settled = settle_unanswered(raised, TODAY)

    assert (settled.state, settled.promised, settled.raise_from) == (
        CuriosityState.WAITING,
        True,
        None,
    )
    assert settled.promise_put_offs == 1


def test_an_unanswered_lead_waits_and_closes_after_its_second_try() -> None:
    once = lead(state=CuriosityState.RAISED, times_raised=1)
    twice = lead(state=CuriosityState.RAISED, times_raised=2)

    assert settle_unanswered(once, TODAY).state == CuriosityState.WAITING
    assert settle_unanswered(twice, TODAY).state == CuriosityState.CLOSED


def test_no_promised_topic_is_pushed_in_a_chat_that_raised_a_lead() -> None:
    raised_lead = lead(state=CuriosityState.RAISED)

    assert promised_topic_to_raise([promise(None)], [raised_lead], LOCAL_NOW) is None
    assert promised_topic_to_raise([promise(None)], [], LOCAL_NOW) is not None
