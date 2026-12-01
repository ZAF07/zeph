from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import MIGRATIONS_DIR, migrate


def add_user(engine: Engine) -> UUID:
    """Add a User in UTC, written in SQL since the database is at an older revision.

    Args:
        engine: The test database.

    Returns:
        The User's ID.
    """
    user_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, auth_id, created_at, time_zone) "
                "VALUES (:id, :auth_id, :created_at, 'UTC')"
            ),
            {
                "id": user_id,
                "auth_id": f"user_{user_id}",
                "created_at": datetime(2026, 11, 1, tzinfo=UTC),
            },
        )
    return user_id


def add_curiosity(
    engine: Engine,
    user_id: UUID,
    question: str,
    created_at: datetime,
    not_before: date | None = None,
    state: str = "waiting",
    aim: str = "look_back",
    not_after: date | None = None,
) -> None:
    """Add a Curiosity in SQL, as it was before the migration.

    Args:
        engine: The test database.
        user_id: The User it is about.
        question: What it asks.
        created_at: When it was saved.
        not_before: Its first day to ask; None for any day.
        state: "waiting", "raised" or "closed".
        aim: What it is trying to learn.
        not_after: Its last day to ask; None for none.
    """
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO curiosities (id, user_id, question, why, not_before, "
                "not_after, sensitivity, state, created_at, aim) VALUES (:id, "
                ":user_id, :question, '', :not_before, :not_after, 'low', :state, "
                ":created_at, :aim)"
            ),
            {
                "id": uuid4(),
                "user_id": user_id,
                "question": question,
                "not_before": not_before,
                "not_after": not_after,
                "state": state,
                "created_at": created_at,
                "aim": aim,
            },
        )


def ask_by_day_per_question(engine: Engine) -> dict[str, date | None]:
    """Read each Curiosity's "ask by" day, by its question."""
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT question, not_after FROM curiosities"))
        return {row.question: row.not_after for row in rows}


def test_waiting_curiosities_get_an_ask_by_day_by_the_rule_and_none_is_deleted(
    engine: Engine, database_url: str
) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0113")
    today = datetime.now(UTC).date()
    now = datetime.now(UTC)
    try:
        user_id = add_user(engine)
        add_curiosity(engine, user_id, "Saved 2 days ago?", now - timedelta(days=2))
        add_curiosity(
            engine,
            user_id,
            "Not before next week?",
            now - timedelta(days=2),
            not_before=today + timedelta(days=5),
        )
        add_curiosity(engine, user_id, "Last day today?", now - timedelta(days=7))
        add_curiosity(engine, user_id, "Long past?", now - timedelta(days=30))
        add_curiosity(
            engine,
            user_id,
            "Already has a day?",
            now - timedelta(days=30),
            not_after=today - timedelta(days=1),
        )
        add_curiosity(
            engine, user_id, "Agenda's?", now - timedelta(days=30), aim="exploration"
        )
        add_curiosity(
            engine, user_id, "Closed?", now - timedelta(days=30), state="closed"
        )
    finally:
        migrate(database_url)

    assert ask_by_day_per_question(engine) == {
        "Saved 2 days ago?": today + timedelta(days=5),
        "Not before next week?": today + timedelta(days=12),
        "Last day today?": today,
        "Long past?": today + timedelta(days=7),
        "Already has a day?": today - timedelta(days=1),
        "Agenda's?": None,
        "Closed?": None,
    }
