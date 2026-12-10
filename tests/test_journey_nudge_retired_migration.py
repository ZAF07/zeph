from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, inspect

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0164"
SEED_PROMPTS_BEFORE = Path(__file__).parent / "seed_prompts_before_0165"
RELOADED_PROMPTS = ("casual_planner_prompt", "conversation_director_prompt")
EDITED = "Plan the reply. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """A prompt as seeded before the Journey nudge was retired."""
    return (SEED_PROMPTS_BEFORE / f"{key}.txt").read_text()


def tables(engine: Engine) -> set[str]:
    """The database's table names."""
    return set(inspect(engine).get_table_names())


def test_the_nudges_table_is_dropped_and_comes_back_on_downgrade(
    engine: Engine, database_url: str
) -> None:
    assert "journey_nudges" not in tables(engine)

    downgrade_to(database_url, BEFORE)
    try:
        assert "journey_nudges" in tables(engine)
    finally:
        migrate(database_url)

    assert "journey_nudges" not in tables(engine)


def test_no_nudge_setting_is_left(seeded_settings: dict[str, Any]) -> None:
    assert not [key for key in seeded_settings if "nudge" in key]


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_each_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    assert "nudge" in previous_prompt(key).lower()
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert "nudge" not in reloaded.lower()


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
