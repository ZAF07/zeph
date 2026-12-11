from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from companion.core.models import (
    CheckInFrequency,
    CheckInKind,
    CheckInNowRequest,
    CheckInSettings,
    Conversation,
    Feature,
    HoldBackReason,
    JourneyFollowUp,
    UserSnapshot,
)
from companion.core.timing import is_open, local_now

REFUSED_CHECK_IN_RETRY_GAP = timedelta(minutes=15)


@dataclass(frozen=True)
class CheckInRules:
    """The Admin-set Check-in rules, read once per tick.

    Attributes:
        frequency_gaps: The fewest time between two Check-ins, per frequency.
        quiet_gap: How long with no message ends a Conversation.
        ignore_threshold: How many ignored Check-ins in a row bring the
            "would you like fewer?" message.
        curiosity_check_ins_per_week: The most Check-ins that ask a
            Curiosity one User gets in 7 days.
        kinds: Every Check-in Kind, in order.
        follow_up_window: How long after a Journey Follow-up a due Check-in
            is skipped.
    """

    frequency_gaps: Mapping[CheckInFrequency, timedelta]
    quiet_gap: timedelta
    ignore_threshold: int
    curiosity_check_ins_per_week: int
    kinds: tuple[CheckInKind, ...]
    follow_up_window: timedelta


@dataclass(frozen=True)
class CheckInFacts:
    """What is known about one due User when deciding on their Check-in.

    Attributes:
        snapshot: The User, their local time and Features, as read for this
            tick.
        telegram_chat_id: Their Telegram chat; None without a Telegram
            Connection.
        latest_conversation: Their newest Conversation, if any.
        used_up_daily_message_limit: Whether they used up today's Daily
            Message Limit.
        limit_skip_today: Whether a limit skip was already recorded on their
            day.
        ignored_in_a_row: How many sent Check-ins in a row they ignored,
            counted at most up to the ignore threshold.
        has_shared_photos: Whether they have any Shared Photos.
        has_due_curiosity: Whether they have a waiting Curiosity whose day
            has come.
        curiosity_check_ins_this_week: How many Check-ins that ask a
            Curiosity were sent to them in the last 7 days.
        last_sent_at: When their newest sent Check-in was decided; None if
            none was sent.
        recent_follow_ups: The Journey Follow-ups sent or woven in lately,
            newest first.
        has_opener: Whether a Promised Topic or a Lead from yesterday's
            chat may open the Check-in (`check_in_opener`), which a Kind
            that asks a Curiosity sends past the weekly limit.
    """

    snapshot: UserSnapshot
    telegram_chat_id: int | None
    latest_conversation: Conversation | None
    used_up_daily_message_limit: bool
    limit_skip_today: bool
    ignored_in_a_row: int
    has_shared_photos: bool
    has_due_curiosity: bool
    curiosity_check_ins_this_week: int
    last_sent_at: datetime | None
    recent_follow_ups: tuple[JourneyFollowUp, ...]
    has_opener: bool = False


@dataclass(frozen=True)
class HoldBack:
    """Send nothing and log nothing; try again at `retry_at`.

    Attributes:
        reason: Why it is held back.
        retry_at: The User's next due time; None for no due time, until they
            resume or connect Telegram. The current due time means they stay
            due.
        until: When it may be decided on its own, for a User who stays due;
            None to show `retry_at`, or nothing when they stay due.
    """

    reason: HoldBackReason
    retry_at: datetime | None
    until: datetime | None = None


@dataclass(frozen=True)
class SkipForDailyLimit:
    """Record a Skipped Check-in for the Daily Message Limit; the User stays due.

    Attributes:
        stays_due_at: Their Due Time, kept so the rhythm stays.
    """

    stays_due_at: datetime


@dataclass(frozen=True)
class SkipForFollowUp:
    """Record a Skipped Check-in: a Journey Follow-up went out within the window.

    Attributes:
        next_due_at: Their next Due Time, never before the window ends.
        window: The Admin-set window, for the skip reason.
    """

    next_due_at: datetime
    window: timedelta


