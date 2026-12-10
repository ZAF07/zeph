from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0173"
KEY = "understand_stage_planner_prompt"
PREVIOUS_PROMPT = (
    Path(__file__).parent / "seed_prompts_before_0174" / f"{KEY}.txt"
).read_text()
EDITED = "Plan the Understand reply. (Edited by an Admin.)"


def test_the_understand_stage_planner_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {KEY: PREVIOUS_PROMPT})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, KEY)
    assert reloaded == seeded_settings[KEY]
    assert reloaded != PREVIOUS_PROMPT
    assert '"knowledge_point"' in reloaded


def test_an_admins_edit_of_the_understand_stage_planner_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {KEY: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, KEY) == EDITED
