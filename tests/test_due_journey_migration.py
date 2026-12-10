from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0161 = Path(__file__).parent / "seed_prompts_before_0161"
KEY = "conversation_director_prompt"
EDITED = "Pick the Direction. (Edited by an Admin.)"


def previous_prompt() -> str:
    """The Director's prompt as seeded before migration 0161."""
    return (SEED_PROMPTS_BEFORE_0161 / f"{KEY}.txt").read_text()


def test_the_directors_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0160")
    try:
        store_prompts(engine, {KEY: previous_prompt()})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, KEY)
    assert reloaded == seeded_settings[KEY]
    assert "Due Journey" in reloaded and "Opening" in reloaded


def test_an_admins_edit_of_the_directors_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0160")
    try:
        store_prompts(engine, {KEY: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, KEY) == EDITED
