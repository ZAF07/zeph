from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.direction_rules import ListingFacts, journeys_to_list
from companion.core.journey_nudge_rules import (
    accept_nudge,
    may_nudge,
    may_offer_nudge,
    nudge_actions,
    nudgeable_journeys,
    pending_nudge,
    read_nudge_action,
    record_nudge_action,
    unpause_picked,
)
from companion.core.journey_rules import (
    apply_brush_off,
    apply_no,
    end_journey,
    new_journey,
    start_step,
    zeph_asks_this_week,
)
from companion.core.models import (
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyNudge,
    JourneyStage,
    JourneyStatus,
    NudgeAction,
    NudgeState,
    Tier,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
WAIT = timedelta(days=3)
USER_ID = uuid4()
CONVERSATION_ID = uuid4()


def started(stage: JourneyStage = JourneyStage.REFLECT) -> Journey:
    """A Journey of the stage with its first step in progress."""
    journey = new_journey(USER_ID, uuid4(), stage, NOW - timedelta(days=10))
    return start_step(journey, journey.steps[0].id, NOW - timedelta(days=10))


def paused_by_brush_offs(days_ago: int) -> Journey:
    """A started Journey two brush-offs paused some days ago."""
    when = NOW - timedelta(days=days_ago)
    return apply_brush_off(apply_brush_off(started(), when), when)


def nudge(
    state: NudgeState = NudgeState.OFFERED,
    direction_id: UUID | None = None,
    journey_ids: tuple[UUID, ...] = (),
    offered_at: datetime = NOW,
    conversation_id: UUID = CONVERSATION_ID,
) -> JourneyNudge:
    """A Journey nudge made in the Conversation."""
    return JourneyNudge(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=conversation_id,
        direction_id=direction_id or uuid4(),
        state=state,
        journey_ids=journey_ids,
        picked_journey_id=None,
        offered_at=offered_at,
        updated_at=offered_at,
    )


def can_nudge(journey: Journey, invited: bool = False, tier: Tier = Tier.ACT) -> bool:
    """Whether the Journey may be nudged now."""
    return may_nudge(journey, invited, tier, NOW, WAIT)


def test_an_active_started_journey_can_be_nudged() -> None:
    assert can_nudge(started())
    assert can_nudge(started(JourneyStage.UNDERSTAND))


def test_a_journey_not_started_and_not_invited_cannot_be_nudged() -> None:
    journey = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW)

    assert not can_nudge(journey)


def test_a_waiting_invitation_can_be_nudged() -> None:
    journey = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW)

    assert can_nudge(journey, invited=True)


def test_a_journey_paused_by_brush_offs_is_nudged_only_after_the_wait() -> None:
    assert not can_nudge(paused_by_brush_offs(days_ago=1))
    assert can_nudge(paused_by_brush_offs(days_ago=3))


def test_the_wait_counts_from_the_pause_not_from_a_later_change() -> None:
    journey = replace(paused_by_brush_offs(days_ago=4), updated_at=NOW)

    assert can_nudge(journey)


def test_a_journey_paused_by_a_first_no_is_never_nudged() -> None:
    journey = apply_no(started(), NOW - timedelta(days=60), timedelta(days=30))

    assert journey is not None
    assert not can_nudge(journey)
    assert not can_nudge(journey, invited=True)


def test_an_ended_or_declined_journey_is_never_nudged() -> None:
    assert not can_nudge(end_journey(started(), NOW))


def test_a_journey_above_the_tier_is_never_nudged() -> None:
    assert not can_nudge(started(JourneyStage.ACT), tier=Tier.REFLECT)


def test_nudgeable_journeys_keeps_only_those_that_can_be_nudged() -> None:
    active = started()
    invited = new_journey(USER_ID, uuid4(), JourneyStage.ACT, NOW)
    fresh_pause = paused_by_brush_offs(days_ago=1)

    kept = nudgeable_journeys(
        [active, invited, fresh_pause], {invited.id}, Tier.ACT, NOW, WAIT
    )

    assert [journey.id for journey in kept] == [active.id, invited.id]


def test_a_nudge_is_offered_at_most_once_per_conversation() -> None:
    assert may_offer_nudge(False, None, False, 1)
    assert not may_offer_nudge(False, nudge(), False, 1)
    assert not may_offer_nudge(False, nudge(NudgeState.NOT_NOW), False, 1)


def test_no_nudge_while_struggling_past_the_cap_or_with_nothing_to_nudge() -> None:
    assert not may_offer_nudge(True, None, False, 1)
    assert not may_offer_nudge(False, None, True, 1)
    assert not may_offer_nudge(False, None, False, 0)


