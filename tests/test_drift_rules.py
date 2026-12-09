import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.direction_rules import (
    FOLLOW_UP_REASON,
    KEPT_DRIFTING_REASON,
    DirectionChoice,
    DriftAction,
    ListingFacts,
    decide_drift,
    describe_listed_journey,
    drift_action,
    drift_count_on,
    follow_up_direction,
    journeys_to_list,
    read_director_choice,
)
from companion.core.journey_rules import new_journey, next_step, schedule_step
from companion.core.models import (
    Direction,
    DirectionRecord,
    JourneyFollowUp,
    JourneyStage,
    Tier,
)
from tests.test_direction_rules import listed, record, started

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
LIMIT = 2


def on_journey(
    journey_id: UUID | None,
    drift_count: int = 0,
    drifted: bool = False,
    direction: Direction = Direction.REFLECT,
) -> DirectionRecord:
    """A Direction record on a Journey, with its drift count."""
    return replace(
        record(direction, journey_id),
        drift_count=drift_count,
        drifted=drifted,
    )


def held(journey_id: UUID, drift: bool) -> DirectionChoice:
    """The Director holding a Reflect Journey, saying whether it was a Drift."""
    return DirectionChoice(Direction.REFLECT, journey_id, "Still on it.", drift=drift)


def test_the_director_says_whether_the_latest_message_is_a_drift() -> None:
    journeys = listed(JourneyStage.REFLECT)
    answer = {"direction": "reflect", "journey": 1, "reason": "Off topic."}

    drifted = read_director_choice(json.dumps({**answer, "drift": True}), journeys)
    not_said = read_director_choice(json.dumps(answer), journeys)

    assert drifted is not None and drifted.drift
    assert not_said is not None and not not_said.drift


def test_the_drift_count_is_carried_by_the_latest_record_on_that_journey() -> None:
    journey_id = uuid4()
    earlier = [
        on_journey(journey_id, drift_count=1),
        on_journey(None, direction=Direction.CASUAL),
        on_journey(uuid4(), drift_count=3),
    ]

    assert drift_count_on(journey_id, earlier, LIMIT) == 1
    assert drift_count_on(uuid4(), earlier, LIMIT) == 0


def test_a_count_past_the_limit_starts_fresh_once_they_chose_to_go_on() -> None:
    journeys = listed(JourneyStage.REFLECT)
    journey_id = journeys[0].journey_id
    asked = on_journey(journey_id, drift_count=3, drifted=True)

    decision = decide_drift(held(journey_id, False), asked, [asked], journeys, LIMIT)

    assert decision.choice == held(journey_id, False)
    assert decision.drift_count == 0
    assert not decision.counted


def test_a_drift_under_the_limit_holds_the_journey_and_pulls_back() -> None:
    journeys = listed(JourneyStage.REFLECT)
    journey_id = journeys[0].journey_id
    current = on_journey(journey_id, drift_count=1)
    casual_pick = DirectionChoice(Direction.CASUAL, None, "New topic.", drift=True)

    decision = decide_drift(casual_pick, current, [current], journeys, LIMIT)

    assert decision.choice.direction == Direction.REFLECT
    assert decision.choice.journey_id == journey_id
    assert decision.drift_count == 2
    assert decision.counted


def test_the_drift_past_the_limit_holds_the_journey_to_ask_whether_to_go_on() -> None:
    journeys = listed(JourneyStage.REFLECT)
    journey_id = journeys[0].journey_id
    current = on_journey(journey_id, drift_count=2, drifted=True)

    decision = decide_drift(held(journey_id, True), current, [current], journeys, LIMIT)

    assert decision.choice.direction == Direction.REFLECT
    assert decision.choice.journey_id == journey_id
    assert "go on now or come back another time" in decision.choice.reason
    assert decision.drift_count == 3
    assert decision.counted


def test_drifting_again_instead_of_answering_goes_casual() -> None:
    journeys = listed(JourneyStage.REFLECT)
    journey_id = journeys[0].journey_id
    asked = on_journey(journey_id, drift_count=3, drifted=True)

    decision = decide_drift(held(journey_id, True), asked, [asked], journeys, LIMIT)

    assert decision.choice == DirectionChoice(
        Direction.CASUAL, None, KEPT_DRIFTING_REASON
    )
    assert decision.drift_count == 0
    assert not decision.counted


def test_a_message_on_the_step_carries_the_count_without_adding_to_it() -> None:
    journeys = listed(JourneyStage.REFLECT)
    journey_id = journeys[0].journey_id
    current = on_journey(journey_id, drift_count=1, drifted=True)

    decision = decide_drift(
        held(journey_id, False), current, [current], journeys, LIMIT
    )

    assert decision.choice == held(journey_id, False)
    assert decision.drift_count == 1
    assert not decision.counted


