import json
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError

from companion.adapters.postgres.database import (
    MIGRATIONS_DIR,
    migrate,
    seed_platform_settings,
)
from tests.conftest import SEED_FILE
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.test_formulations_migration import add_user_with_a_pattern
from tests.test_photo_viewing import stored_setting

OLD_INTRO = (
    Path(__file__).parent / "seed_prompts_before_0138" / "reply_knowledge_intro.txt"
).read_text()
EDITED_INTRO = "My own words before the knowledge entries."
NEW_COLUMNS = {
    "origins",
    "reflection_questions",
    "misreadings",
    "steps",
    "dose",
    "signs_its_working",
    "obstacles",
    "not_when",
}
ADDED_LATER = {"published_at"}
ONE_ORIGIN = json.dumps([{"route": "Praise", "looked_like": "Praised for results."}])
ONE_STEP = json.dumps([{"do": "Sit.", "how_long": "1 minute", "notice": "Breath."}])


def downgrade_to_0137(database_url: str) -> None:
    """Go back to just before typed knowledge."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0137")


def store_intro(engine: Engine, intro: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO platform_settings (key, value, updated_at) "
                "VALUES ('reply_knowledge_intro', :value, now()) "
                "ON CONFLICT (key) DO UPDATE SET value = :value"
            ),
            {"value": json.dumps(intro)},
        )


def add_formulation(engine: Engine, version_id: UUID) -> str:
    """Add a User with a Pattern and a Formulation linking a knowledge version."""
    user_id, pattern_id = add_user_with_a_pattern(engine)
    formulation_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO formulations (id, user_id, pattern_id, "
                "knowledge_version_id, hypothesis, reasoning, status, created_at, "
                "updated_at) VALUES (:id, :user_id, :pattern_id, :version_id, "
                "'They may breathe to settle.', 'Their words.', "
                "'hypothesised', now(), now())"
            ),
            {
                "id": formulation_id,
                "user_id": user_id,
                "pattern_id": pattern_id,
                "version_id": version_id,
            },
        )
    return formulation_id


def row_as_json(engine: Engine, table: str, row_id: Any) -> dict[str, Any]:
    with engine.connect() as connection:
        row: dict[str, Any] = connection.execute(
            text(f"SELECT to_jsonb(t) FROM {table} t WHERE id = :id"), {"id": row_id}
        ).scalar_one()
    return row


def test_an_existing_install_gets_typed_knowledge_and_keeps_what_it_has(
    engine: Engine,
    database_url: str,
    embedder: FakeEmbedder,
    seeded_settings: dict[str, Any],
) -> None:
    version_id = add_knowledge(
        engine,
        embedder,
        knowledge_version("Lantern Breath", "Breathing by lantern light."),
    )
    formulation_id = add_formulation(engine, version_id)
    downgrade_to_0137(database_url)
    try:
        version_before = row_as_json(engine, "knowledge_versions", version_id)
        formulation_before = row_as_json(engine, "formulations", formulation_id)
        assert not NEW_COLUMNS & set(version_before)
        store_intro(engine, OLD_INTRO)
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    version_after = row_as_json(engine, "knowledge_versions", version_id)
    assert set(version_after) - set(version_before) == NEW_COLUMNS | ADDED_LATER
    assert all(version_after[column] is None for column in NEW_COLUMNS)
    assert {key: version_after[key] for key in version_before} == version_before
    formulation_after = row_as_json(engine, "formulations", formulation_id)
    assert {
        key: formulation_after[key] for key in formulation_before
    } == formulation_before
    assert "knowledge_links" in inspect(engine).get_table_names()
    assert (
        stored_setting(engine, "reply_knowledge_intro")
        == seeded_settings["reply_knowledge_intro"]
    )
    assert OLD_INTRO != seeded_settings["reply_knowledge_intro"]


def test_an_admins_edited_knowledge_intro_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to_0137(database_url)
    try:
        store_intro(engine, EDITED_INTRO)
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "reply_knowledge_intro") == EDITED_INTRO


@pytest.mark.parametrize(
    ("item_type", "column", "value"),
    [
        ("practice", "origins", ONE_ORIGIN),
        ("concept", "origins", ONE_ORIGIN),
        ("mechanism", "steps", ONE_STEP),
        ("concept", "steps", ONE_STEP),
        ("construct", "not_when", "[]"),
        ("practice", "reflection_questions", "[]"),
    ],
)
def test_a_field_is_refused_on_a_version_whose_type_may_not_have_it(
    engine: Engine, embedder: FakeEmbedder, item_type: str, column: str, value: str
) -> None:
    version_id = add_knowledge(
        engine,
        embedder,
        knowledge_version("Lantern Breath", "Breathing.", type=item_type),
        status="draft",
    )

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                f"UPDATE knowledge_versions SET {column} = CAST(:value AS jsonb) "
                "WHERE id = :id"
            ),
            {"value": value, "id": version_id},
        )


def test_an_item_is_retyped_away_from_its_fields_only_once_the_version_is_retired(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    version_id = add_knowledge(
        engine,
        embedder,
        knowledge_version("Lantern Breath", "Breathing.", type="practice"),
        status="draft",
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE knowledge_versions SET steps = CAST(:steps AS jsonb), "
                "signs_its_working = ARRAY['Sleeps better.'] WHERE id = :id"
            ),
            {"steps": ONE_STEP, "id": version_id},
        )

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("UPDATE knowledge_items SET type = 'concept' WHERE slug = :slug"),
            {"slug": "lantern-breath"},
        )
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE knowledge_versions SET status = 'retired' WHERE id = :id"),
            {"id": version_id},
        )
        connection.execute(
            text("UPDATE knowledge_items SET type = 'concept' WHERE slug = :slug"),
            {"slug": "lantern-breath"},
        )


def test_a_list_field_must_hold_a_list_and_a_link_is_stored_once(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    add_knowledge(
        engine,
        embedder,
        knowledge_version("Worry Loop", "Worrying in a loop.", type="mechanism"),
    )
    version_id = add_knowledge(
        engine,
        embedder,
        knowledge_version("Lantern Breath", "Breathing.", type="practice"),
        status="draft",
    )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("UPDATE knowledge_versions SET steps = '{}'::jsonb WHERE id = :id"),
            {"id": version_id},
        )
    add_link = text(
        "INSERT INTO knowledge_links (from_item_id, to_item_id, kind) SELECT "
        "practice.id, mechanism.id, 'targets' FROM knowledge_items practice, "
        "knowledge_items mechanism WHERE practice.slug = 'lantern-breath' "
        "AND mechanism.slug = 'worry-loop'"
    )
    with engine.begin() as connection:
        connection.execute(add_link)

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(add_link)
