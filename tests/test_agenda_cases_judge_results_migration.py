from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate
from tests.test_noticed_on_agenda_migration import store_old_seed_case
from tests.test_understanding_migrations import downgrade_to

UNEDITED_CASE = "agenda-noticed-second-situation-asked"
EDITED_CASE = "agenda-condition-asked-naturally"


def stored_keys(engine: Engine) -> set[str]:
    """Say which of the two cases are still stored.

    Args:
        engine: The test database.

    Returns:
        The keys of those still stored.
    """
    with engine.begin() as connection:
        return set(
            connection.execute(
                text("SELECT key FROM eval_cases WHERE key IN (:one, :two)"),
                {"one": UNEDITED_CASE, "two": EDITED_CASE},
            ).scalars()
        )


def test_changed_agenda_cases_reload_unless_an_admin_edited_them(
    engine: Engine, database_url: str
) -> None:
    """Migration 0116 removes an unedited changed case so the seed reloads it."""
    downgrade_to(database_url, "0115")
    try:
        store_old_seed_case(engine, UNEDITED_CASE, edited=False)
        store_old_seed_case(engine, EDITED_CASE, edited=True)
    finally:
        migrate(database_url)

    assert stored_keys(engine) == {EDITED_CASE}
