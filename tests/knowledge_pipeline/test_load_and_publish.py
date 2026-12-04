from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, func, select, text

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
    PublishError,
    final_checks,
    load_item,
    publish_item,
)
from tests.conftest import KNOWLEDGE_BASE_SEED_FILE
from tests.fakes import FakeClock, FakeEmbedder
from tests.knowledge_pipeline.helpers import example_item

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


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
    assert count(engine, knowledge_claims) == 2
    assert count(engine, sources) == 2


def test_loading_the_same_file_again_adds_nothing(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)

    outcome = load_item(engine, example_item(), embedder)

    assert outcome.action == "unchanged"
    assert count(engine, knowledge_versions) == 1
    assert count(engine, knowledge_claims) == 2
    assert count(engine, claim_evidence) == 3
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
    assert count(engine, knowledge_claims) == 2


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


def test_publishing_retires_the_old_version_first(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    seed_knowledge_base(
        engine,
        KNOWLEDGE_BASE_SEED_FILE,
        embedder,
        FakeClock(datetime(2026, 12, 1, tzinfo=UTC)),
    )
    improved = example_item()
    improved["item"]["slug"] = "catastrophising"
    load_item(engine, improved, embedder)

    version = publish_item(engine, "catastrophising", "Owner", NOW)

    assert version == 2
    assert versions_of(engine, "catastrophising") == [
        (1, "retired", "dev knowledge seed"),
        (2, "published", "Owner"),
    ]
    passed, report = final_checks(engine)
    assert passed, report


def test_publishing_marks_its_evidence_reviewed(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)

    publish_item(engine, "catastrophising-example", "Owner", NOW)

    with engine.connect() as connection:
        statuses = set(
            connection.execute(select(claim_evidence.c.review_status)).scalars()
        )
    assert statuses == {"reviewed"}


def test_an_item_without_a_draft_is_not_published(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)
    publish_item(engine, "catastrophising-example", "Owner", NOW)

    with pytest.raises(PublishError):
        publish_item(engine, "catastrophising-example", "Owner", NOW)


def test_the_final_checks_report_counts(engine: Engine, embedder: FakeEmbedder) -> None:
    load_item(engine, example_item(), embedder)

    passed, report = final_checks(engine)

    assert passed
    assert "      knowledge_items: 1" in report
    assert "      versions by status: draft 1" in report
