from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0177"
NEW_TEXT = {
    "understanding_prompt": '"distress": "none" | "hurting" | "overwhelmed"',
    "conversation_director_prompt": "Pain alone is not a reason to stay Casual",
    "understand_stage_planner_prompt": '"overwhelmed": the Understanding says',
    "reflect_stage_planner_prompt": '"overwhelmed": the Understanding says',
    "act_stage_planner_prompt": '"overwhelmed": the Understanding says',
    "casual_planner_prompt": "When they are Hurting",
}
EDITED = "Read them. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """The seed text the migration replaces."""
    return (
        Path(__file__).parent / "seed_prompts_before_0178" / f"{key}.txt"
    ).read_text()


@pytest.mark.parametrize("key", sorted(NEW_TEXT))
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
    assert NEW_TEXT[key] in reloaded


@pytest.mark.parametrize("key", sorted(NEW_TEXT))
def test_an_admins_edit_is_kept(engine: Engine, database_url: str, key: str) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED


def test_the_planner_prompts_no_longer_hold_back_for_struggling(
    seeded_settings: dict[str, Any],
) -> None:
    for key in NEW_TEXT:
        assert "struggling" not in seeded_settings[key]
