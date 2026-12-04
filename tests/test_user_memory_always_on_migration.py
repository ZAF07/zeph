import logging
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import (
    migrate,
    seed_copy,
    seed_platform_settings,
)
from tests.conftest import COPY_SEED_FILE, SEED_FILE
from tests.test_curiosities_ask_by_migration import add_user
from tests.test_photo_viewing import stored_setting
from tests.test_remove_old_pattern_pipeline_migration import (
    add_eval_case,
    rows,
    store_settings,
)
from tests.test_understanding_migrations import downgrade_to

OLD_SEED_PROMPTS = Path(__file__).parent / "seed_prompts_before_0133"
ADMIN_DELETE_DATA_INSTRUCTIONS = "Our own delete-only instructions."
ADMIN_MEMORY_OFF_LINE = "Our own memory-off line, worth keeping."
OLD_ONBOARDING_HEADING = "Can I remember things?"
ADMIN_HOME_TITLE = "Our own home title."
OLD_MOVES_SNAPSHOT = (
    '[{"name": "Look it up", "needed_feature": "web_search"}, '
    '{"name": "Remind them", "needed_feature": "user_memory"}]'
)


def old_seed_prompt(key: str) -> str:
    """Read a prompt as it was seeded before migration 0133.

    Args:
        key: The prompt's Platform Setting key.

    Returns:
        The earlier seed text.
    """
    return (OLD_SEED_PROMPTS / f"{key}.txt").read_text()


def set_copy_text(engine: Engine, key: str, new_text: str) -> None:
    """Store a Copy slot's text, as an older seed or an Admin left it.

    Args:
        engine: The test database.
        key: The Copy slot's key.
        new_text: The text to store.
    """
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE copy_slots SET text = :text WHERE key = :key"),
            {"key": key, "text": new_text},
        )


def copy_text(engine: Engine, key: str) -> str:
    """Read a stored Copy slot's text.

    Args:
        engine: The test database.
        key: The Copy slot's key.

    Returns:
        The stored text.
    """
    [row] = rows(engine, f"SELECT text FROM copy_slots WHERE key = '{key}'")
    stored: str = row.text
    return stored


def set_up_at_0132(engine: Engine, database_url: str) -> UUID:
    """Move back to revision 0132, leave a User with User Memory off, then migrate.

    Args:
        engine: The test database.
        database_url: The test database's address.

    Returns:
        The ID of the User who had User Memory off.
    """
    downgrade_to(database_url, "0132")
    try:
        user_id = add_user(engine)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE users SET user_memory_enabled = false, "
                    "settings_changed_in_chat = jsonb_build_object("
                    "'user_memory', '2026-11-30T10:00:00+00:00', "
                    "'directness', '2026-11-30T10:00:00+00:00'), "
                    "settings_changed_by_admin = jsonb_build_object("
                    "'user_memory', '2026-11-30T10:00:00+00:00') WHERE id = :id"
                ),
                {"id": user_id},
            )
            connection.execute(
                text(
                    "INSERT INTO feature_switches (feature, is_on) VALUES "
                    "('user_memory', false), ('web_search', false)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO user_feature_switches (user_id, feature, is_on, "
                    "changed_at) VALUES (:id, 'user_memory', false, now()), "
                    "(:id, 'stickers', false, now())"
                ),
                {"id": user_id},
            )
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO moves (id, name, when_it_fits, how_to_do_it, "
                    "sort_order, needed_feature) VALUES (gen_random_uuid(), "
                    "'Remind them', 'x', 'y', 900, 'user_memory')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO eval_runs (id, started_from, state, evals, "
                    "queued_at, moves_snapshot) VALUES (gen_random_uuid(), "
                    "'dashboard', 'finished', '[]', now(), CAST(:moves AS jsonb))"
                ),
                {"moves": OLD_MOVES_SNAPSHOT},
            )
        store_settings(
            engine,
            {
                "reply_settings_instructions": old_seed_prompt(
                    "reply_settings_instructions"
                ),
                "reply_delete_data_instructions": ADMIN_DELETE_DATA_INSTRUCTIONS,
                "memory_off_chat_line": ADMIN_MEMORY_OFF_LINE,
            },
        )
        set_copy_text(engine, "onboarding.memory.heading", OLD_ONBOARDING_HEADING)
        set_copy_text(engine, "home.memory.on_title", ADMIN_HOME_TITLE)
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM eval_cases WHERE key IN ('memory-off', 'week-off')")
            )
        add_eval_case(engine, "memory-off", "settings", edited=False)
        add_eval_case(engine, "week-off", "settings", edited=True)
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)
    seed_copy(engine, COPY_SEED_FILE)
    return user_id


