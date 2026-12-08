from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.gap_match import FILLED_SINCE_LAST_MESSAGE
from companion.core.journey_rules import new_journey
from companion.core.models import JourneyStage
from tests.fakes import director_answer, gap_match_answer
from tests.telegram_helpers import (
    auth_headers,
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_conversation import set_platform_setting
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import (
    MISSING_EVIDENCE,
    publish_pleasing,
    seed_formulation,
    the_user_id,
)
from tests.test_formulations import (
    FRIEND_STORY,
    formulation_answer,
    have_another_conversation,
    have_two_conversations,
    proposed,
    publish_pleasing_and_avoidance,
)
from tests.test_journeys import (
    World,
    end_now,
    rows,
    started,
    take_step,
    the_journey,
    world,
)

__all__ = ["world"]

PLAIN_NAME = "Saying yes before checking"
FILLS_THE_GAP = "if I said no to Dave I fear what would happen, he would be furious"
QUOTE = "I fear what would happen, he would be furious"
NOTE = "names what they fear if they said no: Dave being furious"
SMALL_TALK = "hey there"


def understand_journey(world: World) -> UUID:
    """Store a Formulation missing what they fear, with its Understand Journey."""
    formulation_id = seed_formulation(
        world.engine,
        world.clock,
        publish_pleasing(world.engine, world.embedder),
        plain_name=PLAIN_NAME,
    )
    journey = new_journey(
        the_user_id(world.engine),
        formulation_id,
        JourneyStage.UNDERSTAND,
        world.clock.now(),
    )
    build_postgres_repositories(world.engine).journeys.save(journey)
    return journey.id


def gap_notes(world: World) -> list[dict[str, Any]]:
    """Every Gap note, oldest first."""
    return rows(world, "SELECT * FROM gap_notes ORDER BY position")


def step_statuses(world: World) -> list[tuple[str, str]]:
    """Each Journey step's name and status."""
    return [
        (row["step"], row["status"])
        for row in rows(world, "SELECT step, status FROM journey_steps ORDER BY step")
    ]


def fill_the_gap(world: World) -> None:
    """Say in casual chat what the Understand Journey's Formulation is missing."""
    world.chat_model.script_gap_match(gap_match_answer((1, QUOTE, NOTE)))
    send(world.client, world.chat_model, world.clock, FILLS_THE_GAP)


def test_a_casual_message_that_answers_missing_evidence_keeps_a_gap_note(
    world: World,
) -> None:
    journey_id = understand_journey(world)
    steps_before = step_statuses(world)

    fill_the_gap(world)

    order = world.chat_model.call_order
    assert order.index("reply") < order.index("gap_match")
    shown = world.chat_model.gap_match_calls[-1].history[0].text
    assert (
        f'[1] Understand on {PLAIN_NAME}, missing evidence: "{MISSING_EVIDENCE}"'
        in shown
    )
    assert f"Their latest message:\n{FILLS_THE_GAP}" in shown
    [note] = gap_notes(world)
    [direction] = rows(world, "SELECT id FROM directions")
    assert note["journey_id"] == journey_id
    assert note["direction_id"] == direction["id"]
    assert (note["kind"], note["gap"], note["quote"]) == (
        "missing_evidence",
        MISSING_EVIDENCE,
        QUOTE,
    )
    assert note["context"]["note"] == NOTE
    assert [line["text"] for line in note["context"]["exchange"]][0] == FILLS_THE_GAP
    assert step_statuses(world) == steps_before


def test_the_next_understanding_and_director_are_shown_the_gap_note_once(
    world: World,
) -> None:
    understand_journey(world)
    fill_the_gap(world)

    send(world.client, world.chat_model, world.clock, "anyway, long day")

    understanding = world.chat_model.understanding_calls[-1].history[0].text
    director = world.chat_model.director_calls[-1].history[0].text
    for shown in (understanding, director):
        assert FILLED_SINCE_LAST_MESSAGE in shown
        assert (
            f'- Understand on {PLAIN_NAME}, missing evidence "{MISSING_EVIDENCE}": '
            f'"{QUOTE}"'
        ) in shown
        assert f"What it shows: {NOTE}" in shown
        assert f"Person: {FILLS_THE_GAP}" in shown

    send(world.client, world.chat_model, world.clock, "night")

    assert FILLED_SINCE_LAST_MESSAGE not in (
        world.chat_model.understanding_calls[-1].history[0].text
    )
    assert FILLED_SINCE_LAST_MESSAGE not in (
        world.chat_model.director_calls[-1].history[0].text
    )


def test_a_casual_message_near_no_gap_makes_no_gap_match_call(world: World) -> None:
    understand_journey(world)

    send(world.client, world.chat_model, world.clock, SMALL_TALK)

    assert world.chat_model.gap_match_calls == []
    assert gap_notes(world) == []


def test_the_closeness_bar_decides_whether_the_call_is_made(world: World) -> None:
    understand_journey(world)
    set_platform_setting(world.engine, "gap_match_closeness_percent", 100)

    send(world.client, world.chat_model, world.clock, FILLS_THE_GAP)

    assert world.chat_model.gap_match_calls == []

    set_platform_setting(world.engine, "gap_match_closeness_percent", 0)
    send(world.client, world.chat_model, world.clock, SMALL_TALK)

    assert len(world.chat_model.gap_match_calls) == 1


def test_the_journey_the_reply_was_on_is_not_matched(world: World) -> None:
    understand_journey(world)
    world.chat_model.script_director(director_answer("understand", 1, "On it."))
    world.chat_model.script("mm, tell me more")

    send_to_webhook(world.client, telegram_text_update(FILLS_THE_GAP))

    assert world.chat_model.understand_stage_planner_calls
    assert world.chat_model.gap_match_calls == []


def test_a_quote_not_in_their_latest_message_keeps_no_note(world: World) -> None:
    understand_journey(world)
    world.chat_model.script_gap_match(
        gap_match_answer((1, "Dave scares me", "made up"))
    )

    send(world.client, world.chat_model, world.clock, FILLS_THE_GAP)

    assert len(world.chat_model.gap_match_calls) == 1
    assert gap_notes(world) == []


def test_a_failed_gap_match_call_keeps_nothing_and_the_reply_still_goes(
    world: World,
) -> None:
    understand_journey(world)
    world.chat_model.script_gap_match(RuntimeError("model down"))

    send(world.client, world.chat_model, world.clock, FILLS_THE_GAP)

    assert gap_notes(world) == []
    [call] = rows(world, "SELECT error FROM model_calls WHERE step = 'gap_match'")
    assert call["error"]


def test_gap_notes_reach_the_observation_step_at_conversation_end(
    world: World,
) -> None:
    understand_journey(world)
    fill_the_gap(world)

    end_now(world)

    shown = world.chat_model.observation_calls[-1].history[0].text
    assert "Journey gaps their words filled in this Conversation" in shown
    assert f'"{QUOTE}"' in shown
    assert f"What it shows: {NOTE}" in shown


def keep_gap_note_on(world: World, journey_id: UUID, quote: str) -> None:
    """Store a Gap note on a Journey, in the User's latest Conversation."""
    [conversation] = rows(
        world, "SELECT id FROM conversations ORDER BY started_at DESC LIMIT 1"
    )
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO gap_notes (id, user_id, journey_id, conversation_id, "
                "kind, gap, quote, context, made_at) VALUES (:id, :user_id, "
                ":journey_id, :conversation_id, 'step_goal', 'Their goal.', "
                ":quote, CAST(:context AS jsonb), :now)"
            ),
            {
                "id": uuid4(),
                "user_id": the_user_id(world.engine),
                "journey_id": journey_id,
                "conversation_id": conversation["id"],
                "quote": quote,
                "context": '{"note": "kept as evidence", "exchange": []}',
                "now": world.clock.now(),
            },
        )