@dataclass(frozen=True)
class AskAboutFewer:
    """Send the "would you like fewer?" message, then pause until resumed.

    Attributes:
        telegram_chat_id: The User's Telegram chat.
        next_due_at: Their next due time once they resume.
    """

    telegram_chat_id: int
    next_due_at: datetime


@dataclass(frozen=True)
class AskModel:
    """Let the Check-in model pick a Kind and write the message, or skip.

    Attributes:
        kinds: The Check-in Kinds it may pick from.
        telegram_chat_id: The User's Telegram chat.
        next_due_if_sent: Their next due time if this Check-in is sent.
        next_due_if_skipped: Their next due time if it is skipped.
        check_in_now: The Admin's Check in Now it is for; None for a
            scheduled one.
        last_talked_at: When the last message between them was sent; None
            if they never talked.
        recent_follow_ups: The Journey Follow-ups sent or woven in lately,
            newest first, which the Check-in must not ask about again.
        latest_conversation_id: Their newest Conversation, whose last
            Understanding says whether they are overwhelmed; None if they
            never talked.
        curiosity_kinds_for_opener_only: Whether the Kinds that ask a
            Curiosity are offered only for a Promised Topic or Lead to open
            the Check-in, so they may ask no ordinary one.
    """

    kinds: tuple[CheckInKind, ...]
    telegram_chat_id: int
    next_due_if_sent: datetime
    next_due_if_skipped: datetime
    check_in_now: CheckInNowRequest | None = None
    last_talked_at: datetime | None = None
    recent_follow_ups: tuple[JourneyFollowUp, ...] = ()
    latest_conversation_id: UUID | None = None
    curiosity_kinds_for_opener_only: bool = False


CheckInPlan = HoldBack | SkipForDailyLimit | SkipForFollowUp | AskAboutFewer | AskModel


def last_talked_at(facts: CheckInFacts) -> datetime | None:
    """Say when the last message between a User and the Companion was sent.

    Args:
        facts: What is known about the User.

    Returns:
        The time of their newest Conversation's last message; None if they
        never talked.
    """
    conversation = facts.latest_conversation
    return conversation.last_message_at if conversation is not None else None


def decide_check_in(
    facts: CheckInFacts, rules: CheckInRules, now: datetime
) -> CheckInPlan:
    """Decide what to do for a User whose Check-in is due.

    Checked in this order: Check-ins off, paused, Quiet Hours, no Telegram
    Connection, mid-Conversation, a Journey Follow-up within the window, the
    Daily Message Limit, ignored too many, and whether any Kind may be sent.
    Mid-Conversation the User stays due, so a reply may weave the Check-in
    in, until the Conversation could end.
    The next Due Time counts from the one the Check-in was first due at,
    before any hold-back moved it. A waiting Check in Now is decided by
    `decide_check_in_now` instead.

    Args:
        facts: What is known about the User.
        rules: The Admin-set Check-in rules.
        now: The current time.

    Returns:
        Hold back, skip for a Follow-up or the Daily Message Limit, ask about
        fewer, or ask the Check-in model.
    """
    snapshot = facts.snapshot
    settings = snapshot.user.check_ins
    if settings.check_in_now is not None:
        return decide_check_in_now(facts, settings.check_in_now, rules, now)
    current_due_at = settings.next_due_at
    previous_due_at = settings.rhythm_due_at
    if not snapshot.works(Feature.CHECK_INS):
        return HoldBack(HoldBackReason.CHECK_INS_OFF, retry_at=current_due_at)
    if settings.is_paused_at(now):
        return HoldBack(HoldBackReason.PAUSED, retry_at=settings.paused_until)
    if is_in_quiet_hours(settings, snapshot.local_now.time()):
        return HoldBack(
            HoldBackReason.QUIET_HOURS,
            retry_at=quiet_hours_end_after(settings, snapshot.local_now),
        )
    chat_id = facts.telegram_chat_id
    if chat_id is None:
        return HoldBack(HoldBackReason.NO_TELEGRAM_CONNECTION, retry_at=None)
    conversation = facts.latest_conversation
    if conversation is not None and is_open(conversation, now, rules.quiet_gap):
        return HoldBack(
            HoldBackReason.WAITING_TO_BE_WOVEN_IN,
            retry_at=current_due_at,
            until=conversation.last_message_at + rules.quiet_gap,
        )
    gap = rules.frequency_gaps[settings.frequency]
    follow_up = follow_up_within_window(facts.recent_follow_ups, now, rules)
    if follow_up is not None:
        return SkipForFollowUp(
            next_due_at=max(
                next_due_after_decision(previous_due_at, facts.last_sent_at, gap, now),
                follow_up.decided_at + rules.follow_up_window,
            ),
            window=rules.follow_up_window,
        )
    if facts.used_up_daily_message_limit:
        if facts.limit_skip_today:
            return HoldBack(
                HoldBackReason.LIMIT_SKIP_DONE_TODAY, retry_at=current_due_at
            )
        return SkipForDailyLimit(stays_due_at=previous_due_at or now)
    next_due_if_sent = next_due_after_decision(previous_due_at, now, gap, now)
    if facts.ignored_in_a_row >= rules.ignore_threshold:
        return AskAboutFewer(telegram_chat_id=chat_id, next_due_at=next_due_if_sent)
    kinds = kinds_that_may_be_sent(facts, rules)
    if not kinds:
        return HoldBack(HoldBackReason.NO_KIND_TO_SEND, retry_at=current_due_at)
    return AskModel(
        kinds=kinds,
        telegram_chat_id=chat_id,
        next_due_if_sent=next_due_if_sent,
        next_due_if_skipped=next_due_after_decision(
            previous_due_at, facts.last_sent_at, gap, now
        ),
        last_talked_at=last_talked_at(facts),
        recent_follow_ups=facts.recent_follow_ups,
        latest_conversation_id=(conversation.id if conversation is not None else None),
        curiosity_kinds_for_opener_only=curiosity_kinds_for_opener_only(facts, rules),
    )


