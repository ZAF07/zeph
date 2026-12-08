from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import publish_breath_entry
from tests.test_curiosity_goals import store_prompts
from tests.test_formulations_migration import EMBEDDING, add_user_with_a_pattern
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to, key_after_rename

SEED_PROMPTS_BEFORE_0149 = Path(__file__).parent / "seed_prompts_before_0149"
RELOADED = ("formulation_prompt", "formulation_at_once_prompt", "reply_plan_prompt")
HYPOTHESES = {
    "hypothesised": "They may say yes to everyone because displeasure feels worse.",
    "exploring": "They might go quiet when upset, since speaking up feels risky.",
    "supported_and_relevant": "They may work late to feel they've earned rest.",
    "set_aside": "They may avoid the gym because it reminds them of school.",
}


def run(engine: Engine, sql: str, **values: Any) -> None:
    """Run one statement in its own transaction."""
    with engine.begin() as connection:
        connection.execute(text(sql), values)


def add_formulation(
    engine: Engine, user_id: str, pattern_id: str, version_id: str, status: str
) -> str:
    """Store a Formulation with one status, as before the migration."""
    formulation_id = str(uuid4())
    run(
        engine,
        "INSERT INTO formulations (id, user_id, pattern_id, knowledge_version_id, "
        "hypothesis, reasoning, status, shared_at, recognised_at, created_at, "
        "updated_at) VALUES (:id, :user_id, :pattern_id, :version_id, "
        ":hypothesis, 'Their words.', :status, "
        "CASE WHEN :status IN ('exploring', 'supported_and_relevant') THEN now() END, "
        "CASE WHEN :status = 'supported_and_relevant' THEN now() END, now(), now())",
        id=formulation_id,
        user_id=user_id,
        pattern_id=pattern_id,
        version_id=version_id,
        hypothesis=HYPOTHESES[status],
        status=status,
    )
    return formulation_id


def add_journey_data(engine: Engine, user_id: str, formulation_id: str) -> None:
    """Store a Reflect Journey and everything that hangs off Journeys."""
    journey_id, step_id, conversation_id = str(uuid4()), str(uuid4()), str(uuid4())
    run(
        engine,
        "INSERT INTO journeys (id, user_id, formulation_id, stage, status, "
        "created_at, updated_at) VALUES (:id, :user_id, :formulation_id, "
        "'reflect', 'active', now(), now())",
        id=journey_id,
        user_id=user_id,
        formulation_id=formulation_id,
    )
    run(
        engine,
        "INSERT INTO journey_steps (id, journey_id, position, stage, step, status, "
        "goal, updated_at) VALUES (:id, :journey_id, 0, 'reflect', 'meaning', "
        "'in_progress', 'Where it shows up.', now())",
        id=step_id,
        journey_id=journey_id,
    )
    run(
        engine,
        "INSERT INTO conversations (id, user_id, started_at, last_message_at) "
        "VALUES (:id, :user_id, now(), now())",
        id=conversation_id,
        user_id=user_id,
    )
    run(
        engine,
        "INSERT INTO journey_asks (journey_step_id, conversation_id, user_id, "
        "asked_at, raised_by) VALUES (:step_id, :conversation_id, :user_id, now(), "
        "'zeph')",
        step_id=step_id,
        conversation_id=conversation_id,
        user_id=user_id,
    )
    run(
        engine,
        "INSERT INTO journey_follow_ups (id, user_id, journey_step_id, covered, "
        "decided_at) VALUES (gen_random_uuid(), :user_id, :step_id, 'Meaning', now())",
        user_id=user_id,
        step_id=step_id,
    )
    run(
        engine,
        "INSERT INTO reflections (id, user_id, journey_id, text, created_at) "
        "VALUES (gen_random_uuid(), :user_id, :journey_id, 'I see it now.', now())",
        user_id=user_id,
        journey_id=journey_id,
    )
    run(
        engine,
        "INSERT INTO change_plans (id, user_id, goal, status, created_at, "
        "updated_at) VALUES (gen_random_uuid(), :user_id, 'Say no once', 'active', "
        "now(), now())",
        user_id=user_id,
    )
    run(
        engine,
        "INSERT INTO declined_journeys (formulation_id, stage, user_id, declined_at) "
        "VALUES (:formulation_id, 'act', :user_id, now())",
        formulation_id=formulation_id,
        user_id=user_id,
    )
    observation_id = str(uuid4())
    run(
        engine,
        "INSERT INTO observations (id, user_id, type, description, source_excerpt, "
        "embedding, created_at) VALUES (:id, :user_id, 'behaviour', 'Said yes.', "
        "'I said yes like always', CAST(:embedding AS vector), now())",
        id=observation_id,
        user_id=user_id,
        embedding=EMBEDDING,
    )
    run(
        engine,
        "INSERT INTO formulation_evidence (id, formulation_id, observation_id, "
        "stance, reasoning, created_at) VALUES (gen_random_uuid(), "
        ":formulation_id, :observation_id, 'supports', 'Their words.', now())",
        formulation_id=formulation_id,
        observation_id=observation_id,
    )
    old_understand_id = str(uuid4())
    run(
        engine,
        "INSERT INTO journeys (id, user_id, stage, status, observation_id, "
        "created_at, updated_at) VALUES (:id, :user_id, 'understand', 'active', "
        ":observation_id, now(), now())",
        id=old_understand_id,
        user_id=user_id,
        observation_id=observation_id,
    )
    run(
        engine,
        "INSERT INTO journey_steps (id, journey_id, position, stage, step, status, "
        "goal, updated_at) VALUES (gen_random_uuid(), :journey_id, 0, 'understand', "
        "'start_understanding', 'in_progress', 'Whether they want to.', now())",
        journey_id=old_understand_id,
    )
    for aim in ("share_formulation", "explore_formulation", "life_map"):
        run(
            engine,
            "INSERT INTO curiosities (id, user_id, question, why, sensitivity, state, "
            "created_at, aim) VALUES (gen_random_uuid(), :user_id, :question, "
            "'Because.', 'low', 'waiting', now(), :aim)",
            user_id=user_id,
            question=f"A question to {aim}?",
            aim=aim,
        )


