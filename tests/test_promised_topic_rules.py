"""The plain rules of a Promised Topic (moment-to-journey issue 03)."""

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from companion.core.curiosities import (
    CuriosityKeepingContext,
    close_oldest_over_limit,
    plan_curiosity_changes,
)
from companion.core.curiosity_purpose import keep_only_purposeful
from companion.core.direction_rules import (
    DirectionChoice,
    DueFacts,
    hold_for_promised_topic,
    understand_journey_to_start,
)
from companion.core.journey_rules import new_journey
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriositySensitivity,
    CuriosityState,
    Direction,
    DirectionRecord,
    JourneyStage,
    NotNowReason,
    PromisedTopicChoice,
    StagePlanForm,
    ThreadReaction,
)
from companion.core.promised_topics import (
    PROMISED_TOPIC_FIRST_REASON,
    held_too_long_for_something_urgent,
    keep_promise,
    plan_raise_from,
    promised_topic_to_raise,
    read_promised_topic_choice,
    settle_raised_promise,
    wall_clock,
)
from companion.core.stage_planner import HeldBack, plan_or_hold_back

NOW = datetime(2026, 12, 10, 3, 53, tzinfo=UTC)
TODAY = date(2026, 12, 10)
SAID_AT_NIGHT = datetime(2026, 12, 10, 22, 0)
SAID_AFTER_MIDNIGHT = datetime(2026, 12, 11, 1, 0)
FAMILY = "How are you feeling about your daughter and your twin?"
HOLDING_AIM = "Close the thread warmly and ask nothing."


def curiosity(**fields: Any) -> Curiosity:
    """A waiting Curiosity about the family topic, with the given fields set."""
    base = Curiosity(
        id=uuid4(),
        user_id=uuid4(),
        question=FAMILY,
        why="They asked to come back to it.",
        not_before=None,
        sensitivity=CuriositySensitivity.MEDIUM,
        state=CuriosityState.WAITING,
        created_at=NOW,
        aim=CuriosityAim.LOOK_BACK,
    )
    return replace(base, **fields)


def promised(**fields: Any) -> Curiosity:
    """A waiting Promised Topic, with the given fields set."""
    return curiosity(promised=True, **fields)


def keeping_context(
    known: list[Curiosity], raised_here: list[Curiosity], said_at: datetime
) -> CuriosityKeepingContext:
    """What a Conversation end's keeping is checked against."""
    return CuriosityKeepingContext(
        user_id=uuid4(),
        now=NOW,
        today=said_at.date(),
        ask_by_days=timedelta(days=7),
        wait_again=timedelta(days=3),
        known=dict(enumerate(known, start=1)),
        raised_here={item.id for item in raised_here},
        items={},
        threads={},
        said_at=said_at,
    )


def test_tomorrow_said_at_night_is_the_next_date() -> None:
    assert plan_raise_from("tomorrow", None, SAID_AT_NIGHT) == datetime(2026, 12, 11)


def test_tomorrow_said_before_4_am_is_the_same_date() -> None:
    assert plan_raise_from("tomorrow", None, SAID_AFTER_MIDNIGHT) == datetime(
        2026, 12, 11
    )
    assert plan_raise_from("tomorrow", None, datetime(2026, 12, 11, 3, 59)) == datetime(
        2026, 12, 11
    )
    assert plan_raise_from("tomorrow", None, datetime(2026, 12, 11, 4, 0)) == datetime(
        2026, 12, 12
    )


def test_tomorrow_morning_sets_a_time() -> None:
    assert plan_raise_from("tomorrow", "09:00", SAID_AT_NIGHT) == datetime(
        2026, 12, 11, 9, 0
    )
    assert plan_raise_from("tomorrow", "09:00", SAID_AFTER_MIDNIGHT) == datetime(
        2026, 12, 11, 9, 0
    )


