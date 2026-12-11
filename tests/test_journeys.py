import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.core.direction_rules import AWAITS_INVITATION_NOTE, DUE_NOTE
from companion.core.stage_planner import ASK_ONCE_MORE_NOTE, INVITATION_BRIEF_LINE
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
    director_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.telegram_helpers import (
    auth_headers,
    connect_telegram,
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_conversation import set_platform_setting
from tests.test_curiosities import end_current_conversation
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import (
    publish_pleasing,
    seed_formulation,
    the_user_id,
)

ONLY_IF_THEY_RAISE = "Take it only if their own latest message raises this topic."
MEANING_AIM = "Ask where it shows up most in their week."
OUTCOME = "it's always Dave, and honestly my mum too"
THEIR_WORDS = f"hmm, {OUTCOME}. I just can't say no to them"


@dataclass
class World:
    """The running app and its fakes, for one test."""

    client: TestClient
    auth_verifier: FakeAuthVerifier
    chat_model: ScriptedChatModel
    embedder: FakeEmbedder
    clock: FakeClock
    scheduler: FakeScheduler
    seeded_settings: dict[str, Any]
    engine: Engine


@pytest.fixture
def world(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> World:
    """A User connected to Telegram, with the app's fakes."""
    connect_telegram(client, auth_verifier, chat_channel)
    return World(
        client,
        auth_verifier,
        chat_model,
        embedder,
        clock,
        scheduler,
        seeded_settings,
        engine,
    )


def give_tier(world: World, tier: str) -> None:
    """Set the User's own Tier."""
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO user_tiers (user_id, tier, changed_at) "
                "VALUES (:user_id, :tier, :now)"
            ),
            {
                "user_id": the_user_id(world.engine),
                "tier": tier,
                "now": world.clock.now(),
            },
        )


def recognised_formulation(world: World) -> UUID:
    """Store a Formulation the User recognised, with 3 supporting Observations.

    It turns Supported and relevant at the next Conversation end.
    """
    return seed_formulation(
        world.engine,
        world.clock,
        publish_pleasing(world.engine, world.embedder),
        status="exploring",
        supporting=3,
        shared_at=world.clock.now() - timedelta(days=5),
        reacted_at=world.clock.now() - timedelta(days=4),
        recognised_at=world.clock.now() - timedelta(days=4),
    )


def end_now(world: World, *judging: dict[str, Any]) -> None:
    """End the Conversation, the Journey judging call answering with entries."""
    if judging:
        world.chat_model.script_journey_judging(json.dumps({"journeys": list(judging)}))
    end_current_conversation(
        world.chat_model, world.clock, world.scheduler, world.seeded_settings, []
    )


def chat_then_end(world: World, *judging: dict[str, Any]) -> None:
    """Send one plain message, then end the Conversation."""
    send(world.client, world.chat_model, world.clock, "hey there")
    end_now(world, *judging)


def rows(world: World, query: str) -> list[dict[str, Any]]:
    """Run a query and return its rows."""
    with world.engine.connect() as connection:
        return [dict(row) for row in connection.execute(text(query)).mappings()]


def invitations(world: World) -> list[dict[str, Any]]:
    """Every stored Journey invitation Curiosity, oldest first."""
    return rows(
        world,
        "SELECT * FROM curiosities WHERE aim = 'journey_invitation' ORDER BY position",
    )


def journey_steps(world: World) -> dict[str, dict[str, Any]]:
    """The one Journey's steps, by step name."""
    return {
        row["step"]: row
        for row in rows(world, "SELECT * FROM journey_steps ORDER BY position")
    }


def the_journey(world: World) -> dict[str, Any]:
    """The one stored Journey."""
    [journey] = rows(world, "SELECT * FROM journeys")
    return journey


def number_of(shown: str, words: str) -> int:
    """Find the number a listed item has in what the Casual Planner was shown."""
    match = re.search(r"\[(\d+)\][^\n]*" + re.escape(words), shown)
    assert match is not None, shown
    return int(match.group(1))


