import json

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import add_knowledge, knowledge_version

ONE_ORIGIN = json.dumps([{"route": "Praise", "looked_like": "Praised for results."}])
ONE_STEP = json.dumps([{"do": "Sit.", "how_long": "1 minute", "notice": "Breath."}])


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
