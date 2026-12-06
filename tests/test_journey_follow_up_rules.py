from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from uuid import uuid4

import pytest

from companion.core.journey_follow_up_rules import (
    FollowUpPlan,
    HoldForPause,
    SendFollowUp,
    WaitForTelegram,
    WaitToWeaveIn,
    decide_follow_up,
    describe_covered,
    retry_after_refusal,
)
from companion.core.journey_rules import (
    accept_invitation,
    follow_up_step_of,
    hold_follow_up,
    new_journey,
    reach_step,
)
from companion.core.models import (
    CheckInFrequency,
    CheckInSettings,
    Conversation,
    Journey,
    JourneyStage,
    JourneyStatus,
    Tier,
)

NOW = datetime(2026, 12, 10, 11, 0, tzinfo=UTC)
CHAT_ID = 42
QUIET_GAP = timedelta(minutes=30)
USER_ID = uuid4()


def due_journey(minutes_ago: float = 1) -> Journey:
    """A Reflect Journey whose Meaning step's agreed time came a while ago."""
    return accept_invitation(
        new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW - timedelta(days=3)),
        NOW - timedelta(days=3),
        NOW - timedelta(minutes=minutes_ago),
    )


def check_ins(**changes: object) -> CheckInSettings:
    """Check-in settings: off by default, with Quiet Hours over NOW."""
    settings = CheckInSettings(
        enabled=False,
        frequency=CheckInFrequency.MOST_DAYS,
        quiet_hours_start=time(0),
        quiet_hours_end=time(23, 59),
    )
    return replace(settings, **changes)  # type: ignore[arg-type]


def conversation(last_message_minutes_ago: float) -> Conversation:
    """A Conversation whose newest message was a while ago."""
    last = NOW - timedelta(minutes=last_message_minutes_ago)
    return Conversation(
        id=uuid4(),
        user_id=USER_ID,
        started_at=last - timedelta(minutes=5),
        last_message_at=last,
    )


def decide(
    settings: CheckInSettings | None = None,
    chat_id: int | None = CHAT_ID,
    latest: Conversation | None = None,
) -> FollowUpPlan:
    """Decide on a due Follow-up with the given facts."""
    return decide_follow_up(settings or check_ins(), chat_id, latest, NOW, QUIET_GAP)


def test_it_is_sent_even_in_quiet_hours_with_check_ins_off() -> None:
    assert decide() == SendFollowUp(telegram_chat_id=CHAT_ID)


def test_a_check_in_pause_holds_it() -> None:
    paused = check_ins(enabled=True, paused=True, paused_until=NOW + timedelta(days=2))

    assert decide(paused) == HoldForPause()


def test_a_pause_until_resumed_holds_it_and_a_pause_ended_doesnt() -> None:
    assert decide(check_ins(paused=True)) == HoldForPause()
    ended = check_ins(paused=True, paused_until=NOW)

    assert decide(ended) == SendFollowUp(telegram_chat_id=CHAT_ID)


def test_the_pause_wins_over_no_telegram_and_mid_conversation() -> None:
    assert decide(check_ins(paused=True), None, conversation(1)) == HoldForPause()


def test_with_no_telegram_connection_it_waits() -> None:
    assert decide(chat_id=None) == WaitForTelegram()


def test_mid_conversation_it_waits_to_be_woven_in_until_the_quiet_gap() -> None:
    assert decide(latest=conversation(5)) == WaitToWeaveIn(
        until=NOW - timedelta(minutes=5) + QUIET_GAP
    )


def test_once_the_conversation_could_end_it_is_sent_on_its_own() -> None:
    assert decide(latest=conversation(30)) == SendFollowUp(telegram_chat_id=CHAT_ID)


def test_a_refused_follow_up_is_tried_again_after_fifteen_minutes() -> None:
    assert retry_after_refusal(NOW) == NOW + timedelta(minutes=15)


def test_the_step_due_is_the_next_one_whose_time_has_come() -> None:
    journey = due_journey()

    assert follow_up_step_of(journey, Tier.REFLECT, NOW) == journey.steps[0]


@pytest.mark.parametrize("minutes_ago", [-1, -60 * 24])
def test_no_step_is_due_before_its_time(minutes_ago: float) -> None:
    assert follow_up_step_of(due_journey(minutes_ago), Tier.REFLECT, NOW) is None


def test_no_step_is_due_held_for_a_pause_or_waiting_to_retry() -> None:
    journey = due_journey()
    step_id = journey.steps[0].id
    held = hold_follow_up(journey, step_id, NOW)
    waiting = replace(
        journey,
        steps=(
            replace(journey.steps[0], follow_up_retry_at=NOW + timedelta(minutes=5)),
            *journey.steps[1:],
        ),
    )
    retry_passed = replace(
        journey,
        steps=(
            replace(journey.steps[0], follow_up_retry_at=NOW),
            *journey.steps[1:],
        ),
    )

    assert follow_up_step_of(held, Tier.REFLECT, NOW) is None
    assert follow_up_step_of(waiting, Tier.REFLECT, NOW) is None
    assert follow_up_step_of(retry_passed, Tier.REFLECT, NOW) is not None


def test_no_step_is_due_in_a_paused_ended_or_tier_paused_journey() -> None:
    journey = due_journey()

    assert follow_up_step_of(journey, Tier.UNDERSTAND, NOW) is None
    for status in (JourneyStatus.PAUSED, JourneyStatus.ENDED):
        assert follow_up_step_of(replace(journey, status=status), Tier.ACT, NOW) is None


def test_no_step_is_due_once_reached_and_act_steps_are_due_too() -> None:
    journey = due_journey()
    reached = reach_step(journey, journey.steps[0].id, NOW, None)
    origins = replace(
        reached,
        steps=(
            reached.steps[0],
            replace(reached.steps[1], scheduled_at=NOW - timedelta(minutes=1)),
            *reached.steps[2:],
        ),
    )
    act = accept_invitation(
        new_journey(USER_ID, None, JourneyStage.ACT, NOW - timedelta(days=3)),
        NOW - timedelta(days=3),
        NOW - timedelta(minutes=1),
    )

    assert follow_up_step_of(reached, Tier.REFLECT, NOW) is None
    assert follow_up_step_of(origins, Tier.REFLECT, NOW) == origins.steps[1]
    assert follow_up_step_of(act, Tier.ACT, NOW) == act.steps[0]


def test_what_a_follow_up_covered_names_the_stage_step_and_possible_reason() -> None:
    journey = due_journey()

    assert describe_covered(journey, journey.steps[0], "They please people.") == (
        "Reflect, step Meaning, on the possible reason: They please people."
    )
    assert describe_covered(journey, journey.steps[0], None) == "Reflect, step Meaning"
