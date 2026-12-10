from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import (
    migrate,
    seed_check_in_kinds,
    seed_platform_settings,
)
from tests.conftest import CHECK_IN_KINDS_SEED_FILE, SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0164"
SEED_PROMPTS_BEFORE = Path(__file__).parent / "seed_prompts_before_0165"
RELOADED_PROMPTS = ("conversation_director_prompt", "check_in_prompt")
EDITED = "Decide. (Edited by an Admin.)"
DUE_JOURNEY_KIND = "Picking up where we left off"


def previous_prompt(key: str) -> str:
    """A prompt as seeded before Check-ins could start the Due Journey."""
    return (SEED_PROMPTS_BEFORE / f"{key}.txt").read_text()


def stored_kinds(engine: Engine) -> list[tuple[str, bool, int]]:
    """Each Check-in Kind's name, Due Journey flag and place, in order."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT name, starts_due_journey, sort_order FROM check_in_kinds "
                "ORDER BY sort_order"
            )
        ).all()
    return [(row.name, row.starts_due_journey, row.sort_order) for row in rows]


def test_an_existing_install_gets_the_due_journey_kind_last(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM check_in_kinds"))
            connection.execute(
                text(
                    "INSERT INTO check_in_kinds (id, name, description, "
                    "sort_order, sends_shared_photo, raises_curiosity) VALUES "
                    "(gen_random_uuid(), 'A hello', 'Hi.', 0, false, false), "
                    "(gen_random_uuid(), 'A nudge', 'Go on.', 3, false, false)"
                )
            )
    finally:
        migrate(database_url)

    assert stored_kinds(engine) == [
        ("A hello", False, 0),
        ("A nudge", False, 3),
        (DUE_JOURNEY_KIND, True, 4),
    ]
    columns = [column["name"] for column in inspect(engine).get_columns("check_ins")]
    assert "journey_id" in columns


def test_an_install_that_already_has_the_name_gets_no_second_kind(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM check_in_kinds"))
            connection.execute(
                text(
                    "INSERT INTO check_in_kinds (id, name, description, "
                    "sort_order, sends_shared_photo, raises_curiosity) VALUES "
                    "(gen_random_uuid(), :name, 'Mine.', 0, false, false)"
                ),
                {"name": DUE_JOURNEY_KIND},
            )
    finally:
        migrate(database_url)

    assert stored_kinds(engine) == [(DUE_JOURNEY_KIND, False, 0)]


def test_a_fresh_install_gets_the_due_journey_kind_from_the_seed_file(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM check_in_kinds"))
    finally:
        migrate(database_url)
    seed_check_in_kinds(engine, CHECK_IN_KINDS_SEED_FILE)

    flagged = [name for name, flag, _ in stored_kinds(engine) if flag]
    assert flagged == [DUE_JOURNEY_KIND]


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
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
