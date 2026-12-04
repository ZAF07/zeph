from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import MIGRATIONS_DIR, migrate
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import publish_breath_entry
from tests.test_formulations_migration import add_user_with_a_pattern


def downgrade_to_0134(database_url: str) -> None:
    """Go back to just before Formulation reactions."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0134")


def test_an_existing_formulation_keeps_its_data_and_has_no_reactions(
    engine: Engine, database_url: str
) -> None:
    version_id = publish_breath_entry(engine, FakeEmbedder())
    downgrade_to_0134(database_url)
    formulation_id = str(uuid4())
    try:
        columns = {c["name"] for c in inspect(engine).get_columns("formulations")}
        assert "brush_offs" not in columns
        user_id, pattern_id = add_user_with_a_pattern(engine)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO formulations (id, user_id, pattern_id, "
                    "knowledge_version_id, hypothesis, reasoning, status, "
                    "shared_at, created_at, updated_at) VALUES (:id, :user_id, "
                    ":pattern_id, :version_id, 'It may feel like a clean slate.', "
                    "'They said so.', 'exploring', now(), now(), now())"
                ),
                {
                    "id": formulation_id,
                    "user_id": user_id,
                    "pattern_id": pattern_id,
                    "version_id": version_id,
                },
            )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT status, shared_at IS NOT NULL AS shared, reacted_at, "
                "brush_offs, brushed_off_at FROM formulations WHERE id = :id"
            ),
            {"id": formulation_id},
        ).one()
    assert tuple(row) == ("exploring", True, None, 0, None)
