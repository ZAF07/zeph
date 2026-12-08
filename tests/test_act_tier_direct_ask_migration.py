from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_moves_migration import upgrade_to
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to, key_after_rename

SEED_PROMPTS_BEFORE_0147 = Path(__file__).parent / "seed_prompts_before_0147"
RELOADED = ("reply_plan_prompt", "journey_follow_up_prompt")


def add_reflect_journey(engine: Engine) -> None:
    """Store a User with a Reflect Journey, as before the migration."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, auth_id, email, created_at) VALUES "
                "(gen_random_uuid(), 'user_old', 'old@example.com', now())"
            )
        )
        connection.execute(
            text(
                "INSERT INTO journeys (id, user_id, stage, status, created_at, "
                "updated_at) SELECT gen_random_uuid(), id, 'reflect', 'active', "
                "now(), now() FROM users WHERE auth_id = 'user_old'"
            )
        )


def test_existing_journeys_are_kept_with_no_observation(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0146")
    try:
        add_reflect_journey(engine)
        upgrade_to(database_url, "0147")
        with engine.connect() as connection:
            [journey] = connection.execute(
                text("SELECT stage, status, observation_id FROM journeys")
            ).all()
    finally:
        migrate(database_url)

    assert (journey.stage, journey.status, journey.observation_id) == (
        "reflect",
        "active",
        None,
    )


def test_the_migration_reloads_both_prompts_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0146")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0147 / f"{key}.txt").read_text()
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
    assert "### act_ask" in seeded_settings["casual_planner_prompt"]
    assert "asked help with" in seeded_settings["journey_follow_up_prompt"]


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0146")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED:
        assert stored_setting(engine, key_after_rename(key)) == f"Our own {key}."


def test_the_made_at_once_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["formulation_at_once_thinking"] is True
    assert seeded_settings["formulation_at_once_model"]
    assert '"formulation": null' in seeded_settings["formulation_at_once_prompt"]


def test_the_downgrade_removes_understand_journeys_and_the_column(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0146")
    try:
        with engine.connect() as connection:
            columns = set(
                connection.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = 'journeys'"
                    )
                ).scalars()
            )
    finally:
        migrate(database_url)

    assert "observation_id" not in columns
