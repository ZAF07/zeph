from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text

from companion.core.journeys import ASK_NEW_TIME, FOLLOW_UP_DUE
from companion.core.ports import ChatBlockedError, MessageRefusedError
from tests.fakes import DEFAULT_FOLLOW_UP_MESSAGE, FakeChatChannel
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    auth_headers,
    onboarding_answers,
    owner_headers,
)
from tests.test_check_in_sending import send_answer
from tests.test_curiosities import casual_planner_sees
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import PLEASING_HYPOTHESIS
from tests.test_journeys import (
    World,
    ask_invitation,
    end_now,
    invited,
    journey_steps,
    rows,
    world,
)

__all__ = ["world"]

SINGAPORE = ZoneInfo("Asia/Singapore")
COVERED = f"Reflect, step Meaning, on the possible reason: {PLEASING_HYPOTHESIS}"


def onboard(world: World, check_ins_enabled: bool = False) -> dict[str, str]:
    """Onboard the User in Singapore, Check-ins on most days if asked."""
    headers = auth_headers(world.auth_verifier, "user_maya")
    answers = onboarding_answers(
        check_ins_enabled=check_ins_enabled, check_in_frequency="most_days"
    )
    response = world.client.put("/api/onboarding", json=answers, headers=headers)
    assert response.status_code == 200
    return headers


def singapore(day: int, hour: int, minute: int = 0) -> datetime:
    """A time in Singapore in December 2026."""
    return datetime(2026, 12, day, hour, minute, tzinfo=SINGAPORE)


def agreed_for(world: World, at: datetime) -> None:
    """Invite the User; they say "not now" and pick a day and time."""
    invited(world)
    ask_invitation(world, "not now, maybe later this week?")
    end_now(
        world,
        {
            "item": 1,
            "answer": "time",
            "time": at.astimezone(SINGAPORE).strftime("%Y-%m-%d %H:%M"),
            "outcome": None,
        },
    )


def move_clock_to(world: World, at: datetime) -> None:
    """Move the fake clock forward to a time."""
    world.clock.advance(at - world.clock.now())


def follow_ups(world: World) -> list[dict[str, Any]]:
    """Every stored Journey Follow-up, oldest first."""
    return rows(world, "SELECT * FROM journey_follow_ups ORDER BY decided_at")


def sent_texts(channel: FakeChatChannel) -> list[str]:
    """The texts sent to the User's chat."""
    return channel.texts_sent_to(TELEGRAM_CHAT_ID)


def test_at_the_agreed_time_it_is_sent_even_in_quiet_hours(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world, check_ins_enabled=True)
    at = singapore(1, 23)
    agreed_for(world, at)
    chat_channel.sent.clear()
    move_clock_to(world, at - timedelta(minutes=1))
    world.scheduler.tick()
    assert DEFAULT_FOLLOW_UP_MESSAGE not in sent_texts(chat_channel)

    move_clock_to(world, at)
    world.scheduler.tick()

    assert DEFAULT_FOLLOW_UP_MESSAGE in sent_texts(chat_channel)
    [follow_up] = follow_ups(world)
    meaning = journey_steps(world)["meaning"]
    assert follow_up["journey_step_id"] == meaning["id"]
    assert follow_up["covered"] == COVERED
    assert follow_up["message"] == DEFAULT_FOLLOW_UP_MESSAGE
    assert not follow_up["woven_in"]
    assert (meaning["status"], meaning["scheduled_at"]) == ("in_progress", None)
    [call] = world.chat_model.journey_follow_up_calls
    told = call.history[0].text
    assert "When they agreed to come back to it: Tuesday 1 Dec 2026, 23:00" in told
    assert PLEASING_HYPOTHESIS in told
    assert meaning["goal"] in told
    assert call.model == world.seeded_settings["journey_follow_up_model"]
    assert world.seeded_settings["persona"] in call.instructions
    logged = rows(
        world,
        "SELECT trace_kind FROM model_calls WHERE step = 'journey_follow_up'",
    )
    assert logged == [{"trace_kind": "journey_follow_up"}]
    world.clock.advance(timedelta(hours=1))
    world.scheduler.tick()
    assert sent_texts(chat_channel).count(DEFAULT_FOLLOW_UP_MESSAGE) == 1


