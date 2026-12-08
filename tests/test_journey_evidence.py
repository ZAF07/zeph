from datetime import timedelta
from typing import Any

from sqlalchemy import text

from companion.core.journey_evidence import NO_CONTEXT
from tests.telegram_helpers import auth_headers
from tests.test_conversation import set_platform_setting
from tests.test_curiosity_pace_in_replies import send
from tests.test_journeys import (
    OUTCOME,
    THEIR_WORDS,
    World,
    end_now,
    journey_steps,
    rows,
    started,
    take_step,
    world,
)
from tests.test_reflect_steps import MEANING_SAID, fill_pleasing, ready, take

__all__ = ["world"]

NOTE = "names who it happens with: Dave and their mum"


def meaning_reached_with_a_note(world: World) -> None:
    """Take the Meaning step, have the User answer it, and judge it reached."""
    started(world)
    take_step(world, raised_by_user=False)
    send(world.client, world.chat_model, world.clock, THEIR_WORDS)
    end_now(
        world,
        {
            "item": 1,
            "answer": "reached",
            "time": None,
            "outcome": OUTCOME,
            "note": NOTE,
        },
    )


def last_conversation_messages(world: World) -> list[dict[str, Any]]:
    """The last Conversation's messages, oldest first."""
    return rows(
        world,
        "SELECT direction, content FROM conversation_messages WHERE conversation_id = ("
        "SELECT id FROM conversations ORDER BY started_at DESC LIMIT 1) "
        "ORDER BY sent_at, position",
    )


def kept_exchange(world: World) -> list[dict[str, Any]]:
    """The exchange kept with the Meaning step's outcome, as direction and text."""
    context = journey_steps(world)["meaning"]["outcome_context"]
    return [
        {"direction": line["direction"], "content": line["text"]}
        for line in context["exchange"]
    ]


def test_a_step_reached_keeps_its_quote_with_the_exchange_and_a_note(
    world: World,
) -> None:
    meaning_reached_with_a_note(world)

    meaning = journey_steps(world)["meaning"]
    assert meaning["outcome"] == OUTCOME
    assert meaning["outcome_context"]["note"] == NOTE
    conversation = last_conversation_messages(world)
    assert [line["content"] for line in conversation][:3] == [
        "hello again",
        conversation[1]["content"],
        THEIR_WORDS,
    ]
    assert kept_exchange(world) == conversation
    assert all(line["sent_at"] for line in meaning["outcome_context"]["exchange"])


def test_the_admin_set_size_limits_the_exchange(world: World) -> None:
    set_platform_setting(world.engine, "journey_evidence_context_messages", 2)

    meaning_reached_with_a_note(world)

    conversation = last_conversation_messages(world)
    assert kept_exchange(world) == conversation[1:3]


def test_the_exchange_is_kept_after_message_retention_deletes_the_messages(
    world: World,
) -> None:
    meaning_reached_with_a_note(world)
    kept = kept_exchange(world)

    world.clock.advance(
        timedelta(days=world.seeded_settings["message_retention_days"] + 1)
    )
    world.scheduler.tick()

    assert rows(world, "SELECT * FROM conversation_messages") == []
    assert kept_exchange(world) == kept
    assert journey_steps(world)["meaning"]["outcome_context"]["note"] == NOTE


def test_delete_my_data_removes_the_evidence_and_its_context(world: World) -> None:
    meaning_reached_with_a_note(world)

    response = world.client.delete(
        "/api/me/data", headers=auth_headers(world.auth_verifier, "user_maya")
    )

    assert response.status_code == 204
    assert rows(world, "SELECT * FROM journey_steps") == []


def test_account_deletion_removes_the_evidence_and_its_context(world: World) -> None:
    meaning_reached_with_a_note(world)

    response = world.client.delete(
        "/api/me", headers=auth_headers(world.auth_verifier, "user_maya")
    )

    assert response.status_code == 204
    assert rows(world, "SELECT * FROM journey_steps") == []


def reach_up_to_what_i_see_now(world: World) -> None:
    """Mark Origins, Costs and gains and Links reached, with no words kept."""
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE journey_steps SET status = 'reached', reached_at = :now "
                "WHERE step IN ('origins', 'costs_and_gains', 'links')"
            ),
            {"now": world.clock.now()},
        )


def test_a_later_step_is_shown_the_quote_with_its_exchange_and_note(
    world: World,
) -> None:
    meaning_reached_with_a_note(world)
    fill_pleasing(world)
    reach_up_to_what_i_see_now(world)
    world.clock.advance(timedelta(days=1))

    shown = take(world)

    assert "step What I see now" in shown
    assert f'- Meaning: "{OUTCOME}"' in shown
    assert f"What it shows: {NOTE}" in shown
    assert f"Person: {THEIR_WORDS}" in shown
    assert "Companion: " in shown
    assert NO_CONTEXT not in shown


def test_evidence_kept_before_context_was_saved_is_shown_as_no_context(
    world: World,
) -> None:
    ready(world, "what_i_see_now", meaning=MEANING_SAID)

    shown = take(world)

    assert f'- Meaning: "{MEANING_SAID}" {NO_CONTEXT}' in shown


def test_follow_up_writing_is_shown_the_earlier_quote_with_its_exchange_and_note(
    world: World,
) -> None:
    meaning_reached_with_a_note(world)
    agreed_at = world.clock.now() + timedelta(hours=2)
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE journey_steps SET status = 'in_progress', "
                "scheduled_at = :at WHERE step = 'origins'"
            ),
            {"at": agreed_at},
        )

    world.clock.advance(agreed_at - world.clock.now())
    world.scheduler.tick()

    [call] = world.chat_model.journey_follow_up_calls
    told = call.history[0].text
    assert f'- Meaning: "{OUTCOME}"' in told
    assert f"What it shows: {NOTE}" in told
    assert f"Person: {THEIR_WORDS}" in told
