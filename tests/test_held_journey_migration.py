from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_overdue_journeys_migration import column_names
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0168 = Path(__file__).parent / "seed_prompts_before_0168"
NEW_LINES = {
    "conversation_director_prompt": 'A "Held Journey" note',
    "casual_planner_prompt": "When a Journey is held open",
}
EDITED = "Our own prompt. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """A prompt as seeded before migration 0168."""
    return (SEED_PROMPTS_BEFORE_0168 / f"{key}.txt").read_text()


@pytest.mark.parametrize("key", sorted(NEW_LINES))
def test_the_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, "0167")
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert NEW_LINES[key] in reloaded


@pytest.mark.parametrize("key", sorted(NEW_LINES))
def test_an_admins_edit_of_the_prompt_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, "0167")
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED


def test_the_held_journey_column_comes_and_goes(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0167")
    try:
        assert "held_journey_id" not in column_names(engine, "directions")
    finally:
        migrate(database_url)

    assert "held_journey_id" in column_names(engine, "directions")
