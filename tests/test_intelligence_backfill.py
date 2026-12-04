from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import MIGRATIONS_DIR, migrate
from companion.adapters.postgres.repositories import PostgresConversationRepository
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import connect_telegram
from tests.test_check_in_sending import set_up_user_with_check_ins
from tests.test_formulation_sharing import (
    formulation_curiosities,
    publish_pleasing,
    seed_formulation,
)
from tests.test_observations_and_patterns import (
    DEADLINE_STORY,
    SISTER_STORY,
    end_conversation,
    observation_answer,
    observed,
    pattern_answer,
    says_yes_pattern,
    stored_evidence,
    stored_observations,
)

INTELLIGENCE_STEPS = {"observations", "patterns", "formulations"}


def downgrade_to_0135(database_url: str) -> None:
    """Go back to just before the Intelligence backfill mark."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0135")


def mark_every_processed_conversation(engine: Engine) -> None:
    """Mark the processed Conversations for backfill, as migration 0136 does."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE conversations SET awaits_intelligence_backfill = true "
                "WHERE processed_at IS NOT NULL"
            )
        )


def awaiting_backfill(engine: Engine) -> int:
    """How many Conversations still await the backfill."""
    with engine.connect() as connection:
        count: int = connection.execute(
            text(
                "SELECT count(*) FROM conversations WHERE awaits_intelligence_backfill"
            )
        ).scalar_one()
        return count


def have_two_past_conversations(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    """End two Conversations whose Observation calls found nothing, as before."""
    for story in (DEADLINE_STORY, SISTER_STORY):
        end_conversation(client, chat_model, clock, scheduler, seeded_settings, story)
        clock.advance(timedelta(days=2))


def test_the_migration_marks_only_the_conversations_already_processed(
    engine: Engine, database_url: str
) -> None:
    downgrade_to_0135(database_url)
    user_id = str(uuid4())
    processed_id, open_id = str(uuid4()), str(uuid4())
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, auth_id, role, created_at) "
                    "VALUES (:id, :auth_id, 'user', now())"
                ),
                {"id": user_id, "auth_id": f"auth_{user_id}"},
            )
            connection.execute(
                text(
                    "INSERT INTO conversations (id, user_id, started_at, "
                    "last_message_at, ended_at, processed_at) VALUES "
                    "(:processed, :user_id, now(), now(), now(), now()), "
                    "(:open, :user_id, now(), now(), NULL, NULL)"
                ),
                {"processed": processed_id, "open": open_id, "user_id": user_id},
            )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        marks = dict(
            connection.execute(
                text("SELECT id::text, awaits_intelligence_backfill FROM conversations")
            ).all()
        )
    assert marks == {processed_id: True, open_id: False}


def test_past_conversations_are_learned_from_oldest_first_and_make_a_pattern(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    have_two_past_conversations(client, chat_model, clock, scheduler, seeded_settings)
    assert stored_observations(engine) == []
    mark_every_processed_conversation(engine)
    steps_before = len(chat_model.call_order)

    chat_model.script_observations(
        observation_answer(observed("I stayed late and said nothing"))
    )
    scheduler.tick()

    assert [o["message_content"] for o in stored_observations(engine)] == [
        DEADLINE_STORY
    ]
    assert awaiting_backfill(engine) == 1

    chat_model.script_observations(
        observation_answer(observed("I said yes like always"))
    )
    chat_model.script_patterns(pattern_answer(new_patterns=[says_yes_pattern(1, 2)]))
    scheduler.tick()

    assert stored_evidence(engine) == [
        ("Goes along, says nothing", "I stayed late and said nothing", "supports"),
        ("Goes along, says nothing", "I said yes like always", "supports"),
    ]
    assert awaiting_backfill(engine) == 0
    assert set(chat_model.call_order[steps_before:]) <= INTELLIGENCE_STEPS

    steps_after_backfill = len(chat_model.call_order)
    scheduler.tick()

    assert chat_model.call_order[steps_after_backfill:] == []


def test_a_new_conversation_end_waits_until_the_users_backfill_is_done(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    have_two_past_conversations(client, chat_model, clock, scheduler, seeded_settings)
    mark_every_processed_conversation(engine)
    chat_model.script_observations(
        observation_answer(observed("I stayed late and said nothing"))
    )

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "Work asked me to come in on Sunday and I just agreed",
    )

    with engine.connect() as connection:
        unprocessed = connection.execute(
            text("SELECT count(*) FROM conversations WHERE processed_at IS NULL")
        ).scalar_one()
    assert unprocessed == 1

    chat_model.script_observations(
        observation_answer(observed("I said yes like always")),
        observation_answer(observed("I just agreed")),
    )
    scheduler.tick()

    assert [o["source_excerpt"] for o in stored_observations(engine)] == [
        "I stayed late and said nothing",
        "I said yes like always",
        "I just agreed",
    ]
    with engine.connect() as connection:
        unprocessed = connection.execute(
            text("SELECT count(*) FROM conversations WHERE processed_at IS NULL")
        ).scalar_one()
    assert unprocessed == 0


def test_a_ready_formulation_gets_a_share_curiosity_once_the_backfill_ends(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    have_two_past_conversations(client, chat_model, clock, scheduler, seeded_settings)
    version_id = publish_pleasing(engine, embedder)
    formulation_id = seed_formulation(engine, clock, version_id, supporting=3)
    mark_every_processed_conversation(engine)

    scheduler.tick()

    assert formulation_curiosities(engine) == []

    scheduler.tick()

    [share] = formulation_curiosities(engine)
    assert share["aim"] == "share_formulation"
    assert share["state"] == "waiting"
    assert share["formulation_id"] == formulation_id
    assert share["knowledge_version_id"] == version_id


def test_a_share_is_planned_even_when_the_last_conversation_fails_to_backfill(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    have_two_past_conversations(client, chat_model, clock, scheduler, seeded_settings)
    version_id = publish_pleasing(engine, embedder)
    formulation_id = seed_formulation(engine, clock, version_id, supporting=3)
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE conversations SET awaits_intelligence_backfill = true "
                "WHERE id = (SELECT id FROM conversations ORDER BY started_at DESC "
                "LIMIT 1)"
            )
        )

    def fail_to_load(*_: object) -> None:
        raise RuntimeError("database went away")

    monkeypatch.setattr(PostgresConversationRepository, "list_messages", fail_to_load)
    scheduler.tick()
    monkeypatch.undo()

    assert awaiting_backfill(engine) == 0
    [share] = formulation_curiosities(engine)
    assert share["formulation_id"] == formulation_id
