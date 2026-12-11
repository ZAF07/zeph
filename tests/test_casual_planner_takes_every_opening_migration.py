from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_planner_split_cleanup_migration import run
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0178"
NEW_TEXT = {
    "casual_planner_prompt": "### 8. Take every Opening",
    "check_in_prompt": "was Zeph's own choice",
}
EDITED = "Plan it. (Edited by an Admin.)"
RETIRED_SETTINGS = (
    "curiosity_replies_between",
    "curiosity_replies_between_gentle",
    "curiosity_replies_between_direct",
    "curiosity_back_off_days",
)
SHARED_OPENING_EXAMPLES = (
    '"For sure man"',
    '"One hundred percent"',
    '"Haha right?! Love that guy"',
    '"He does yeah"',
    "a complete answer to what Zeph asked",
)
NEVER_AN_OPENING = (
    "It is never an Opening when they are mid-story (telling something that "
    "isn't finished, or waiting for Zeph to answer it), Overwhelmed, busy, or "
    'leaving ("gotta go", "night", "talk later").'
)
OLD_LEARNING_AIM_RULE = (
    "Ask toward the aim only at an opening",
    "never chase it. If no opening comes, it waits.",
)


def previous_prompt(key: str) -> str:
    """The seed text the migration replaces."""
    return (
        Path(__file__).parent / "seed_prompts_before_0179" / f"{key}.txt"
    ).read_text()


def stored_keys(engine: Engine) -> set[str]:
    """The keys of every stored Platform Setting."""
    with engine.connect() as connection:
        return set(
            connection.execute(text("SELECT key FROM platform_settings")).scalars()
        )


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


def test_the_fixed_gap_settings_are_deleted_and_backing_off_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        for key in (*RETIRED_SETTINGS, "curiosity_brush_offs_to_back_off"):
            run(
                engine,
                "INSERT INTO platform_settings (key, value, updated_at) VALUES "
                "(:key, '4', now()) ON CONFLICT (key) DO UPDATE SET value = '4'",
                key=key,
            )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    keys = stored_keys(engine)
    assert not keys & set(RETIRED_SETTINGS)
    assert stored_setting(engine, "curiosity_brush_offs_to_back_off") == 4
    assert stored_setting(engine, "life_map_chats_to_wait") == 3


def test_the_seed_no_longer_holds_the_fixed_gap_settings(
    seeded_settings: dict[str, Any],
) -> None:
    assert not set(seeded_settings) & set(RETIRED_SETTINGS)
    assert seeded_settings["curiosity_brush_offs_to_back_off"] == 2


def test_the_casual_planner_prompt_shares_the_directors_opening_definition(
    seeded_settings: dict[str, Any],
) -> None:
    casual = seeded_settings["casual_planner_prompt"]
    director = seeded_settings["conversation_director_prompt"]

    for example in SHARED_OPENING_EXAMPLES:
        assert example in casual
        assert example in director
    assert NEVER_AN_OPENING in casual


def test_the_learning_aim_rule_is_rewritten(seeded_settings: dict[str, Any]) -> None:
    casual = seeded_settings["casual_planner_prompt"]

    for old_line in OLD_LEARNING_AIM_RULE:
        assert old_line not in casual
    assert "At an Opening, the reply asks toward the aim" in casual
    assert "two Openings in a row get two questions" in casual
    assert "The only reasons to hold back at an Opening are:" in casual
    assert (
        "Never chase: don't ask again toward an aim they brushed off, and never "
        "cut in mid-story."
    ) in casual
    assert '"opening": "taken",' in casual
    assert 'a Life Map Curiosity marked "Has waited N chats"' in casual
