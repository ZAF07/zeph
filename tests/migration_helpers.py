from typing import Any
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import MIGRATIONS_DIR


def downgrade_to(database_url: str, revision: str) -> None:
    """Move the test database back to an earlier migration.

    Args:
        database_url: SQLAlchemy URL of the test database.
        revision: The migration to move back to.
    """
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, revision)


def column_names(engine: Engine, table: str) -> set[str]:
    """Read the names of a table's columns.

    Args:
        engine: The test database.
        table: The table's name.

    Returns:
        The column names.
    """
    return {column["name"] for column in inspect(engine).get_columns(table)}


def run(engine: Engine, sql: str, **values: Any) -> None:
    """Run one SQL statement.

    Args:
        engine: The test database.
        sql: The statement, with `:name` placeholders.
        **values: The placeholder values.
    """
    with engine.begin() as connection:
        connection.execute(text(sql), values)


def rows(engine: Engine, sql: str) -> list[Any]:
    """Read every row of a query.

    Args:
        engine: The test database.
        sql: The query.

    Returns:
        The rows.
    """
    with engine.connect() as connection:
        return list(connection.execute(text(sql)))


def add_user_with_a_message(engine: Engine) -> dict[str, str]:
    """Add a User, a Conversation and one message in plain SQL.

    Plain SQL works on an older schema, after a downgrade.

    Args:
        engine: The test database.

    Returns:
        The new ids, under "user", "conversation" and "message".
    """
    ids = {"user": str(uuid4()), "conversation": str(uuid4()), "message": str(uuid4())}
    run(
        engine,
        "INSERT INTO users (id, auth_id, email, created_at) "
        "VALUES (:id, :auth_id, :email, now())",
        id=ids["user"],
        auth_id=ids["user"],
        email=f"{ids['user']}@example.com",
    )
    run(
        engine,
        "INSERT INTO conversations (id, user_id, started_at, last_message_at) "
        "VALUES (:id, :user_id, now(), now())",
        id=ids["conversation"],
        user_id=ids["user"],
    )
    run(
        engine,
        "INSERT INTO conversation_messages (id, conversation_id, direction, kind, "
        "content, sent_at) VALUES (:id, :conversation, 'incoming', 'text', 'hi', "
        "now())",
        id=ids["message"],
        conversation=ids["conversation"],
    )
    return ids


def copy_text(engine: Engine, key: str) -> str:
    """Read a stored Copy slot's text.

    Args:
        engine: The test database.
        key: The Copy slot's key.

    Returns:
        The stored text.
    """
    [row] = rows(engine, f"SELECT text FROM copy_slots WHERE key = '{key}'")
    stored: str = row.text
    return stored
