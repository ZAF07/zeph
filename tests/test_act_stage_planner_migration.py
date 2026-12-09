from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0158 = Path(__file__).parent / "seed_prompts_before_0158"
RELOADED = (
    "step_check_prompt",
    "conversation_director_prompt",
    "casual_planner_prompt",
)


def previous_prompt(key: str) -> str:
    """A prompt as seeded before migration 0158."""
    return (SEED_PROMPTS_BEFORE_0158 / f"{key}.txt").read_text()


def test_the_new_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["act_stage_moves"] == [
        "Get curious",
        "Mirror",
        "Suggest",
        "Plan steps",
    ]
    assert '"act_ask"' in seeded_settings["act_stage_planner_prompt"]
    assert '"check_step_exit"' in seeded_settings["act_stage_planner_prompt"]
    assert seeded_settings["act_stage_planner_model"]
    assert seeded_settings["act_stage_planner_thinking"] is True


@pytest.mark.parametrize("key", RELOADED)
def test_each_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, "0157")
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == seeded_settings[key]


def test_the_reloaded_prompts_know_the_act_steps_and_the_direct_ask(
    seeded_settings: dict[str, Any],
) -> None:
    assert '"practice"' in seeded_settings["step_check_prompt"]
    assert '"part_of_life"' in seeded_settings["step_check_prompt"]
    assert '"direct_ask"' in seeded_settings["conversation_director_prompt"]
    assert "act_ask" not in seeded_settings["casual_planner_prompt"]


@pytest.mark.parametrize("key", RELOADED)
def test_an_admins_edit_is_kept(engine: Engine, database_url: str, key: str) -> None:
    edited = f"{key} (edited by an Admin)"
    downgrade_to(database_url, "0157")
    try:
        store_prompts(engine, {key: edited})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == edited


def test_the_direct_ask_storage_and_change_plan_context_are_added(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0157")
    migrate(database_url)

    with engine.connect() as connection:
        columns = {
            (row.table_name, row.column_name)
            for row in connection.exec_driver_sql(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_name IN ('change_plans', 'directions', 'direct_asks')"
            )
        }
    assert ("change_plans", "goal_context") in columns
    assert ("directions", "direct_ask") in columns
    assert ("direct_asks", "next_direction") in columns
