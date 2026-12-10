from pathlib import Path
from typing import Any

from sqlalchemy import Engine, inspect

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0162 = Path(__file__).parent / "seed_prompts_before_0162"
KEY = "conversation_director_prompt"
EDITED = "Pick the Direction. (Edited by an Admin.)"


def previous_prompt() -> str:
    """The Director's prompt as seeded before migration 0162."""
    return (SEED_PROMPTS_BEFORE_0162 / f"{KEY}.txt").read_text()


def column_names(engine: Engine, table: str) -> set[str]:
    """The names of a table's columns."""
    return {column["name"] for column in inspect(engine).get_columns(table)}


def test_the_directors_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0161")
    try:
        store_prompts(engine, {KEY: previous_prompt()})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, KEY)
    assert reloaded == seeded_settings[KEY]
    assert "Overdue" in reloaded


def test_an_admins_edit_of_the_directors_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0161")
    try:
        store_prompts(engine, {KEY: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, KEY) == EDITED


def test_the_due_count_and_due_journey_columns_come_and_go(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0161")
    try:
        assert "due_conversations" not in column_names(engine, "journeys")
        assert "due_journey_id" not in column_names(engine, "directions")
    finally:
        migrate(database_url)

    assert "due_conversations" in column_names(engine, "journeys")
    assert "due_journey_id" in column_names(engine, "directions")
