"""A due Check-in opens with a Promised Topic or yesterday's Lead (issue 07).

The test User lives in Asia/Singapore (UTC+8), with the seeded Quiet Hours
22:00 to 07:30. The clock starts on Wed 11 Nov 2026 at 17:00 Singapore
time; the morning Check-in is due on Thu 12 Nov at 07:30 Singapore time.
"""

import logging
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text

from companion.core.check_in_openers import (
    LEAD_OPENER_FOR_CHECK_IN,
    OPENER_ASK_ONCE_MORE_NOTE,
    OPENER_NOT_TAKEN_WARNING,
    PROMISED_TOPIC_OPENER_FOR_CHECK_IN,
)
from companion.core.leads import LEAD_GOAL, LEAD_OPENED_BY_CHECK_IN
from companion.core.models import CuriosityAim, CuriosityPurpose, ThreadReaction
from tests.fakes import FakeChatChannel
from tests.telegram_helpers import (
    auth_headers,
    onboarding_answers,
)
from tests.test_curiosity_check_in import WONDERING, wondering_answer
from tests.test_journeys import World, rows
from tests.test_promised_topics import (
    FAMILY,
    a_curiosity,
    chat,
    end_chat,
    promised_entry,
    store,
    stored,
    world_in_utc,
)
from tests.test_promised_topics import world as world_in_singapore

__all__ = ["world_in_singapore", "world_in_utc"]

MOMENT = "her daughter and twin weren't there for her → she is giving up on them"
LEAD_QUESTION = "Has giving a lot and getting nothing back happened before?"
FEELING_FIRST = (
    "Morning Maya. Been thinking about what you said yesterday about your "
    "daughter and twin. How are you feeling about it today?"
)
PROMISE_OPENER = "Morning! You wanted to talk about your daughter and twin today."
OPENER_START = PROMISED_TOPIC_OPENER_FOR_CHECK_IN.split("{")[0]
LEAD_OPENER_START = LEAD_OPENER_FOR_CHECK_IN.split("{")[0]
SKIP = '{"decision": "skip", "reason": "a quiet morning"}'
CASUAL_HELLO = '{"decision": "send", "kind": "A casual hello", "message": "hey!"}'


@pytest.fixture
def world(world_in_singapore: World) -> World:
    """The running app, its Singapore User with Check-ins on "most days"."""
    headers = auth_headers(world_in_singapore.auth_verifier, "user_maya")
    answers = onboarding_answers(check_ins_enabled=True, check_in_frequency="most_days")
    response = world_in_singapore.client.put(
        "/api/onboarding", json=answers, headers=headers
    )
    assert response.status_code == 200
    return world_in_singapore


def at_half_past_seven_next_morning(world: World) -> None:
    """Move to Thu 12 Nov 07:30 Singapore time, with the Check-in due then."""
    morning = datetime(2026, 11, 11, 23, 30, tzinfo=world.clock.now().tzinfo)
    world.clock.advance(morning - world.clock.now())
    with world.engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET check_in_next_due_at = :now"),
            {"now": world.clock.now()},
        )


def check_in_calls(world: World) -> list[str]:
    """What each Check-in model call was told, oldest first."""
    return [
        str(call.history[0].text)
        for call in world.chat_model.calls
        if "Check-in Kinds you may choose from" in str(call.history[0].text)
    ]


def offered_kinds(told: str) -> list[str]:
    """The Kind names a Check-in call was offered."""
    section = told.split("\n\n")[0]
    return [line[2:].split(":")[0] for line in section.splitlines()[1:]]


def store_lead(world: World, chat_day: date | None, **fields: Any) -> None:
    """Save a waiting Lead Curiosity from the chat of a given day."""
    store(
        world,
        replace(
            a_curiosity(world, LEAD_QUESTION, goal=LEAD_GOAL),
            aim=CuriosityAim.LEARNING_AIM,
            purpose=CuriosityPurpose.LEAD,
            life_area=None,
            moment=MOMENT,
            lead_chat_day=chat_day,
            **fields,
        ),
    )


def test_a_due_check_in_opens_with_the_promised_topic(
    world: World, chat_channel: FakeChatChannel
) -> None:
    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())
    at_half_past_seven_next_morning(world)
    world.chat_model.script(wondering_answer(PROMISE_OPENER, 1))

    world.scheduler.tick()

    [told] = check_in_calls(world)
    assert offered_kinds(told) == [WONDERING]
    assert OPENER_START in told
    assert FAMILY in told
    assert chat_channel.sent[-1].text == PROMISE_OPENER
    topic = stored(world)
    assert (topic["state"], topic["times_raised"]) == ("raised", 1)
    assert topic["promised"] is True
    [check_in] = rows(world, "SELECT opener, curiosity_id FROM check_ins")
    assert check_in == {"opener": "promised_topic", "curiosity_id": topic["id"]}


def test_put_off_to_a_new_time_after_the_check_in_it_is_promised_again(
    world: World,
) -> None:
    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())
    at_half_past_seven_next_morning(world)
    world.chat_model.script(wondering_answer(PROMISE_OPENER, 1))
    world.scheduler.tick()

    chat(world, "can't now, on the train. tonight after work?")
    end_chat(
        world,
        {"curiosity": 1, "promised": True, "raise_day": "today", "raise_time": "18:30"},
        {"curiosity": 1, "reaction": "engaged", "outcome": "partly"},
    )

    topic = stored(world)
    assert (topic["state"], topic["promised"]) == ("waiting", True)
    assert topic["raise_from"] == datetime(2026, 11, 12, 18, 30)
    assert topic["named_time"] is True


