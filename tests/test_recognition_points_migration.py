from typing import Any

from sqlalchemy import text

from tests.test_journeys import World, rows, world
from tests.test_recognition import recognised_at_validate
from tests.test_understand_stage_planner import at_validate

__all__ = ["world"]


def test_the_new_prompts_ask_for_the_recognition_points(
    seeded_settings: dict[str, Any],
) -> None:
    assert '"points"' in seeded_settings["step_check_prompt"]
    assert "Recognition points" in seeded_settings["understand_stage_planner_prompt"]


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
