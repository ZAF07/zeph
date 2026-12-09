from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_directions_migration import public_tables
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0153 = Path(__file__).parent / "seed_prompts_before_0153"
RELOADED = ("conversation_director_prompt", "journey_judging_prompt")


def test_the_gap_match_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["gap_match_model"] == "deepseek/deepseek-v4.1-flash-1017"
    assert seeded_settings["gap_match_thinking"] is False
    assert seeded_settings["gap_match_closeness_percent"] == 60
    assert '"filled"' in seeded_settings["gap_match_prompt"]


def test_the_migration_reloads_the_prompts_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0152")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0153 / f"{key}.txt").read_text()
                for key in RELOADED
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED:
        assert stored_setting(engine, key) == seeded_settings[key]
    assert (
        "Journey gaps their words filled"
        in (seeded_settings["conversation_director_prompt"])
    )
    assert "Gap notes" in seeded_settings["journey_judging_prompt"]


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0152")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED:
        assert stored_setting(engine, key) == f"Our own {key}."


def test_the_downgrade_drops_gap_notes(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, "0152")
    try:
        tables = public_tables(engine)
    finally:
        migrate(database_url)

    assert "gap_notes" not in tables
    assert "gap_notes" in public_tables(engine)