def seed_before_the_migration(engine: Engine, database_url: str) -> dict[str, str]:
    """Store a User's Formulations and Journey data at 0148; then migrate."""
    version_id = publish_breath_entry(engine, FakeEmbedder())
    downgrade_to(database_url, "0148")
    try:
        user_id, pattern_id = add_user_with_a_pattern(engine)
        ids = {
            status: add_formulation(engine, user_id, pattern_id, version_id, status)
            for status in HYPOTHESES
        }
        add_journey_data(engine, user_id, ids["supported_and_relevant"])
    finally:
        migrate(database_url)
    return ids


def count(engine: Engine, sql: str) -> int:
    """Count rows with one query."""
    with engine.connect() as connection:
        return int(connection.execute(text(sql)).scalar_one())


def test_formulations_are_reset_and_each_open_one_gets_its_understand_journey(
    engine: Engine, database_url: str
) -> None:
    ids = seed_before_the_migration(engine, database_url)

    with engine.connect() as connection:
        formulations = {
            row.id: row
            for row in connection.execute(
                text(
                    "SELECT id::text, status, recognised_at, shared_at, plain_name, "
                    "hypothesis FROM formulations"
                )
            )
        }
        journeys = {
            row.formulation_id: row.steps
            for row in connection.execute(
                text(
                    "SELECT j.formulation_id::text, array_agg(s.step || ':' || "
                    "s.status ORDER BY s.position) AS steps FROM journeys j "
                    "JOIN journey_steps s ON s.journey_id = j.id "
                    "WHERE j.stage = 'understand' AND j.status = 'active' "
                    "GROUP BY j.formulation_id"
                )
            )
        }
    statuses = {status: formulations[ids[status]].status for status in ids}
    assert statuses == {
        "hypothesised": "hypothesised",
        "exploring": "exploring",
        "supported_and_relevant": "exploring",
        "set_aside": "set_aside",
    }
    assert formulations[ids["supported_and_relevant"]].recognised_at is None
    assert formulations[ids["supported_and_relevant"]].shared_at is not None
    assert journeys == {
        ids["hypothesised"]: [
            "explore:pending",
            "share:pending",
            "validate:pending",
            "recognise:pending",
        ],
        ids["exploring"]: [
            "explore:reached",
            "share:reached",
            "validate:pending",
            "recognise:pending",
        ],
        ids["supported_and_relevant"]: [
            "explore:reached",
            "share:reached",
            "validate:pending",
            "recognise:pending",
        ],
    }
    assert formulations[ids["hypothesised"]].plain_name == "say yes to everyone"
    assert formulations[ids["exploring"]].plain_name == "go quiet when upset"
    assert {row.hypothesis for row in formulations.values()} == set(HYPOTHESES.values())


def test_the_migration_wipes_exactly_the_journey_data_and_keeps_the_rest(
    engine: Engine, database_url: str
) -> None:
    seed_before_the_migration(engine, database_url)

    assert (
        count(engine, "SELECT count(*) FROM journeys WHERE stage <> 'understand'") == 0
    )
    assert (
        count(engine, "SELECT count(*) FROM journeys WHERE formulation_id IS NULL") == 0
    )
    assert (
        count(
            engine,
            "SELECT count(*) FROM journey_steps WHERE step = 'start_understanding'",
        )
        == 0
    )
    assert count(engine, "SELECT count(*) FROM observations") == 1
    assert count(engine, "SELECT count(*) FROM formulation_evidence") == 1
    assert count(engine, "SELECT count(*) FROM journey_asks") == 0
    assert count(engine, "SELECT count(*) FROM journey_follow_ups") == 0
    assert count(engine, "SELECT count(*) FROM reflections") == 0
    assert count(engine, "SELECT count(*) FROM change_plans") == 0
    with engine.connect() as connection:
        aims = list(connection.execute(text("SELECT aim FROM curiosities")).scalars())
    assert aims == ["life_map"]
    assert count(engine, "SELECT count(*) FROM declined_journeys") == 1
    assert count(engine, "SELECT count(*) FROM patterns") == 1
    assert count(engine, "SELECT count(*) FROM conversations") == 1
    assert count(engine, "SELECT count(*) FROM formulations") == 4


def test_the_migration_reloads_the_prompts_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0148")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0149 / f"{key}.txt").read_text()
                for key in RELOADED
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED:
        assert (
            stored_setting(engine, key_after_rename(key))
            == seeded_settings[key_after_rename(key)]
        )
    assert '"plain_name"' in seeded_settings["formulation_prompt"]
    assert '"plain_name"' in seeded_settings["formulation_at_once_prompt"]
    assert "Understand, step Explore" in seeded_settings["casual_planner_prompt"]


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0148")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED:
        assert stored_setting(engine, key_after_rename(key)) == f"Our own {key}."


def test_an_admin_edit_to_exit_criteria_survives_reseeding(
    engine: Engine, seeded_settings: dict[str, Any]
) -> None:
    assert "that's me" in seeded_settings["exit_criteria_recognise"]
    store_prompts(engine, {"exit_criteria_recognise": "Our own criteria."})

    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "exit_criteria_recognise") == "Our own criteria."