def test_the_promised_topic_opens_it_past_the_weekly_curiosity_limit(
    world: World, chat_channel: FakeChatChannel
) -> None:
    world.seeded_settings["curiosity_check_ins_per_week"] = 0
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE platform_settings SET value = '0' "
                "WHERE key = 'curiosity_check_ins_per_week'"
            )
        )
    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())
    at_half_past_seven_next_morning(world)
    world.chat_model.script(wondering_answer(PROMISE_OPENER, 1))

    world.scheduler.tick()

    assert chat_channel.sent[-1].text == PROMISE_OPENER
    assert stored(world)["state"] == "raised"


def test_a_skip_is_asked_once_more_then_logged_and_the_topic_waits(
    world: World, chat_channel: FakeChatChannel, caplog: pytest.LogCaptureFixture
) -> None:
    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())
    at_half_past_seven_next_morning(world)
    world.chat_model.script(SKIP)
    world.chat_model.script(SKIP)
    chat_channel.sent.clear()

    with caplog.at_level(logging.WARNING):
        world.scheduler.tick()

    first, second = check_in_calls(world)
    assert OPENER_ASK_ONCE_MORE_NOTE.split("{")[0] not in first
    assert OPENER_ASK_ONCE_MORE_NOTE.split("{")[0] in second
    assert OPENER_NOT_TAKEN_WARNING in caplog.text
    assert chat_channel.sent == []
    [check_in] = rows(world, "SELECT outcome, opener FROM check_ins")
    assert check_in == {"outcome": "skipped", "opener": None}
    assert stored(world)["state"] == "waiting"


def test_a_skip_then_a_send_on_the_retry_is_sent(
    world: World, chat_channel: FakeChatChannel
) -> None:
    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())
    at_half_past_seven_next_morning(world)
    world.chat_model.script(SKIP)
    world.chat_model.script(wondering_answer(PROMISE_OPENER, 1))

    world.scheduler.tick()

    assert chat_channel.sent[-1].text == PROMISE_OPENER
    assert stored(world)["state"] == "raised"


def test_a_lead_from_yesterdays_chat_opens_it_feeling_first(
    world: World, chat_channel: FakeChatChannel
) -> None:
    store_lead(world, chat_day=date(2026, 11, 11))
    at_half_past_seven_next_morning(world)
    world.chat_model.script(wondering_answer(FEELING_FIRST, 1))

    world.scheduler.tick()

    [told] = check_in_calls(world)
    assert offered_kinds(told) == [WONDERING]
    assert LEAD_OPENER_START in told
    assert MOMENT in told
    assert "Never a probing question" in told
    assert LEAD_QUESTION not in told
    assert chat_channel.sent[-1].text == FEELING_FIRST
    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["times_raised"]) == ("raised", 1)
    [check_in] = rows(world, "SELECT opener FROM check_ins")
    assert check_in["opener"] == "lead"


def test_a_lead_two_days_later_does_not_open_it(world: World) -> None:
    store_lead(world, chat_day=date(2026, 11, 10))
    at_half_past_seven_next_morning(world)
    world.chat_model.script(
        '{"decision": "send", "kind": "A casual hello", "message": "hey!"}'
    )

    world.scheduler.tick()

    [told] = check_in_calls(world)
    assert WONDERING not in offered_kinds(told)
    assert LEAD_OPENER_START not in told
    assert stored(world, LEAD_QUESTION)["state"] == "waiting"


def test_a_lead_last_brushed_off_does_not_open_it(world: World) -> None:
    store_lead(world, chat_day=date(2026, 11, 11), reaction=ThreadReaction.BRUSHED_OFF)
    at_half_past_seven_next_morning(world)
    world.chat_model.script(
        '{"decision": "send", "kind": "A casual hello", "message": "hey!"}'
    )

    world.scheduler.tick()

    [told] = check_in_calls(world)
    assert LEAD_OPENER_START not in told
    assert stored(world, LEAD_QUESTION)["state"] == "waiting"


def test_after_the_lead_check_in_the_chat_asks_for_another_occasion(
    world: World,
) -> None:
    store_lead(world, chat_day=date(2026, 11, 11))
    at_half_past_seven_next_morning(world)
    world.chat_model.script(wondering_answer(FEELING_FIRST, 1))
    world.scheduler.tick()

    planner_saw = chat(world, "still sad tbh", lead="ask")

    assert MOMENT in planner_saw
    assert LEAD_OPENED_BY_CHECK_IN in planner_saw
    [plan] = rows(world, "SELECT form FROM casual_plans")
    assert plan["form"]["lead_choice"] == "ask"
    end_chat(world)
    leads = [
        row
        for row in rows(world, "SELECT * FROM curiosities")
        if row["purpose"] == "lead"
    ]
    assert [(lead["question"], lead["state"]) for lead in leads] == [
        (LEAD_QUESTION, "waiting")
    ]


def test_an_unanswered_promised_topic_check_in_is_put_off_to_the_next_chat(
    world: World,
) -> None:
    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())
    at_half_past_seven_next_morning(world)
    world.chat_model.script(wondering_answer(PROMISE_OPENER, 1))
    world.scheduler.tick()

    world.clock.advance(timedelta(hours=24, minutes=1))
    world.scheduler.tick()

    topic = stored(world)
    assert (topic["state"], topic["promised"], topic["raise_from"]) == (
        "waiting",
        True,
        None,
    )
    assert topic["promise_put_offs"] == 1


def test_an_unanswered_lead_check_in_counts_as_a_try_and_waits(world: World) -> None:
    store_lead(world, chat_day=date(2026, 11, 11))
    at_half_past_seven_next_morning(world)
    world.chat_model.script(wondering_answer(FEELING_FIRST, 1))
    world.scheduler.tick()

    world.clock.advance(timedelta(hours=24, minutes=1))
    world.scheduler.tick()

    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["times_raised"]) == ("waiting", 1)