def test_tonight_after_work_is_the_same_date_at_that_time() -> None:
    said_at_lunch = datetime(2026, 12, 10, 12, 30)

    assert plan_raise_from("today", "18:30", said_at_lunch) == datetime(
        2026, 12, 10, 18, 30
    )


def test_a_named_day_is_that_date() -> None:
    assert plan_raise_from("2026-12-13", None, SAID_AT_NIGHT) == datetime(2026, 12, 13)


@pytest.mark.parametrize("day", [None, "some other time", "", 3, "2026-12-01"])
def test_a_vague_or_past_day_sets_no_time(day: object) -> None:
    assert plan_raise_from(day, "09:00", SAID_AT_NIGHT) is None


def test_an_odd_time_counts_as_no_time() -> None:
    assert plan_raise_from("tomorrow", "morning", SAID_AT_NIGHT) == datetime(
        2026, 12, 11
    )


def test_the_same_moment_reads_by_the_clock_where_the_user_is() -> None:
    """17:30 UTC is 01:30 the next day in Singapore and 17:30 in London."""
    moment = datetime(2026, 12, 10, 17, 30, tzinfo=UTC)
    in_singapore = wall_clock(moment, "Asia/Singapore")
    in_london = wall_clock(moment, "Europe/London")

    assert in_singapore == datetime(2026, 12, 11, 1, 30)
    assert in_london == datetime(2026, 12, 10, 17, 30)
    assert plan_raise_from("tomorrow", None, in_singapore) == datetime(2026, 12, 11)
    assert plan_raise_from("tomorrow", None, in_london) == datetime(2026, 12, 11)
    assert plan_raise_from("tomorrow", "09:00", in_london) == datetime(
        2026, 12, 11, 9, 0
    )


def test_a_promise_frees_the_curiosity_of_its_days_to_ask() -> None:
    dated = curiosity(not_before=date(2026, 12, 20), not_after=date(2026, 12, 25))

    kept = keep_promise(
        dated, {"promised": True, "raise_day": "tomorrow"}, SAID_AT_NIGHT
    )

    assert kept.promised
    assert kept.raise_from == datetime(2026, 12, 11)
    assert (kept.not_before, kept.not_after) == (None, None)
    assert keep_promise(dated, {"promised": "yes"}, SAID_AT_NIGHT) == dated


def test_a_promised_topic_waits_for_its_time_on_the_users_clock() -> None:
    topic = promised(raise_from=datetime(2026, 12, 11, 9, 0))
    half_past_eight_in_singapore = datetime(2026, 12, 11, 0, 30, tzinfo=UTC).astimezone(
        ZoneInfo("Asia/Singapore")
    )
    nine_in_singapore = half_past_eight_in_singapore + timedelta(minutes=30)

    assert promised_topic_to_raise([topic], [], half_past_eight_in_singapore) is None
    assert promised_topic_to_raise([topic], [], nine_in_singapore) == topic
    assert promised_topic_to_raise([topic], [], datetime(2026, 12, 11, 9, 0)) == topic


def test_a_vague_promised_topic_is_raised_at_the_next_chat() -> None:
    topic = promised()

    assert promised_topic_to_raise([topic], [], datetime(2026, 12, 10, 12, 0)) == topic


def test_the_promised_topic_due_longest_goes_first() -> None:
    later = promised(raise_from=datetime(2026, 12, 11, 9, 0))
    sooner = promised(raise_from=datetime(2026, 12, 10, 9, 0))
    ordinary = curiosity()

    assert (
        promised_topic_to_raise(
            [ordinary, later, sooner], [], datetime(2026, 12, 12, 9, 0)
        )
        == sooner
    )


def test_only_one_promised_topic_is_pushed_per_chat() -> None:
    raised = promised(state=CuriosityState.RAISED)
    another = promised()

    assert (
        promised_topic_to_raise([another], [raised], datetime(2026, 12, 12, 9, 0))
        is None
    )
    assert (
        promised_topic_to_raise(
            [another],
            [curiosity(state=CuriosityState.RAISED)],
            datetime(2026, 12, 12, 9, 0),
        )
        == another
    )


