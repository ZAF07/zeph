from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.direction_rules import (
    KEPT_DRIFTING_REASON,
    OVERWHELMED_REASON,
    DirectionChoice,
    DueFacts,
    ListingFacts,
    decide_drift,
    describe_held_journey_for_director,
    due_journey,
    hold_for_commitment,
    journeys_to_list,
    ongoing_journey_id,
    pick_held_journey_id,
)
from companion.core.held_journeys import (
    AnsweredAsk,
    answered_on_journey,
    describe_held_journey_for_casual_planner,
)
from companion.core.journey_rules import new_journey, schedule_step, start_step
from companion.core.models import (
    ConversationMessage,
    Direction,
    JourneyStage,
    JourneyStepName,
    MessageDirection,
    MessageKind,
    StagePlan,
    StagePlanForm,
    Tier,
)
from tests.test_direction_rules import listed, record

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
USER_ID = uuid4()
CONVERSATION_ID = uuid4()


def casual(reason: str = OVERWHELMED_REASON) -> DirectionChoice:
    """A Casual choice."""
    return DirectionChoice(Direction.CASUAL, None, reason)


def test_going_casual_because_they_are_upset_holds_the_current_journey() -> None:
    items = listed(JourneyStage.UNDERSTAND)
    current = record(Direction.UNDERSTAND, items[0].journey_id, held=15)

    held = pick_held_journey_id(casual(), current, [], upset=True)

    assert held == items[0].journey_id


def test_a_journey_already_held_stays_held_while_they_are_still_upset() -> None:
    journey_id = uuid4()
    current = replace(record(Direction.CASUAL, None), held_journey_id=journey_id)

    assert pick_held_journey_id(casual(), current, [], upset=True) == journey_id


def test_a_calm_casual_reply_keeps_the_hold_while_the_journey_is_listed() -> None:
    items = listed(JourneyStage.UNDERSTAND)
    current = replace(
        record(Direction.CASUAL, None), held_journey_id=items[0].journey_id
    )

    kept = pick_held_journey_id(casual("A light reply."), current, items, upset=False)
    gone = pick_held_journey_id(casual("A light reply."), current, [], upset=False)

    assert kept == items[0].journey_id
    assert gone is None


def test_going_back_to_a_journey_ends_the_hold() -> None:
    items = listed(JourneyStage.UNDERSTAND)
    current = replace(
        record(Direction.CASUAL, None), held_journey_id=items[0].journey_id
    )
    back = DirectionChoice(Direction.UNDERSTAND, items[0].journey_id, "Back to it.")

    assert pick_held_journey_id(back, current, items, upset=False) is None


def test_the_director_going_casual_off_a_journey_holds_nothing() -> None:
    items = listed(JourneyStage.UNDERSTAND)
    current = record(Direction.UNDERSTAND, items[0].journey_id)

    by_director = pick_held_journey_id(
        casual("They want to stop."), current, items, False
    )
    kept_drifting = pick_held_journey_id(
        casual(KEPT_DRIFTING_REASON), current, items, False
    )

    assert by_director is None
    assert kept_drifting is None


def test_a_held_journey_counts_as_the_ongoing_one() -> None:
    journey_id = uuid4()
    on_it = record(Direction.UNDERSTAND, journey_id)
    holding = replace(record(Direction.CASUAL, None), held_journey_id=journey_id)

    assert ongoing_journey_id(on_it) == journey_id
    assert ongoing_journey_id(holding) == journey_id
    assert ongoing_journey_id(record(Direction.CASUAL, None)) is None
    assert ongoing_journey_id(None) is None


def test_the_held_journey_is_due_even_after_a_natural_stop() -> None:
    made = new_journey(USER_ID, uuid4(), JourneyStage.UNDERSTAND, NOW)
    held = start_step(made, made.steps[0].id, NOW)
    older = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW - timedelta(days=9))
    other = start_step(older, older.steps[0].id, NOW)
    journeys = [other, held]
    items = journeys_to_list(
        journeys, ListingFacts(names={}), Tier.ACT, NOW, False, held.id
    )

    stopped = due_journey(
        journeys,
        items,
        DueFacts({}, 5, natural_stop=True, held_journey_id=held.id),
        NOW,
    )
    first = due_journey(journeys, items, DueFacts({}, 5, held_journey_id=held.id), NOW)
    without = due_journey(journeys, items, DueFacts({}, 5, natural_stop=True), NOW)

    assert stopped == held.id
    assert first == held.id
    assert without is None


def test_a_held_journey_waiting_for_an_agreed_time_is_not_due() -> None:
    made = new_journey(USER_ID, uuid4(), JourneyStage.UNDERSTAND, NOW)
    held = schedule_step(made, made.steps[0].id, NOW + timedelta(days=1), NOW)
    items = journeys_to_list(
        [held], ListingFacts(names={}), Tier.ACT, NOW, False, held.id
    )

    assert (
        due_journey([held], items, DueFacts({}, 5, held_journey_id=held.id), NOW)
        is None
    )


