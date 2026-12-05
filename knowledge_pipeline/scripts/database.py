from collections.abc import Mapping

from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import OperationalError

LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
DEFAULT_PORT = "5432"


class NotLocalDatabaseError(Exception):
    """Raised when the pipeline is pointed at anything but a local database."""


def local_database_url(env: Mapping[str, str | None], host: str) -> URL:
    """Build the URL of the local dev or worktree database from `.env` values.

    The pipeline only ever writes to the database of the stack on this
    machine, which Docker publishes on `localhost:POSTGRES_PORT`. It refuses
    a non-local host, and a `.env` whose `COMPOSE_PROFILES` includes `prod`
    (the production box's `.env`).

    Args:
        env: The `.env` values: `POSTGRES_USER`, `POSTGRES_PASSWORD`,
            `POSTGRES_DB`, optional `POSTGRES_PORT` and `COMPOSE_PROFILES`.
        host: The host to connect to.

    Returns:
        The SQLAlchemy URL.

    Raises:
        NotLocalDatabaseError: When the host is not local or `.env` is
            production's.
    """
    if host not in LOCAL_HOSTS:
        raise NotLocalDatabaseError(
            f"Refusing host '{host}': the pipeline writes to a local database only."
        )
    profiles = (env.get("COMPOSE_PROFILES") or "").split(",")
    if "prod" in (profile.strip() for profile in profiles):
        raise NotLocalDatabaseError(
            "Refusing: this .env is production's (COMPOSE_PROFILES has 'prod')."
        )
    return URL.create(
        "postgresql+psycopg",
        username=env.get("POSTGRES_USER"),
        password=env.get("POSTGRES_PASSWORD"),
        host=host,
        port=int(env.get("POSTGRES_PORT") or DEFAULT_PORT),
        database=env.get("POSTGRES_DB"),
    )


def database_item_types(
    env: Mapping[str, str | None], host: str = LOCAL_HOSTS[0]
) -> dict[str, str]:
    """Read the type of every knowledge item in the local database.

    Lint uses it to check link slugs. Lint also runs with the stack down:
    then no item is known from the database, and a note says so.

    Args:
        env: The `.env` values, as for `local_database_url`.
        host: The host to connect to.

    Returns:
        Types by slug; empty when the database can't be reached.
    """
    engine = create_engine(local_database_url(env, host))
    try:
        with engine.connect() as connection:
            rows = connection.execute(text("SELECT slug, type FROM knowledge_items"))
            return {row.slug: row.type for row in rows}
    except OperationalError:
        print(
            "NOTE  the local database is not running; "
            "links are checked against items/ only."
        )
        return {}
    finally:
        engine.dispose()


def database_links(
    env: Mapping[str, str | None], host: str = LOCAL_HOSTS[0]
) -> set[tuple[str, str, str]]:
    """Read every link between knowledge items in the local database.

    Args:
        env: The `.env` values, as for `local_database_url`.
        host: The host to connect to.

    Returns:
        Each link as (linking slug, kind, linked slug); empty when the
        database can't be reached.
    """
    engine = create_engine(local_database_url(env, host))
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT linking.slug, link.kind::text, linked.slug "
                    "FROM knowledge_links link "
                    "JOIN knowledge_items linking ON linking.id = link.from_item_id "
                    "JOIN knowledge_items linked ON linked.id = link.to_item_id"
                )
            )
            return {(row[0], row[1], row[2]) for row in rows}
    except OperationalError:
        return set()
    finally:
        engine.dispose()
