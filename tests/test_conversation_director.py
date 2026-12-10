from datetime import timedelta
from typing import Any
from uuid import UUID

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.direction_rules import (
    DUE_NOTE,
    FAILED_KEEP_REASON,
    NO_JOURNEY_REASON,
    SAFEGUARD_REASON,
    STRUGGLING_REASON,
)
from companion.core.journey_rules import STEP_GOALS, new_journey, start_step
from companion.core.models import JourneyStage, JourneyStepName
from tests.fakes import director_answer, understanding_answer
from tests.telegram_helpers import (
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import (
    PLEASING_HYPOTHESIS,
    publish_pleasing,
    seed_formulation,
    the_user_id,
)
from tests.test_journeys import World, give_tier, invitations, invited, rows, world
from tests.test_learning_aim import MONEY_AIM

__all__ = ["world"]

PLAIN_NAME = "Saying yes before checking"
REASON = "They brought up Dave asking for favours again."


def started_reflect_journey(world: World) -> UUID:
    """Store a Reflect User's Reflect Journey, started at Meaning."""
    give_tier(world, "reflect")
    formulation_id = seed_formulation(
        world.engine,
        world.clock,
        publish_pleasing(world.engine, world.embedder),
        status="supported_and_relevant",
        supporting=3,
        plain_name=PLAIN_NAME,
    )
    journey = new_journey(
        the_user_id(world.engine),
        formulation_id,
        JourneyStage.REFLECT,
        world.clock.now(),
    )
    journey = start_step(journey, journey.steps[0].id, world.clock.now())
    build_postgres_repositories(world.engine).journeys.save(journey)
    return journey.id


def say(world: World, message: str) -> None:
    """Send a message a minute after the last, on a Reflect Direction."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script("mm, tell me more")
    send_to_webhook(world.client, telegram_text_update(message))


def directions(world: World) -> list[dict[str, Any]]:
    """Every Direction record, oldest first."""
    return rows(world, "SELECT * FROM directions ORDER BY position")


def director_sees(world: World) -> str:
    """What the latest Director call was given."""
    return world.chat_model.director_calls[-1].history[0].text


def test_a_user_with_no_journeys_makes_no_director_call(world: World) -> None:
    send(world.client, world.chat_model, world.clock, "hey there")

    assert world.chat_model.director_calls == []
    assert "conversation_director" not in world.chat_model.call_order
    [record] = directions(world)
    assert record["direction"] == "casual"
    assert record["journey_id"] is None
    assert record["reason"] == NO_JOURNEY_REASON
    assert record["asked_director"] is False
    assert record["turns_held"] == 1


def test_a_user_with_an_active_journey_gets_a_director_call_and_its_pick_is_kept(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)
    world.chat_model.script_director(director_answer("reflect", 1, REASON))

    say(world, "Dave asked again, ugh")

    order = world.chat_model.call_order
    assert (
        order.index("understanding")
        < order.index("conversation_director")
        < order.index("reflect_stage_planner")
    )
    shown = director_sees(world)
    assert f"[1] {PLAIN_NAME}: Reflect, step Meaning, active, {DUE_NOTE}." in shown
    assert "Current Direction: none yet" in shown
    [record] = directions(world)
    assert record["direction"] == "reflect"
    assert record["journey_id"] == journey_id
    assert record["reason"] == REASON
    assert record["asked_director"] is True
    assert record["turns_held"] == 1
    [call] = rows(
        world, "SELECT * FROM model_calls WHERE step = 'conversation_director'"
    )
    assert call["error"] is None


def test_the_director_sees_its_earlier_records_and_the_turns_held_count_on(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)
    world.chat_model.script_director(
        director_answer("reflect", 1, REASON),
        director_answer("reflect", 1, "Still on it."),
    )

    say(world, "Dave asked again, ugh")
    say(world, "and I said yes, again")

    shown = director_sees(world)
    assert (
        f"Current Direction: Reflect on {PLAIN_NAME}, held 1 turn; drift count 0."
        in shown
    )
    assert f"- Reflect on {PLAIN_NAME} (held 1 turn): {REASON}" in shown
    assert [
        (record["journey_id"], record["turns_held"]) for record in directions(world)
    ] == [(journey_id, 1), (journey_id, 2)]


def test_a_struggling_user_skips_the_director_call(world: World) -> None:
    started_reflect_journey(world)
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", struggling=True)
    )

    send(world.client, world.chat_model, world.clock, "I can't cope today")

    assert world.chat_model.director_calls == []
    [record] = directions(world)
    assert record["direction"] == "casual"
    assert record["reason"] == STRUGGLING_REASON
    assert record["asked_director"] is False


def test_the_safeguard_set_off_in_the_conversation_skips_the_director_call(
    world: World,
) -> None:
    started_reflect_journey(world)
    world.chat_model.script_safeguard("suicide_or_self_harm")
    send_to_webhook(world.client, telegram_text_update("I want to end it"))

    send(world.client, world.chat_model, world.clock, "sorry, rough night")

    assert world.chat_model.director_calls == []
    assert directions(world)[-1]["reason"] == SAFEGUARD_REASON


def test_a_failed_director_call_keeps_the_current_direction(world: World) -> None:
    journey_id = started_reflect_journey(world)
    world.chat_model.script_director(
        director_answer("reflect", 1, REASON), RuntimeError("model down")
    )

    say(world, "Dave asked again, ugh")
    say(world, "and I said yes, again")

    last = directions(world)[-1]
    assert last["direction"] == "reflect"
    assert last["journey_id"] == journey_id
    assert last["reason"] == FAILED_KEEP_REASON
    assert last["turns_held"] == 2
    assert len(world.chat_model.reflect_stage_planner_calls) == 2


def test_a_pick_it_was_not_shown_falls_back_to_casual(world: World) -> None:
    started_reflect_journey(world)
    world.chat_model.script_director(director_answer("act", 1, "Try a practice."))

    send(world.client, world.chat_model, world.clock, "Dave asked again, ugh")

    [record] = directions(world)
    assert record["direction"] == "casual"
    assert record["journey_id"] is None


def test_the_director_is_never_shown_step_details_curiosities_or_learning_aims(
    world: World,
) -> None:
    started_reflect_journey(world)
    send(
        world.client,
        world.chat_model,
        world.clock,
        "money is tight this month",
        learning_aim={**MONEY_AIM},
    )
    world.clock.advance(timedelta(minutes=1))

    send(world.client, world.chat_model, world.clock, "Dave asked again, ugh")

    shown = director_sees(world)
    assert world.chat_model.director_calls
    assert STEP_GOALS[JourneyStepName.MEANING] not in shown
    assert PLEASING_HYPOTHESIS not in shown
    assert MONEY_AIM["aim"] not in shown
    assert "Curiosit" not in shown
    assert "Learning Aim" not in shown


def test_an_admin_sets_the_directors_model_and_its_step_is_logged(
    world: World,
) -> None:
    started_reflect_journey(world)
    headers = owner_headers(world.client, world.auth_verifier)
    world.client.patch(
        "/api/admin/settings",
        json={
            "values": {
                "conversation_director_model": "anthropic/claude-haiku-5.5",
                "conversation_director_thinking": True,
            }
        },
        headers=headers,
    )

    send(world.client, world.chat_model, world.clock, "Dave asked again, ugh")

    [call] = world.chat_model.director_calls
    assert call.model == "anthropic/claude-haiku-5.5"
    assert call.thinking is True
    services = world.client.get("/api/admin/core-services", headers=headers).json()
    [director] = [
        service
        for service in services["services"]
        if service["name"] == "Conversation Director"
    ]
    assert director["prompt_key"] == "conversation_director_prompt"
    assert director["model_key"] == "conversation_director_model"
    assert director["thinking_key"] == "conversation_director_thinking"


def test_the_director_is_never_shown_a_waiting_curiosity(world: World) -> None:
    invited(world)
    [invitation] = invitations(world)

    send(world.client, world.chat_model, world.clock, "work was a lot today")

    shown = director_sees(world)
    assert "invited, not started yet" in shown
    assert invitation["question"] not in shown
    assert invitation["question"].split(":")[0] not in shown
