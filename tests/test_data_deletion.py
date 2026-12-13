import json
import logging
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from companion.adapters.clerk.accounts import ClerkAccounts
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.user_data import UserDataService
from tests.conftest import DASHBOARD_URL
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
    casual_planner_answer,
)
from tests.knowledge_base_helpers import publish_breath_entry
from tests.telegram_helpers import (
    OWNER_AUTH_ID,
    TELEGRAM_USER_ID,
    auth_headers,
    owner_headers,
    send_to_webhook,
    telegram_photo_update,
    telegram_sticker_update,
    telegram_text_update,
)
from tests.test_check_in_sending import (
    recent_check_ins,
    send_check_ins,
    set_up_user_with_check_ins,
)
from tests.test_post_conversation import (
    have_conversation,
    memory_contents,
    processing_answer,
)

TABLES_KEPT_BY_DELETE_MY_DATA = (
    "daily_usage",
    "safeguard_events",
    "user_feature_switches",
    "user_tiers",
)


def set_up_user_with_every_kind_of_data(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> tuple[dict[str, str], str]:
    """Give a User messages, User Memory, a Check-in and a Telegram Connection.

    Their User Memory holds a Memory Item, a Day Summary, a Shared
    Photo, two Life Threads, an Observation, a Pattern with that
    Observation as evidence, a Move Outcome and a User Portrait, and they
    have a Personal Sticker and a Curiosity.

    Returns:
        Their Dashboard API headers and their User ID.
    """
    headers = set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    client.put(
        "/api/admin/features/personal_stickers",
        json={"on": True},
        headers=owner_headers(client, auth_verifier),
    )
    chat_model.script_casual_planner(
        casual_planner_answer(need="Accountability", lead_move="Push")
    )
    chat_model.script("what a lovely desk", "haha")
    send_to_webhook(client, telegram_photo_update(caption="my new desk"))
    send_to_webhook(client, telegram_sticker_update("😂", "laugh"))
    chat_model.script_sticker_keeping(
        json.dumps({"stickers_to_keep": [{"sticker": 1, "note": "For a happy moment"}]})
    )
    chat_model.script_thread_keeping(
        json.dumps(
            {
                "threads": [
                    {
                        "title": "New job",
                        "story": "Started.",
                        "people": ["design"],
                        "areas": ["work"],
                    },
                    {"title": "New desk", "story": "Bought.", "people": ["desk"]},
                ]
            }
        )
    )
    chat_model.script_life_map(
        json.dumps({"areas": [{"area": "work", "known": "A new job.", "missing": [2]}]})
    )
    chat_model.script_portrait("A designer who just started a new job.")
    chat_model.script_move_outcome_keeping(
        json.dumps(
            {
                "move_outcomes": [
                    {
                        "move": 1,
                        "situation": "Setting up for a new job.",
                        "feeling": "excited",
                        "result": "helped",
                        "why": "They got going.",
                    }
                ]
            }
        )
    )
    chat_model.script_curiosity_keeping(
        json.dumps(
            {
                "curiosities": [
                    {
                        "aim": "look_back",
                        "ask": "How is the new job?",
                        "why": "Just started.",
                        "goal": "how the new job is going",
                        "area": "work",
                    }
                ]
            }
        )
    )
    have_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "I started a new job in design",
        processing_answer(
            summary="Shared that they started a new job.",
            operations=[
                {"action": "add", "category": "Life details", "content": "Designer"}
            ],
            photos_to_keep=[{"photo": 1, "note": "Their desk at the new job"}],
        ),
    )
    send_check_ins(chat_model, clock, scheduler, count=1)
    chat_model.script("thanks for checking in")
    send_to_webhook(client, telegram_text_update("doing well, thanks"))
    user_id: str = client.get("/api/me", headers=headers).json()["id"]
    add_observation_with_its_pattern(client.engine, user_id, clock)
    return headers, user_id