def test_it_is_sent_with_check_ins_off(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world, check_ins_enabled=False)
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO feature_switches (feature, is_on) "
                "VALUES ('check_ins', false) "
                "ON CONFLICT (feature) DO UPDATE SET is_on = false"
            )
        )
    at = singapore(2, 19)
    agreed_for(world, at)
    chat_channel.sent.clear()

    move_clock_to(world, at)
    world.scheduler.tick()

    assert sent_texts(chat_channel) == [DEFAULT_FOLLOW_UP_MESSAGE]


def test_during_a_check_in_pause_it_is_held_and_the_next_reply_asks_a_new_time(
    world: World, chat_channel: FakeChatChannel
) -> None:
    headers = onboard(world, check_ins_enabled=True)
    at = singapore(2, 19)
    agreed_for(world, at)
    world.client.put(
        "/api/check-ins/pause", json={"length": "until_resumed"}, headers=headers
    )
    chat_channel.sent.clear()

    move_clock_to(world, at)
    world.scheduler.tick()

    assert sent_texts(chat_channel) == []
    assert follow_ups(world) == []
    meaning = journey_steps(world)["meaning"]
    assert meaning["follow_up_held"]
    world.client.delete("/api/check-ins/pause", headers=headers)
    world.clock.advance(timedelta(hours=2))
    world.scheduler.tick()
    assert DEFAULT_FOLLOW_UP_MESSAGE not in sent_texts(chat_channel)

    shown = send(
        world.client,
        world.chat_model,
        world.clock,
        "hey, back again",
        journey_step={"number": 1, "raised_by_user": False},
    )
    send(world.client, world.chat_model, world.clock, "how about Sunday 10am?")
    sunday = singapore(6, 10)
    end_now(
        world,
        {
            "item": 1,
            "answer": "time",
            "time": sunday.strftime("%Y-%m-%d %H:%M"),
            "outcome": None,
        },
    )

    assert ASK_NEW_TIME in shown
    [ask] = rows(world, "SELECT raised_by FROM journey_asks")
    assert ask["raised_by"] == "follow_up"
    meaning = journey_steps(world)["meaning"]
    assert not meaning["follow_up_held"]
    assert meaning["scheduled_at"] == sunday
    move_clock_to(world, sunday)
    world.scheduler.tick()
    assert DEFAULT_FOLLOW_UP_MESSAGE in sent_texts(chat_channel)