def test_a_direct_ask_is_never_held() -> None:
    journey_id = uuid4()
    current = replace(record(Direction.ACT, journey_id), direct_ask=True)

    assert pick_held_journey_id(casual(), current, [], upset=True) is None


def test_a_commitment_follow_up_lets_the_held_journey_be_picked() -> None:
    items = listed(JourneyStage.UNDERSTAND)
    current = replace(
        record(Direction.CASUAL, None), held_journey_id=items[0].journey_id
    )
    back = DirectionChoice(Direction.UNDERSTAND, items[0].journey_id, "Back to it.")

    assert hold_for_commitment(back, current, commitment_first=True) == back


def test_going_back_to_a_held_journey_is_no_drift() -> None:
    items = listed(JourneyStage.UNDERSTAND)
    current = replace(
        record(Direction.CASUAL, None), held_journey_id=items[0].journey_id
    )
    back = DirectionChoice(
        Direction.UNDERSTAND, items[0].journey_id, "Back to it.", drift=True
    )

    decision = decide_drift(back, current, [current], items, limit=2)

    assert not decision.counted
    assert decision.drift_count == 0


def test_the_director_is_told_the_held_journey_was_paused_because_they_were_upset() -> (
    None
):
    items = listed(JourneyStage.UNDERSTAND, JourneyStage.REFLECT)

    note = describe_held_journey_for_director(items[1].journey_id, items)

    assert "[2] Journey 2" in note
    assert "upset" in note
    assert describe_held_journey_for_director(uuid4(), items) == ""
    assert describe_held_journey_for_director(None, items) == ""


def message(text: str, incoming: bool) -> ConversationMessage:
    """A saved text in the Conversation."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=CONVERSATION_ID,
        direction=MessageDirection.INCOMING if incoming else MessageDirection.OUTGOING,
        kind=MessageKind.TEXT,
        content=text,
        sent_at=NOW,
    )


def plan(journey_id: UUID, message_id: UUID, aim: str) -> StagePlan:
    """An Explore it together Stage Plan made for a User message."""
    return StagePlan(
        id=uuid4(),
        user_id=USER_ID,
        journey_id=journey_id,
        conversation_id=CONVERSATION_ID,
        message_id=message_id,
        step=JourneyStepName.EXPLORE_TOGETHER,
        form=StagePlanForm(step_aim=aim),
        made_at=NOW,
    )


def test_each_ask_on_the_journey_is_paired_with_what_they_answered() -> None:
    journey_id = uuid4()
    first = message("they never check in after", True)
    heard = message("always you starting it, huh", False)
    asked = message("what would you want them to give you?", False)
    answer = message("just to feel like I matter to them", True)
    more = message("you know?", True)
    second_asked = message("that makes sense", False)
    upset = message("so fucked yo", True)
    messages = [first, heard, asked, answer, more, second_asked, upset]
    plans = [
        plan(journey_id, first.id, "Ask what they want the catch-ups to give them."),
        plan(uuid4(), answer.id, "Another Journey's ask."),
        plan(journey_id, more.id, "Check the point fits."),
    ]

    answered = answered_on_journey(journey_id, plans, messages)

    assert answered == [
        AnsweredAsk(
            "Ask what they want the catch-ups to give them.",
            "just to feel like I matter to them / you know?",
        ),
        AnsweredAsk("Check the point fits.", "so fucked yo"),
    ]


def test_long_asks_and_answers_are_cut_short() -> None:
    journey_id = uuid4()
    first = message("they never check in", True)
    asked = message("what do you want?", False)
    answer = message("a" * 500, True)

    [answered] = answered_on_journey(
        journey_id, [plan(journey_id, first.id, "b" * 500)], [first, asked, answer]
    )

    assert answered == AnsweredAsk("b" * 160, "a" * 200)


def test_the_casual_planner_note_names_the_open_step_and_what_they_answered() -> None:
    note = describe_held_journey_for_casual_planner(
        "Friends who pull back",
        JourneyStage.UNDERSTAND,
        JourneyStepName.EXPLORE_TOGETHER,
        [AnsweredAsk("Ask what they want from friends.", "to feel I matter")],
    )

    assert "Friends who pull back" in note
    assert "Understand" in note
    assert "Explore it together" in note
    assert '- Ask what they want from friends. They said: "to feel I matter"' in note
    assert "don't ask again" in note.lower()


def test_the_casual_planner_note_without_answers_says_so() -> None:
    note = describe_held_journey_for_casual_planner(
        "Friends who pull back",
        JourneyStage.UNDERSTAND,
        JourneyStepName.EXPLORE_TOGETHER,
        [],
    )

    assert "None in this Conversation." in note
