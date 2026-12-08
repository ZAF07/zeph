from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate
from tests.fakes import director_answer
from tests.test_conversation_director import directions, started_reflect_journey
from tests.test_curiosity_pace_in_replies import send
from tests.test_journeys import World, world
from tests.test_understanding_migrations import downgrade_to

__all__ = ["world"]


def public_tables(engine: Engine) -> set[str]:
    """The tables in the public schema."""
    with engine.connect() as connection:
        return set(
            connection.execute(
                text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public'"
                )
            ).scalars()
        )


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
    send(world.client, world.chat_model, world.clock, "Dave asked again, ugh")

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


def test_the_downgrade_drops_direction_records(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0150")
    try:
        tables = public_tables(engine)
    finally:
        migrate(database_url)

    assert "directions" not in tables
    assert "directions" in public_tables(engine)
