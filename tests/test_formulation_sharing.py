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
    send_to_webhook,
    telegram_text_update,
)
from tests.test_check_in_sending import set_up_user_with_check_ins
from tests.test_curiosities import (
    bring_up_curiosity,
    casual_planner_sees,
    end_conversation,
    end_current_conversation,
    reply_instructions,
    stored_curiosities,
)
from tests.test_curiosity_check_in import wondering_answer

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


def reaction(number: int, how: str) -> dict[str, Any]:
    """Build a reaction to a Formulation as the keeping model writes it."""
    return {"formulation": number, "reaction": how}


def shared_days_ago(clock: FakeClock, days: int) -> datetime:
    """When a Formulation was shared, some days before now."""
    return clock.now() - timedelta(days=days)


def test_a_ready_formulation_is_shared_by_check_in_and_then_recognised(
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
    version_id = publish_pleasing(engine, embedder)
    formulation_id = seed_formulation(engine, clock, version_id, supporting=3)

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )

    [share] = formulation_curiosities(engine)
    assert share["aim"] == "share_formulation"
    assert share["state"] == "waiting"
    assert share["formulation_id"] == formulation_id
    assert share["knowledge_version_id"] == version_id
    assert PLEASING_HYPOTHESIS in share["question"]
    assert share["not_after"] is None
    assert stored_formulation(engine, formulation_id)["status"] == "hypothesised"

    clock.advance(timedelta(days=2))
    chat_channel.sent.clear()
    chat_model.script(
        wondering_answer(
            "been wondering... could saying yes feel safer than saying no?", 1
        )
    )
    scheduler.tick()

    assert [sent.text for sent in chat_channel.sent] == [
        "been wondering... could saying yes feel safer than saying no?"
    ]
    check_in_saw = chat_model.calls[-1].history[0].text
    assert PLEASING_HYPOTHESIS in check_in_saw
    shared = stored_formulation(engine, formulation_id)
    assert shared["status"] == "exploring"
    assert shared["shared_at"] == clock.now()

    clock.advance(timedelta(hours=1))
    chat_model.script("that makes a lot of sense")
    send_to_webhook(client, telegram_text_update("yes, that's me"))
    end_current_conversation(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [{"curiosity": 1, "outcome": "learned"}, reaction(1, "recognised")],
    )

    keeping_saw = chat_model.curiosity_keeping_calls[-1].history[0].text
    assert "Possible reasons Zeph brought up in this Conversation" in keeping_saw
    assert f"[1] {PLEASING_HYPOTHESIS}" in keeping_saw
    recognised = stored_formulation(engine, formulation_id)
    assert recognised["recognised_at"] is not None
    assert recognised["reacted_at"] is not None
    assert recognised["status"] == "supported_and_relevant"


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


def test_a_share_curiosity_asked_in_chat_makes_the_formulation_exploring(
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
    formulation_id = seed_formulation(engine, clock, version_id)
    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )
    clock.advance(timedelta(days=1))

    bring_up_curiosity(chat_model, 1)
    shown = casual_planner_sees(
        client, chat_model, "my boss asked me to stay late again"
    )

    assert "share a possible reason for something they keep doing" in shown
    assert PLEASING_HYPOTHESIS in shown
    [share] = formulation_curiosities(engine)
    assert share["state"] == "raised"
    shared = stored_formulation(engine, formulation_id)
    assert shared["status"] == "exploring"
    assert shared["shared_at"] == clock.now()


