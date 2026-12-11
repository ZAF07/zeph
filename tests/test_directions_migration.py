from typing import Any

from sqlalchemy import text

from tests.fakes import director_answer
from tests.test_conversation_director import directions, say, started_reflect_journey
from tests.test_curiosity_pace_in_replies import send
from tests.test_journeys import World, world

__all__ = ["world"]


def test_the_directors_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["conversation_director_model"] == (
        "deepseek/deepseek-v4.1-flash-1017"
    )
    assert seeded_settings["conversation_director_thinking"] is False
    assert '"direction"' in seeded_settings["conversation_director_prompt"]


def test_a_deleted_journey_leaves_its_direction_records_with_no_journey(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)
    world.chat_model.script_director(director_answer("reflect", 1, "On it."))
    say(world, "Dave asked again, ugh")

    with world.engine.begin() as connection:
        connection.execute(
            text("DELETE FROM journeys WHERE id = :id"), {"id": journey_id}
        )

    [record] = directions(world)
    assert record["direction"] == "reflect"
    assert record["journey_id"] is None


def test_a_deleted_message_takes_its_direction_record_with_it(world: World) -> None:
    send(world.client, world.chat_model, world.clock, "hey there")

    with world.engine.begin() as connection:
        connection.execute(
            text("DELETE FROM conversation_messages WHERE direction = 'incoming'")
        )

    assert directions(world) == []