INVITE_AIM = "Invite them to look at where this shows up for them, now or later."


def invited(world: World) -> None:
    """Get a Reflect User to a Reflect Journey waiting for its invitation."""
    give_tier(world, "reflect")
    recognised_formulation(world)
    chat_then_end(world)
    world.clock.advance(timedelta(days=1))


def ask_invitation(world: World, message: str = "haha yeah") -> str:
    """Send an Opening: the Director picks the Reflect Journey and it invites.

    Returns:
        What the Reflect Stage Planner was shown.
    """
    return take_step(world, message, plan=stage_plan_answer(INVITE_AIM))


def started(world: World) -> None:
    """Get a Reflect User to a started Journey: they said yes to the invitation."""
    invited(world)
    ask_invitation(world)
    end_now(world, {"item": 1, "answer": "now", "time": None, "outcome": None})
    world.clock.advance(timedelta(days=1))


def test_a_formulation_turning_supported_makes_a_reflect_journey_and_no_curiosity(
    world: World,
) -> None:
    give_tier(world, "reflect")
    formulation_id = recognised_formulation(world)

    chat_then_end(world)

    [formulation] = rows(world, "SELECT status FROM formulations")
    assert formulation["status"] == "supported_and_relevant"
    journey = the_journey(world)
    assert (journey["formulation_id"], journey["stage"], journey["status"]) == (
        formulation_id,
        "reflect",
        "active",
    )
    steps = journey_steps(world)
    assert list(steps) == [
        "meaning",
        "origins",
        "costs_and_gains",
        "links",
        "what_i_see_now",
    ]
    assert {step["status"] for step in steps.values()} == {"pending"}
    assert invitations(world) == []


def test_an_understand_user_gets_no_journey(world: World) -> None:
    recognised_formulation(world)

    chat_then_end(world)

    assert rows(world, "SELECT status FROM formulations")[0]["status"] == (
        "supported_and_relevant"
    )
    assert rows(world, "SELECT * FROM journeys") == []


def test_an_opening_picks_the_due_reflect_journey_and_opens_with_the_invitation(
    world: World,
) -> None:
    invited(world)

    shown = ask_invitation(world, "haha yeah")

    director_saw = world.chat_model.director_calls[-1].history[0].text
    assert (
        f"step Meaning, active, {AWAITS_INVITATION_NOTE}, {DUE_NOTE}." in director_saw
    )
    turn = world.chat_model.call_order[-4:]
    assert "casual_planner" not in turn
    assert "Not started yet: this reply opens with its stage invitation." in shown
    assert world.seeded_settings["invitation_lines_start_reflect"][0] in shown
    assert world.seeded_settings["invitation_lines_follow_up_time"][0] in shown
    assert ASK_ONCE_MORE_NOTE not in shown
    told = world.chat_model.calls[-1].instructions
    assert INVITE_AIM in told
    assert INVITATION_BRIEF_LINE in told
    [ask] = rows(world, "SELECT * FROM journey_asks")
    steps = journey_steps(world)
    assert (ask["journey_step_id"], ask["raised_by"]) == (
        steps["meaning"]["id"],
        "zeph",
    )
    assert {step["status"] for step in steps.values()} == {"pending"}
    assert invitations(world) == []


def test_now_starts_meaning_in_the_same_conversation(world: World) -> None:
    invited(world)
    ask_invitation(world)

    take_step(
        world,
        "yes let's do it now",
        plan=stage_plan_answer(MEANING_AIM, starts_now=True),
    )

    steps = journey_steps(world)
    assert steps["meaning"]["status"] == "in_progress"
    assert INVITATION_BRIEF_LINE not in world.chat_model.calls[-1].instructions
    assert MEANING_AIM in world.chat_model.calls[-1].instructions
    assert len(rows(world, "SELECT * FROM journey_asks")) == 1
    shown = take_step(world, "hmm, at work mostly")
    assert "Not started yet" not in shown
    assert "Reflect, step Meaning." in shown

    end_now(world, {"item": 1, "answer": "not_reached", "time": None, "outcome": None})

    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "[1] Step Meaning of Reflect" in judged
    assert journey_steps(world)["meaning"]["status"] == "in_progress"
    assert the_journey(world)["status"] == "active"


