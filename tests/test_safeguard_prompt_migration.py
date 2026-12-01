from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0120 = Path(__file__).parent / "seed_prompts_before_0120"


def test_the_migration_reloads_the_safeguard_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0119")
    try:
        store_prompts(
            engine,
            {
                "safeguard_prompt": (
                    SEED_PROMPTS_BEFORE_0120 / "safeguard_prompt.txt"
                ).read_text()
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "safeguard_prompt")
        == (seeded_settings["safeguard_prompt"])
    )


def test_the_migration_keeps_a_safeguard_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0119")
    try:
        store_prompts(engine, {"safeguard_prompt": "Our own Safeguard prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "safeguard_prompt") == "Our own Safeguard prompt."