def test_the_casual_planner_may_say_shared_formulations_and_keeps_the_rest_silent(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    version_id = publish_pleasing(engine, embedder)
    exploring_id = seed_formulation(
        engine,
        clock,
        version_id,
        status="exploring",
        shared_at=shared_days_ago(clock, 3),
    )
    seed_formulation(
        engine, clock, version_id, supporting=1, hypothesis=AVOIDANCE_HYPOTHESIS
    )

    chat_model.script_casual_planner(
        casual_planner_answer(
            read="Saying yes keeps the peace for them.",
            say_read=True,
            formulations_said=[1, 2, 7],
        )
    )
    shown = casual_planner_sees(client, chat_model, "i said yes to everything again")

    sayable = shown.index("They have been told these")
    silent = shown.index("Possible reasons they have not been told yet")
    assert sayable < silent
    assert f"[1] (exploring) {PLEASING_HYPOTHESIS} Knowledge entry: [1]." in shown
    assert f"- {AVOIDANCE_HYPOTHESIS}" in shown[silent:]
    assert AVOIDANCE_HYPOTHESIS not in shown[:silent]
    assert "[1] People-pleasing (mechanism):" in shown
    with engine.connect() as connection:
        said = connection.execute(
            text("SELECT form -> 'formulations_said' FROM casual_plans")
        ).scalar_one()
    assert said == [str(exploring_id)]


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


def test_why_do_i_do_that_after_a_share_draws_on_the_pinned_knowledge(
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
        shared_at=shared_days_ago(clock, 1),
    )

    chat_model.script_casual_planner(casual_planner_answer(knowledge=[1]))
    told = reply_instructions(client, chat_model, "why do I do that?")

    assert f"People-pleasing (mechanism, knowledge version {version_id}" in told
    assert "Putting what someone asks ahead of your own needs" in told


def test_a_rejected_formulation_is_set_aside_and_never_shared_again(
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
    formulation_id = seed_formulation(engine, clock, version_id, supporting=4)
    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )
    clock.advance(timedelta(days=1))
    bring_up_curiosity(chat_model, 1)
    casual_planner_sees(client, chat_model, "my boss asked me to stay late again")

    chat_model.script("hmm, no, that's not me at all")
    send_to_webhook(client, telegram_text_update("no, that's not me at all"))
    end_current_conversation(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [{"curiosity": 1, "outcome": "learned"}, reaction(1, "rejected")],
    )

    rejected = stored_formulation(engine, formulation_id)
    assert rejected["status"] == "set_aside"
    assert rejected["rejected_at"] is not None
    assert [c["aim"] for c in formulation_curiosities(engine)] == ["share_formulation"]

    clock.advance(timedelta(days=30))
    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "another day", []
    )

    assert stored_formulation(engine, formulation_id)["status"] == "set_aside"
    assert [c["aim"] for c in formulation_curiosities(engine)] == ["share_formulation"]


def test_an_exploring_formulation_gets_an_explore_curiosity_after_the_wait(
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
    formulation_id = seed_formulation(
        engine,
        clock,
        version_id,
        status="exploring",
        shared_at=shared_days_ago(clock, 2),
        reacted_at=shared_days_ago(clock, 2),
    )

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )

    [explore] = formulation_curiosities(engine)
    assert explore["aim"] == "explore_formulation"
    assert explore["question"] == EXPLORATION_QUESTION
    assert explore["formulation_id"] == formulation_id
    assert explore["purpose"] == "journey"
    assert explore["not_before"] is not None


def test_two_brush_offs_stop_a_formulation_being_brought_up(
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
    formulation_id = seed_formulation(
        engine,
        clock,
        version_id,
        status="exploring",
        shared_at=shared_days_ago(clock, 3),
        brush_offs=1,
        brushed_off_at=shared_days_ago(clock, 1),
    )

    chat_model.script_casual_planner(
        casual_planner_answer(
            read="It keeps the peace.", say_read=True, formulations_said=[1]
        )
    )
    casual_planner_sees(client, chat_model, "i said yes to everything again")
    end_current_conversation(
        chat_model, clock, scheduler, seeded_settings, [reaction(1, "brushed_off")]
    )

    held = stored_formulation(engine, formulation_id)
    assert held["brush_offs"] == 2
    assert held["status"] == "exploring"
    assert formulation_curiosities(engine) == []
    shown = casual_planner_sees(client, chat_model, "anyway, how are you")
    assert PLEASING_HYPOTHESIS not in shown


def test_the_keeping_model_is_never_shown_a_waiting_share_curiosity(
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
    seed_formulation(engine, clock, version_id)
    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day today", []
    )
    clock.advance(timedelta(days=1))

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "another long day",
        [{"curiosity": 1, "close": True}],
    )

    keeping_saw = chat_model.curiosity_keeping_calls[-1].history[0].text
    assert PLEASING_HYPOTHESIS not in keeping_saw
    [share] = formulation_curiosities(engine)
    assert share["state"] == "waiting"