def add_observation_with_its_pattern(
    engine: Engine, user_id: str, clock: FakeClock
) -> None:
    """Give a User an Observation, a Pattern it supports and a Formulation of it.

    The rows are written straight into the tables, so the test doesn't
    depend on the steps that write them.
    """
    observation_id, pattern_id, formulation_id = uuid4(), uuid4(), uuid4()
    knowledge_version_id = publish_breath_entry(engine, FakeEmbedder())
    embedding = "[" + ",".join(["0.1"] * 384) + "]"
    with engine.begin() as connection:
        message_id = connection.execute(
            text(
                "SELECT conversation_messages.id FROM conversation_messages "
                "JOIN conversations ON conversations.id = "
                "conversation_messages.conversation_id "
                "WHERE conversations.user_id = :user_id "
                "AND conversation_messages.direction = 'incoming' "
                "ORDER BY conversation_messages.position DESC LIMIT 1"
            ),
            {"user_id": user_id},
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO observations (id, user_id, message_id, type, "
                "description, source_excerpt, embedding, created_at) VALUES "
                "(:id, :user_id, :message_id, 'experience', 'Started a new job.', "
                "'doing well', CAST(:embedding AS vector), :now)"
            ),
            {
                "id": observation_id,
                "user_id": user_id,
                "message_id": message_id,
                "embedding": embedding,
                "now": clock.now(),
            },
        )
        connection.execute(
            text(
                "INSERT INTO patterns (id, user_id, name, description, situation, "
                "response, status, embedding, first_observed_at, last_observed_at, "
                "created_at, updated_at) VALUES (:id, :user_id, 'Fresh starts', "
                "'Throws themselves into a fresh start.', 'A new beginning', "
                "'Goes all in at once', 'emerging', CAST(:embedding AS vector), "
                ":now, :now, :now, :now)"
            ),
            {
                "id": pattern_id,
                "user_id": user_id,
                "embedding": embedding,
                "now": clock.now(),
            },
        )
        connection.execute(
            text(
                "INSERT INTO pattern_evidence (id, pattern_id, observation_id, "
                "stance, reasoning, created_at) VALUES (:id, :pattern_id, "
                ":observation_id, 'supports', 'Same fresh start.', :now)"
            ),
            {
                "id": uuid4(),
                "pattern_id": pattern_id,
                "observation_id": observation_id,
                "now": clock.now(),
            },
        )
        connection.execute(
            text(
                "INSERT INTO formulations (id, user_id, pattern_id, "
                "knowledge_version_id, hypothesis, reasoning, status, created_at, "
                "updated_at) VALUES (:id, :user_id, :pattern_id, "
                ":knowledge_version_id, 'A fresh start may feel like a clean "
                "slate.', 'They said so.', 'hypothesised', :now, :now)"
            ),
            {
                "id": formulation_id,
                "user_id": user_id,
                "pattern_id": pattern_id,
                "knowledge_version_id": knowledge_version_id,
                "now": clock.now(),
            },
        )
        connection.execute(
            text(
                "INSERT INTO formulation_evidence (id, formulation_id, "
                "observation_id, stance, reasoning, created_at) VALUES (:id, "
                ":formulation_id, :observation_id, 'supports', 'Fits.', :now)"
            ),
            {
                "id": uuid4(),
                "formulation_id": formulation_id,
                "observation_id": observation_id,
                "now": clock.now(),
            },
        )
        add_journey(connection, user_id, formulation_id, clock)