def test_a_plan_can_only_wait_for_a_listed_reason() -> None:
    topic = promised()

    assert read_promised_topic_choice(None, topic) == PromisedTopicChoice.RAISE
    assert read_promised_topic_choice("keep it light", topic) == (
        PromisedTopicChoice.RAISE
    )
    assert read_promised_topic_choice("Not_Today", topic) == (
        PromisedTopicChoice.NOT_TODAY
    )
    assert read_promised_topic_choice("urgent_new_topic", topic) == (
        PromisedTopicChoice.URGENT_NEW_TOPIC
    )
    assert read_promised_topic_choice("they_raised_it", topic) == (
        PromisedTopicChoice.THEY_RAISED_IT
    )
    assert read_promised_topic_choice("not_today", None) is None


def test_a_first_not_today_moves_it_to_the_next_chat() -> None:
    raised = promised(
        state=CuriosityState.RAISED,
        times_raised=3,
        raise_from=datetime(2026, 12, 11),
    )

    settled = settle_raised_promise(raised, ThreadReaction.BRUSHED_OFF, TODAY)

    assert settled.promised
    assert settled.promise_put_offs == 1
    assert settled.state == CuriosityState.WAITING
    assert settled.raise_from is None
    assert promised_topic_to_raise([settled], [], datetime(2026, 12, 12, 8, 0))


def test_a_second_not_now_makes_it_an_ordinary_curiosity() -> None:
    raised = promised(state=CuriosityState.RAISED, promise_put_offs=1)
    wait_until = TODAY + timedelta(days=3)

    settled = settle_raised_promise(raised, ThreadReaction.BRUSHED_OFF, wait_until)

    assert not settled.promised
    assert settled.state == CuriosityState.WAITING
    assert settled.not_before == wait_until


@pytest.mark.parametrize(
    "reaction",
    [
        ThreadReaction.ENGAGED,
        ThreadReaction.CHANGED_SUBJECT,
        ThreadReaction.ASKED_TO_DROP,
    ],
)
def test_a_promised_topic_talked_about_or_dropped_is_no_longer_promised(
    reaction: ThreadReaction,
) -> None:
    raised = promised(state=CuriosityState.RAISED, times_raised=1)

    settled = settle_raised_promise(raised, reaction, TODAY)

    assert not settled.promised
    assert settled.state == CuriosityState.RAISED


def test_a_promised_topic_never_answered_comes_back_at_the_next_chat() -> None:
    raised = promised(state=CuriosityState.RAISED, times_raised=1)

    settled = settle_raised_promise(raised, None, TODAY)

    assert settled.promised
    assert settled.state == CuriosityState.WAITING
    assert settled.promise_put_offs == 1


def test_a_promised_topic_learned_is_no_longer_promised() -> None:
    learned = promised(state=CuriosityState.CLOSED)

    assert not settle_raised_promise(learned, None, TODAY).promised


def test_a_new_promise_starts_with_no_put_offs() -> None:
    put_off = promised(state=CuriosityState.RAISED, promise_put_offs=1)

    kept = keep_promise(put_off, {"promised": True}, SAID_AT_NIGHT)

    assert kept.promise_put_offs == 0
    assert kept.state == CuriosityState.WAITING


def test_something_urgent_holds_it_for_two_replies_in_a_row_at_most() -> None:
    urgent = PromisedTopicChoice.URGENT_NEW_TOPIC

    assert not held_too_long_for_something_urgent([])
    assert not held_too_long_for_something_urgent([urgent])
    assert not held_too_long_for_something_urgent([urgent, None, urgent])
    assert held_too_long_for_something_urgent([None, urgent, urgent])


