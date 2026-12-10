from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, inspect

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0167"
SEED_PROMPTS_BEFORE = Path(__file__).parent / "seed_prompts_before_0168"
RELOADED_PROMPTS = (
    "exit_criteria_validate",
    "step_check_prompt",
    "understand_stage_planner_prompt",
)
EDITED = "Judge it. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """A prompt as seeded before Validate revised on their words."""
    return (SEED_PROMPTS_BEFORE / f"{key}.txt").read_text()


def test_formulations_keep_what_did_not_fit(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, BEFORE)
    migrate(database_url)

    columns = {
        column["name"]: column for column in inspect(engine).get_columns("formulations")
    }
    assert "revised_because" in columns
    assert columns["revised_because"]["nullable"] is False


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_each_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert reloaded != previous_prompt(key)


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_an_admins_edit_of_each_prompt_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED
