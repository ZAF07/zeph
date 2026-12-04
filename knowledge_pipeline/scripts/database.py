from collections.abc import Mapping

from sqlalchemy import URL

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
