from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.curiosity_pace import brush_offs_in_a_row, may_offer_curiosity
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    ThreadReaction,
)

NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
BRUSH_OFFS_TO_BACK_OFF = 2
THIS_CONVERSATION = uuid4()
EARLIER_CONVERSATION = uuid4()
ENGAGED = ThreadReaction.ENGAGED
BRUSHED_OFF = ThreadReaction.BRUSHED_OFF
ASKED_TO_DROP = ThreadReaction.ASKED_TO_DROP


def raised(
    reaction: ThreadReaction | None,
    ago: timedelta = timedelta(hours=1),
    conversation_id: UUID = EARLIER_CONVERSATION,
) -> Curiosity:
    """A Curiosity raised some time ago, taken as given."""
    return Curiosity(
        id=uuid4(),
        user_id=uuid4(),
        question="How did the presentation go?",
        why="They were nervous.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.RAISED,
        created_at=NOW - ago - timedelta(days=1),
        aim=CuriosityAim.LOOK_BACK,
        raised_at=NOW - ago,
        raised_conversation_id=conversation_id,
        reaction=reaction,
    )


def test_brush_offs_in_a_row_stop_at_the_newest_engaged_answer() -> None:
    newest, older = raised(BRUSHED_OFF), raised(ASKED_TO_DROP)

    streak = brush_offs_in_a_row([newest, older, raised(ENGAGED), raised(BRUSHED_OFF)])

    assert streak == [newest, older]


def test_a_curiosity_whose_reaction_is_unknown_neither_counts_nor_breaks_a_streak() -> (
    None
):
    newest, older = raised(BRUSHED_OFF), raised(BRUSHED_OFF)

    assert brush_offs_in_a_row([newest, raised(None), older]) == [newest, older]


def test_with_nothing_raised_before_a_curiosity_may_be_offered() -> None:
    assert may_offer_curiosity([], THIS_CONVERSATION, BRUSH_OFFS_TO_BACK_OFF)


def test_a_curiosity_may_be_offered_right_after_the_last_one() -> None:
    history = [raised(ENGAGED, ago=timedelta(minutes=1))]

    assert may_offer_curiosity(history, THIS_CONVERSATION, BRUSH_OFFS_TO_BACK_OFF)


def test_after_the_set_brush_offs_in_a_row_none_is_offered_for_the_rest_of_it() -> None:
    history = [
        raised(BRUSHED_OFF, conversation_id=THIS_CONVERSATION),
        raised(BRUSHED_OFF, ago=timedelta(days=1)),
    ]

    assert not may_offer_curiosity(history, THIS_CONVERSATION, BRUSH_OFFS_TO_BACK_OFF)


def test_one_brush_off_short_of_the_set_number_does_not_back_off() -> None:
    history = [raised(BRUSHED_OFF, conversation_id=THIS_CONVERSATION)]

    assert may_offer_curiosity(history, THIS_CONVERSATION, BRUSH_OFFS_TO_BACK_OFF)


def test_the_next_conversation_after_backing_off_may_offer_one_at_once() -> None:
    history = [
        raised(BRUSHED_OFF, ago=timedelta(minutes=10)),
        raised(BRUSHED_OFF, ago=timedelta(minutes=20)),
    ]

    assert may_offer_curiosity(history, THIS_CONVERSATION, BRUSH_OFFS_TO_BACK_OFF)


def test_one_engaged_answer_ends_the_backing_off() -> None:
    history = [
        raised(ENGAGED, conversation_id=THIS_CONVERSATION),
        raised(BRUSHED_OFF, conversation_id=THIS_CONVERSATION),
        raised(BRUSHED_OFF, conversation_id=THIS_CONVERSATION),
    ]

    assert may_offer_curiosity(history, THIS_CONVERSATION, BRUSH_OFFS_TO_BACK_OFF)


def test_a_changed_subject_neither_counts_as_a_brush_off_nor_ends_a_run() -> None:
    newest, older = raised(BRUSHED_OFF), raised(BRUSHED_OFF)
    changed = raised(ThreadReaction.CHANGED_SUBJECT)

    streak = brush_offs_in_a_row([newest, changed, older, raised(ENGAGED)])
    only_changes = brush_offs_in_a_row(
        [changed, raised(ThreadReaction.CHANGED_SUBJECT)]
    )

    assert streak == [newest, older]
    assert only_changes == []
