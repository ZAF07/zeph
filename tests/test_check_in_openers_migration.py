from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_overdue_journeys_migration import column_names
from tests.test_photo_viewing import stored_setting
from tests.test_planner_split_cleanup_migration import add_user_with_a_message, run
from tests.test_promised_topics_migration import add_curiosity
from tests.test_understanding_migrations import downgrade_to

CURIOSITY_COLUMNS = {"named_time", "lead_chat_day"}
SEED_PROMPTS_BEFORE_0183 = Path(__file__).parent / "seed_prompts_before_0183"
KEY = "curiosity_keeping_prompt"
NEW_LINE = "doesn't come back to it at that time as if it never came up"
EDITED = "Our own prompt. (Edited by an Admin.)"


def test_the_keeping_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    previous = (SEED_PROMPTS_BEFORE_0183 / f"{KEY}.txt").read_text()
    downgrade_to(database_url, "0182")
    try:
        store_prompts(engine, {KEY: previous})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, KEY)
    assert reloaded == seeded_settings[KEY]
    assert NEW_LINE in reloaded


def test_an_admins_edit_of_the_keeping_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0182")
    try:
        store_prompts(engine, {KEY: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, KEY) == EDITED


def test_the_named_time_prompt_is_seeded(seeded_settings: dict[str, Any]) -> None:
    assert seeded_settings["promised_topic_follow_up_prompt"].startswith(
        "Now you are coming back to a topic at the time they asked for."
    )


def stored_columns(engine: Engine, curiosity_id: str) -> dict[str, Any]:
    """The new columns of one Curiosity."""
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT named_time, lead_chat_day FROM curiosities WHERE id = :id"),
            {"id": curiosity_id},
        ).one()
        return dict(row._mapping)


def test_old_curiosities_have_no_named_time_and_no_lead_chat_day(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0182")
    try:
        ids = add_user_with_a_message(engine)
        curiosity_id = add_curiosity(engine, ids["user"])
    finally:
        migrate(database_url)

    assert stored_columns(engine, curiosity_id) == {
        "named_time": False,
        "lead_chat_day": None,
    }


def test_old_journey_follow_ups_have_no_curiosity(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0182")
    try:
        ids = add_user_with_a_message(engine)
        run(
            engine,
            "INSERT INTO journey_follow_ups (id, user_id, covered, decided_at) "
            "VALUES (gen_random_uuid(), :user_id, 'Reflect, step Meaning', now())",
            user_id=ids["user"],
        )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT curiosity_id FROM journey_follow_ups")
        ).scalars().all() == [None]


def test_the_columns_come_and_go(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, "0182")
    try:
        assert not CURIOSITY_COLUMNS & column_names(engine, "curiosities")
        assert "curiosity_id" not in column_names(engine, "journey_follow_ups")
        assert "opener" not in column_names(engine, "check_ins")
    finally:
        migrate(database_url)

    assert CURIOSITY_COLUMNS <= column_names(engine, "curiosities")
    assert "curiosity_id" in column_names(engine, "journey_follow_ups")
    assert "opener" in column_names(engine, "check_ins")


def test_deleting_a_curiosity_keeps_its_follow_up(
    engine: Engine, database_url: str
) -> None:
    ids = add_user_with_a_message(engine)
    curiosity_id = add_curiosity(engine, ids["user"])
    run(
        engine,
        "INSERT INTO journey_follow_ups (id, user_id, covered, decided_at, "
        "curiosity_id) VALUES (gen_random_uuid(), :user_id, 'A Promised Topic', "
        "now(), :curiosity_id)",
        user_id=ids["user"],
        curiosity_id=curiosity_id,
    )

    run(engine, "DELETE FROM curiosities WHERE id = :id", id=curiosity_id)

    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT curiosity_id FROM journey_follow_ups")
        ).scalars().all() == [None]
