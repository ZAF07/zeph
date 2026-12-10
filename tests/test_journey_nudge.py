from datetime import timedelta
from typing import Any
from uuid import UUID

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.journey_nudges import (
    DIRECTOR_LISTED,
    DIRECTOR_OFFERED,
    JOURNEYS_HEADER,
    LISTED_NOTE,
    NOT_NOW_BRIEF,
    OFFER_NOTE,
    OFFERED_NOTE,
)
from companion.core.journey_rules import apply_brush_off
from tests.fakes import (
    casual_planner_answer,
    director_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_conversation import set_platform_setting
from tests.test_conversation_director import (
    PLAIN_NAME,
    directions,
    director_sees,
    started_reflect_journey,
)
from tests.test_journeys import MEANING_AIM, World, end_now, rows, world

__all__ = ["world"]

REST = timedelta(days=3)


def pause_by_brush_offs(
    world: World, journey_id: UUID, days_ago: int, rest: timedelta = REST
) -> None:
    """Rest a Journey with two brush-offs some days ago."""
    repositories = build_postgres_repositories(world.engine)
    [journey] = [
        journey
        for journey in repositories.journeys.list_for_user(the_user(world))
        if journey.id == journey_id
    ]
    when = world.clock.now() - timedelta(days=days_ago)
    repositories.journeys.save(
        apply_brush_off(apply_brush_off(journey, when, rest), when, rest)
    )


def the_user(world: World) -> UUID:
    """The connected User's ID."""
    [row] = rows(world, "SELECT id FROM users")
    user_id: UUID = row["id"]
    return user_id


def paused_journey(world: World, days_ago: int = 5) -> UUID:
    """A Reflect User's started Reflect Journey, paused by brush-offs."""
    journey_id = started_reflect_journey(world)
    pause_by_brush_offs(world, journey_id, days_ago)
    return journey_id


def casual_turn(
    world: World,
    message: str,
    nudge: str | None = None,
    struggling: bool = False,
) -> None:
    """Send a message the Director keeps Casual, a minute later.

    Args:
        world: The running app.
        message: The User's text.
        nudge: What the Casual Planner answers for "journey_nudge"; None
            leaves it out.
        struggling: Whether the Understanding finds them struggling, so no
            Director call is made.
    """
    world.clock.advance(timedelta(minutes=1))
    if struggling:
        world.chat_model.script_understanding(
            understanding_answer(mood="desperate", intensity="high", struggling=True)
        )
    else:
        world.chat_model.script_director(director_answer("casual", None, "Chatting."))
    world.chat_model.script_casual_planner(casual_planner_answer(journey_nudge=nudge))
    world.chat_model.script("haha nice")
    send_to_webhook(world.client, telegram_text_update(message))


def casual_sees(world: World) -> str:
    """What the latest Casual Planner call was given."""
    return world.chat_model.casual_planner_calls[-1].history[0].text


def reply_brief(world: World) -> str:
    """The instructions of the latest reply."""
    return world.chat_model.calls[-1].instructions


def nudges(world: World) -> list[dict[str, Any]]:
    """Every Journey nudge, oldest first."""
    return rows(world, "SELECT * FROM journey_nudges ORDER BY offered_at")


def journey_row(world: World, journey_id: UUID) -> dict[str, Any]:
    """The stored Journey's status, brush-offs and pause time."""
    [row] = rows(
        world,
        f"SELECT status, brush_offs, paused_at FROM journeys WHERE id = '{journey_id}'",
    )
    return row


def test_owners_example_nudge_yes_list_pick_carries_on_the_paused_journey(
    world: World,
) -> None:
    journey_id = paused_journey(world)

    casual_turn(world, "haha that was great", nudge="offer")

    shown = casual_sees(world)
    assert JOURNEYS_HEADER in shown
    assert f"- {PLAIN_NAME}: Reflect, paused for a while." in shown
    assert OFFER_NOTE in shown
    assert "ask lightly whether they'd like to explore" in reply_brief(world)
    [offered] = nudges(world)
    assert offered["state"] == "offered"

    casual_turn(world, "oh yeah sure!", nudge="list")

    assert DIRECTOR_OFFERED in director_sees(world)
    assert f"- [1] {PLAIN_NAME}" in director_sees(world)
    assert OFFERED_NOTE in casual_sees(world)
    assert f"Name their Journeys in their own terms, {PLAIN_NAME}," in reply_brief(
        world
    )
    [listed] = nudges(world)
    assert listed["state"] == "listed"

    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(director_answer("reflect", 1, "They picked it."))
    world.chat_model.script_reflect_stage_planner(stage_plan_answer(MEANING_AIM))
    world.chat_model.script("okay, let's go")
    send_to_webhook(world.client, telegram_text_update("the saying yes one"))

    assert DIRECTOR_LISTED in director_sees(world)
    last = directions(world)[-1]
    assert (last["direction"], last["journey_id"]) == ("reflect", journey_id)
    assert len(world.chat_model.reflect_stage_planner_calls) == 1
    assert MEANING_AIM in reply_brief(world)
    [accepted] = nudges(world)
    assert accepted["state"] == "accepted"
    assert accepted["picked_journey_id"] == journey_id
    assert journey_row(world, journey_id) == {
        "status": "active",
        "brush_offs": 0,
        "paused_at": None,
    }


def test_whatever_you_think_lets_the_director_pick_and_carries_on(
    world: World,
) -> None:
    journey_id = paused_journey(world)
    casual_turn(world, "haha that was great", nudge="offer")
    casual_turn(world, "oh yeah sure!", nudge="list")

    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(
        director_answer("reflect", 1, "They let Zeph pick.")
    )
    world.chat_model.script_reflect_stage_planner(stage_plan_answer(MEANING_AIM))
    world.chat_model.script("okay")
    send_to_webhook(world.client, telegram_text_update("whatever you think"))

    assert directions(world)[-1]["journey_id"] == journey_id
    assert journey_row(world, journey_id)["status"] == "active"


def test_a_journey_paused_within_the_wait_is_not_nudged(world: World) -> None:
    paused_journey(world, days_ago=1)

    casual_turn(world, "haha that was great", nudge="offer")

    assert JOURNEYS_HEADER not in casual_sees(world)
    assert nudges(world) == []


def test_a_journey_whose_rest_is_over_can_be_nudged(world: World) -> None:
    assert world.seeded_settings["journey_rest_after_brush_offs_days"] == 3
    journey_id = started_reflect_journey(world)
    pause_by_brush_offs(world, journey_id, days_ago=1, rest=timedelta(days=1))

    casual_turn(world, "haha that was great", nudge="offer")

    assert OFFER_NOTE in casual_sees(world)
    assert [row["state"] for row in nudges(world)] == ["offered"]


def test_no_nudge_while_struggling(world: World) -> None:
    paused_journey(world)

    casual_turn(world, "I can't cope today", nudge="offer", struggling=True)

    assert JOURNEYS_HEADER not in casual_sees(world)
    assert nudges(world) == []


def test_at_most_one_nudge_per_conversation(world: World) -> None:
    paused_journey(world)
    casual_turn(world, "haha that was great", nudge="offer")
    casual_turn(world, "nah not now", nudge="not_now")

    casual_turn(world, "anyway, lunch was good", nudge="offer")

    shown = casual_sees(world)
    assert f"- {PLAIN_NAME}: Reflect, paused for a while." in shown
    assert OFFER_NOTE not in shown
    assert OFFERED_NOTE not in shown
    assert [row["state"] for row in nudges(world)] == ["not_now"]


def test_a_nudge_they_talk_past_is_let_go(world: World) -> None:
    paused_journey(world)
    casual_turn(world, "haha that was great", nudge="offer")
    casual_turn(world, "oh look a dog", nudge=None)

    casual_turn(world, "so cute", nudge="list")

    assert OFFERED_NOTE not in casual_sees(world)
    assert LISTED_NOTE not in casual_sees(world)
    assert [row["state"] for row in nudges(world)] == ["offered"]


def test_not_now_counts_nothing(world: World) -> None:
    journey_id = paused_journey(world)
    set_platform_setting(world.engine, "journey_asks_per_week", 1)
    casual_turn(world, "haha that was great", nudge="offer")

    casual_turn(world, "nah not now", nudge="not_now")

    assert NOT_NOW_BRIEF in reply_brief(world)
    assert journey_row(world, journey_id)["brush_offs"] == 2
    end_now(world)
    casual_turn(world, "morning!", nudge="offer")
    assert OFFER_NOTE in casual_sees(world)
    assert [row["state"] for row in nudges(world)] == ["not_now", "offered"]


def test_a_nudge_doesnt_count_toward_the_weekly_cap(world: World) -> None:
    started_reflect_journey(world)
    set_platform_setting(world.engine, "journey_asks_per_week", 1)
    casual_turn(world, "haha that was great", nudge="offer")
    end_now(world)

    casual_turn(world, "morning!", nudge="offer")

    assert OFFER_NOTE in casual_sees(world)
    assert len(nudges(world)) == 2


def test_a_pick_past_the_weekly_cap_is_still_allowed(world: World) -> None:
    journey_id = paused_journey(world)
    set_platform_setting(world.engine, "journey_asks_per_week", 1)
    casual_turn(world, "haha that was great", nudge="offer")

    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(director_answer("reflect", 1, "They picked it."))
    world.chat_model.script_reflect_stage_planner(stage_plan_answer(MEANING_AIM))
    world.chat_model.script("okay")
    send_to_webhook(world.client, telegram_text_update("yes! the saying yes one"))

    assert directions(world)[-1]["journey_id"] == journey_id
    assert nudges(world)[0]["state"] == "accepted"


def test_an_active_journey_is_shown_so_casual_can_ask_how_it_is_going(
    world: World,
) -> None:
    started_reflect_journey(world)

    casual_turn(world, "hey")

    shown = casual_sees(world)
    assert f"- {PLAIN_NAME}: Reflect, they're on it." in shown
    assert "Meaning" not in shown.split(JOURNEYS_HEADER)[1].split("\n\n")[0]
