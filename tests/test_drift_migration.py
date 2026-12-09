from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, inspect

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0157 = Path(__file__).parent / "seed_prompts_before_0157"
RELOADED_PROMPTS = (
    "conversation_director_prompt",
    "understand_stage_planner_prompt",
    "reflect_stage_planner_prompt",
)
EDITED = "Plan the reply. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """A prompt as seeded before migration 0157."""
    return (SEED_PROMPTS_BEFORE_0157 / f"{key}.txt").read_text()


def direction_columns(engine: Engine) -> set[str]:
    """The Direction records table's column names."""
    return {column["name"] for column in inspect(engine).get_columns("directions")}


def test_the_drift_limit_loads_with_its_starting_value(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_drift_limit"] == 2
    assert '"drift"' in seeded_settings["conversation_director_prompt"]


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_each_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, "0156")
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert "drift" in reloaded


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_an_admins_edit_of_each_prompt_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, "0156")
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED


def test_direction_records_get_drifted_and_lose_it_on_downgrade(
    engine: Engine, database_url: str
) -> None:
    assert "drifted" in direction_columns(engine)

    downgrade_to(database_url, "0156")
    try:
        assert "drifted" not in direction_columns(engine)
    finally:
        migrate(database_url)

    assert "drifted" in direction_columns(engine)