def follow_up_within_window(
    follow_ups: Sequence[JourneyFollowUp], now: datetime, rules: CheckInRules
) -> JourneyFollowUp | None:
    """Find the newest Journey Follow-up within the window before now.

    Args:
        follow_ups: The User's recent Follow-ups.
        now: The current time.
        rules: Holds the Admin-set window.

    Returns:
        The newest Follow-up decided less than the window ago; None if none.
    """
    within = [
        follow_up
        for follow_up in follow_ups
        if now - follow_up.decided_at < rules.follow_up_window
    ]
    return max(within, key=lambda follow_up: follow_up.decided_at, default=None)


def decide_check_in_now(
    facts: CheckInFacts,
    check_in_now: CheckInNowRequest,
    rules: CheckInRules,
    now: datetime,
) -> CheckInPlan:
    """Decide what to do for a User an Admin asked a Check in Now for.

    It goes past the Feature switch, the pause, Quiet Hours, the half-gap,
    the Daily Message Limit and the Ignore Threshold, straight to the
    Check-in model. Only no Telegram Connection, mid-Conversation and no
    Kind to send hold it back, and the request keeps waiting. Sent or
    skipped, the next Due Time is one frequency gap from now. A Kind that
    starts the Due Journey is never offered, since a Due Journey Check-in
    never goes past Check-ins off, a pause or Quiet Hours.

    Args:
        facts: What is known about the User.
        check_in_now: The Admin's request.
        rules: The Admin-set Check-in rules.
        now: The current time.

    Returns:
        Hold back, or ask the Check-in model.
    """
    settings = facts.snapshot.user.check_ins
    chat_id = facts.telegram_chat_id
    if chat_id is None:
        return HoldBack(HoldBackReason.NO_TELEGRAM_CONNECTION, retry_at=None)
    conversation = facts.latest_conversation
    if conversation is not None and is_open(conversation, now, rules.quiet_gap):
        return HoldBack(
            HoldBackReason.WAITING_TO_BE_WOVEN_IN,
            retry_at=conversation.last_message_at + rules.quiet_gap,
        )
    kinds = tuple(
        kind
        for kind in kinds_that_may_be_sent(facts, rules)
        if not kind.starts_due_journey
    )
    if not kinds:
        return HoldBack(HoldBackReason.NO_KIND_TO_SEND, retry_at=settings.next_due_at)
    next_due_at = now + rules.frequency_gaps[settings.frequency]
    return AskModel(
        kinds=kinds,
        telegram_chat_id=chat_id,
        next_due_if_sent=next_due_at,
        next_due_if_skipped=next_due_at,
        check_in_now=check_in_now,
        last_talked_at=last_talked_at(facts),
        recent_follow_ups=facts.recent_follow_ups,
        latest_conversation_id=(conversation.id if conversation is not None else None),
        curiosity_kinds_for_opener_only=curiosity_kinds_for_opener_only(facts, rules),
    )


