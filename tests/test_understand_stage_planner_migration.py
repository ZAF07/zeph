from typing import Any

from sqlalchemy import text

from tests.fakes import stage_plan_answer
from tests.test_journeys import World, rows, world
from tests.test_understand_stage_planner import say, understand_journey

__all__ = ["world"]


def test_the_new_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["understand_stage_moves"] == [
        "Get curious",
        "Mirror",
        "Reframe",
        "Offer a perspective",
    ]
    assert '"check_step_exit"' in seeded_settings["understand_stage_planner_prompt"]
    assert '"result"' in seeded_settings["step_check_prompt"]
    assert seeded_settings["understand_stage_planner_model"]
    assert seeded_settings["step_check_model"]


def test_a_deleted_journey_takes_its_stage_plans_with_it(world: World) -> None:
    _, journey_id = understand_journey(world)
    say(world, "I said yes again", stage_plan_answer())
    assert len(rows(world, "SELECT * FROM stage_plans")) == 1

    with world.engine.begin() as connection:
        connection.execute(
            text("DELETE FROM journeys WHERE id = :id"), {"id": journey_id}
        )

    assert rows(world, "SELECT * FROM stage_plans") == []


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