def test_a_nudge_is_pending_only_right_after_the_reply_that_made_it() -> None:
    direction_id = uuid4()
    made = nudge(direction_id=direction_id)

    assert pending_nudge(made, direction_id) == made
    assert pending_nudge(made, uuid4()) is None
    assert pending_nudge(None, direction_id) is None
    assert pending_nudge(replace(made, state=NudgeState.NOT_NOW), direction_id) is None
    listed = replace(made, state=NudgeState.LISTED)
    assert pending_nudge(listed, direction_id) == listed


def test_the_planner_may_offer_or_answer_a_pending_nudge_never_both() -> None:
    assert nudge_actions(may_offer=True, pending=None) == {NudgeAction.OFFER}
    assert nudge_actions(may_offer=False, pending=nudge()) == {
        NudgeAction.LIST,
        NudgeAction.NOT_NOW,
    }
    assert nudge_actions(may_offer=False, pending=None) == frozenset()


def test_an_action_it_may_not_take_reads_as_none() -> None:
    allowed = frozenset({NudgeAction.OFFER})

    assert read_nudge_action("offer", allowed) == NudgeAction.OFFER
    assert read_nudge_action("list", allowed) == NudgeAction.NONE
    assert read_nudge_action(None, allowed) == NudgeAction.NONE
    assert read_nudge_action(3, allowed) == NudgeAction.NONE


def test_recording_an_action_makes_or_moves_the_nudge() -> None:
    direction_id = uuid4()
    ids = (uuid4(), uuid4())

    offered = record_nudge_action(
        None, NudgeAction.OFFER, USER_ID, CONVERSATION_ID, direction_id, ids, NOW
    )
    assert offered is not None
    assert offered.state == NudgeState.OFFERED
    assert offered.journey_ids == ids
    assert offered.direction_id == direction_id

    later = uuid4()
    listed = record_nudge_action(
        offered, NudgeAction.LIST, USER_ID, CONVERSATION_ID, later, ids, NOW
    )
    assert listed is not None
    assert (listed.state, listed.direction_id) == (NudgeState.LISTED, later)

    not_now = record_nudge_action(
        offered, NudgeAction.NOT_NOW, USER_ID, CONVERSATION_ID, later, ids, NOW
    )
    assert not_now is not None and not_now.state == NudgeState.NOT_NOW

    assert (
        record_nudge_action(
            None, NudgeAction.NONE, USER_ID, CONVERSATION_ID, later, ids, NOW
        )
        is None
    )


def test_a_pick_accepts_the_nudge() -> None:
    picked = uuid4()

    accepted = accept_nudge(nudge(journey_ids=(picked,)), picked, NOW)

    assert accepted.state == NudgeState.ACCEPTED
    assert accepted.picked_journey_id == picked


def test_a_paused_pick_unpauses_and_an_active_one_is_left_alone() -> None:
    paused = paused_by_brush_offs(days_ago=5)
    active = started()

    unpaused = unpause_picked(paused, NOW)

    assert unpaused.status == JourneyStatus.ACTIVE
    assert unpaused.brush_offs == 0
    assert unpaused.paused_at is None
    assert unpause_picked(active, NOW) == active


def test_a_nudge_counts_toward_the_weekly_cap_but_not_now_does_not() -> None:
    offered = nudge()
    said_not_now = nudge(NudgeState.NOT_NOW, conversation_id=uuid4())
    last_month = nudge(offered_at=NOW - timedelta(days=30), conversation_id=uuid4())

    assert zeph_asks_this_week([], [], NOW, nudges=[offered]) == 1
    assert zeph_asks_this_week([], [], NOW, nudges=[said_not_now, last_month]) == 0


def test_an_accepted_nudge_and_the_ask_on_its_pick_count_once() -> None:
    journey = started()
    accepted = accept_nudge(nudge(journey_ids=(journey.id,)), journey.id, NOW)
    ask = JourneyAsk(
        journey_step_id=journey.steps[0].id,
        conversation_id=CONVERSATION_ID,
        asked_at=NOW,
        raised_by=JourneyAskRaiser.ZEPH,
    )

    counted = zeph_asks_this_week(
        [ask], [], NOW, {journey.steps[0].id: journey.id}, nudges=[accepted]
    )

    assert counted == 1


def test_the_director_may_pick_a_nudged_journey_past_the_weekly_cap() -> None:
    journey = started()
    facts = ListingFacts(names={}, nudged_ids={journey.id})

    past_cap = journeys_to_list(
        [journey], ListingFacts(names={}), Tier.ACT, NOW, True, None
    )
    nudged = journeys_to_list([journey], facts, Tier.ACT, NOW, True, None)

    assert past_cap == []
    assert [item.journey_id for item in nudged] == [journey.id]


def test_a_journey_never_started_is_not_nudged_even_paused_by_brush_offs() -> None:
    when = NOW - timedelta(days=10)
    journey = new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, when)
    paused = apply_brush_off(apply_brush_off(journey, when), when)

    assert not can_nudge(paused)
    assert can_nudge(paused, invited=True)
