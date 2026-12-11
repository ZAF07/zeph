from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import migrate
from tests.migration_helpers import downgrade_to


def table_names(engine: Engine) -> set[str]:
    """Read the names of the tables in the public schema.

    Args:
        engine: The test database.

    Returns:
        The table names.
    """
    return set(inspect(engine).get_table_names())


def test_every_migration_goes_down_to_the_start_and_back_up(
    engine: Engine, database_url: str
) -> None:
    tables_at_head = table_names(engine)
    with engine.connect() as connection:
        head = connection.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar()

    downgrade_to(database_url, "base")
    try:
        assert table_names(engine) <= {"alembic_version"}
    finally:
        migrate(database_url)

    assert table_names(engine) == tables_at_head
    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
            == head
        )
