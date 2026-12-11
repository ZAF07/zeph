from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, inspect, make_url, text

from companion.adapters.evals.environment import (
    PostgresEvalEnvironment,
    create_database_if_missing,
)
from tests.conftest import SEED_DIR, shared_postgres_url
from tests.fakes import FakeEmbedder, FakePhotoViewer, ScriptedChatModel
from tests.migration_helpers import downgrade_to

LEFTOVER_TABLE = "left_from_an_earlier_run"


@pytest.fixture
def eval_environment_url(
    request: pytest.FixtureRequest, worker_id: str
) -> Iterator[str]:
    """Give this test process an Eval database of its own for these tests."""
    url = (
        make_url(shared_postgres_url(request.config))
        .set(database=f"companion_eval_environment_test_{worker_id}")
        .render_as_string(hide_password=False)
    )
    create_database_if_missing(url)
    yield url
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text(f"DROP TABLE IF EXISTS {LEFTOVER_TABLE}"))
    finally:
        engine.dispose()


@pytest.fixture
def environment(eval_environment_url: str) -> PostgresEvalEnvironment:
    """The Eval environment on its own database, with fakes for the models."""
    return PostgresEvalEnvironment(
        database_url=eval_environment_url,
        chat_model=ScriptedChatModel(),
        photo_viewer=FakePhotoViewer(),
        embedder=FakeEmbedder(),
        seed_dir=SEED_DIR,
    )


def add_leftover_table(database_url: str) -> None:
    """Add a table no migration makes, as if an earlier run left it.

    Args:
        database_url: The Eval database's URL.
    """
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text(f"CREATE TABLE {LEFTOVER_TABLE} (id int)"))
    finally:
        engine.dispose()


def table_names(database_url: str) -> set[str]:
    """Read the names of the Eval database's tables.

    Args:
        database_url: The Eval database's URL.

    Returns:
        The table names.
    """
    engine = create_engine(database_url)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_a_run_on_an_up_to_date_database_does_not_rebuild_it(
    environment: PostgresEvalEnvironment, eval_environment_url: str
) -> None:
    environment.start_run()
    add_leftover_table(eval_environment_url)

    environment.start_run()

    assert LEFTOVER_TABLE in table_names(eval_environment_url)


def test_a_run_on_a_database_behind_the_migrations_rebuilds_it(
    environment: PostgresEvalEnvironment, eval_environment_url: str
) -> None:
    environment.start_run()
    tables_when_current = table_names(eval_environment_url)
    downgrade_to(eval_environment_url, "-1")
    add_leftover_table(eval_environment_url)

    environment.start_run()

    assert table_names(eval_environment_url) == tables_when_current