def test_a_drift_is_never_counted_off_a_stage_direction() -> None:
    journeys = listed(JourneyStage.REFLECT)
    journey_id = journeys[0].journey_id
    casual = on_journey(None, direction=Direction.CASUAL)
    gone = on_journey(uuid4())
    pick = held(journey_id, True)

    for current in (None, casual, gone):
        decision = decide_drift(pick, current, [], journeys, LIMIT)
        assert decision.choice == pick
        assert decision.drift_count == 0
        assert not decision.counted


def test_a_drift_holds_the_current_journey_even_when_another_is_picked() -> None:
    journeys = listed(JourneyStage.REFLECT, JourneyStage.REFLECT)
    current = on_journey(journeys[0].journey_id)
    other_pick = held(journeys[1].journey_id, True)

    decision = decide_drift(other_pick, current, [current], journeys, LIMIT)

    assert decision.choice.journey_id == journeys[0].journey_id
    assert decision.drift_count == 1
    assert decision.counted


def test_a_limit_of_zero_asks_at_the_first_drift() -> None:
    journeys = listed(JourneyStage.REFLECT)
    current = on_journey(journeys[0].journey_id)

    decision = decide_drift(
        held(journeys[0].journey_id, True), current, [current], journeys, 0
    )

    assert decision.drift_count == 1
    assert (
        drift_action(on_journey(journeys[0].journey_id, 1, drifted=True), 0)
        == DriftAction.ASK_TO_GO_ON
    )


def test_a_drifted_stage_record_pulls_back_up_to_the_limit_then_asks() -> None:
    journey_id = uuid4()

    assert drift_action(on_journey(journey_id, 1, True), LIMIT) == DriftAction.PULL_BACK
    assert drift_action(on_journey(journey_id, 2, True), LIMIT) == DriftAction.PULL_BACK
    assert (
        drift_action(on_journey(journey_id, 3, True), LIMIT) == DriftAction.ASK_TO_GO_ON
    )
    assert drift_action(on_journey(journey_id, 1), LIMIT) == DriftAction.NONE
    assert (
        drift_action(on_journey(None, 3, True, direction=Direction.CASUAL), LIMIT)
        == DriftAction.NONE
    )


def test_a_due_follow_up_is_listed_as_a_reason_to_switch() -> None:
    journey = started(JourneyStage.REFLECT)
    step = next_step(journey)
    assert step is not None
    due = schedule_step(journey, step.id, NOW - timedelta(minutes=5), NOW)
    later = schedule_step(journey, step.id, NOW + timedelta(days=1), NOW)

    [due_item] = journeys_to_list(
        [due], ListingFacts({journey.id: "Saying yes"}), Tier.ACT, NOW, False, None
    )
    [later_item] = journeys_to_list(
        [later], ListingFacts({journey.id: "Saying yes"}), Tier.ACT, NOW, False, None
    )

    assert due_item.follow_up_due
    assert not later_item.follow_up_due
    assert describe_listed_journey(due_item) == (
        "[1] Saying yes: Reflect, step Meaning, active, Follow-up due at the time "
        "they agreed (switch to it at the next opening)."
    )


def test_a_sent_follow_up_sets_the_direction_to_its_journey() -> None:
    journey = started(JourneyStage.REFLECT)
    step = journey.steps[0]
    conversation_id, message_id = uuid4(), uuid4()
    follow_up = JourneyFollowUp(
        id=uuid4(),
        user_id=journey.user_id,
        journey_step_id=step.id,
        covered="Meaning",
        decided_at=NOW,
        message="Hey, you said tonight works to look at this again?",
    )

    made = follow_up_direction([journey], follow_up, conversation_id, message_id, NOW)

    assert made is not None
    assert made.direction == Direction.REFLECT
    assert made.journey_id == journey.id
    assert made.conversation_id == conversation_id
    assert made.message_id == message_id
    assert made.reason == FOLLOW_UP_REASON
    assert made.turns_held == 0
    assert made.drift_count == 0
    assert not made.asked_director


def test_a_follow_up_whose_journey_is_gone_sets_no_direction() -> None:
    journey = new_journey(uuid4(), uuid4(), JourneyStage.ACT, NOW)
    follow_up = JourneyFollowUp(
        id=uuid4(),
        user_id=journey.user_id,
        journey_step_id=uuid4(),
        covered="Plan",
        decided_at=NOW,
    )

    assert follow_up_direction([journey], follow_up, uuid4(), uuid4(), NOW) is None
