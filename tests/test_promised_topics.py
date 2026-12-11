"""A Promised Topic is caught at Conversation end and raised first (issue 03).

The test User lives in Asia/Singapore (UTC+8). The clock starts on Wed 11 Nov
2026 at 17:00 Singapore time.
"""

from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.direction_rules import DUE_NOTE
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    LifeArea,
)
from companion.core.promised_topics import (
    PROMISED_TOPIC_FIRST_REASON,
    PROMISED_TOPIC_FOR_REPLY,
)
from tests.fakes import (
    casual_planner_answer,
    director_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_conversation_director import directions, director_sees
from tests.test_curiosities import end_current_conversation
from tests.test_due_journey import (
    PULL_BACK_NAME,
    journey_line,
    number_of,
    two_unstarted_journeys,
)
from tests.test_formulation_sharing import the_user_id
from tests.test_journeys import World, rows
from tests.test_journeys import world as world_in_utc
from tests.test_understand_stage_planner import (
    at_validate,
    latest_turn,
    planner_sees,
    say,
)

__all__ = ["world_in_utc"]

FAMILY = "How are you feeling about your daughter and your twin?"
FAMILY_WHY = "They never gave back the support she gave; she asked to go on tomorrow."
FAMILY_GOAL = "how she sees it after a night's sleep"
WALKS = "Did the morning walks stick?"
DESK = "Did the new desk arrive?"
PROMISED_SECTION = "A Promised Topic is waiting."
OPENING_REASON = "A calm Opening: carry the Due Journey on."
PLAN_AIM = "Ask when it last happened with a friend."


@pytest.fixture
def world(world_in_utc: World) -> World:
    """The running app, its User living in Singapore."""
    with world_in_utc.engine.begin() as connection:
        connection.execute(text("UPDATE users SET time_zone = 'Asia/Singapore'"))
    return world_in_utc


def a_curiosity(world: World, question: str, **fields: Any) -> Curiosity:
    """A waiting Curiosity of the test User, with the given fields set."""
    return Curiosity(
        id=uuid4(),
        user_id=the_user_id(world.engine),
        question=question,
        why=fields.pop("why", "Zeph wonders."),
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.WAITING,
        created_at=world.clock.now(),
        aim=CuriosityAim.LOOK_BACK,
        goal=fields.pop("goal", "how it went"),
        purpose=CuriosityPurpose.LIFE_MAP,
        life_area=LifeArea.FAMILY,
        **fields,
    )


def store(world: World, *curiosities: Curiosity) -> None:
    """Save Curiosities as they are."""
    build_postgres_repositories(world.engine).curiosities.save_changes(
        CuriosityChanges(added=list(curiosities), updated=[], reactions={})
    )


def store_promised_topic(
    world: World, question: str = FAMILY, raise_from: datetime | None = None
) -> UUID:
    """Save a waiting Promised Topic, to raise from a time on the User's clock."""
    topic = a_curiosity(
        world,
        question,
        why=FAMILY_WHY,
        goal=FAMILY_GOAL,
        promised=True,
        raise_from=raise_from,
    )
    store(world, topic)
    return topic.id


def stored(world: World, question: str = FAMILY) -> dict[str, Any]:
    """One saved Curiosity, by its question."""
    [row] = [
        row
        for row in rows(world, "SELECT * FROM curiosities ORDER BY position")
        if row["question"] == question
    ]
    return row


def chat(world: World, message: str, **plan: Any) -> str:
    """Send a message a minute after the last; return what its Casual Planner saw."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_casual_planner(casual_planner_answer(**plan))
    world.chat_model.script("mm, tell me more")
    send_to_webhook(world.client, telegram_text_update(message))
    return str(world.chat_model.casual_planner_calls[-1].history[0].text)


def reply_told(world: World) -> str:
    """What the latest reply call was told."""
    return str(world.chat_model.calls[-1].instructions)


def end_chat(world: World, *curiosities: dict[str, Any]) -> None:
    """End the Conversation with what the keeping model answers."""
    end_current_conversation(
        world.chat_model,
        world.clock,
        world.scheduler,
        world.seeded_settings,
        list(curiosities),
    )


def promised_entry(**fields: Any) -> dict[str, Any]:
    """A new Promised Topic as the keeping model writes it."""
    return {
        "aim": "look_back",
        "ask": FAMILY,
        "why": FAMILY_WHY,
        "goal": FAMILY_GOAL,
        "area": "family",
        "sensitivity": "medium",
        "promised": True,
        "raise_day": "tomorrow",
        "raise_time": None,
        **fields,
    }


def test_asking_to_continue_tomorrow_ends_with_a_promised_topic_in_their_time_zone(
    world: World,
) -> None:
    """Said at 04:01 Singapore time on 12 Nov (20:01 UTC on 11 Nov)."""
    world.clock.advance(timedelta(hours=11))

    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())

    topic = stored(world)
    assert topic["promised"] is True
    assert topic["raise_from"] == datetime(2026, 11, 13, 0, 0)
    assert topic["state"] == "waiting"
    assert (topic["not_before"], topic["not_after"]) == (None, None)


def test_tomorrow_said_at_1_am_their_time_is_the_same_date(world: World) -> None:
    """Said at 01:01 Singapore time on 12 Nov."""
    world.clock.advance(timedelta(hours=8))

    chat(world, "talk tomorrow morning? need to sleep")
    end_chat(world, promised_entry(raise_time="09:00"))

    assert stored(world)["raise_from"] == datetime(2026, 11, 12, 9, 0)


def test_the_keeping_model_is_shown_a_waiting_promised_topic(world: World) -> None:
    store_promised_topic(world, raise_from=datetime(2026, 11, 12, 9, 0))

    chat(world, "long day", promised_topic="urgent_new_topic")
    end_chat(world)

    shown = world.chat_model.curiosity_keeping_calls[-1].history[0].text
    assert "a Promised Topic, to raise from 12 Nov 2026 09:00" in shown


def test_the_next_days_first_opening_raises_it_even_with_a_due_journey_waiting(
    world: World,
) -> None:
    due_id = two_unstarted_journeys(world)
    chat(world, "can we talk about my daughter and my twin tomorrow?")
    end_chat(world, promised_entry())
    world.clock.advance(timedelta(hours=16))
    world.chat_model.script_director(
        director_answer("understand", number_of(world, due_id), OPENING_REASON)
    )

    planner_saw = chat(world, "morning!")

    shown = director_sees(world)
    assert f'A Promised Topic is waiting: "{FAMILY}"' in shown
    assert DUE_NOTE not in journey_line(shown, PULL_BACK_NAME)
    record = directions(world)[-1]
    assert (record["direction"], record["journey_id"]) == ("casual", None)
    assert record["reason"] == PROMISED_TOPIC_FIRST_REASON
    assert record["due_journey_id"] is None
    assert PROMISED_SECTION in planner_saw
    assert FAMILY in planner_saw
    told = reply_told(world)
    assert PROMISED_TOPIC_FOR_REPLY in told
    assert FAMILY in told
    topic = stored(world)
    assert (topic["state"], topic["times_raised"]) == ("raised", 1)


def test_it_is_not_raised_before_its_time_and_never_as_an_ordinary_curiosity(
    world: World,
) -> None:
    store_promised_topic(world, raise_from=datetime(2026, 11, 12, 0, 0))

    planner_saw = chat(world, "hey, back again tonight")

    assert PROMISED_SECTION not in planner_saw
    assert FAMILY not in planner_saw
    assert stored(world)["state"] == "waiting"


def test_the_model_cannot_drop_it(world: World) -> None:
    store_promised_topic(world)

    chat(
        world,
        "haha yeah",
        need="Be heard",
        promised_topic="keep it light",
        no_curiosity_why="Light mood, late.",
    )

    assert PROMISED_TOPIC_FOR_REPLY in reply_told(world)
    assert stored(world)["state"] == "raised"


def test_an_overwhelmed_user_is_not_asked_and_it_waits(world: World) -> None:
    store_promised_topic(world)
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", distress="overwhelmed")
    )

    planner_saw = chat(world, "I can't cope today")

    assert PROMISED_SECTION not in planner_saw
    assert stored(world)["state"] == "waiting"


def test_not_today_moves_it_to_the_next_chat_and_a_second_not_now_makes_it_ordinary(
    world: World,
) -> None:
    store_promised_topic(world)

    chat(world, "morning!")
    chat(world, "not today, ok?", curiosity_taken="brushed_off")
    end_chat(world, {"curiosity": 1, "reaction": "brushed_off"})

    topic = stored(world)
    assert (topic["promised"], topic["state"]) == (True, "waiting")
    assert (topic["raise_from"], topic["promise_put_offs"]) == (None, 1)

    world.clock.advance(timedelta(days=1))
    assert PROMISED_SECTION in chat(world, "hey")
    assert PROMISED_TOPIC_FOR_REPLY in reply_told(world)
    chat(world, "not now", curiosity_taken="brushed_off")
    end_chat(world)

    topic = stored(world)
    assert (topic["promised"], topic["state"]) == (False, "waiting")
    assert topic["times_raised"] == 2
    assert topic["not_before"] is not None

    world.clock.advance(timedelta(days=1))
    assert PROMISED_SECTION not in chat(world, "hi again")
    assert PROMISED_TOPIC_FOR_REPLY not in reply_told(world)


def test_not_today_said_before_zeph_asks_counts_as_the_first_not_today(
    world: World,
) -> None:
    store_promised_topic(world)

    chat(
        world,
        "morning. I know I said we'd talk about them, but not today",
        promised_topic="not_today",
    )

    assert PROMISED_TOPIC_FOR_REPLY not in reply_told(world)
    topic = stored(world)
    assert (topic["state"], topic["reaction"]) == ("raised", "brushed_off")

    assert PROMISED_SECTION not in chat(world, "anyway, how are you")
    end_chat(world)

    topic = stored(world)
    assert (topic["promised"], topic["state"]) == (True, "waiting")


def test_something_urgent_comes_first_and_it_is_raised_at_the_next_calm_moment(
    world: World,
) -> None:
    store_promised_topic(world)

    chat(world, "I just lost my job", promised_topic="urgent_new_topic")

    assert PROMISED_TOPIC_FOR_REPLY not in reply_told(world)
    assert stored(world)["state"] == "waiting"

    planner_saw = chat(world, "thanks, that helped. I'll be ok")

    assert PROMISED_SECTION in planner_saw
    assert PROMISED_TOPIC_FOR_REPLY in reply_told(world)
    assert stored(world)["state"] == "raised"


def test_after_two_urgent_replies_in_a_row_code_raises_it(world: World) -> None:
    store_promised_topic(world)
    chat(world, "work is on fire", promised_topic="urgent_new_topic")
    chat(world, "still on fire", promised_topic="urgent_new_topic")
    assert stored(world)["state"] == "waiting"

    chat(world, "ok it's calmer now", promised_topic="urgent_new_topic")

    assert PROMISED_TOPIC_FOR_REPLY in reply_told(world)
    assert stored(world)["state"] == "raised"


def test_asked_and_never_answered_it_comes_back_at_the_next_chat(
    world: World,
) -> None:
    store_promised_topic(world)
    chat(world, "morning!")
    end_chat(world)

    topic = stored(world)
    assert (topic["promised"], topic["state"]) == (True, "waiting")

    world.clock.advance(timedelta(days=1))
    assert PROMISED_SECTION in chat(world, "hey")


def test_a_curiosity_zeph_asked_before_keeps_its_first_not_today(
    world: World,
) -> None:
    store(world, a_curiosity(world, FAMILY, why=FAMILY_WHY))
    chat(world, "hi", bring_up=[{"curiosity": 1, "how": "lead"}])
    chat(world, "can we talk about that tomorrow?")
    end_chat(world, {"curiosity": 1, "promised": True, "raise_day": "tomorrow"})
    world.clock.advance(timedelta(days=1))

    chat(world, "morning!")
    chat(world, "not today", curiosity_taken="brushed_off")
    end_chat(world)

    topic = stored(world)
    assert (topic["promised"], topic["state"]) == (True, "waiting")
    assert (topic["times_raised"], topic["promise_put_offs"]) == (2, 1)


def test_raised_by_the_user_first_it_counts_as_raised_and_is_not_raised_again(
    world: World,
) -> None:
    store_promised_topic(world)

    chat(
        world,
        "so, about my daughter and my twin",
        promised_topic="they_raised_it",
    )

    assert PROMISED_TOPIC_FOR_REPLY not in reply_told(world)
    topic = stored(world)
    assert (topic["state"], topic["times_raised"]) == ("raised", 1)

    planner_saw = chat(world, "it still hurts, honestly")

    assert PROMISED_SECTION not in planner_saw
    assert "A Curiosity Zeph asked earlier in this Conversation" in planner_saw
    assert PROMISED_TOPIC_FOR_REPLY not in reply_told(world)
    end_chat(world, {"curiosity": 1, "reaction": "engaged", "outcome": "learned"})

    topic = stored(world)
    assert (topic["promised"], topic["state"]) == (False, "closed")


def test_it_skips_the_pace_and_only_one_is_pushed_per_chat(world: World) -> None:
    store(world, a_curiosity(world, DESK))
    store_promised_topic(world, raise_from=datetime(2026, 11, 12, 9, 0))
    store_promised_topic(world, WALKS, raise_from=datetime(2026, 11, 12, 10, 0))
    chat(world, "hi", bring_up=[{"curiosity": 1, "how": "lead"}])
    assert stored(world, DESK)["state"] == "raised"
    end_chat(world)
    world.clock.advance(timedelta(hours=17))

    planner_saw = chat(world, "morning!")

    assert "whose time has come:\nNone." in planner_saw
    assert PROMISED_SECTION in planner_saw
    assert FAMILY in reply_told(world)
    assert stored(world)["state"] == "raised"

    planner_saw = chat(
        world, "it still hurts. anyway, what a week", curiosity_taken="engaged"
    )

    assert PROMISED_SECTION not in planner_saw
    assert PROMISED_TOPIC_FOR_REPLY not in reply_told(world)
    assert stored(world, WALKS)["state"] == "waiting"

    end_chat(world)
    assert PROMISED_SECTION in chat(world, "hey again")
    assert WALKS in reply_told(world)


def test_a_stage_planner_may_hold_its_journey_back_for_a_promised_topic(
    world: World,
) -> None:
    """The topic's time (17:03 Singapore time) comes while a Journey is under way."""
    _, journey_id = at_validate(world)
    store_promised_topic(world, raise_from=datetime(2026, 11, 11, 17, 3))
    say(world, "about that thing with Dave", stage_plan_answer(PLAN_AIM))
    assert "A Promised Topic is waiting" not in planner_sees(world)
    world.clock.advance(timedelta(minutes=3))

    say(
        world,
        "yeah, that's it really",
        stage_plan_answer(
            "Hold this.", lead_move=None, not_now_reason="promised_topic_first"
        ),
    )

    assert f'A Promised Topic is waiting: "{FAMILY}"' in planner_sees(world)
    turn = latest_turn(world)
    assert turn.index("understand_stage_planner") < turn.index("casual_planner")
    assert turn.count("understand_stage_planner") == 1
    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["held_journey_id"] == journey_id
    assert "promised_topic_first" in str(record["reason"])
    assert PROMISED_TOPIC_FOR_REPLY in reply_told(world)
    assert stored(world)["state"] == "raised"
