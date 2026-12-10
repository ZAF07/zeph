from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0159 = Path(__file__).parent / "seed_prompts_before_0159"
RELOADED_PROMPTS = ("casual_planner_prompt", "conversation_director_prompt")
EDITED = "Plan the reply. (Edited by an Admin.)"
PAUSED_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def previous_prompt(key: str) -> str:
    """A prompt as seeded before migration 0159."""
    return (SEED_PROMPTS_BEFORE_0159 / f"{key}.txt").read_text()


def tables(engine: Engine) -> set[str]:
    """The database's table names."""
    return set(inspect(engine).get_table_names())


def journey_columns(engine: Engine) -> set[str]:
    """The Journeys table's column names."""
    return {column["name"] for column in inspect(engine).get_columns("journeys")}


def add_journey(engine: Engine, status: str) -> str:
    """Add a User and a Journey in SQL, as the database is at revision 0158."""
    user_id, journey_id = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, auth_id, email, created_at) "
                "VALUES (:id, :auth_id, :email, :now)"
            ),
            {
                "id": user_id,
                "auth_id": str(user_id),
                "email": f"{user_id}@example.com",
                "now": PAUSED_AT,
            },
        )
        connection.execute(
            text(
                "INSERT INTO journeys (id, user_id, stage, status, created_at, "
                "updated_at) VALUES (:id, :user_id, 'reflect', :status, :now, :now)"
            ),
            {"id": journey_id, "user_id": user_id, "status": status, "now": PAUSED_AT},
        )
    return str(journey_id)


def paused_at(engine: Engine, journey_id: str) -> datetime | None:
    """A Journey's pause time."""
    with engine.connect() as connection:
        value: datetime | None = connection.execute(
            text("SELECT paused_at FROM journeys WHERE id = :id"), {"id": journey_id}
        ).scalar_one()
    return value


def test_the_nudge_wait_loads_with_its_starting_value(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_rest_after_brush_offs_days"] == 3
    assert '"journey_nudge"' in seeded_settings["casual_planner_prompt"]
    assert "Journey nudge" in seeded_settings["conversation_director_prompt"]


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_each_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, "0158")
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert "nudge" in reloaded


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_an_admins_edit_of_each_prompt_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, "0158")
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED


def test_paused_journeys_take_their_last_change_as_the_pause_time(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0158")
    try:
        paused = add_journey(engine, "paused")
        active = add_journey(engine, "active")
    finally:
        migrate(database_url)

    assert paused_at(engine, paused) == PAUSED_AT
    assert paused_at(engine, active) is None


def test_the_nudges_table_and_paused_at_go_on_downgrade(
    engine: Engine, database_url: str
) -> None:
    assert "journey_nudges" in tables(engine)
    assert "paused_at" in journey_columns(engine)

    downgrade_to(database_url, "0158")
    try:
        assert "journey_nudges" not in tables(engine)
        assert "paused_at" not in journey_columns(engine)
    finally:
        migrate(database_url)

    assert "journey_nudges" in tables(engine)
