from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import MIGRATIONS_DIR, migrate
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import publish_breath_entry

EMBEDDING = "[" + ",".join(["0.1"] * 384) + "]"


def downgrade_to_0132(database_url: str) -> None:
    """Go back to just before Formulations."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0132")


def add_user_with_a_pattern(engine: Engine) -> tuple[str, str]:
    """Add a User with one Pattern, written straight into the tables."""
    user_id, pattern_id = str(uuid4()), str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, auth_id, role, created_at) "
                "VALUES (:id, :auth_id, 'user', now())"
            ),
            {"id": user_id, "auth_id": f"auth_{user_id}"},
        )
        connection.execute(
            text(
                "INSERT INTO patterns (id, user_id, name, description, situation, "
                "response, status, embedding, first_observed_at, last_observed_at, "
                "created_at, updated_at) VALUES (:id, :user_id, 'Fresh starts', "
                "'Goes all in.', 'A new beginning', 'Goes all in at once', "
                "'emerging', CAST(:embedding AS vector), now(), now(), now(), now())"
            ),
            {"id": pattern_id, "user_id": user_id, "embedding": EMBEDDING},
        )
    return user_id, pattern_id


def test_an_existing_install_gets_formulations_and_keeps_its_patterns(
    engine: Engine, database_url: str
) -> None:
    downgrade_to_0132(database_url)
    try:
        assert "formulations" not in inspect(engine).get_table_names()
        _, pattern_id = add_user_with_a_pattern(engine)
    finally:
        migrate(database_url)

    tables = set(inspect(engine).get_table_names())
    assert {"formulations", "formulation_evidence"} <= tables
    with engine.connect() as connection:
        checked_at = connection.execute(
            text("SELECT formulation_checked_at FROM patterns WHERE id = :id"),
            {"id": pattern_id},
        ).one()
    assert checked_at == (None,)


def test_a_curiosity_goes_with_its_formulation_and_outlives_its_knowledge_link(
    engine: Engine,
) -> None:
    user_id, pattern_id = add_user_with_a_pattern(engine)
    version_id = publish_breath_entry(engine, FakeEmbedder())
    formulation_id = str(uuid4())
    insert_curiosity = text(
        "INSERT INTO curiosities (id, user_id, question, why, sensitivity, state, "
        "created_at, aim, formulation_id, knowledge_version_id) VALUES "
        "(:id, :user_id, 'Why?', 'To learn.', 'light', 'waiting', now(), "
        "'look_back', :formulation_id, :knowledge_version_id)"
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO formulations (id, user_id, pattern_id, "
                "knowledge_version_id, hypothesis, reasoning, status, created_at, "
                "updated_at) VALUES (:id, :user_id, :pattern_id, :version_id, "
                "'It may feel like a clean slate.', 'They said so.', "
                "'hypothesised', now(), now())"
            ),
            {
                "id": formulation_id,
                "user_id": user_id,
                "pattern_id": pattern_id,
                "version_id": version_id,
            },
        )
        connection.execute(
            insert_curiosity,
            {
                "id": str(uuid4()),
                "user_id": user_id,
                "formulation_id": formulation_id,
                "knowledge_version_id": version_id,
            },
        )
        connection.execute(
            insert_curiosity,
            {
                "id": str(uuid4()),
                "user_id": user_id,
                "formulation_id": None,
                "knowledge_version_id": None,
            },
        )

    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM patterns WHERE id = :id"), {"id": pattern_id}
        )

    with engine.connect() as connection:
        left = connection.execute(
            text(
                "SELECT (SELECT count(*) FROM formulations), "
                "(SELECT count(*) FROM curiosities)"
            )
        ).one()
    assert left == (0, 1)