def test_gap_notes_on_a_judged_journey_reach_journey_judging(world: World) -> None:
    started(world)
    take_step(world, raised_by_user=False)
    keep_gap_note_on(world, the_journey(world)["id"], "it's always Dave")

    end_now(world, {"item": 1, "answer": "not_reached", "time": None})

    shown = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "Gap notes: their words in casual chat" in shown
    assert '"it\'s always Dave"' in shown
    assert "What it shows: kept as evidence" in shown


def test_gap_notes_survive_message_retention(world: World) -> None:
    understand_journey(world)
    fill_the_gap(world)
    end_now(world)

    world.clock.advance(
        timedelta(days=world.seeded_settings["message_retention_days"] + 1)
    )
    world.scheduler.tick()

    assert rows(world, "SELECT * FROM conversation_messages") == []
    [note] = gap_notes(world)
    assert note["quote"] == QUOTE
    assert note["context"]["exchange"][0]["text"] == FILLS_THE_GAP


def test_delete_my_data_removes_gap_notes(world: World) -> None:
    understand_journey(world)
    fill_the_gap(world)

    response = world.client.delete(
        "/api/me/data", headers=auth_headers(world.auth_verifier, "user_maya")
    )

    assert response.status_code == 204
    assert gap_notes(world) == []


def test_account_deletion_removes_gap_notes(world: World) -> None:
    understand_journey(world)
    fill_the_gap(world)

    response = world.client.delete(
        "/api/me", headers=auth_headers(world.auth_verifier, "user_maya")
    )

    assert response.status_code == 204
    assert gap_notes(world) == []


