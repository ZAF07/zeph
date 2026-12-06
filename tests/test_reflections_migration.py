from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0146 = Path(__file__).parent / "seed_prompts_before_0146"


def test_the_migration_reloads_the_journey_judging_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0145")
    try:
        store_prompts(
            engine,
            {
                "journey_judging_prompt": (
                    SEED_PROMPTS_BEFORE_0146 / "journey_judging_prompt.txt"
                ).read_text()
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "journey_judging_prompt")
        == (seeded_settings["journey_judging_prompt"])
    )
    assert '"avoided"' in seeded_settings["journey_judging_prompt"]


def test_the_migration_keeps_a_journey_judging_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0145")
    try:
        store_prompts(engine, {"journey_judging_prompt": "Our own judging prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "journey_judging_prompt") == (
        "Our own judging prompt."
    )


def test_the_origins_closeness_setting_loads_with_its_starting_value(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_origins_closeness_percent"] == 60


def test_the_downgrade_drops_reflections_and_the_claims_fact_check_id(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0145")
    try:
        with engine.connect() as connection:
            tables = set(
                connection.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public'"
                    )
                ).scalars()
            )
            claim_columns = set(
                connection.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = 'knowledge_claims'"
                    )
                ).scalars()
            )
    finally:
        migrate(database_url)

    assert "reflections" not in tables
    assert "fact_check_id" not in claim_columns
