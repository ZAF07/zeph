from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_overdue_journeys_migration import column_names
from tests.test_photo_viewing import stored_setting
from tests.test_planner_split_cleanup_migration import add_user_with_a_message, run
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0179 = Path(__file__).parent / "seed_prompts_before_0179"
KEY = "curiosity_keeping_prompt"
NEW_LINE = '"promised": true'
EDITED = "Our own prompt. (Edited by an Admin.)"
PROMISED_COLUMNS = {"promised", "raise_from", "promise_put_offs"}


def previous_prompt() -> str:
    """The keeping prompt as seeded before migration 0179."""
    return (SEED_PROMPTS_BEFORE_0179 / f"{KEY}.txt").read_text()


def add_curiosity(engine: Engine, user_id: str) -> str:
    """Add a waiting Curiosity in SQL, as at revision 0178."""
    curiosity_id = str(uuid4())
    run(
        engine,
        "INSERT INTO curiosities (id, user_id, question, why, sensitivity, state, "
        "created_at, aim) VALUES (:id, :user_id, 'How did it go?', 'They were "
        "nervous.', 'low', 'waiting', now(), 'look_back')",
        id=curiosity_id,
        user_id=user_id,
    )
    return curiosity_id


def stored_promise(engine: Engine, curiosity_id: str) -> dict[str, Any]:
    """The Promised Topic columns of one Curiosity."""
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT promised, raise_from, promise_put_offs FROM curiosities "
                "WHERE id = :id"
            ),
            {"id": curiosity_id},
        ).one()
        return dict(row._mapping)


def test_the_keeping_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0178")
    try:
        store_prompts(engine, {KEY: previous_prompt()})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, KEY)
    assert reloaded == seeded_settings[KEY]
    assert NEW_LINE in reloaded


def test_an_admins_edit_of_the_keeping_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0178")
    try:
        store_prompts(engine, {KEY: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, KEY) == EDITED


def test_old_curiosities_are_not_promised(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, "0178")
    try:
        ids = add_user_with_a_message(engine)
        curiosity_id = add_curiosity(engine, ids["user"])
    finally:
        migrate(database_url)

    assert stored_promise(engine, curiosity_id) == {
        "promised": False,
        "raise_from": None,
        "promise_put_offs": 0,
    }


def test_the_promised_columns_come_and_go(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, "0178")
    try:
        assert not PROMISED_COLUMNS & column_names(engine, "curiosities")
    finally:
        migrate(database_url)

    assert PROMISED_COLUMNS <= column_names(engine, "curiosities")
