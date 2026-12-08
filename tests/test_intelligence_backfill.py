from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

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
    FakeUserWorkQueue,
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


def downgrade_to(database_url: str, revision: str) -> None:
    """Go back to a migration revision."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, revision)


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
    downgrade_to(database_url, "0135")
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


def unprocessed_conversations(engine: Engine) -> int:
    """How many ended Conversations are still unprocessed."""
    with engine.connect() as connection:
        count: int = connection.execute(
            text("SELECT count(*) FROM conversations WHERE processed_at IS NULL")
        ).scalar_one()
        return count


def test_migration_0137_marks_again_only_processed_conversations_with_no_observation(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0136")
    user_id, message_id = str(uuid4()), str(uuid4())
    learned_id, cut_off_id, open_id = str(uuid4()), str(uuid4()), str(uuid4())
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
                    "(:learned, :user_id, now(), now(), now(), now()), "
                    "(:cut_off, :user_id, now(), now(), now(), now()), "
                    "(:open, :user_id, now(), now(), NULL, NULL)"
                ),
                {
                    "learned": learned_id,
                    "cut_off": cut_off_id,
                    "open": open_id,
                    "user_id": user_id,
                },
            )
            connection.execute(
                text(
                    "INSERT INTO conversation_messages (id, conversation_id, "
                    "direction, kind, content, sent_at) VALUES (:id, :conversation, "
                    "'incoming', 'text', 'I said yes again', now())"
                ),
                {"id": message_id, "conversation": learned_id},
            )
            connection.execute(
                text(
                    "INSERT INTO observations (id, user_id, message_id, type, "
                    "description, source_excerpt, embedding, occurred_at, "
                    "created_at) VALUES (:id, :user_id, :message_id, 'behaviour', "
                    "'Said yes.', 'I said yes again', "
                    "array_fill(0::real, ARRAY[384])::vector, now(), now())"
                ),
                {"id": str(uuid4()), "user_id": user_id, "message_id": message_id},
            )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        marks = dict(
            connection.execute(
                text("SELECT id::text, awaits_intelligence_backfill FROM conversations")
            ).all()
        )
    assert marks == {learned_id: False, cut_off_id: True, open_id: False}


def test_past_conversations_get_observations_and_patterns_then_formulations_once(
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
        observation_answer(observed("I stayed late and said nothing")),
        observation_answer(observed("I said yes like always")),
    )
    chat_model.script_patterns(
        pattern_answer(),
        pattern_answer(new_patterns=[says_yes_pattern(1, 2)]),
    )
    scheduler.tick()

    assert [o["message_content"] for o in stored_observations(engine)] == [
        DEADLINE_STORY,
        SISTER_STORY,
    ]
    assert stored_evidence(engine) == [
        ("Goes along, says nothing", "I stayed late and said nothing", "supports"),
        ("Goes along, says nothing", "I said yes like always", "supports"),
    ]
    assert chat_model.call_order[steps_before:] == [
        "observations",
        "patterns",
        "observations",
        "patterns",
        "formulations",
    ]
    assert awaiting_backfill(engine) == 0

    steps_after_backfill = len(chat_model.call_order)
    scheduler.tick()

    assert chat_model.call_order[steps_after_backfill:] == []


def test_a_conversation_with_saved_observations_is_not_sent_to_the_observation_step(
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
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(observed("I stayed late and said nothing")),
    )
    mark_every_processed_conversation(engine)
    steps_before = len(chat_model.call_order)

    scheduler.tick()

    assert "observations" not in chat_model.call_order[steps_before:]
    assert len(stored_observations(engine)) == 1
    assert awaiting_backfill(engine) == 0


def test_a_new_conversation_end_waits_until_the_users_backfill_is_done(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    work_queue: FakeUserWorkQueue,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    have_two_past_conversations(client, chat_model, clock, scheduler, seeded_settings)
    mark_every_processed_conversation(engine)
    work_queue.hold("backfill:")

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "Work asked me to come in on Sunday and I just agreed",
    )

    assert unprocessed_conversations(engine) == 1

    chat_model.script_observations(
        observation_answer(observed("I stayed late and said nothing")),
        observation_answer(observed("I said yes like always")),
        observation_answer(observed("I just agreed")),
    )
    work_queue.run_held()
    scheduler.tick()

    assert [o["source_excerpt"] for o in stored_observations(engine)] == [
        "I stayed late and said nothing",
        "I said yes like always",
        "I just agreed",
    ]
    assert unprocessed_conversations(engine) == 0


def understand_journey_stages(engine: Engine, formulation_id: UUID) -> list[str]:
    """The stages of a Formulation's stored Journeys."""
    with engine.connect() as connection:
        return list(
            connection.execute(
                text("SELECT stage FROM journeys WHERE formulation_id = :id"),
                {"id": formulation_id},
            ).scalars()
        )


def test_a_formulation_gets_its_understand_journey_once_the_backfill_ends(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    work_queue: FakeUserWorkQueue,
    seeded_settings: dict[str, Any],
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    have_two_past_conversations(client, chat_model, clock, scheduler, seeded_settings)
    version_id = publish_pleasing(engine, embedder)
    formulation_id = seed_formulation(engine, clock, version_id, supporting=3)
    mark_every_processed_conversation(engine)
    work_queue.hold("backfill:")

    scheduler.tick()

    assert understand_journey_stages(engine, formulation_id) == []

    work_queue.run_held()

    assert understand_journey_stages(engine, formulation_id) == ["understand"]
    assert formulation_curiosities(engine) == []


def test_formulations_are_kept_even_when_the_last_conversation_fails_to_backfill(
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
    assert understand_journey_stages(engine, formulation_id) == ["understand"]
