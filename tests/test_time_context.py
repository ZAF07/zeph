from datetime import UTC, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from companion.core.check_ins import (
    describe_check_in,
    describe_due_curiosities_for_check_in,
)
from companion.core.curiosities import (
    DueCuriosities,
    NumberedCuriosity,
    describe_due_curiosities,
)
from companion.core.models import (
    ChatLine,
    ChatRole,
    CheckInKind,
    ConversationMessage,
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    MessageDirection,
    MessageKind,
    ReplyPart,
    User,
)
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.response_composition import (
    link_to_texts,
    numbered_message_line,
    split_into_messages,
    to_chat_history,
    write_instructions,
)

SINGAPORE = "Asia/Singapore"
CONVERSATION_ID = uuid4()
LAST_NIGHT = datetime(2026, 11, 28, 13, 40, tzinfo=UTC)
NOON_TODAY = datetime(2026, 11, 29, 4, 0, tzinfo=UTC)


def saved(
    direction: MessageDirection, content: str, sent_at: datetime
) -> ConversationMessage:
    """Build a saved text message in the Conversation."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=CONVERSATION_ID,
        direction=direction,
        kind=MessageKind.TEXT,
        content=content,
        sent_at=sent_at,
    )


def a_user() -> User:
    """Build a User who lives in Singapore."""
    return User(
        id=uuid4(),
        auth_id="auth-1",
        email=None,
        created_at=LAST_NIGHT,
        name="Sam",
        time_zone=SINGAPORE,
    )


def a_curiosity() -> Curiosity:
    """Build a waiting Curiosity saved last night."""
    return Curiosity(
        id=uuid4(),
        user_id=uuid4(),
        question="How did the interview go?",
        why="It was on Friday.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.WAITING,
        created_at=LAST_NIGHT,
        aim=CuriosityAim.LOOK_BACK,
    )


def curiosity_kind() -> CheckInKind:
    """Build a Check-in Kind that asks a Curiosity."""
    return CheckInKind(
        id=uuid4(),
        name="Something I've been wondering",
        description="Asks one thing.",
        sort_order=1,
        raises_curiosity=True,
    )


EARLIER = [
    saved(MessageDirection.INCOMING, "off to bed", LAST_NIGHT),
    saved(MessageDirection.OUTGOING, "sleep well", LAST_NIGHT),
]
LATEST = [
    saved(MessageDirection.INCOMING, "lunch was great", NOON_TODAY),
    saved(MessageDirection.INCOMING, "back to work now", NOON_TODAY),
]


def test_the_replys_chat_history_says_when_each_message_was_sent() -> None:
    history = to_chat_history(EARLIER, SINGAPORE, with_times=True)

    assert history == [
        ChatLine(role=ChatRole.USER, text="[28 Nov 2026 21:40] off to bed"),
        ChatLine(role=ChatRole.COMPANION, text="[28 Nov 2026 21:40] sleep well"),
    ]


def test_the_message_being_answered_says_when_each_text_was_sent() -> None:
    assert numbered_message_line(LATEST[:1], SINGAPORE).text == (
        "[29 Nov 2026 12:00] lunch was great"
    )
    assert numbered_message_line(LATEST, SINGAPORE).text == (
        "[1] [29 Nov 2026 12:00] lunch was great\n"
        "[2] [29 Nov 2026 12:00] back to work now"
    )


def test_a_time_stamp_the_reply_copied_never_reaches_the_user() -> None:
    reply = "[29 Nov 2026 12:01] glad to hear it\n\n[29 Nov 2026 12:01] [re 1] yum"

    assert link_to_texts(split_into_messages(reply), []) == [
        ReplyPart("glad to hear it"),
        ReplyPart("yum"),
    ]


def test_the_reply_is_told_the_time_where_the_user_is_now() -> None:
    instructions = write_instructions(
        voice="You are Zeph.",
        response_prompt="Reply in short texts.",
        boundaries=[],
        asked_now=[],
        guidance="",
        memory="",
        optional_extras=[],
        time_now="Sunday 29 Nov 2026, 12:00",
    )

    assert instructions.for_this_message.startswith(
        "Time where they are now: Sunday 29 Nov 2026, 12:00."
    )
    assert "Time where they are now" not in instructions.fixed


def test_the_recent_messages_say_when_each_message_was_sent() -> None:
    recent = RecentMessages(CONVERSATION_ID, [*EARLIER, *LATEST])

    described = describe_recent_messages(recent, SINGAPORE)

    assert "[28 Nov 2026 21:40] Person: off to bed" in described
    assert "[28 Nov 2026 21:40] Companion: sleep well" in described
    assert described.endswith(
        "Latest message:\n"
        "[29 Nov 2026 12:00] Person: lunch was great\n"
        "[29 Nov 2026 12:00] Person: back to work now"
    )


def test_a_check_in_is_told_the_full_day_and_time_and_when_they_last_talked() -> None:
    described = describe_check_in(
        a_user(),
        [curiosity_kind()],
        NOON_TODAY.astimezone(ZoneInfo(SINGAPORE)),
        LAST_NIGHT,
        recent="None.",
        memory="",
    )

    assert "Their local time: Sunday 29 Nov 2026, 12:00\n" in described
    assert "When you last talked: 28 Nov 2026 21:40\n" in described


def test_a_check_in_for_a_user_who_never_talked_says_so() -> None:
    described = describe_check_in(
        a_user(),
        [curiosity_kind()],
        NOON_TODAY.astimezone(ZoneInfo(SINGAPORE)),
        None,
        recent="None.",
        memory="",
    )

    assert "When you last talked: never\n" in described


def test_a_check_in_sees_when_each_curiosity_was_saved() -> None:
    described = describe_due_curiosities_for_check_in(
        [curiosity_kind()], [a_curiosity()], SINGAPORE
    )

    assert described.endswith(
        "1. How did the interview go? Why: It was on Friday. "
        "Sensitivity: low. Saved 28 Nov 2026 21:40."
    )


def test_the_casual_planner_sees_the_day_and_time_each_curiosity_was_saved() -> None:
    due = DueCuriosities(
        offered=(NumberedCuriosity(1, a_curiosity()),),
        raised_here=0,
        per_conversation=1,
        per_reply=1,
    )

    assert describe_due_curiosities(due, SINGAPORE, NOON_TODAY.date()).endswith(
        "Saved 28 Nov 2026 21:40."
    )


def test_stamped_lines_on_single_newlines_are_split_into_texts() -> None:
    reply = "[1 Dec 2026 19:48] First text.\n[1 Dec 2026 19:48] Second text."

    assert link_to_texts(split_into_messages(reply), []) == [
        ReplyPart("First text."),
        ReplyPart("Second text."),
    ]


def test_a_time_stamp_copied_mid_text_never_reaches_the_user() -> None:
    reply = (
        "Fair — I was being vague. Let me say it plainer.[10 Dec 2026 17:44] "
        "You said two things back to back."
    )

    assert link_to_texts(split_into_messages(reply), []) == [
        ReplyPart(
            "Fair — I was being vague. Let me say it plainer. "
            "You said two things back to back."
        ),
    ]


def test_a_short_time_stamp_copied_mid_text_is_taken_out() -> None:
    reply = "See you then [17:44] then we talk."

    assert link_to_texts(split_into_messages(reply), []) == [
        ReplyPart("See you then then we talk."),
    ]


def test_brackets_that_are_not_time_stamps_stay_mid_text() -> None:
    reply = "Read [this](https://example.com) and [the other one] later."

    assert link_to_texts(split_into_messages(reply), []) == [
        ReplyPart("Read [this](https://example.com) and [the other one] later."),
    ]
