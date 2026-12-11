"""Migration 0182: a Lead's Occasions, Patterns from a Lead, one prompt reloaded."""

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.knowledge_pipeline.helpers import add_pattern
from tests.test_curiosity_goals import store_prompts
from tests.test_overdue_journeys_migration import column_names
from tests.test_photo_viewing import stored_setting
from tests.test_planner_split_cleanup_migration import add_user_with_a_message
from tests.test_promised_topics_migration import add_curiosity
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0181"
KEY = "pattern_prompt"
PREVIOUS_PROMPT = (
    Path(__file__).parent / "seed_prompts_before_0182" / f"{KEY}.txt"
).read_text()
NEW_TEXT = "Say which Observations are Occasions of each open Lead."
EDITED = "Our own prompt. (Edited by an Admin.)"


def test_the_pattern_prompt_is_reloaded_where_unedited(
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
    assert NEW_TEXT in reloaded
    assert '"leads": [' in reloaded


def test_an_admins_edit_is_kept(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {KEY: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, KEY) == EDITED


def test_old_curiosities_have_no_occasions_and_old_patterns_are_not_from_a_lead(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        ids = add_user_with_a_message(engine)
        curiosity_id = add_curiosity(engine, ids["user"])
        pattern_id = add_pattern(engine, ids["user"], "Goes along", "emerging", True)
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        occasion_ids = connection.execute(
            text("SELECT occasion_ids FROM curiosities WHERE id = :id"),
            {"id": curiosity_id},
        ).scalar_one()
        from_lead = connection.execute(
            text("SELECT from_lead FROM patterns WHERE id = :id"), {"id": pattern_id}
        ).scalar_one()
    assert occasion_ids == []
    assert from_lead is False


def test_the_two_columns_come_and_go(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        assert "occasion_ids" not in column_names(engine, "curiosities")
        assert "from_lead" not in column_names(engine, "patterns")
    finally:
        migrate(database_url)

    assert "occasion_ids" in column_names(engine, "curiosities")
    assert "from_lead" in column_names(engine, "patterns")