def test_the_keeping_step_marks_a_new_curiosity_promised() -> None:
    context = keeping_context([], [], SAID_AT_NIGHT)

    changes = plan_curiosity_changes(
        [
            {
                "ask": FAMILY,
                "why": "They asked to continue tomorrow.",
                "promised": True,
                "raise_day": "tomorrow",
                "raise_time": None,
            }
        ],
        context,
    )

    [new] = keep_only_purposeful(changes).added
    assert new.promised
    assert new.raise_from == datetime(2026, 12, 11)
    assert new.aim == CuriosityAim.LOOK_BACK
    assert new.not_after is None


def test_the_keeping_step_marks_a_waiting_curiosity_promised() -> None:
    waiting = curiosity()
    context = keeping_context([waiting], [], SAID_AFTER_MIDNIGHT)

    changes = plan_curiosity_changes(
        [{"curiosity": 1, "promised": True, "raise_day": "tomorrow"}], context
    )

    [updated] = changes.updated
    assert updated.id == waiting.id
    assert updated.promised
    assert updated.raise_from == datetime(2026, 12, 11)


def test_a_new_curiosity_with_no_purpose_is_still_left_out_unless_promised() -> None:
    plain = curiosity(goal=None)
    changes = CuriosityChanges(
        added=[plain, promised(goal=None)], updated=[], reactions={}
    )

    [kept] = keep_only_purposeful(changes).added

    assert kept.promised


def test_a_raised_promised_topic_brushed_off_waits_for_the_next_chat() -> None:
    raised = promised(state=CuriosityState.RAISED, times_raised=1)
    context = keeping_context([raised], [raised], SAID_AT_NIGHT)

    changes = plan_curiosity_changes(
        [{"curiosity": 1, "reaction": "brushed_off"}], context
    )

    [judged] = changes.judged
    assert judged.promised
    assert judged.state == CuriosityState.WAITING


def test_a_raised_promised_topic_is_settled_even_with_no_answer_for_it() -> None:
    brushed_off = promised(
        state=CuriosityState.RAISED,
        times_raised=1,
        reaction=ThreadReaction.BRUSHED_OFF,
    )
    talked_about = promised(
        state=CuriosityState.RAISED, times_raised=1, reaction=ThreadReaction.ENGAGED
    )
    context = keeping_context(
        [brushed_off, talked_about], [brushed_off, talked_about], SAID_AT_NIGHT
    )

    changes = plan_curiosity_changes([], context)

    by_id = {item.id: item for item in changes.judged}
    assert by_id[brushed_off.id].promised
    assert by_id[brushed_off.id].state == CuriosityState.WAITING
    assert not by_id[talked_about.id].promised


def test_a_raised_promised_topic_given_a_new_time_is_promised_again() -> None:
    raised = promised(state=CuriosityState.RAISED, promise_put_offs=1)
    context = keeping_context([raised], [raised], SAID_AT_NIGHT)

    changes = plan_curiosity_changes(
        [
            {
                "curiosity": 1,
                "reaction": "brushed_off",
                "promised": True,
                "raise_day": "tomorrow",
                "raise_time": "09:00",
            }
        ],
        context,
    )

    [judged] = changes.judged
    assert judged.promised
    assert judged.state == CuriosityState.WAITING
    assert judged.raise_from == datetime(2026, 12, 11, 9, 0)


def test_a_waiting_promised_topic_is_never_closed_for_room() -> None:
    oldest = promised()
    newer = curiosity()
    no_changes = CuriosityChanges(added=[curiosity()], updated=[], reactions={})

    changes = close_oldest_over_limit(no_changes, [oldest, newer], limit=2)

    assert [(item.id, item.state) for item in changes.updated] == [
        (newer.id, CuriosityState.CLOSED)
    ]


def direction_record(journey_id: object = None) -> DirectionRecord:
    """A Conversation's latest Direction record, on a Journey or Casual."""
    return DirectionRecord(
        id=uuid4(),
        user_id=uuid4(),
        conversation_id=uuid4(),
        message_id=None,
        direction=Direction.UNDERSTAND if journey_id else Direction.CASUAL,
        journey_id=journey_id,  # type: ignore[arg-type]
        reason="",
        turns_held=1,
        drift_count=0,
        asked_director=True,
        made_at=NOW,
    )