def test_yes_at_conversation_end_starts_meaning_which_is_then_reached(
    world: World,
) -> None:
    invited(world)
    ask_invitation(world)

    end_now(world, {"item": 1, "answer": "now", "time": None, "outcome": None})

    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "[1] Stage invitation: start Reflect" in judged
    steps = journey_steps(world)
    assert steps["meaning"]["status"] == "in_progress"
    world.clock.advance(timedelta(days=1))

    shown = take_step(world, "work was fine today, quiet")

    assert "Reflect, step Meaning." in shown
    assert "The knowledge it rests on:" in shown
    assert "Not started yet" not in shown
    asks = rows(world, "SELECT * FROM journey_asks ORDER BY asked_at")
    assert [ask["journey_step_id"] for ask in asks] == [steps["meaning"]["id"]] * 2
    assert MEANING_AIM in world.chat_model.calls[-1].instructions
    send(world.client, world.chat_model, world.clock, THEIR_WORDS)

    end_now(
        world,
        {"item": 1, "answer": "reached", "time": None, "outcome": OUTCOME},
    )

    meaning = journey_steps(world)["meaning"]
    assert meaning["status"] == "reached"
    assert meaning["outcome"] == OUTCOME
    assert meaning["reached_at"] is not None
    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "[1] Step Meaning of Reflect" in judged


def test_another_day_with_a_time_stores_the_time_on_the_step(world: World) -> None:
    invited(world)
    ask_invitation(world)
    take_step(world, "not now, maybe Thursday 7pm?")

    end_now(
        world,
        {"item": 1, "answer": "time", "time": "2026-12-10 19:00", "outcome": None},
    )

    meaning = journey_steps(world)["meaning"]
    assert meaning["scheduled_at"] == datetime(2026, 12, 10, 19, 0, tzinfo=UTC)
    assert meaning["status"] == "in_progress"
    assert the_journey(world)["status"] == "active"


