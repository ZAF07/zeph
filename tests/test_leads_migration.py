"""Migration 0181: a Lead's moment on Curiosities, and three prompts reloaded."""

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_overdue_journeys_migration import column_names
from tests.test_photo_viewing import stored_setting
from tests.test_planner_split_cleanup_migration import add_user_with_a_message
from tests.test_promised_topics_migration import add_curiosity
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0180"
SEED_PROMPTS_BEFORE = Path(__file__).parent / "seed_prompts_before_0181"
NEW_TEXT = {
    "casual_planner_prompt": "### 9. Go after a Lead",
    "conversation_director_prompt": "A strong new moment is new and big",
    "curiosity_keeping_prompt": 'An aim marked "a Lead"',
}
LEAD_EXAMPLES = (
    "My daughter and my twin never gave back the support I gave them.",
    "My boss took credit again and I just smiled. I hate that I do that.",
    "Traffic was bad, so annoyed.",
    'Not a Lead yet: "Most people don\'t care."',
    "Borderline, a Lead:",
    "Borderline, not a Lead:",
)
EDITED = "Our own prompt. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """The seed text the migration replaces."""
    return (SEED_PROMPTS_BEFORE / f"{key}.txt").read_text()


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


def test_the_casual_planner_prompt_carries_yes_no_and_borderline_lead_examples(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = seeded_settings["casual_planner_prompt"]

    for example in LEAD_EXAMPLES:
        assert example in prompt
    assert '"lead": null' in prompt
    assert '"covered_by_pattern": null' in prompt


def test_old_curiosities_have_no_moment(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        ids = add_user_with_a_message(engine)
        curiosity_id = add_curiosity(engine, ids["user"])
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT moment, purpose FROM curiosities WHERE id = :id"),
            {"id": curiosity_id},
        ).one()
    assert (row.moment, row.purpose) == (None, None)


def test_the_moment_column_comes_and_goes(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        assert "moment" not in column_names(engine, "curiosities")
    finally:
        migrate(database_url)

    assert "moment" in column_names(engine, "curiosities")