def test_mid_conversation_it_is_woven_into_the_reply_not_sent_separately(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    move_clock_to(world, at - timedelta(minutes=5))
    send(world.client, world.chat_model, world.clock, "hey, long day")
    move_clock_to(world, at)
    world.scheduler.tick()
    assert follow_ups(world) == []

    shown = send(
        world.client,
        world.chat_model,
        world.clock,
        "just got home",
        journey_step={"number": 1, "raised_by_user": False},
    )
    end_now(world)
    world.scheduler.tick()

    assert FOLLOW_UP_DUE in shown
    assert "Move a Journey forward in this reply" in (
        world.chat_model.calls[-1].instructions
    )
    [follow_up] = follow_ups(world)
    assert follow_up["woven_in"]
    assert follow_up["message"] is None
    assert follow_up["covered"] == COVERED
    assert follow_up["conversation_id"] is not None
    assert DEFAULT_FOLLOW_UP_MESSAGE not in sent_texts(chat_channel)
    assert world.chat_model.journey_follow_up_calls == []


def test_mid_conversation_one_the_reply_leaves_out_goes_once_the_chat_is_quiet(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    move_clock_to(world, at)
    send(world.client, world.chat_model, world.clock, "hey, long day")
    world.scheduler.tick()
    assert DEFAULT_FOLLOW_UP_MESSAGE not in sent_texts(chat_channel)

    end_now(world)

    assert DEFAULT_FOLLOW_UP_MESSAGE in sent_texts(chat_channel)
    [follow_up] = follow_ups(world)
    assert not follow_up["woven_in"]


def test_a_reply_to_it_starts_a_conversation_with_it_and_is_judged(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    move_clock_to(world, at)
    world.scheduler.tick()
    world.clock.advance(timedelta(hours=1))

    shown = send(
        world.client,
        world.chat_model,
        world.clock,
        "yeah ok, it's mostly with my boss",
        journey_step={"number": 1, "raised_by_user": False},
    )
    end_now(world)

    assert DEFAULT_FOLLOW_UP_MESSAGE in shown
    [follow_up] = follow_ups(world)
    assert follow_up["replied_at"] is not None
    assert follow_up["conversation_id"] is not None
    [ask] = rows(world, "SELECT raised_by, conversation_id FROM journey_asks")
    assert ask == {
        "raised_by": "follow_up",
        "conversation_id": follow_up["conversation_id"],
    }
    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "[1] Step Meaning of Reflect" in judged


def test_a_check_in_due_within_the_window_after_it_is_skipped_with_a_reason(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world, check_ins_enabled=True)
    at = singapore(2, 16)
    agreed_for(world, at)
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE users SET check_in_next_due_at = :due "
                "WHERE auth_id = 'user_maya'"
            ),
            {"due": at + timedelta(hours=2)},
        )
    move_clock_to(world, at)
    world.scheduler.tick()
    world.chat_model.script(send_answer("hey, how's the week?"))

    move_clock_to(world, at + timedelta(hours=2))
    world.scheduler.tick()

    assert sent_texts(chat_channel).count("hey, how's the week?") == 0
    admin = owner_headers(world.client, world.auth_verifier)
    entries = world.client.get(
        "/api/admin/check-ins", params={"days": 7}, headers=admin
    ).json()["entries"]
    assert entries[0]["outcome"] == "skipped"
    assert entries[0]["skip_reason"] == (
        "A Journey Follow-up went out within the last 24 hours"
    )
    [due_at] = rows(
        world,
        "SELECT check_in_next_due_at FROM users WHERE auth_id = 'user_maya'",
    )
    assert due_at["check_in_next_due_at"] >= at + timedelta(hours=24)


def test_outside_the_window_the_check_in_is_told_the_follow_up_to_not_repeat(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world, check_ins_enabled=True)
    at = singapore(2, 16)
    agreed_for(world, at)
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE users SET check_in_next_due_at = :due "
                "WHERE auth_id = 'user_maya'"
            ),
            {"due": at + timedelta(hours=28)},
        )
    move_clock_to(world, at)
    world.scheduler.tick()
    world.chat_model.script(send_answer("hey, how's the week?"))

    move_clock_to(world, at + timedelta(hours=28))
    world.scheduler.tick()

    assert "hey, how's the week?" in sent_texts(chat_channel)
    told = world.chat_model.calls[-1].history[0].text
    assert "Journey Follow-ups Zeph sent lately" in told
    assert "never ask about the same thing again" in told
    assert COVERED in told


def test_a_moved_time_is_stored_and_the_follow_up_goes_at_the_new_time(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    thursday = singapore(3, 19)
    agreed_for(world, thursday)
    world.clock.advance(timedelta(days=1))

    shown = send(
        world.client,
        world.chat_model,
        world.clock,
        "hey, can we make that Friday instead?",
        journey_step={"number": 1, "raised_by_user": True},
    )
    friday = singapore(4, 19)
    end_now(
        world,
        {
            "item": 1,
            "answer": "time",
            "time": friday.strftime("%Y-%m-%d %H:%M"),
            "outcome": None,
        },
    )

    assert "They agreed to come back to this on Thursday 3 Dec 2026, 19:00" in shown
    assert "even only to put it off, pick a day and time or move one" in shown
    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "They agreed to come back to it on Thursday 3 Dec 2026, 19:00" in judged
    assert journey_steps(world)["meaning"]["scheduled_at"] == friday
    move_clock_to(world, thursday)
    world.scheduler.tick()
    assert DEFAULT_FOLLOW_UP_MESSAGE not in sent_texts(chat_channel)
    move_clock_to(world, friday)
    world.scheduler.tick()
    assert DEFAULT_FOLLOW_UP_MESSAGE in sent_texts(chat_channel)


def test_taking_an_upcoming_step_without_moving_it_keeps_the_time(
    world: World,
) -> None:
    onboard(world)
    thursday = singapore(3, 19)
    agreed_for(world, thursday)
    world.clock.advance(timedelta(days=1))

    send(
        world.client,
        world.chat_model,
        world.clock,
        "still on for Thursday right?",
        journey_step={"number": 1, "raised_by_user": True},
    )

    assert journey_steps(world)["meaning"]["scheduled_at"] == thursday


def test_a_refused_follow_up_is_taken_back_and_tried_again_15_minutes_later(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    chat_channel.sent.clear()
    chat_channel.text_send_failures = [MessageRefusedError("Too Many Requests")]
    move_clock_to(world, at)
    world.scheduler.tick()
    assert follow_ups(world) == []
    meaning = journey_steps(world)["meaning"]
    assert meaning["scheduled_at"] == at
    assert meaning["follow_up_retry_at"] == at + timedelta(minutes=15)

    world.clock.advance(timedelta(minutes=14))
    world.scheduler.tick()
    assert len(world.chat_model.journey_follow_up_calls) == 1
    world.clock.advance(timedelta(minutes=1))
    world.scheduler.tick()

    assert sent_texts(chat_channel) == [DEFAULT_FOLLOW_UP_MESSAGE]
    assert len(follow_ups(world)) == 1


def test_a_follow_up_to_a_user_who_blocked_the_companion_is_dropped(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    chat_channel.text_send_failures = [ChatBlockedError("bot was blocked")]
    move_clock_to(world, at)

    world.scheduler.tick()
    world.clock.advance(timedelta(hours=1))
    world.scheduler.tick()

    assert follow_ups(world) == []
    assert len(world.chat_model.journey_follow_up_calls) == 1
    assert journey_steps(world)["meaning"]["scheduled_at"] is None


def test_a_casual_planner_wont_take_a_held_step_twice_after_it_was_sent(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    move_clock_to(world, at)
    world.scheduler.tick()
    world.clock.advance(timedelta(days=2))

    shown = casual_planner_sees(world.client, world.chat_model, "hi")

    assert FOLLOW_UP_DUE not in shown


def test_a_follow_up_sent_while_a_reply_is_planned_is_not_woven_in_too(
    world: World,
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    move_clock_to(world, at)

    def the_job_sends_it_meanwhile() -> None:
        with world.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO journey_follow_ups (id, user_id, journey_step_id, "
                    "covered, decided_at, message) SELECT gen_random_uuid(), "
                    "j.user_id, s.id, 'Reflect, step Meaning', now(), 'sent' FROM "
                    "journey_steps s JOIN journeys j ON j.id = s.journey_id "
                    "WHERE s.step = 'meaning'"
                )
            )
            connection.execute(
                text(
                    "UPDATE journey_steps SET scheduled_at = NULL "
                    "WHERE step = 'meaning'"
                )
            )

    world.chat_model.before_next_reply = the_job_sends_it_meanwhile

    send(
        world.client,
        world.chat_model,
        world.clock,
        "back again",
        journey_step={"number": 1, "raised_by_user": False},
    )

    [follow_up] = follow_ups(world)
    assert not follow_up["woven_in"]
    assert journey_steps(world)["meaning"]["scheduled_at"] is None
