from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_formulations_migration import add_user_with_a_pattern
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0150 = Path(__file__).parent / "seed_prompts_before_0150"
RELOADED = ("journey_judging_prompt", "journey_follow_up_prompt")
OLD_OUTCOME = "it's always at work, and with my mum"


def add_reached_step(engine: Engine) -> None:
    """Store a Reflect Journey whose Meaning step was reached, as at 0149."""
    user_id, _ = add_user_with_a_pattern(engine)
    journey_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO journeys (id, user_id, stage, status, created_at, "
                "updated_at) VALUES (:id, :user_id, 'reflect', 'active', now(), "
                "now())"
            ),
            {"id": journey_id, "user_id": user_id},
        )
        connection.execute(
            text(
                "INSERT INTO journey_steps (id, journey_id, position, stage, step, "
                "status, goal, reached_at, outcome, updated_at) VALUES (:id, "
                ":journey_id, 0, 'reflect', 'meaning', 'reached', 'Where it shows "
                "up.', now(), :outcome, now())"
            ),
            {"id": str(uuid4()), "journey_id": journey_id, "outcome": OLD_OUTCOME},
        )


def test_an_outcome_kept_before_the_migration_has_no_context(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0149")
    try:
        add_reached_step(engine)
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        [step] = connection.execute(
            text("SELECT outcome, outcome_context FROM journey_steps")
        ).mappings()
    assert (step["outcome"], step["outcome_context"]) == (OLD_OUTCOME, None)


def test_the_migration_reloads_the_prompts_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0149")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0150 / f"{key}.txt").read_text()
                for key in RELOADED
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED:
        assert stored_setting(engine, key) == seeded_settings[key]
    assert '"note"' in seeded_settings["journey_judging_prompt"]
    assert "no context" in seeded_settings["journey_follow_up_prompt"]


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0149")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED:
        assert stored_setting(engine, key) == f"Our own {key}."


def test_the_evidence_context_size_is_seeded_at_six(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_evidence_context_messages"] == 6
