from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_directions_migration import public_tables
from tests.test_formulation_sharing import (
    publish_pleasing,
    seed_formulation,
    stored_formulation,
)
from tests.test_journeys import World, rows, world
from tests.test_photo_viewing import stored_setting
from tests.test_recognition import recognised_at_validate
from tests.test_understand_stage_planner import at_validate
from tests.test_understanding_migrations import downgrade_to

__all__ = ["world"]

SEED_PROMPTS_BEFORE_0155 = Path(__file__).parent / "seed_prompts_before_0155"
RELOADED = ("step_check_prompt", "understand_stage_planner_prompt")


def previous_prompt(key: str) -> str:
    """A prompt as seeded before migration 0155."""
    return (SEED_PROMPTS_BEFORE_0155 / f"{key}.txt").read_text()


def test_the_new_prompts_ask_for_the_recognition_points(
    seeded_settings: dict[str, Any],
) -> None:
    assert '"points"' in seeded_settings["step_check_prompt"]
    assert "Recognition points" in seeded_settings["understand_stage_planner_prompt"]


@pytest.mark.parametrize("key", RELOADED)
def test_the_prompts_are_reloaded_where_unedited(
    engine: Engine,
    database_url: str,
    seeded_settings: dict[str, Any],
    key: str,
) -> None:
    downgrade_to(database_url, "0154")
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == seeded_settings[key]


@pytest.mark.parametrize("key", RELOADED)
def test_an_admins_edit_of_the_prompts_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    edited = f"{previous_prompt(key)}\n(Edited by an Admin.)"
    downgrade_to(database_url, "0154")
    try:
        store_prompts(engine, {key: edited})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == edited


def test_a_bare_recognition_from_before_is_cleared(
    world: World, database_url: str
) -> None:
    pleasing = publish_pleasing(world.engine, world.embedder)
    downgrade_to(database_url, "0154")
    try:
        formulation_id = seed_formulation(
            world.engine,
            world.clock,
            pleasing,
            status="supported_and_relevant",
            supporting=3,
            shared_at=world.clock.now() - timedelta(days=5),
            recognised_at=world.clock.now() - timedelta(days=4),
        )
    finally:
        migrate(database_url)

    formulation = stored_formulation(world.engine, formulation_id)
    assert (formulation["status"], formulation["recognised_at"]) == (
        "exploring",
        None,
    )


def test_points_outlive_the_conversation_message_retention_deletes(
    world: World,
) -> None:
    at_validate(world)
    recognised_at_validate(world)

    with world.engine.begin() as connection:
        connection.execute(text("DELETE FROM conversation_messages"))
        connection.execute(text("DELETE FROM conversations"))

    points = rows(world, "SELECT * FROM recognition_points")
    assert len(points) == 3
    assert {point["conversation_id"] for point in points} == {None}
    assert all(point["context"]["exchange"] for point in points)


def test_the_downgrade_drops_the_points_and_the_column(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0154")
    try:
        tables = public_tables(engine)
        with engine.connect() as connection:
            columns = set(
                connection.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_name = 'formulations'"
                    )
                ).scalars()
            )
    finally:
        migrate(database_url)

    assert "recognition_points" not in tables
    assert "recognition_summed_up_at" not in columns
    assert "recognition_points" in public_tables(engine)
