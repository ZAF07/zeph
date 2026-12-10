from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.direction_rules import (
    COMMITMENT_FIRST_REASON,
    DUE_NOTE,
    OVERDUE_NOTE,
    DirectionChoice,
    DueFacts,
    ListingFacts,
    commitment_goes_first,
    describe_listed_journey,
    due_journey,
    hold_for_commitment,
    is_overdue,
    journeys_to_list,
    mark_due,
    next_due_count,
)
from companion.core.journey_rules import apply_brush_off, new_journey
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    Direction,
    DirectionRecord,
    Journey,
    JourneyStage,
    Tier,
)

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
TODAY = date(2026, 12, 10)
USER_ID = uuid4()


def understand_journey(due_conversations: int = 0) -> Journey:
    """An unstarted Understand Journey that has been due some Conversations."""
    made = new_journey(USER_ID, uuid4(), JourneyStage.UNDERSTAND, NOW)
    return replace(made, due_conversations=due_conversations)


def record(
    direction: Direction = Direction.CASUAL,
    journey_id: UUID | None = None,
    due_journey_id: UUID | None = None,
) -> DirectionRecord:
    """One reply's Direction record in the Conversation that ended."""
    return DirectionRecord(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=uuid4(),
        message_id=uuid4(),
        direction=direction,
        journey_id=journey_id,
        reason="A reason.",
        turns_held=1,
        drift_count=0,
        asked_director=True,
        made_at=NOW,
        due_journey_id=due_journey_id,
    )


def test_the_count_goes_up_for_a_conversation_it_was_due_in_and_not_worked_on() -> None:
    journey = understand_journey(due_conversations=1)

    records = [record(due_journey_id=journey.id), record(due_journey_id=journey.id)]

    assert next_due_count(journey, records) == 2


def test_the_count_stays_for_a_conversation_it_was_not_due_in() -> None:
    journey = understand_journey(due_conversations=1)
    other = understand_journey()

    assert next_due_count(journey, [record(due_journey_id=other.id)]) == 1
    assert next_due_count(journey, []) == 1


def test_the_count_resets_when_the_journey_is_worked_on() -> None:
    journey = understand_journey(due_conversations=1)

    records = [
        record(due_journey_id=journey.id),
        record(Direction.UNDERSTAND, journey.id, due_journey_id=journey.id),
    ]

    assert next_due_count(journey, records) == 0


def test_the_count_resets_when_the_journey_rests() -> None:
    journey = understand_journey(due_conversations=1)
    rest_for = timedelta(days=3)
    resting = apply_brush_off(apply_brush_off(journey, NOW, rest_for), NOW, rest_for)

    assert next_due_count(resting, [record(due_journey_id=journey.id)]) == 0


def test_a_journey_is_overdue_at_two_conversations() -> None:
    assert not is_overdue(understand_journey(due_conversations=1))
    assert is_overdue(understand_journey(due_conversations=2))
    assert is_overdue(understand_journey(due_conversations=3))


def test_an_overdue_due_journey_is_marked_overdue_for_the_director() -> None:
    journey = understand_journey(due_conversations=2)
    listed = journeys_to_list(
        [journey], ListingFacts(names={}), Tier.ACT, NOW, False, None
    )

    [item] = mark_due(listed, journey.id, overdue=True)

    shown = describe_listed_journey(item)
    assert DUE_NOTE in shown
    assert OVERDUE_NOTE in shown


def test_a_due_journey_not_overdue_has_no_overdue_note() -> None:
    journey = understand_journey(due_conversations=1)
    listed = journeys_to_list(
        [journey], ListingFacts(names={}), Tier.ACT, NOW, False, None
    )

    [item] = mark_due(listed, journey.id)

    assert OVERDUE_NOTE not in describe_listed_journey(item)


def commitment(
    ask_by: date | None,
    aim: CuriosityAim = CuriosityAim.COMMITMENT,
    state: CuriosityState = CuriosityState.WAITING,
    not_before: date | None = None,
) -> Curiosity:
    """A Curiosity with an "ask by" day."""
    return Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question="Did you call your mum?",
        why="They said they would call her today.",
        not_before=not_before,
        sensitivity=CuriositySensitivity.LOW,
        state=state,
        created_at=NOW - timedelta(days=1),
        aim=aim,
        not_after=ask_by,
    )


def test_a_commitment_follow_up_to_ask_by_today_goes_first() -> None:
    assert commitment_goes_first([commitment(TODAY)], TODAY)


def test_other_curiosities_and_later_days_do_not_go_first() -> None:
    assert not commitment_goes_first([commitment(TODAY + timedelta(days=1))], TODAY)
    assert not commitment_goes_first([commitment(None)], TODAY)
    assert not commitment_goes_first(
        [commitment(TODAY, aim=CuriosityAim.LIFE_MAP)], TODAY
    )
    assert not commitment_goes_first([commitment(TODAY, aim=CuriosityAim.GUESS)], TODAY)


def test_a_commitment_follow_up_already_raised_does_not_go_first() -> None:
    assert not commitment_goes_first(
        [commitment(TODAY, state=CuriosityState.RAISED)], TODAY
    )


def test_a_commitment_follow_up_not_yet_askable_does_not_go_first() -> None:
    assert not commitment_goes_first(
        [commitment(TODAY, not_before=TODAY + timedelta(days=1))], TODAY
    )


def test_no_journey_is_due_while_a_commitment_follow_up_goes_first() -> None:
    journey = understand_journey()
    listed = journeys_to_list(
        [journey], ListingFacts(names={}), Tier.ACT, NOW, False, None
    )

    assert due_journey([journey], listed, DueFacts({}, 5), NOW) == journey.id
    assert (
        due_journey([journey], listed, DueFacts({}, 5, commitment_first=True), NOW)
        is None
    )


def test_a_pick_of_another_journey_goes_casual_while_a_commitment_goes_first() -> None:
    journey = understand_journey()
    picked = DirectionChoice(Direction.UNDERSTAND, journey.id, "An Opening.")

    held = hold_for_commitment(picked, None, commitment_first=True)

    assert (held.direction, held.journey_id, held.reason) == (
        Direction.CASUAL,
        None,
        COMMITMENT_FIRST_REASON,
    )
    assert hold_for_commitment(picked, None, commitment_first=False) == picked


def test_holding_the_current_journey_or_a_direct_ask_is_kept() -> None:
    journey = understand_journey()
    holding = DirectionChoice(Direction.UNDERSTAND, journey.id, "Holding it.")
    current = record(Direction.UNDERSTAND, journey.id)
    direct_ask = DirectionChoice(Direction.ACT, None, "Asks for help.", direct_ask=True)

    assert hold_for_commitment(holding, current, commitment_first=True) == holding
    assert hold_for_commitment(direct_ask, None, commitment_first=True) == direct_ask
