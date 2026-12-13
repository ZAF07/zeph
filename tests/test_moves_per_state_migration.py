from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate
from tests.migration_helpers import downgrade_to, run
from tests.test_moves import how_to_do_it, when_it_fits
from tests.test_moves_migration import move_names

NEW_MOVES = ["Observe", "Synthesise", "Explain", "Challenge", "Conclude"]
ADMINS_EXPLAIN = "Say why, the way I would."


def stored_moves(engine: Engine) -> dict[str, dict[str, Any]]:
    """Every stored Move's wording and settings, by name."""
    with engine.connect() as connection:
        return {
            row.name: dict(row._mapping)
            for row in connection.execute(
                text(
                    "SELECT name, when_it_fits, how_to_do_it, asks_a_question, "
                    "explains, journeys_only FROM moves"
                )
            )
        }


def test_the_journey_moves_are_added_journeys_only_and_an_admins_own_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0194")
    try:
        run(engine, "DELETE FROM moves WHERE name = ANY(:names)", names=NEW_MOVES)
        run(
            engine,
            "INSERT INTO moves (id, name, when_it_fits, how_to_do_it, sort_order) "
            "SELECT gen_random_uuid(), 'explain', :wording, :wording, "
            "max(sort_order) + 1 FROM moves",
            wording=ADMINS_EXPLAIN,
        )
    finally:
        migrate(database_url)

    moves = stored_moves(engine)
    added = ["Observe", "Synthesise", "Challenge", "Conclude"]
    assert move_names(engine)[-4:] == added
    for name in added:
        assert moves[name]["when_it_fits"] == when_it_fits(name)
        assert moves[name]["how_to_do_it"] == how_to_do_it(name)
        assert moves[name]["journeys_only"] is True
        assert moves[name]["asks_a_question"] is False
    assert moves["Challenge"]["explains"] is True
    assert moves["Observe"]["explains"] is False
    assert moves["explain"]["how_to_do_it"] == ADMINS_EXPLAIN
    assert moves["explain"]["journeys_only"] is False
    assert moves["Get curious"]["journeys_only"] is False
