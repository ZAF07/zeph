import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.direction_rules import (
    FAILED_CASUAL_REASON,
    FAILED_KEEP_REASON,
    NO_JOURNEY_REASON,
    SAFEGUARD_REASON,
    STRUGGLING_REASON,
    DirectionChoice,
    ListedJourney,
    ListingFacts,
    describe_listed_journey,
    fallback_choice,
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
)
from companion.core.models import (
    Direction,
    DirectionRecord,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    Tier,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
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
            ready=False,
            invited=False,
        )
        for number, stage in enumerate(stages, start=1)
    ]


def test_struggling_skips_the_call_before_anything_else() -> None:
    assert skip_reason(True, True, listed(JourneyStage.REFLECT)) == STRUGGLING_REASON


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


def test_a_reflect_journey_not_started_is_listed_only_while_invited() -> None:
    journey = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW)

    assert listed_ids([journey]) == []
    assert listed_ids([journey], facts=ListingFacts({}, invited_ids={journey.id})) == [
        journey.id
    ]


def test_a_journey_paused_by_brush_offs_is_listed_as_paused() -> None:
    journey = started(JourneyStage.REFLECT)
    paused = apply_brush_off(apply_brush_off(journey, NOW), NOW)

    [item] = journeys_to_list([paused], ListingFacts({}), Tier.ACT, NOW, False, None)

    assert item.status == JourneyStatus.PAUSED


def test_over_the_weekly_cap_only_the_current_journey_or_a_due_time_is_listed() -> None:
    current = started(JourneyStage.REFLECT)
    other = started(JourneyStage.REFLECT)
    due = started(JourneyStage.ACT)
    step = next_step(due)
    assert step is not None
    due = schedule_step(due, step.id, NOW - timedelta(minutes=5), NOW)

    assert listed_ids(
        [current, other, due], cap_reached=True, current_journey_id=current.id
    ) == [current.id, due.id]


def test_listed_journeys_are_numbered_with_name_stage_step_and_flags() -> None:
    journey = understand()
    reached = reach_step(journey, journey.steps[0].id, NOW, None)

    [item] = journeys_to_list(
        [reached],
        ListingFacts({journey.id: "Saying yes first"}, ready_ids={journey.id}),
        Tier.UNDERSTAND,
        NOW,
        False,
        None,
    )

    assert item.number == 1
    assert item.name == "Saying yes first"
    assert item.step == JourneyStepName.SHARE
    assert item.ready
    assert describe_listed_journey(item) == (
        "[1] Saying yes first: Understand, step Share, active, ready to share."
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
