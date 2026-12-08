from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.fakes import stage_plan_answer
from tests.test_curiosity_goals import store_prompts
from tests.test_directions_migration import public_tables
from tests.test_journeys import World, rows, world
from tests.test_photo_viewing import stored_setting
from tests.test_understand_stage_planner import say, understand_journey
from tests.test_understanding_migrations import downgrade_to

__all__ = ["world"]

SEED_PROMPTS_BEFORE_0154 = Path(__file__).parent / "seed_prompts_before_0154"
EDITED_SHARE = "Share is reached when Zeph has said it. (Edited by an Admin.)"


def previous_share_criteria() -> str:
    """Share's Exit criteria as seeded before migration 0154."""
    return (SEED_PROMPTS_BEFORE_0154 / "exit_criteria_share.txt").read_text()


def test_the_new_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["understand_stage_moves"] == [
        "Get curious",
        "Mirror",
        "Reframe",
    ]
    assert '"check_step_exit"' in seeded_settings["understand_stage_planner_prompt"]
    assert '"result"' in seeded_settings["step_check_prompt"]
    assert seeded_settings["understand_stage_planner_model"]
    assert seeded_settings["step_check_model"]


def test_shares_criteria_are_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0153")
    try:
        store_prompts(engine, {"exit_criteria_share": previous_share_criteria()})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, "exit_criteria_share")
    assert reloaded == seeded_settings["exit_criteria_share"]
    assert "they don't need to have answered yet" in reloaded


def test_an_admins_edit_of_shares_criteria_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0153")
    try:
        store_prompts(engine, {"exit_criteria_share": EDITED_SHARE})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "exit_criteria_share") == EDITED_SHARE


def test_a_deleted_journey_takes_its_stage_plans_with_it(world: World) -> None:
    _, journey_id = understand_journey(world)
    say(world, "I said yes again", stage_plan_answer())
    assert len(rows(world, "SELECT * FROM stage_plans")) == 1

    with world.engine.begin() as connection:
        connection.execute(
            text("DELETE FROM journeys WHERE id = :id"), {"id": journey_id}
        )

    assert rows(world, "SELECT * FROM stage_plans") == []


def test_the_downgrade_drops_stage_plans_and_the_revision_columns(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0153")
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

    assert "stage_plans" not in tables
    assert not {"revised_at", "set_aside_revised_at"} & columns
    assert "stage_plans" in public_tables(engine)


def test_a_stage_plan_outlives_the_messages_message_retention_deletes(
    world: World,
) -> None:
    understand_journey(world)
    say(world, "I said yes again", stage_plan_answer())

    with world.engine.begin() as connection:
        connection.execute(text("DELETE FROM conversation_messages"))
        connection.execute(text("DELETE FROM conversations"))

    [plan] = rows(world, "SELECT * FROM stage_plans")
    assert (plan["message_id"], plan["conversation_id"]) == (None, None)