def kinds_that_may_be_sent(
    facts: CheckInFacts, rules: CheckInRules
) -> tuple[CheckInKind, ...]:
    """List the Check-in Kinds that may be sent to a due User.

    Photo Kinds are offered only with Shared Photos and Photo Viewing
    working. Kinds that ask a Curiosity are offered only with Curiosities
    working, and either a Promised Topic or Lead to open the Check-in, or
    a Curiosity due and the weekly limit not reached. A Kind that
    starts the Due Journey is kept here; the Check-in service drops it when
    no Journey is due or the User is overwhelmed, which needs their
    Journeys, read only for a User the model is asked for.

    Args:
        facts: What is known about the User.
        rules: The Admin-set Check-in rules.

    Returns:
        The Kinds, in order.
    """
    snapshot = facts.snapshot
    photos_may_be_sent = facts.has_shared_photos and snapshot.works(
        Feature.PHOTO_VIEWING
    )
    curiosity_may_be_asked = snapshot.works(Feature.CURIOSITIES) and (
        facts.has_opener or ordinary_curiosity_may_be_asked(facts, rules)
    )
    return tuple(
        kind
        for kind in rules.kinds
        if (photos_may_be_sent or not kind.sends_shared_photo)
        and (curiosity_may_be_asked or not kind.raises_curiosity)
    )


def curiosity_kinds_for_opener_only(facts: CheckInFacts, rules: CheckInRules) -> bool:
    """Say whether the Kinds that ask a Curiosity are offered only for an opener.

    Args:
        facts: What is known about the User.
        rules: Holds the weekly limit.

    Returns:
        True with a Promised Topic or Lead to open the Check-in and no
        ordinary Curiosity that may be asked.
    """
    return facts.has_opener and not ordinary_curiosity_may_be_asked(facts, rules)


def ordinary_curiosity_may_be_asked(facts: CheckInFacts, rules: CheckInRules) -> bool:
    """Say whether a Check-in may ask one of a due User's ordinary Curiosities.

    Args:
        facts: What is known about the User.
        rules: Holds the weekly limit.

    Returns:
        True with a Curiosity due, Curiosities working and the weekly limit
        not reached.
    """
    return (
        facts.has_due_curiosity
        and facts.snapshot.works(Feature.CURIOSITIES)
        and facts.curiosity_check_ins_this_week < rules.curiosity_check_ins_per_week
    )


def is_in_quiet_hours(settings: CheckInSettings, local_time: time) -> bool:
    """Tell whether a local time falls in a User's quiet hours.

    Quiet hours may run past midnight, e.g. 22:00 until 07:30. When they
    start and end at the same time there are none.

    Args:
        settings: The User's Check-in settings.
        local_time: The time of day where the User is.

    Returns:
        True if it is quiet hours.
    """
    start, end = settings.quiet_hours_start, settings.quiet_hours_end
    if start < end:
        return start <= local_time < end
    if start > end:
        return local_time >= start or local_time < end
    return False


def quiet_hours_end_after(settings: CheckInSettings, local_now: datetime) -> datetime:
    """Work out when the User's quiet hours next end.

    Args:
        settings: The User's Check-in settings.
        local_now: The time where the User is, with their time zone.

    Returns:
        The next time their quiet hours end, after `local_now`, in UTC.
    """
    end_today = datetime.combine(
        local_now.date(), settings.quiet_hours_end, tzinfo=local_now.tzinfo
    )
    if end_today > local_now:
        return end_today.astimezone(UTC)
    end_tomorrow = datetime.combine(
        local_now.date() + timedelta(days=1),
        settings.quiet_hours_end,
        tzinfo=local_now.tzinfo,
    )
    return end_tomorrow.astimezone(UTC)


