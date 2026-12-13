import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from companion.core.direction_rules import (
    FAILED_CASUAL_REASON,
    FAILED_KEEP_REASON,
    KEPT_ON_JOURNEY_REASON,
    NO_JOURNEY_REASON,
    OVERWHELMED_REASON,
    SAFEGUARD_REASON,
    DirectionChoice,
    ListedJourney,
    ListingFacts,
    describe_listed_journey,
    fallback_choice,
    handoff_choice,
    hold_on_journey_talk,
    journeys_to_list,
    read_director_choice,
    skip_reason,
    turns_held,
)
from companion.core.journey_rules import (
    apply_brush_off,
    apply_no,
    new_journey,
    next_step,
    reach_step,
    schedule_step,
    start_step,
    understand_journey,
)
from companion.core.models import (
    DirectAskRecord,
    Direction,
    DirectionRecord,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    Tier,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
REST = timedelta(days=3)
USER_ID = uuid4()


def started(stage: JourneyStage) -> Journey:
    """A Journey of the stage with its first step in progress."""
    journey = new_journey(USER_ID, uuid4(), stage, NOW)
    return start_step(journey, journey.steps[0].id, NOW)


def understand() -> Journey:
    """A Formulation's Understand Journey at Explore, not started."""
    return new_journey(USER_ID, uuid4(), JourneyStage.UNDERSTAND, NOW)


def listed_ids(
    journeys: list[Journey],
    tier: Tier = Tier.ACT,
    cap_reached: bool = False,
    current_journey_id: UUID | None = None,
    facts: ListingFacts | None = None,
) -> list[UUID]:
    """The IDs of the Journeys the Director may pick."""
    return [
        item.journey_id
        for item in journeys_to_list(
            journeys,
            facts or ListingFacts(names={}),
            tier,
            NOW,
            cap_reached,
            current_journey_id,
        )
    ]


def record(
    direction: Direction, journey_id: UUID | None, held: int = 1
) -> DirectionRecord:
    """A Direction record for the current reply."""
    return DirectionRecord(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=uuid4(),
        message_id=uuid4(),
        direction=direction,
        journey_id=journey_id,
        reason="Earlier reason.",
        turns_held=held,
        drift_count=0,
        asked_director=True,
        made_at=NOW,
    )


def listed(*stages: JourneyStage) -> list[ListedJourney]:
    """Listed Journeys of the stages, numbered from 1."""
    return [
        ListedJourney(
            number=number,
            journey_id=uuid4(),
            name=f"Journey {number}",
            stage=stage,
            step=JourneyStepName.MEANING,
            status=JourneyStatus.ACTIVE,
            awaits_invitation=False,
        )
        for number, stage in enumerate(stages, start=1)
    ]


def test_overwhelmed_skips_the_call_before_anything_else() -> None:
    assert skip_reason(True, True, listed(JourneyStage.REFLECT)) == OVERWHELMED_REASON


def test_the_safeguard_set_off_in_the_conversation_skips_the_call() -> None:
    assert skip_reason(False, True, listed(JourneyStage.REFLECT)) == SAFEGUARD_REASON


def test_no_journey_to_pick_skips_the_call() -> None:
    assert skip_reason(False, False, []) == NO_JOURNEY_REASON


def test_a_journey_to_pick_asks_the_director() -> None:
    assert skip_reason(False, False, listed(JourneyStage.REFLECT)) is None


def test_a_formulations_understand_journey_is_listed_without_an_invitation() -> None:
    journey = understand()

    assert listed_ids([journey], tier=Tier.UNDERSTAND) == [journey.id]


def test_a_stage_above_the_tier_is_never_listed() -> None:
    reflect = started(JourneyStage.REFLECT)
    act = started(JourneyStage.ACT)

    assert listed_ids([reflect, act], tier=Tier.REFLECT) == [reflect.id]
    assert listed_ids([reflect, act], tier=Tier.UNDERSTAND) == []


def test_a_journey_paused_by_no_is_never_listed() -> None:
    paused = apply_no(started(JourneyStage.REFLECT), NOW, timedelta(days=14))
    assert paused is not None

    assert listed_ids([paused]) == []


def test_an_ended_journey_is_never_listed() -> None:
    journey = started(JourneyStage.REFLECT)
    ended = replace(journey, status=JourneyStatus.ENDED)

    assert listed_ids([ended]) == []


def test_a_reflect_or_act_journey_not_started_is_listed_as_invited() -> None:
    reflect = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW)
    act = new_journey(USER_ID, uuid4(), JourneyStage.ACT, NOW)

    items = journeys_to_list(
        [reflect, act], ListingFacts({}), Tier.ACT, NOW, False, None
    )

    assert [(item.journey_id, item.awaits_invitation) for item in items] == [
        (reflect.id, True),
        (act.id, True),
    ]


