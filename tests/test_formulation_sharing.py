from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
    casual_planner_answer,
)
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import (
    connect_telegram,
)
from tests.test_curiosities import (
    casual_planner_sees,
    end_conversation,
    stored_curiosities,
)

PLEASING_HYPOTHESIS = (
    "They may go along with what others ask because keeping others pleased "
    "feels safer than saying no."
)
AVOIDANCE_HYPOTHESIS = (
    "They may say yes to get away from the discomfort of a refusal in the moment."
)
EXPLORATION_QUESTION = "What goes through your mind just before you say yes?"
MISSING_EVIDENCE = "What they fear would happen if they said no"


def publish_pleasing(engine: Engine, embedder: FakeEmbedder) -> UUID:
    """Publish the People-pleasing knowledge entry."""
    return add_knowledge(
        engine,
        embedder,
        knowledge_version(
            "People-pleasing",
            "Putting what someone asks ahead of your own needs to keep them pleased.",
        ),
    )


def the_user_id(engine: Engine) -> UUID:
    """The ID of the one User in the test database."""
    with engine.connect() as connection:
        user_id: UUID = connection.execute(text("SELECT id FROM users")).scalar_one()
        return user_id


def seed_formulation(
    engine: Engine,
    clock: FakeClock,
    knowledge_version_id: UUID,
    status: str = "hypothesised",
    supporting: int = 2,
    hypothesis: str = PLEASING_HYPOTHESIS,
    **columns: Any,
) -> UUID:
    """Store a Pattern with supporting Observations and a Formulation explaining it.

    Args:
        engine: The test database.
        clock: The fake clock; the Observations were said in the days before.
        knowledge_version_id: The knowledge version it is pinned to.
        status: Its status.
        supporting: How many Observations support it.
        hypothesis: Its hypothesis.
        **columns: Other `formulations` columns, e.g. shared_at.

    Returns:
        The Formulation's ID.
    """
    user_id = the_user_id(engine)
    now = clock.now()
    pattern_id, formulation_id = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO patterns (id, user_id, name, description, situation, "
                "response, status, embedding, first_observed_at, last_observed_at, "
                "created_at, updated_at) VALUES (:id, :user_id, 'Goes along', "
                "'They take on what is asked.', 'Someone asks more of them', "
                "'They go along with it and say nothing', 'emerging', "
                "array_fill(0::real, ARRAY[384])::vector, :now, :now, :now, :now)"
            ),
            {"id": pattern_id, "user_id": user_id, "now": now},
        )
        connection.execute(
            text(
                "INSERT INTO formulations (id, user_id, pattern_id, "
                "knowledge_version_id, hypothesis, reasoning, missing_evidence, "
                "exploration_questions, status, created_at, updated_at) VALUES "
                "(:id, :user_id, :pattern_id, :version, :hypothesis, 'Their words.', "
                ":missing, :questions, :status, :now, :now)"
            ),
            {
                "id": formulation_id,
                "user_id": user_id,
                "pattern_id": pattern_id,
                "version": knowledge_version_id,
                "hypothesis": hypothesis,
                "missing": [MISSING_EVIDENCE],
                "questions": [EXPLORATION_QUESTION],
                "status": status,
                "now": now - timedelta(days=1),
            },
        )
        for number in range(supporting):
            observation_id = uuid4()
            said_at = now - timedelta(days=number + 2)
            connection.execute(
                text(
                    "INSERT INTO observations (id, user_id, type, description, "
                    "source_excerpt, embedding, occurred_at, created_at) VALUES "
                    "(:id, :user_id, 'behaviour', 'Said yes again.', :quote, "
                    "array_fill(0::real, ARRAY[384])::vector, :said_at, :said_at)"
                ),
                {
                    "id": observation_id,
                    "user_id": user_id,
                    "quote": f"I said yes again ({number})",
                    "said_at": said_at,
                },
            )
            for table, owner in (
                ("pattern_evidence", "pattern_id"),
                ("formulation_evidence", "formulation_id"),
            ):
                connection.execute(
                    text(
                        f"INSERT INTO {table} (id, {owner}, observation_id, stance, "
                        "reasoning, created_at) VALUES (:id, :owner, :observation, "
                        "'supports', 'Their words.', :said_at)"
                    ),
                    {
                        "id": uuid4(),
                        "owner": pattern_id
                        if table == "pattern_evidence"
                        else formulation_id,
                        "observation": observation_id,
                        "said_at": said_at,
                    },
                )
        if columns:
            assignments = ", ".join(f"{name} = :{name}" for name in columns)
            connection.execute(
                text(f"UPDATE formulations SET {assignments} WHERE id = :id"),
                {**columns, "id": formulation_id},
            )
    return formulation_id


def stored_formulation(engine: Engine, formulation_id: UUID) -> dict[str, Any]:
    """Read one stored Formulation."""
    with engine.connect() as connection:
        return dict(
            connection.execute(
                text("SELECT * FROM formulations WHERE id = :id"),
                {"id": formulation_id},
            )
            .mappings()
            .one()
        )


def formulation_curiosities(engine: Engine) -> list[dict[str, Any]]:
    """Every stored Curiosity that shares or explores a Formulation, oldest first."""
    return [
        curiosity
        for curiosity in stored_curiosities(engine)
        if curiosity["formulation_id"] is not None
    ]


def shared_days_ago(clock: FakeClock, days: int) -> datetime:
    """When a Formulation was shared, some days before now."""
    return clock.now() - timedelta(days=days)


def test_a_formulation_that_is_not_ready_gets_no_share_curiosity(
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
    connect_telegram(client, auth_verifier, chat_channel)
    version_id = publish_pleasing(engine, embedder)
    seed_formulation(engine, clock, version_id, supporting=1)

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )

    assert formulation_curiosities(engine) == []


def test_a_read_held_back_names_no_formulation(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    version_id = publish_pleasing(engine, embedder)
    seed_formulation(
        engine,
        clock,
        version_id,
        status="exploring",
        shared_at=shared_days_ago(clock, 3),
    )

    chat_model.script_casual_planner(
        casual_planner_answer(read="It keeps the peace.", formulations_said=[1])
    )
    casual_planner_sees(client, chat_model, "i said yes to everything again")

    with engine.connect() as connection:
        said = connection.execute(
            text("SELECT form -> 'formulations_said' FROM casual_plans")
        ).scalar_one()
    assert said == []