def next_due_after_check_in(
    frequency: CheckInFrequency,
    frequency_gaps: Mapping[CheckInFrequency, timedelta],
    now: datetime,
) -> datetime:
    """Work out the next due time after a Check-in is sent or skipped.

    Args:
        frequency: The User's frequency.
        frequency_gaps: The fewest time between two Check-ins, per frequency.
        now: When the Check-in was decided.

    Returns:
        One frequency gap later.
    """
    return now + frequency_gaps[frequency]


def next_due_after_decision(
    previous_due_at: datetime | None,
    last_sent_at: datetime | None,
    gap: timedelta,
    now: datetime,
) -> datetime:
    """Work out the next Due Time after a Check-in is sent or skipped.

    It is the first of "previous Due Time + n × gap" still to come, so Due
    Times missed while held back are not made up. It never falls within half
    a gap of the last sent Check-in; one that would is moved to the end of
    that half gap.

    Args:
        previous_due_at: The Due Time this Check-in was first due at; None
            for none, which makes it one gap from now.
        last_sent_at: When the newest sent Check-in was decided, now if this
            one is sent; None if none was sent.
        gap: The User's frequency gap.
        now: When the Check-in was decided.

    Returns:
        The next Due Time.
    """
    if previous_due_at is None:
        due_at = now + gap
    else:
        gaps_passed = max(0, (now - previous_due_at) // gap)
        due_at = previous_due_at + (gaps_passed + 1) * gap
    if last_sent_at is None:
        return due_at
    return max(due_at, last_sent_at + gap / 2)


def retry_after_refusal(decided_at: datetime) -> datetime:
    """Work out when to try again after the chat channel refused a Check-in.

    Args:
        decided_at: When the refused Check-in was decided.

    Returns:
        One retry gap later.
    """
    return decided_at + REFUSED_CHECK_IN_RETRY_GAP


def next_due_after_change(
    before: CheckInSettings,
    after: CheckInSettings,
    frequency_gaps: Mapping[CheckInFrequency, timedelta],
    now: datetime,
) -> datetime | None:
    """Work out the next due time after the User changes their Check-in settings.

    A pause holds a due User back with no due time, or until the pause ends.
    So when the pause changes or ends, a due time the pause set, or one
    already passed, becomes now, and the next tick decides again. A due time
    of now also wins over a tick that read the old one and is holding the
    User back meanwhile.

    Args:
        before: The settings before the change.
        after: The settings after the change, with the old due time.
        frequency_gaps: The fewest time between two Check-ins, per frequency.
        now: The current time.

    Returns:
        None when off; one frequency gap from now when just turned on or the
        frequency changed; now when the pause changed and had set the due
        time or it had passed; otherwise the due time as it was.
    """
    if not after.enabled:
        return None
    if not before.enabled or before.frequency != after.frequency:
        return next_due_after_check_in(after.frequency, frequency_gaps, now)
    pause_changed = (before.paused, before.paused_until) != (
        after.paused,
        after.paused_until,
    )
    pause_set_due_time = before.paused and (
        before.next_due_at is None
        or before.next_due_at == before.paused_until
        or before.next_due_at <= now
    )
    if pause_changed and pause_set_due_time:
        return now
    return after.next_due_at


def next_due_after_quiet_hours_move(
    before: CheckInSettings, time_zone: str | None, now: datetime
) -> datetime | None:
    """Work out the next due time after the User's Quiet Hours or time zone change.

    A User held back by Quiet Hours is due when the old Quiet Hours end. So
    that due time, or one already passed, becomes now, and the next tick
    decides with the new Quiet Hours.

    Args:
        before: The settings before the change.
        time_zone: The User's time zone before the change.
        now: The current time.

    Returns:
        Now if the old Quiet Hours set the due time or it had passed;
        otherwise the due time as it was.
    """
    due_at = before.next_due_at
    if due_at is None:
        return None
    if due_at <= now:
        return now
    old_local_now = local_now(time_zone, now)
    set_by_quiet_hours = is_in_quiet_hours(
        before, old_local_now.time()
    ) and due_at == quiet_hours_end_after(before, old_local_now)
    return now if set_by_quiet_hours else due_at