def test_a_pick_that_starts_a_journey_goes_casual_while_a_promised_topic_waits() -> (
    None
):
    pick = DirectionChoice(Direction.UNDERSTAND, uuid4(), "An Opening.")

    held = hold_for_promised_topic(pick, direction_record(), promised_first=True)

    assert held == DirectionChoice(Direction.CASUAL, None, PROMISED_TOPIC_FIRST_REASON)
    assert hold_for_promised_topic(pick, None, promised_first=False) == pick


def test_the_journey_under_way_is_left_to_its_stage_planner() -> None:
    journey_id = uuid4()
    pick = DirectionChoice(Direction.UNDERSTAND, journey_id, "Mid-answer.")

    assert (
        hold_for_promised_topic(pick, direction_record(journey_id), promised_first=True)
        == pick
    )


def test_a_promised_topics_journey_starts_first_when_a_slot_frees() -> None:
    user_id = uuid4()
    most_evidence = new_journey(user_id, uuid4(), JourneyStage.UNDERSTAND, NOW)
    of_the_promise = new_journey(
        user_id, uuid4(), JourneyStage.UNDERSTAND, NOW + timedelta(minutes=1)
    )
    supporting = {most_evidence.id: 5, of_the_promise.id: 1}

    assert (
        understand_journey_to_start(
            [most_evidence, of_the_promise], DueFacts(supporting, 2)
        )
        == most_evidence.id
    )
    assert (
        understand_journey_to_start(
            [most_evidence, of_the_promise],
            DueFacts(
                supporting, 2, promised_journey_ids=frozenset({of_the_promise.id})
            ),
        )
        == of_the_promise.id
    )


def test_a_faded_promised_journey_is_still_skipped() -> None:
    user_id = uuid4()
    faded = new_journey(user_id, uuid4(), JourneyStage.UNDERSTAND, NOW)
    other = new_journey(user_id, uuid4(), JourneyStage.UNDERSTAND, NOW)

    assert (
        understand_journey_to_start(
            [faded, other],
            DueFacts(
                {},
                2,
                faded_journey_ids=frozenset({faded.id}),
                promised_journey_ids=frozenset({faded.id}),
            ),
        )
        == other.id
    )


def scripted(
    *forms: StagePlanForm | None,
) -> tuple[list[str], Callable[[str], StagePlanForm | None]]:
    """A planner call that answers the forms in order and keeps what it was given."""
    given: list[str] = []
    answers = list(forms)

    def ask(description: str) -> StagePlanForm | None:
        given.append(description)
        return answers.pop(0)

    return given, ask


def test_promised_topic_first_holds_the_journey_back_while_one_waits() -> None:
    journey_id = uuid4()
    given, ask = scripted(
        StagePlanForm(
            step_aim=HOLDING_AIM, not_now_reason=NotNowReason.PROMISED_TOPIC_FIRST
        )
    )

    held = plan_or_hold_back(
        ask, "plan it", journey_id, True, False, "A Promised Topic is waiting."
    )

    assert held == HeldBack(journey_id, NotNowReason.PROMISED_TOPIC_FIRST)
    assert given == ["plan it\n\nA Promised Topic is waiting."]


def test_promised_topic_first_with_none_waiting_counts_as_no_reason() -> None:
    journey_id = uuid4()
    made_up = StagePlanForm(
        step_aim=HOLDING_AIM, not_now_reason=NotNowReason.PROMISED_TOPIC_FIRST
    )
    given, ask = scripted(made_up, made_up)

    held = plan_or_hold_back(ask, "plan it", journey_id, True, overwhelmed=False)

    assert held == HeldBack(journey_id, None)
    assert len(given) == 2