def test_not_now_rests_it_until_tomorrow_and_isnt_a_brush_off(world: World) -> None:
    invited(world)
    ask_invitation(world, "not now")

    end_now(world, {"item": 1, "answer": "not_now", "time": None, "outcome": None})

    journey = the_journey(world)
    tomorrow = (world.clock.now() + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    assert (journey["status"], journey["pause_until"]) == ("paused", tomorrow)
    assert (journey["brush_offs"], journey["no_count"]) == (0, 0)
    assert {step["status"] for step in journey_steps(world).values()} == {"pending"}
    world.clock.advance(tomorrow - world.clock.now())
    world.scheduler.tick()
    assert the_journey(world)["status"] == "active"
    ask_invitation(world, "morning!")
    director_saw = world.chat_model.director_calls[-1].history[0].text
    assert DUE_NOTE in director_saw


def end_rests(world: World, days: float) -> None:
    """Move the clock on, then run a scheduler tick, which ends rests that are over."""
    world.clock.advance(timedelta(days=days))
    world.scheduler.tick()


def test_a_first_no_rests_the_journey_and_a_second_ends_it(world: World) -> None:
    invited(world)
    ask_invitation(world)

    end_now(world, {"item": 1, "answer": "no", "time": None, "outcome": None})

    journey = the_journey(world)
    assert (journey["status"], journey["no_count"]) == ("paused", 1)
    assert journey["pause_until"] == world.clock.now() + timedelta(days=7)
    end_rests(world, 6)
    assert the_journey(world)["status"] == "paused"
    end_rests(world, 1)
    assert the_journey(world)["status"] == "active"
    world.clock.advance(timedelta(days=1))

    shown = ask_invitation(world, "hey, how's it going")

    assert ASK_ONCE_MORE_NOTE in shown
    end_now(world, {"item": 1, "answer": "no", "time": None, "outcome": None})

    assert rows(world, "SELECT * FROM journeys") == []
    assert rows(world, "SELECT * FROM journey_steps") == []
    chat_then_end(world)
    assert rows(world, "SELECT * FROM journeys") == []
    assert invitations(world) == []


def test_a_first_no_at_a_step_rests_it_then_a_second_no_ends_it(world: World) -> None:
    set_platform_setting(world.engine, "journey_asks_per_week", 10)
    started(world)
    take_step(world, "hey")

    end_now(world, {"item": 1, "answer": "no", "time": None, "outcome": None})

    journey = the_journey(world)
    assert (journey["status"], journey["no_count"]) == ("paused", 1)
    assert journey["pause_until"] == world.clock.now() + timedelta(days=7)
    end_rests(world, 7)
    journey = the_journey(world)
    assert (journey["status"], journey["no_count"]) == ("active", 1)
    assert journey["pause_until"] is None
    assert "Reflect, step Meaning." in take_step(world, "hey again")

    end_now(world, {"item": 1, "answer": "no", "time": None, "outcome": None})

    assert rows(world, "SELECT * FROM journeys") == []


def take_step(
    world: World,
    message: str = "hello again",
    plan: str | None = None,
    check: str | None = None,
) -> str:
    """Send a message the Director puts on the Reflect Journey, a minute later.

    Returns:
        What the Reflect Stage Planner was shown; "" when it wasn't called,
        e.g. when code went Casual without asking the Director.
    """
    world.clock.advance(timedelta(minutes=1))
    planner_calls = world.chat_model.reflect_stage_planner_calls
    calls_before = len(planner_calls)
    world.chat_model.script_director(director_answer("reflect", 1, "They raised it."))
    world.chat_model.script_reflect_stage_planner(
        plan or stage_plan_answer(MEANING_AIM)
    )
    if check is not None:
        world.chat_model.script_step_check(check)
    world.chat_model.script("mm, tell me more")
    send_to_webhook(world.client, telegram_text_update(message))
    if len(planner_calls) == calls_before:
        return ""
    return planner_calls[-1].history[0].text


def test_carrying_on_a_started_journey_doesnt_count_toward_the_weekly_cap(
    world: World,
) -> None:
    set_platform_setting(world.engine, "journey_asks_per_week", 2)
    started(world)
    for _ in range(3):
        assert take_step(world)
        end_now(world)
        world.clock.advance(timedelta(hours=6))

    asks = rows(world, "SELECT raised_by, starts_journey FROM journey_asks")
    assert [(ask["raised_by"], ask["starts_journey"]) for ask in asks] == [
        ("zeph", True),
        *[("zeph", False)] * 3,
    ]
    assert take_step(world)


def test_the_invitation_counts_toward_the_weekly_cap_and_carrying_on_doesnt(
    world: World,
) -> None:
    set_platform_setting(world.engine, "journey_asks_per_week", 1)
    started(world)

    assert take_step(world) != ""
    asks = rows(world, "SELECT starts_journey FROM journey_asks ORDER BY asked_at")
    assert [ask["starts_journey"] for ask in asks] == [True, False]


def test_no_journey_step_is_shown_while_the_user_is_overwhelmed(world: World) -> None:
    started(world)
    world.chat_model.script_understanding(understanding_answer(distress="overwhelmed"))

    shown = take_step(world)

    assert shown == ""
    assert len(rows(world, "SELECT * FROM journey_asks")) == 1


def test_two_brush_offs_rest_the_journey_and_the_user_raising_it_ends_the_rest(
    world: World,
) -> None:
    set_platform_setting(world.engine, "journey_asks_per_week", 10)
    started(world)
    for _ in range(2):
        take_step(world)
        end_now(
            world, {"item": 1, "answer": "brushed_off", "time": None, "outcome": None}
        )
        world.clock.advance(timedelta(days=1))
    assert the_journey(world)["status"] == "paused"
    assert the_journey(world)["pause_until"] is not None

    shown = take_step(world, "actually, about saying yes to everyone, again")

    assert "Reflect, step Meaning." in shown
    journey = the_journey(world)
    assert (journey["status"], journey["brush_offs"]) == ("active", 0)
    [*_, ask] = rows(world, "SELECT raised_by FROM journey_asks ORDER BY asked_at")
    assert ask["raised_by"] == "user"


def test_two_brush_offs_rest_the_journey_then_it_is_active_again(
    world: World,
) -> None:
    set_platform_setting(world.engine, "journey_asks_per_week", 10)
    started(world)
    for _ in range(2):
        take_step(world)
        end_now(
            world, {"item": 1, "answer": "brushed_off", "time": None, "outcome": None}
        )
    rested_at = world.clock.now()

    journey = the_journey(world)
    assert (journey["status"], journey["brush_offs"]) == ("paused", 2)
    assert journey["pause_until"] == rested_at + timedelta(days=3)
    end_rests(world, 2)
    assert the_journey(world)["status"] == "paused"
    end_rests(world, 1)
    journey = the_journey(world)
    assert (journey["status"], journey["brush_offs"]) == ("active", 0)
    assert (journey["pause_until"], journey["paused_at"]) == (None, None)


def test_a_downgrade_pauses_steps_above_the_tier(world: World) -> None:
    started(world)
    with world.engine.begin() as connection:
        connection.execute(text("UPDATE user_tiers SET tier = 'understand'"))

    shown = take_step(world)

    assert shown == ""
    assert the_journey(world)["status"] == "active"


def test_deleting_the_formulation_deletes_its_journey_and_steps(world: World) -> None:
    started(world)

    with world.engine.begin() as connection:
        connection.execute(text("DELETE FROM formulations"))

    assert rows(world, "SELECT * FROM journeys") == []
    assert rows(world, "SELECT * FROM journey_steps") == []
    assert invitations(world) == []


def test_admins_see_journey_counts_per_status_and_steps_reached_never_content(
    world: World,
) -> None:
    meaning_reached(world)

    response = world.client.get(
        "/api/admin/users", headers=owner_headers(world.client, world.auth_verifier)
    )

    user = next(row for row in response.json()["users"] if row["role"] == "user")
    assert user["journey_counts"] == {"active": 1, "paused": 0, "ended": 0}
    assert user["journey_steps_reached"] == 1
    assert "Dave" not in response.text
    assert "shows up in their life" not in response.text


def meaning_reached(world: World, outcome: str = OUTCOME) -> None:
    """Take the Meaning step, have the User answer it, and judge it reached."""
    started(world)
    take_step(world)
    send(world.client, world.chat_model, world.clock, THEIR_WORDS)
    end_now(world, {"item": 1, "answer": "reached", "time": None, "outcome": outcome})


def test_an_outcome_not_in_the_users_own_words_is_not_kept(world: World) -> None:
    meaning_reached(world, outcome="They notice it most with their manager.")

    meaning = journey_steps(world)["meaning"]
    assert meaning["status"] == "reached"
    assert meaning["outcome"] is None


def test_delete_my_data_removes_the_steps_and_their_outcomes(world: World) -> None:
    meaning_reached(world)
    assert journey_steps(world)["meaning"]["outcome"] == OUTCOME

    response = world.client.delete(
        "/api/me/data", headers=auth_headers(world.auth_verifier, "user_maya")
    )

    assert response.status_code == 204
    assert rows(world, "SELECT * FROM journeys") == []
    assert rows(world, "SELECT * FROM journey_steps") == []