def test_a_journey_paused_by_brush_offs_is_listed_as_paused() -> None:
    journey = started(JourneyStage.REFLECT)
    paused = apply_brush_off(apply_brush_off(journey, NOW, REST), NOW, REST)

    [item] = journeys_to_list([paused], ListingFacts({}), Tier.ACT, NOW, False, None)

    assert item.status == JourneyStatus.PAUSED


def test_over_the_cap_an_unstarted_journey_is_listed_only_if_current_or_due() -> None:
    current = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW)
    other = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW)
    due = new_journey(USER_ID, uuid4(), JourneyStage.ACT, NOW)
    step = next_step(due)
    assert step is not None
    due = schedule_step(due, step.id, NOW - timedelta(minutes=5), NOW)
    carrying_on = started(JourneyStage.REFLECT)

    assert listed_ids(
        [current, other, due, carrying_on],
        cap_reached=True,
        current_journey_id=current.id,
    ) == [current.id, due.id, carrying_on.id]


def test_listed_journeys_are_numbered_with_name_stage_and_flags() -> None:
    journey = understand()
    reached = reach_step(journey, journey.steps[0].id, NOW, None)

    [item] = journeys_to_list(
        [reached],
        ListingFacts({journey.id: "Saying yes first"}),
        Tier.UNDERSTAND,
        NOW,
        False,
        None,
    )

    assert item.number == 1
    assert item.name == "Saying yes first"
    assert item.step == JourneyStepName.SHARE
    assert describe_listed_journey(item) == (
        "[1] Saying yes first: Understand, active."
    )


def test_a_journey_with_no_formulation_gets_a_stand_in_name() -> None:
    journey = new_journey(USER_ID, None, JourneyStage.ACT, NOW)
    journey = start_step(journey, journey.steps[0].id, NOW)

    [item] = journeys_to_list([journey], ListingFacts({}), Tier.ACT, NOW, False, None)

    assert item.name == "A change they want to make"


def test_the_director_may_pick_casual() -> None:
    answer = json.dumps(
        {"direction": "casual", "journey": None, "reason": "Small talk."}
    )

    assert read_director_choice(answer, listed(JourneyStage.REFLECT)) == (
        DirectionChoice(Direction.CASUAL, None, "Small talk.")
    )


def test_the_director_may_pick_a_listed_journey_of_that_stage() -> None:
    journeys = listed(JourneyStage.UNDERSTAND, JourneyStage.REFLECT)
    answer = (
        "```json\n"
        + json.dumps(
            {"direction": "reflect", "journey": 2, "reason": "They raised it."}
        )
        + "\n```"
    )

    assert read_director_choice(answer, journeys) == DirectionChoice(
        Direction.REFLECT, journeys[1].journey_id, "They raised it."
    )


def test_a_journey_not_listed_or_of_another_stage_is_not_read() -> None:
    journeys = listed(JourneyStage.REFLECT)

    for answer in (
        {"direction": "reflect", "journey": 2, "reason": "x"},
        {"direction": "act", "journey": 1, "reason": "x"},
        {"direction": "reflect", "journey": None, "reason": "x"},
        {"direction": "reflect", "journey": True, "reason": "x"},
        {"direction": "explore", "journey": 1, "reason": "x"},
    ):
        assert read_director_choice(json.dumps(answer), journeys) is None
    assert read_director_choice("no json here", journeys) is None


def test_a_failed_call_keeps_the_current_journey_direction_while_listed() -> None:
    journeys = listed(JourneyStage.REFLECT)
    current = record(Direction.REFLECT, journeys[0].journey_id)

    assert fallback_choice(current, journeys) == DirectionChoice(
        Direction.REFLECT, journeys[0].journey_id, FAILED_KEEP_REASON
    )


def test_a_failed_call_goes_casual_when_there_is_nothing_to_keep() -> None:
    journeys = listed(JourneyStage.REFLECT)
    casual = DirectionChoice(Direction.CASUAL, None, FAILED_CASUAL_REASON)

    assert fallback_choice(None, journeys) == casual
    assert fallback_choice(record(Direction.CASUAL, None), journeys) == casual
    assert fallback_choice(record(Direction.REFLECT, uuid4()), journeys) == casual