def test_a_user_who_had_user_memory_off_has_no_switch_or_marks_left(
    engine: Engine, database_url: str
) -> None:
    user_id = set_up_at_0132(engine, database_url)

    columns = {column["name"] for column in inspect(engine).get_columns("users")}
    [user] = rows(
        engine,
        "SELECT settings_changed_in_chat, settings_changed_by_admin FROM users "
        f"WHERE id = '{user_id}'",
    )
    assert "user_memory_enabled" not in columns
    assert user.settings_changed_in_chat == {"directness": "2026-11-30T10:00:00+00:00"}
    assert user.settings_changed_by_admin == {}


def test_the_user_memory_feature_switches_go_and_the_others_stay(
    engine: Engine, database_url: str
) -> None:
    set_up_at_0132(engine, database_url)

    assert [row.feature for row in rows(engine, "SELECT * FROM feature_switches")] == [
        "web_search"
    ]
    assert [
        row.feature for row in rows(engine, "SELECT * FROM user_feature_switches")
    ] == ["stickers"]


def test_the_settings_prompts_reload_unless_edited_and_the_off_line_is_logged(
    engine: Engine,
    database_url: str,
    seeded_settings: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        set_up_at_0132(engine, database_url)

    keys = {row.key for row in rows(engine, "SELECT key FROM platform_settings")}
    assert "memory_off_chat_line" not in keys
    assert ADMIN_MEMORY_OFF_LINE in caplog.text
    assert (
        stored_setting(engine, "reply_settings_instructions")
        == (seeded_settings["reply_settings_instructions"])
    )
    assert "can't be turned off" in seeded_settings["reply_settings_instructions"]
    assert stored_setting(engine, "reply_delete_data_instructions") == (
        ADMIN_DELETE_DATA_INSTRUCTIONS
    )
    assert "reply_delete_data_instructions" in caplog.text


def test_changed_copy_reloads_unless_edited_and_removed_slots_go(
    engine: Engine, database_url: str
) -> None:
    set_up_at_0132(engine, database_url)

    keys = {row.key for row in rows(engine, "SELECT key FROM copy_slots")}
    assert (
        copy_text(engine, "onboarding.memory.heading") == "I remember what you share."
    )
    assert copy_text(engine, "home.memory.on_title") == ADMIN_HOME_TITLE
    assert not {key for key in keys if "memory_off" in key or "memories.switch" in key}
    assert "account.memory.title" not in keys
    assert "onboarding.memory.switch_label" not in keys


def test_the_memory_off_eval_case_reloads_and_an_edited_case_stays(
    engine: Engine, database_url: str
) -> None:
    set_up_at_0132(engine, database_url)

    keys = [
        row.key
        for row in rows(engine, "SELECT key FROM eval_cases WHERE eval = 'settings'")
    ]
    assert "memory-off" not in keys
    assert "week-off" in keys


def test_a_move_that_needed_user_memory_now_needs_nothing(
    engine: Engine, database_url: str
) -> None:
    set_up_at_0132(engine, database_url)

    [move] = rows(engine, "SELECT needed_feature FROM moves WHERE name = 'Remind them'")
    [run] = rows(
        engine,
        "SELECT moves_snapshot FROM eval_runs WHERE moves_snapshot @> "
        '\'[{"name": "Remind them"}]\'',
    )
    assert move.needed_feature is None
    assert run.moves_snapshot == [
        {"name": "Look it up", "needed_feature": "web_search"},
        {"name": "Remind them", "needed_feature": None},
    ]
