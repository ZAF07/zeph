from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0174"
NEW_TEXT = {
    "conversation_director_prompt": '"For sure man"',
    "understand_stage_planner_prompt": '"not_now_reason"',
    "reflect_stage_planner_prompt": '"not_now_reason"',
    "act_stage_planner_prompt": '"not_now_reason"',
}
EDITED = "Plan it. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """The seed text the migration replaces."""
    return (
        Path(__file__).parent / "seed_prompts_before_0175" / f"{key}.txt"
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


def test_the_stage_planner_prompts_no_longer_say_carry_on_from_earlier_plans(
    seeded_settings: dict[str, Any],
) -> None:
    for key in NEW_TEXT:
        assert "Carry on from your earlier plans" not in seeded_settings[key]
    assert (
        "When unsure, pick Casual."
        not in (seeded_settings["conversation_director_prompt"])
    )