def test_turns_held_counts_on_while_the_direction_and_journey_stay() -> None:
    journey_id = uuid4()
    current = record(Direction.REFLECT, journey_id, held=2)

    assert turns_held(current, DirectionChoice(Direction.REFLECT, journey_id, "")) == 3
    assert turns_held(current, DirectionChoice(Direction.REFLECT, uuid4(), "")) == 1
    assert turns_held(current, DirectionChoice(Direction.CASUAL, None, "")) == 1
    assert turns_held(None, DirectionChoice(Direction.CASUAL, None, "")) == 1


DIRECT_ASK_ANSWER = json.dumps(
    {"direction": "act", "direct_ask": True, "journey": None, "reason": "Help."}
)


def test_an_act_tier_users_director_is_asked_with_no_journey() -> None:
    assert skip_reason(False, False, [], may_direct_ask=True) is None
    assert skip_reason(True, False, [], may_direct_ask=True) == OVERWHELMED_REASON


def test_a_direct_ask_is_read_only_when_offered() -> None:
    assert read_director_choice(DIRECT_ASK_ANSWER, [], may_direct_ask=True) == (
        DirectionChoice(Direction.ACT, None, "Help.", direct_ask=True)
    )
    assert read_director_choice(DIRECT_ASK_ANSWER, [], may_direct_ask=False) is None


def test_the_another_time_journey_picked_is_a_direct_ask_on_it() -> None:
    another = replace(listed(JourneyStage.UNDERSTAND)[0], direct_ask=True)
    for direction in ("act", "understand"):
        answer = json.dumps({"direction": direction, "journey": 1, "reason": "Yes."})
        assert read_director_choice(answer, [another], may_direct_ask=True) == (
            DirectionChoice(Direction.ACT, another.journey_id, "Yes.", direct_ask=True)
        )


def test_the_another_time_journey_is_listed_only_for_the_act_tier() -> None:
    journey = understand_journey(USER_ID, uuid4(), "They say yes.", NOW)

    assert listed_ids([journey], tier=Tier.ACT) == [journey.id]
    assert listed_ids([journey], tier=Tier.REFLECT) == []


def test_a_failed_call_keeps_a_direct_ask_while_one_may_be_picked() -> None:
    current = replace(record(Direction.ACT, None), direct_ask=True)

    assert fallback_choice(current, [], may_direct_ask=True) == DirectionChoice(
        Direction.ACT, None, FAILED_KEEP_REASON, direct_ask=True
    )
    assert fallback_choice(current, [], may_direct_ask=False).direction == (
        Direction.CASUAL
    )


def ask_record(
    current: DirectionRecord, direction: Direction | None, journey_id: UUID | None
) -> DirectAskRecord:
    """A Direct ask record for the current reply."""
    return DirectAskRecord(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=current.conversation_id,
        message_id=current.message_id,
        act_ask=None,
        step_aim="Offer.",
        next_direction=direction,
        next_journey_id=journey_id,
        made_at=NOW,
    )


def test_the_choice_leads_only_the_very_next_reply() -> None:
    journey_id = uuid4()
    current = replace(record(Direction.ACT, None), direct_ask=True)
    chosen = ask_record(current, Direction.ACT, journey_id)

    choice = handoff_choice(current, chosen)

    assert choice is not None
    assert (choice.direction, choice.journey_id) == (Direction.ACT, journey_id)
    assert handoff_choice(current, ask_record(current, None, None)) is None
    later = replace(current, message_id=uuid4())
    assert handoff_choice(later, chosen) is None
    assert handoff_choice(replace(current, direct_ask=False), chosen) is None


@pytest.mark.parametrize(
    ("leave_reason", "natural_stop", "still_listed", "kept"),
    [
        (None, False, True, True),
        ("declined", False, True, True),
        ("leaving", False, True, False),
        (None, True, True, False),
        (None, False, False, False),
    ],
    ids=[
        "no reason: kept",
        "a reason not on the list: kept",
        "leaving: casual",
        "after a natural stop: casual",
        "journey no longer listed: casual",
    ],
)
def test_going_casual_while_on_a_journey_needs_a_reason(
    leave_reason: str | None, natural_stop: bool, still_listed: bool, kept: bool
) -> None:
    journeys = listed(JourneyStage.UNDERSTAND)
    current = record(Direction.UNDERSTAND, journeys[0].journey_id)
    answer = json.dumps(
        {
            "direction": "casual",
            "journey": None,
            "reason": "Mid-topic.",
            "drift": False,
            "leave_reason": leave_reason,
        }
    )
    picked = read_director_choice(answer, journeys)
    assert picked is not None

    choice = hold_on_journey_talk(
        picked, current, journeys if still_listed else [], natural_stop
    )

    if kept:
        assert choice == DirectionChoice(
            Direction.UNDERSTAND, journeys[0].journey_id, KEPT_ON_JOURNEY_REASON
        )
    else:
        assert choice == picked
