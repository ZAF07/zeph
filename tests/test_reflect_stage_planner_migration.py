from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0156 = Path(__file__).parent / "seed_prompts_before_0156"
EDITED_STEP_CHECK = "Judge the step. (Edited by an Admin.)"


def previous_step_check_prompt() -> str:
    """The Step Check's prompt as seeded before migration 0156."""
    return (SEED_PROMPTS_BEFORE_0156 / "step_check_prompt.txt").read_text()


def test_the_new_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["reflect_stage_moves"] == [
        "Get curious",
        "Mirror",
        "Reframe",
    ]
    assert '"check_step_exit"' in seeded_settings["reflect_stage_planner_prompt"]
    assert seeded_settings["reflect_stage_planner_model"]
    assert seeded_settings["reflect_stage_planner_thinking"] is True


def test_the_step_check_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0155")
    try:
        store_prompts(engine, {"step_check_prompt": previous_step_check_prompt()})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, "step_check_prompt")
    assert reloaded == seeded_settings["step_check_prompt"]
    assert '"skipped"' in reloaded
    assert "Reflection" in reloaded


def test_an_admins_edit_of_the_step_check_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0155")
    try:
        store_prompts(engine, {"step_check_prompt": EDITED_STEP_CHECK})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "step_check_prompt") == EDITED_STEP_CHECK
