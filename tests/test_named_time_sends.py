"""A Promised Topic is sent at the time the User named (issue 07).

The test User lives in Asia/Singapore (UTC+8), with the seeded Quiet Hours
22:00 to 07:30. The clock starts on Wed 11 Nov 2026 at 17:00 Singapore
time.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text

from tests.fakes import FakeChatChannel, without_times
from tests.telegram_helpers import auth_headers, onboarding_answers
from tests.test_journeys import World, rows
from tests.test_promised_topics import (
    FAMILY,
    chat,
    end_chat,
    promised_entry,
    stored,
    world,
    world_in_utc,
)

__all__ = ["world", "world_in_utc"]

TONIGHT = "Hey, it's 11 — you wanted to talk about your daughter and twin tonight."
WRITER_LINE = "Now you are coming back to a topic at the time they asked for."


def promise_tonight_at_eleven(world: World) -> None:
    """A chat that ends with a Promised Topic for 23:00 tonight, Singapore time."""
    chat(world, "can we talk about my daughter and twin tonight at 11?")
    end_chat(world, promised_entry(raise_day="today", raise_time="23:00"))


def move_to(world: World, moment: datetime) -> None:
    """Move the clock to a moment."""
    world.clock.advance(moment - world.clock.now())


def writer_calls(world: World) -> list[Any]:
    """The calls that wrote a named-time send."""
    return [call for call in world.chat_model.calls if WRITER_LINE in call.instructions]


def follow_ups(world: World) -> list[dict[str, Any]]:
    """Every saved Journey Follow-up."""
    return rows(world, "SELECT * FROM journey_follow_ups")


ELEVEN_PM_SINGAPORE = datetime(2026, 11, 11, 15, 0, tzinfo=UTC)


def test_at_the_named_time_with_no_chat_it_is_sent_inside_quiet_hours(
    world: World, chat_channel: FakeChatChannel
) -> None:
    promise_tonight_at_eleven(world)
    assert stored(world)["named_time"] is True
    move_to(world, ELEVEN_PM_SINGAPORE)
    chat_channel.sent.clear()
    world.chat_model.script(TONIGHT)

    world.scheduler.tick()

    assert [sent.text for sent in chat_channel.sent] == [TONIGHT]
    [call] = writer_calls(world)
    told = call.history[0].text
    assert f"The topic: {FAMILY}" in told
    assert "The time they asked to come back to it: Wednesday 11 Nov 2026, 23:00" in (
        told
    )
    topic = stored(world)
    assert (topic["state"], topic["times_raised"]) == ("raised", 1)
    [follow_up] = follow_ups(world)
    assert follow_up["curiosity_id"] == topic["id"]
    assert follow_up["journey_step_id"] is None
    assert follow_up["message"] == TONIGHT


def test_before_the_named_time_nothing_is_sent(
    world: World, chat_channel: FakeChatChannel
) -> None:
    promise_tonight_at_eleven(world)
    move_to(world, ELEVEN_PM_SINGAPORE - timedelta(minutes=1))
    chat_channel.sent.clear()

    world.scheduler.tick()

    assert chat_channel.sent == []
    assert stored(world)["state"] == "waiting"


def test_raised_by_the_user_first_in_a_chat_nothing_is_sent(
    world: World, chat_channel: FakeChatChannel
) -> None:
    promise_tonight_at_eleven(world)
    move_to(world, ELEVEN_PM_SINGAPORE)
    chat(world, "ok so about my daughter and twin...", promised_topic="they_raised_it")
    chat_channel.sent.clear()

    world.clock.advance(timedelta(minutes=5))
    world.scheduler.tick()

    assert chat_channel.sent == []
    assert writer_calls(world) == []
    assert stored(world)["state"] == "raised"


def test_talked_about_before_its_time_and_closed_nothing_is_sent(
    world: World, chat_channel: FakeChatChannel
) -> None:
    promise_tonight_at_eleven(world)
    move_to(world, ELEVEN_PM_SINGAPORE - timedelta(hours=3))
    chat(world, "actually let's talk about my daughter and twin now")
    end_chat(world, {"curiosity": 1, "close": True})
    move_to(world, ELEVEN_PM_SINGAPORE)
    chat_channel.sent.clear()

    world.scheduler.tick()

    assert chat_channel.sent == []
    assert stored(world)["state"] == "closed"


def test_a_user_who_moved_to_london_gets_it_at_londons_morning(
    world: World, chat_channel: FakeChatChannel
) -> None:
    chat(world, "can we talk about my daughter and twin tomorrow morning?")
    end_chat(world, promised_entry(raise_time="09:00"))
    with world.engine.begin() as connection:
        connection.execute(text("UPDATE users SET time_zone = 'Europe/London'"))
    nine_am_singapore = datetime(2026, 11, 12, 1, 0, tzinfo=UTC)
    nine_am_london = datetime(2026, 11, 12, 9, 0, tzinfo=UTC)
    move_to(world, nine_am_singapore)
    chat_channel.sent.clear()

    world.scheduler.tick()

    assert chat_channel.sent == []
    move_to(world, nine_am_london)
    world.chat_model.script("Morning! You wanted to talk about your family today.")

    world.scheduler.tick()

    assert [sent.text for sent in chat_channel.sent] == [
        "Morning! You wanted to talk about your family today."
    ]
    assert stored(world)["state"] == "raised"


def test_their_reply_starts_a_chat_the_promised_topic_was_raised_in(
    world: World, chat_channel: FakeChatChannel
) -> None:
    promise_tonight_at_eleven(world)
    move_to(world, ELEVEN_PM_SINGAPORE)
    world.chat_model.script(TONIGHT)
    world.scheduler.tick()

    planner_saw = chat(world, "yeah, still upset about it")

    reply_call = world.chat_model.calls[-1]
    assert [without_times(line.text) for line in reply_call.history][-2:] == [
        TONIGHT,
        "yeah, still upset about it",
    ]
    assert "A Promised Topic is waiting." not in planner_saw
    topic = stored(world)
    assert topic["raised_conversation_id"] is not None
    [follow_up] = follow_ups(world)
    assert follow_up["conversation_id"] == topic["raised_conversation_id"]


def test_a_check_in_due_soon_after_is_skipped(
    world: World, chat_channel: FakeChatChannel
) -> None:
    headers = auth_headers(world.auth_verifier, "user_maya")
    answers = onboarding_answers(check_ins_enabled=True, check_in_frequency="most_days")
    assert (
        world.client.put("/api/onboarding", json=answers, headers=headers).status_code
        == 200
    )
    promise_tonight_at_eleven(world)
    move_to(world, ELEVEN_PM_SINGAPORE)
    world.chat_model.script(TONIGHT)
    world.scheduler.tick()
    with world.engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET check_in_next_due_at = :due"),
            {"due": datetime(2026, 11, 11, 23, 30, tzinfo=UTC)},
        )
    move_to(world, datetime(2026, 11, 11, 23, 30, tzinfo=UTC))
    chat_channel.sent.clear()

    world.scheduler.tick()

    assert chat_channel.sent == []
    [check_in] = rows(world, "SELECT outcome, skip_reason FROM check_ins")
    assert check_in["outcome"] == "skipped"


def test_a_day_without_a_time_is_never_sent_on_its_own(
    world: World, chat_channel: FakeChatChannel
) -> None:
    chat(world, "can we talk about my daughter and twin tomorrow?")
    end_chat(world, promised_entry(raise_time=None))
    move_to(world, datetime(2026, 11, 12, 1, 0, tzinfo=UTC))
    chat_channel.sent.clear()

    world.scheduler.tick()

    assert chat_channel.sent == []
    assert stored(world)["named_time"] is False