def test_an_admin_sets_the_gap_match_model_and_its_step_is_logged(
    world: World,
) -> None:
    understand_journey(world)
    headers = owner_headers(world.client, world.auth_verifier)
    world.client.patch(
        "/api/admin/settings",
        json={
            "values": {
                "gap_match_model": "anthropic/claude-haiku-5.5",
                "gap_match_thinking": True,
                "gap_match_closeness_percent": 40,
            }
        },
        headers=headers,
    )

    fill_the_gap(world)

    [call] = world.chat_model.gap_match_calls
    assert call.model == "anthropic/claude-haiku-5.5"
    assert call.thinking is True
    [logged] = rows(world, "SELECT error FROM model_calls WHERE step = 'gap_match'")
    assert logged["error"] is None
    services = world.client.get("/api/admin/core-services", headers=headers).json()
    [gap_match] = [
        service for service in services["services"] if service["name"] == "Gap Match"
    ]
    assert gap_match["prompt_key"] == "gap_match_prompt"
    assert gap_match["model_key"] == "gap_match_model"
    assert gap_match["thinking_key"] == "gap_match_thinking"


def test_gap_notes_on_its_journey_reach_the_formulation_update_call(
    world: World,
) -> None:
    publish_pleasing_and_avoidance(world.engine, world.embedder)
    have_two_conversations(
        world.client,
        world.chat_model,
        world.clock,
        world.scheduler,
        world.seeded_settings,
        formulation_answer(proposed()),
    )
    [journey] = rows(world, "SELECT id FROM journeys WHERE stage = 'understand'")
    keep_gap_note_on(world, journey["id"], "my mum would be hurt")

    have_another_conversation(
        world.client,
        world.chat_model,
        world.clock,
        world.scheduler,
        world.seeded_settings,
        FRIEND_STORY,
        "I agreed again",
        formulations=formulation_answer(proposed(evidence={3: "supports"})),
    )

    shown = world.chat_model.formulation_calls[-1].history[0].text
    assert "The Formulation to update:" in shown
    assert "Gap notes on this Formulation" in shown
    assert '"my mum would be hurt"' in shown