def add_journey(
    connection: Connection, user_id: str, formulation_id: UUID, clock: FakeClock
) -> None:
    """Give a User a Journey with a step raised once and followed up, a
    Gap note, a Recognition point, a Reflection, and a stage they
    declined."""
    journey_id, step_id = uuid4(), uuid4()
    conversation_id = connection.execute(
        text("SELECT id FROM conversations WHERE user_id = :user_id LIMIT 1"),
        {"user_id": user_id},
    ).scalar_one()
    values = {
        "journey_id": journey_id,
        "step_id": step_id,
        "user_id": user_id,
        "formulation_id": formulation_id,
        "conversation_id": conversation_id,
        "now": clock.now(),
    }
    connection.execute(
        text(
            "INSERT INTO journeys (id, user_id, formulation_id, stage, status, "
            "created_at, updated_at) VALUES (:journey_id, :user_id, "
            ":formulation_id, 'reflect', 'active', :now, :now)"
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO journey_steps (id, journey_id, position, stage, step, "
            "status, goal, updated_at) VALUES (:step_id, :journey_id, 0, "
            "'reflect', 'meaning', 'in_progress', 'Where it shows up.', :now)"
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO journey_asks (journey_step_id, conversation_id, user_id, "
            "asked_at, raised_by) VALUES (:step_id, :conversation_id, :user_id, "
            ":now, 'zeph')"
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO journey_follow_ups (id, user_id, journey_step_id, covered, "
            "decided_at, message) VALUES (:follow_up_id, :user_id, :step_id, "
            "'Reflect, step Meaning', :now, 'you said Thursday 7pm')"
        ),
        values | {"follow_up_id": uuid4()},
    )
    connection.execute(
        text(
            "INSERT INTO declined_journeys (formulation_id, stage, user_id, "
            "declined_at) VALUES (:formulation_id, 'act', :user_id, :now)"
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO reflections (id, user_id, journey_id, text, created_at) "
            "VALUES (gen_random_uuid(), :user_id, :journey_id, 'I see it now', :now)"
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO gap_notes (id, user_id, journey_id, journey_step_id, "
            "conversation_id, kind, gap, quote, context, made_at) VALUES "
            "(gen_random_uuid(), :user_id, :journey_id, :step_id, "
            ":conversation_id, 'step_goal', 'Where it shows up.', 'with my mates "
            "too', CAST(:context AS jsonb), :now)"
        ),
        values | {"context": '{"note": "friends too", "exchange": []}'},
    )
    connection.execute(
        text(
            "INSERT INTO journey_questions (id, user_id, journey_id, question, "
            "why, state, status, created_at, updated_at) VALUES "
            "(gen_random_uuid(), :user_id, :journey_id, 'Who asks the most of "
            "you?', 'To learn the scope.', 'get_context', 'queued', :now, :now)"
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO journey_matching_words (id, user_id, journey_id, quote, "
            "context, fit, part, kept_at) VALUES (gen_random_uuid(), :user_id, "
            ":journey_id, 'with my mates too', CAST(:context AS jsonb), 'fits', "
            "'where it shows up', :now)"
        ),
        values | {"context": '{"note": "", "exchange": []}'},
    )
    connection.execute(
        text(
            "INSERT INTO journey_knowledge_offered (id, user_id, journey_id, "
            "knowledge_version_id, name, said, landed, offered_at) VALUES "
            "(gen_random_uuid(), :user_id, :journey_id, gen_random_uuid(), "
            "'People-pleasing', 'A yes can be about them, not you.', "
            "'no_reaction', :now)"
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO recognition_points (id, user_id, formulation_id, "
            "conversation_id, point, quote, context, met_at) VALUES "
            "(gen_random_uuid(), :user_id, :formulation_id, :conversation_id, "
            "'recognises', 'with my mates too', CAST(:context AS jsonb), :now)"
        ),
        values | {"context": '{"note": "a real moment", "exchange": []}'},
    )
    connection.execute(
        text(
            "INSERT INTO stage_plans (id, user_id, journey_id, conversation_id, "
            "message_id, step, form, made_at) VALUES (gen_random_uuid(), :user_id, "
            ":journey_id, :conversation_id, (SELECT id FROM conversation_messages "
            "WHERE conversation_id = :conversation_id LIMIT 1), 'meaning', "
            '\'{"step_aim": "Ask where it shows up."}\', :now)'
        ),
        values,
    )
    connection.execute(
        text(
            "INSERT INTO change_plans (id, user_id, journey_id, goal, goal_context, "
            "tries, status, created_at, updated_at) VALUES (gen_random_uuid(), "
            ":user_id, :journey_id, 'say no more', CAST(:context AS jsonb), "
            "CAST(:tries AS jsonb), 'active', :now, :now)"
        ),
        values
        | {
            "context": '{"note": "the change", "exchange": []}',
            "tries": '[{"at": "2026-11-20T10:00:00+00:00", "how_it_went": "ok", '
            '"context": {"note": "a try", "exchange": []}}]',
        },
    )
    connection.execute(
        text(
            "INSERT INTO direct_asks (id, user_id, conversation_id, message_id, "
            "step_aim, made_at) VALUES (gen_random_uuid(), :user_id, "
            ":conversation_id, (SELECT id FROM conversation_messages "
            "WHERE conversation_id = :conversation_id LIMIT 1), 'Offer.', :now)"
        ),
        values,
    )


def pattern_evidence_count(engine: Engine) -> int:
    """Count every Pattern's evidence rows, which hold no User ID of their own."""
    with engine.connect() as connection:
        count: int = connection.execute(
            text("SELECT count(*) FROM pattern_evidence")
        ).scalar_one()
    return count


def formulation_evidence_count(engine: Engine) -> int:
    """Count every Formulation's evidence rows, which hold no User ID of their own."""
    with engine.connect() as connection:
        count: int = connection.execute(
            text("SELECT count(*) FROM formulation_evidence")
        ).scalar_one()
    return count


def tables_with_a_user_id_column(engine: Engine) -> list[str]:
    """List every table with a `user_id` column, so a new one is never missed."""
    with engine.connect() as connection:
        return list(
            connection.execute(
                text(
                    "SELECT table_name FROM information_schema.columns "
                    "WHERE table_schema = 'public' AND column_name = 'user_id' "
                    "ORDER BY table_name"
                )
            ).scalars()
        )


def user_data_tables(engine: Engine) -> list[str]:
    """List the tables Delete My Data must clear: every per-User table not kept."""
    return [
        table
        for table in tables_with_a_user_id_column(engine)
        if table not in TABLES_KEPT_BY_DELETE_MY_DATA
    ]


def rows_per_table(engine: Engine, user_id: str, tables: list[str]) -> dict[str, int]:
    """Count a User's rows in each of the given tables."""
    with engine.connect() as connection:
        return {
            table: connection.execute(
                text(f"SELECT count(*) FROM {table} WHERE user_id = :user_id"),  # noqa: S608
                {"user_id": user_id},
            ).scalar_one()
            for table in tables
        }


def message_count(engine: Engine) -> int:
    """Count every saved message."""
    with engine.connect() as connection:
        count: int = connection.execute(
            text("SELECT count(*) FROM conversation_messages")
        ).scalar_one()
    return count


def assert_treated_as_unknown_telegram_user(
    client: TestClient,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    seeded_settings: dict[str, Any],
) -> None:
    """Check a message from the User's Telegram gets the unknown-user reply."""
    chat_channel.sent.clear()
    model_calls_before = len(chat_model.calls)

    send_to_webhook(client, telegram_text_update("hello again"))

    expected_reply = seeded_settings["unknown_telegram_user_reply"].replace(
        "{dashboard_url}", DASHBOARD_URL
    )
    assert chat_channel.texts_sent_to(TELEGRAM_USER_ID) == [expected_reply]
    assert len(chat_model.calls) == model_calls_before


def test_delete_my_data_removes_every_kind_of_data_but_keeps_the_account(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    headers, user_id = set_up_user_with_every_kind_of_data(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
    )
    data_tables = user_data_tables(engine)
    before = rows_per_table(engine, user_id, data_tables)
    tables_without_test_data = [table for table, count in before.items() if count == 0]
    assert tables_without_test_data == []
    assert pattern_evidence_count(engine) == 1
    assert formulation_evidence_count(engine) == 1
    kept_before = rows_per_table(engine, user_id, list(TABLES_KEPT_BY_DELETE_MY_DATA))

    response = client.delete("/api/me/data", headers=headers)

    assert response.status_code == 204
    assert rows_per_table(engine, user_id, data_tables) == dict.fromkeys(data_tables, 0)
    assert (
        rows_per_table(engine, user_id, list(TABLES_KEPT_BY_DELETE_MY_DATA))
        == kept_before
    )
    assert message_count(engine) == 0
    assert pattern_evidence_count(engine) == 0
    assert formulation_evidence_count(engine) == 0
    assert memory_contents(client, headers) == {}
    summaries = client.get("/api/day-summaries", headers=headers).json()
    assert summaries == {"summaries": []}
    photos = client.get("/api/shared-photos", headers=headers).json()
    assert photos == {"photos": []}
    stickers = client.get("/api/personal-stickers", headers=headers).json()
    assert stickers == {"stickers": []}
    portrait = client.get("/api/user-portrait", headers=headers).json()
    assert portrait == {"portrait": None}
    assert recent_check_ins(client, headers) == []
    connection = client.get("/api/telegram-connection", headers=headers).json()
    assert connection == {"connection": None, "latest_token": None}
    me = client.get("/api/me", headers=headers).json()
    assert me["name"] == "Maya"
    assert me["onboarding_completed_at"] is not None
    assert auth_verifier.deleted_accounts == []
    assert_treated_as_unknown_telegram_user(
        client, chat_channel, chat_model, seeded_settings
    )


def test_delete_my_data_leaves_other_users_alone(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    _, user_id = set_up_user_with_every_kind_of_data(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
    )
    every_table = tables_with_a_user_id_column(engine)
    before = rows_per_table(engine, user_id, every_table)

    response = client.delete(
        "/api/me/data", headers=owner_headers(client, auth_verifier)
    )

    assert response.status_code == 204
    assert rows_per_table(engine, user_id, every_table) == before


def test_delete_account_removes_the_user_and_their_auth_account(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    headers, user_id = set_up_user_with_every_kind_of_data(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
    )

    response = client.delete("/api/me", headers=headers)

    assert response.status_code == 204
    assert auth_verifier.deleted_accounts == ["user_maya"]
    with engine.connect() as connection:
        users_left = connection.execute(
            text("SELECT count(*) FROM users WHERE id = :user_id"),
            {"user_id": user_id},
        ).scalar_one()
    assert users_left == 0
    every_table = tables_with_a_user_id_column(engine)
    assert rows_per_table(engine, user_id, every_table) == dict.fromkeys(every_table, 0)
    assert message_count(engine) == 0
    assert pattern_evidence_count(engine) == 0
    assert formulation_evidence_count(engine) == 0
    assert client.get("/api/me", headers=headers).status_code == 401
    assert_treated_as_unknown_telegram_user(
        client, chat_channel, chat_model, seeded_settings
    )


def test_the_last_admin_cannot_delete_their_account(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    headers = owner_headers(client, auth_verifier)

    response = client.delete("/api/me", headers=headers)

    assert response.status_code == 409
    assert "only Admin" in response.json()["detail"]
    assert auth_verifier.deleted_accounts == []
    assert client.get("/api/me", headers=headers).json()["role"] == "admin"


def test_an_admin_can_delete_their_account_while_another_admin_remains(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    owner = owner_headers(client, auth_verifier)
    maya = auth_headers(auth_verifier, "user_maya")
    maya_id = client.get("/api/me", headers=maya).json()["id"]
    promoted = client.put(
        f"/api/admin/users/{maya_id}/role", json={"role": "admin"}, headers=owner
    )
    assert promoted.status_code == 200

    response = client.delete("/api/me", headers=owner)

    assert response.status_code == 204
    assert auth_verifier.deleted_accounts == [OWNER_AUTH_ID]
    assert client.get("/api/me", headers=maya).json()["role"] == "admin"


def pending_auth_account_deletions(engine: Engine) -> list[tuple[str, ...]]:
    """List every row of the Clerk accounts still to delete, as plain values."""
    with engine.connect() as connection:
        return [
            tuple(str(value) for value in row)
            for row in connection.execute(
                text("SELECT * FROM pending_auth_account_deletions ORDER BY auth_id")
            )
        ]


def count_users_with_auth_id(engine: Engine, auth_id: str) -> int:
    """Count the Users signed in with an auth provider account."""
    with engine.connect() as connection:
        count: int = connection.execute(
            text("SELECT count(*) FROM users WHERE auth_id = :auth_id"),
            {"auth_id": auth_id},
        ).scalar_one()
    return count


def delete_account_while_auth_provider_fails(
    client: TestClient, auth_verifier: FakeAuthVerifier, auth_id: str
) -> dict[str, str]:
    """Sign a User in, then delete their account while their auth delete fails.

    Returns:
        Their Dashboard API headers.
    """
    headers = auth_headers(auth_verifier, auth_id)
    client.get("/api/me", headers=headers)
    auth_verifier.failing_deletes.add(auth_id)
    client.delete("/api/me", headers=headers)
    return headers


def test_a_failed_auth_account_delete_still_deletes_the_users_data(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    clock: FakeClock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    headers = auth_headers(auth_verifier, "user_maya")
    client.get("/api/me", headers=headers)
    auth_verifier.failing_deletes.add("user_maya")

    with caplog.at_level(logging.ERROR):
        response = client.delete("/api/me", headers=headers)

    assert response.status_code == 204
    assert count_users_with_auth_id(engine, "user_maya") == 0
    assert auth_verifier.deleted_accounts == []
    assert pending_auth_account_deletions(engine) == [("user_maya", str(clock.now()))]
    assert "Could not delete an account at the auth provider" in caplog.text


def test_a_successful_delete_leaves_no_auth_account_to_retry(
    client: TestClient, engine: Engine, auth_verifier: FakeAuthVerifier
) -> None:
    headers = auth_headers(auth_verifier, "user_maya")
    client.get("/api/me", headers=headers)

    client.delete("/api/me", headers=headers)

    assert pending_auth_account_deletions(engine) == []


def test_a_later_tick_deletes_the_auth_account_once_the_provider_works(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    scheduler: FakeScheduler,
    caplog: pytest.LogCaptureFixture,
) -> None:
    headers = delete_account_while_auth_provider_fails(
        client, auth_verifier, "user_maya"
    )

    with caplog.at_level(logging.ERROR):
        scheduler.tick()
    assert len(pending_auth_account_deletions(engine)) == 1
    assert caplog.text.count("Could not delete an account at the auth provider") == 2

    auth_verifier.failing_deletes.clear()
    scheduler.tick()

    assert auth_verifier.deleted_accounts == ["user_maya"]
    assert pending_auth_account_deletions(engine) == []
    assert client.get("/api/me", headers=headers).status_code == 401


def test_one_failing_retry_does_not_stop_the_others(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    scheduler: FakeScheduler,
) -> None:
    for auth_id in ("user_ana", "user_maya"):
        delete_account_while_auth_provider_fails(client, auth_verifier, auth_id)
    auth_verifier.failing_deletes = {"user_ana"}

    scheduler.tick()

    assert auth_verifier.deleted_accounts == ["user_maya"]
    assert [row[0] for row in pending_auth_account_deletions(engine)] == ["user_ana"]


def test_the_retry_also_deletes_a_user_made_by_signing_in_again(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    scheduler: FakeScheduler,
) -> None:
    headers = delete_account_while_auth_provider_fails(
        client, auth_verifier, "user_maya"
    )
    assert client.get("/api/me", headers=headers).status_code == 200
    assert count_users_with_auth_id(engine, "user_maya") == 1

    auth_verifier.failing_deletes.clear()
    scheduler.tick()

    assert count_users_with_auth_id(engine, "user_maya") == 0
    assert pending_auth_account_deletions(engine) == []
    assert client.get("/api/me", headers=headers).status_code == 401


def test_an_account_already_gone_from_clerk_on_retry_counts_as_deleted(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    clock: FakeClock,
) -> None:
    client.get("/api/me", headers=auth_headers(auth_verifier, "user_maya"))
    clerk_answers = iter([500, 404])
    clerk = ClerkAccounts(
        "sk_test_123",
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(next(clerk_answers), json={})
            )
        ),
    )
    repositories = build_postgres_repositories(engine)
    user_data = UserDataService(repositories, clerk, clock)
    user = repositories.users.get_by_auth_id("user_maya")
    assert user is not None

    user_data.delete_account(user)
    assert len(pending_auth_account_deletions(engine)) == 1
    user_data.delete_pending_auth_accounts()

    assert pending_auth_account_deletions(engine) == []


def test_deleting_an_account_twice_is_harmless(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    clock: FakeClock,
) -> None:
    client.get("/api/me", headers=auth_headers(auth_verifier, "user_maya"))
    auth_verifier.failing_deletes.add("user_maya")
    repositories = build_postgres_repositories(engine)
    user_data = UserDataService(repositories, auth_verifier, clock)
    user = repositories.users.get_by_auth_id("user_maya")
    assert user is not None

    user_data.delete_account(user)
    user_data.delete_account(user)

    assert count_users_with_auth_id(engine, "user_maya") == 0
    assert len(pending_auth_account_deletions(engine)) == 1


def test_deleting_needs_sign_in(client: TestClient) -> None:
    assert client.delete("/api/me/data").status_code == 401
    assert client.delete("/api/me").status_code == 401
