from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, func, select, text

from companion.adapters.postgres.approved_knowledge import KnowledgeLinkError
from companion.adapters.postgres.knowledge_base_seed import seed_knowledge_base
from companion.adapters.postgres.tables import (
    claim_evidence,
    frameworks,
    knowledge_claims,
    knowledge_items,
    knowledge_versions,
    sources,
)
from knowledge_pipeline.scripts.knowledge_writer import (
    ItemTypeChangedError,
    final_checks,
    load_item,
    load_links,
)
from tests.conftest import KNOWLEDGE_BASE_SEED_FILE
from tests.fakes import FakeClock, FakeEmbedder
from tests.knowledge_pipeline.helpers import (
    concept_item,
    example_item,
    practice_item,
)


def versions_of(engine: Engine, slug: str) -> list[tuple[int, str, str | None]]:
    with engine.connect() as connection:
        rows = connection.execute(
            select(
                knowledge_versions.c.version,
                knowledge_versions.c.status,
                knowledge_versions.c.reviewed_by,
            )
            .join(knowledge_items)
            .where(knowledge_items.c.slug == slug)
            .order_by(knowledge_versions.c.version)
        ).all()
    return [(row.version, row.status, row.reviewed_by) for row in rows]


def count(engine: Engine, table: Any) -> int:
    with engine.connect() as connection:
        total: int = connection.execute(
            select(func.count()).select_from(table)
        ).scalar_one()
    return total


def test_an_item_loads_as_an_unreviewed_draft(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    outcome = load_item(engine, example_item(), embedder)

    assert (outcome.action, outcome.version) == ("added", 1)
    assert versions_of(engine, "catastrophising-example") == [(1, "draft", None)]
    with engine.connect() as connection:
        width = connection.execute(
            text("SELECT vector_dims(embedding) FROM knowledge_versions")
        ).scalar_one()
        statuses = connection.execute(select(claim_evidence.c.review_status)).scalars()
        assert width == 384
        assert set(statuses) == {"unreviewed"}
    assert count(engine, knowledge_claims) == 3
    assert count(engine, sources) == 2


def test_loading_the_same_file_again_adds_nothing(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)

    outcome = load_item(engine, example_item(), embedder)

    assert outcome.action == "unchanged"
    assert count(engine, knowledge_versions) == 1
    assert count(engine, knowledge_claims) == 3
    assert count(engine, claim_evidence) == 4
    assert count(engine, sources) == 2


def test_a_changed_file_replaces_its_own_earlier_draft(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)
    changed = example_item()
    changed["version"]["definition"] = "Leaping to the worst case."

    outcome = load_item(engine, changed, embedder)

    assert (outcome.action, outcome.version) == ("replaced", 1)
    assert count(engine, knowledge_versions) == 1
    assert count(engine, knowledge_claims) == 3


def test_a_seeded_item_gets_a_new_draft_and_its_published_version_is_untouched(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    seed_knowledge_base(
        engine,
        KNOWLEDGE_BASE_SEED_FILE,
        embedder,
        FakeClock(datetime(2026, 12, 1, tzinfo=UTC)),
    )
    frameworks_before = count(engine, frameworks)
    improved = example_item()
    improved["item"]["slug"] = "catastrophising"

    load_item(engine, improved, embedder)

    assert versions_of(engine, "catastrophising") == [
        (1, "published", "dev knowledge seed"),
        (2, "draft", None),
    ]
    assert count(engine, frameworks) == frameworks_before


def test_the_final_checks_report_counts(engine: Engine, embedder: FakeEmbedder) -> None:
    load_item(engine, example_item(), embedder)

    passed, report = final_checks(engine)

    assert passed
    assert "      knowledge_items: 1" in report
    assert "      versions by status: draft 1" in report


def test_draft_items_load_with_their_fields_and_links(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    items = [practice_item(), concept_item(), example_item()]
    for item in items:
        load_item(engine, item, embedder)

    load_links(engine, items)

    with engine.connect() as connection:
        links = connection.execute(
            text(
                "SELECT linking.slug, link.kind::text, linked.slug "
                "FROM knowledge_links link "
                "JOIN knowledge_items linking ON linking.id = link.from_item_id "
                "JOIN knowledge_items linked ON linked.id = link.to_item_id "
                "ORDER BY linking.slug"
            )
        ).all()
        dose, steps = connection.execute(
            text(
                "SELECT dose, jsonb_array_length(steps) FROM knowledge_versions "
                "WHERE steps IS NOT NULL"
            )
        ).one()
        questions = connection.execute(
            text(
                "SELECT jsonb_array_length(reflection_questions) "
                "FROM knowledge_versions WHERE reflection_questions IS NOT NULL"
            )
        ).scalar_one()
    assert [tuple(link) for link in links] == [
        ("body-scan-example", "targets", "catastrophising-example"),
        ("dichotomy-of-control-example", "pairs_with", "catastrophising-example"),
    ]
    assert dose == practice_item()["version"]["dose"]
    assert (steps, questions) == (3, 4)
    passed, report = final_checks(engine)
    assert passed, report
    assert "      knowledge_links: 2" in report


def test_a_draft_linking_an_item_not_loaded_writes_no_link(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, practice_item(), embedder)

    with pytest.raises(KnowledgeLinkError) as refused:
        load_links(engine, [practice_item()])

    assert "'catastrophising-example' (targets), which doesn't exist" in str(
        refused.value
    )
    assert count(engine, knowledge_items) == 1


def test_a_draft_cannot_change_its_items_type(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)
    as_practice = practice_item()
    as_practice["item"]["slug"] = "catastrophising-example"

    with pytest.raises(ItemTypeChangedError) as refused:
        load_item(engine, as_practice, embedder)

    assert "is a mechanism in the database and a practice in its file" in str(
        refused.value
    )
    assert versions_of(engine, "catastrophising-example") == [(1, "draft", None)]
