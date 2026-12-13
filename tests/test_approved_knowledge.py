import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, func, insert, select

from companion.adapters.postgres.approved_knowledge import (
    load_approved_item,
    load_approved_knowledge,
)
from companion.adapters.postgres.knowledge_base import PostgresKnowledgeBaseRepository
from companion.adapters.postgres.knowledge_base_seed import seed_knowledge_base
from companion.adapters.postgres.tables import (
    claim_evidence,
    frameworks,
    knowledge_items,
    knowledge_versions,
    sources,
)
from companion.core.models import KnowledgeExample, LookAlikeQuestion
from companion.main import APPROVED_KNOWLEDGE_DIR
from knowledge_pipeline.scripts.knowledge_writer import final_checks, load_item
from tests.conftest import KNOWLEDGE_BASE_SEED_FILE
from tests.fakes import FakeClock, FakeEmbedder
from tests.knowledge_pipeline.helpers import example_item

APPROVED_AT = "2026-12-04T09:00:00+00:00"


def approved(item: dict[str, Any]) -> dict[str, Any]:
    return {**item, "approval": {"approved_by": "owner", "approved_at": APPROVED_AT}}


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


def seed(engine: Engine, embedder: FakeEmbedder) -> None:
    seed_knowledge_base(
        engine,
        KNOWLEDGE_BASE_SEED_FILE,
        embedder,
        FakeClock(datetime(2026, 12, 1, tzinfo=UTC)),
    )


def test_an_approved_item_is_published_with_its_approver(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    outcome = load_approved_item(engine, approved(example_item()), embedder)

    assert (outcome.action, outcome.version) == ("added", 1)
    assert versions_of(engine, "catastrophising-example") == [(1, "published", "owner")]
    with engine.connect() as connection:
        reviewed_at = connection.execute(
            select(knowledge_versions.c.reviewed_at)
        ).scalar_one()
        statuses = set(
            connection.execute(select(claim_evidence.c.review_status)).scalars()
        )
    assert reviewed_at == datetime.fromisoformat(APPROVED_AT)
    assert statuses == {"reviewed"}
    passed, report = final_checks(engine)
    assert passed, report


def test_loading_it_again_adds_nothing(engine: Engine, embedder: FakeEmbedder) -> None:
    load_approved_item(engine, approved(example_item()), embedder)

    outcome = load_approved_item(engine, approved(example_item()), embedder)

    assert outcome.action == "unchanged"
    assert versions_of(engine, "catastrophising-example") == [(1, "published", "owner")]


def test_a_changed_item_becomes_a_new_version_and_the_old_one_retires(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_approved_item(engine, approved(example_item()), embedder)
    changed = example_item()
    changed["version"]["definition"] = "Leaping to the worst case."

    outcome = load_approved_item(engine, approved(changed), embedder)

    assert (outcome.action, outcome.version) == ("added", 2)
    assert versions_of(engine, "catastrophising-example") == [
        (1, "retired", "owner"),
        (2, "published", "owner"),
    ]


def test_examples_and_look_alike_questions_load_onto_the_version_and_its_entry(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    knowledge_base = PostgresKnowledgeBaseRepository(engine)
    untaught = example_item()
    del untaught["version"]["examples"]
    del untaught["version"]["look_alike_questions"]
    load_approved_item(engine, approved(untaught), embedder)
    [before] = knowledge_base.published(knowledge_base.published_version_ids())
    taught = example_item()
    taught["version"]["examples"] = [
        {
            "move": "Reframe",
            "user": "If I fail this exam my life is over.",
            "good": "One exam feels like everything right now.",
            "bad": "You're catastrophising.",
            "why": "It names the leap without labelling them.",
        }
    ]
    taught["version"]["look_alike_questions"] = [
        {
            "question": "Is the worst case the only one they can see?",
            "tells_apart_from": "Realistic worry",
        }
    ]

    load_approved_item(engine, approved(taught), embedder)

    [after] = knowledge_base.published(knowledge_base.published_version_ids())
    assert (before.examples, before.look_alike_questions) == ((), ())
    assert after.examples == (
        KnowledgeExample(
            move="Reframe",
            user="If I fail this exam my life is over.",
            good="One exam feels like everything right now.",
            bad="You're catastrophising.",
            why="It names the leap without labelling them.",
        ),
    )
    assert after.look_alike_questions == (
        LookAlikeQuestion(
            question="Is the worst case the only one they can see?",
            tells_apart_from="Realistic worry",
        ),
    )
    assert knowledge_base.current_versions_of([before.version_id]) == [after]


def test_a_seeded_item_gets_a_new_published_version(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    seed(engine, embedder)
    improved = example_item()
    improved["item"]["slug"] = "catastrophising"

    load_approved_item(engine, approved(improved), embedder)

    assert versions_of(engine, "catastrophising") == [
        (1, "retired", "dev knowledge seed"),
        (2, "published", "owner"),
    ]


def test_a_draft_of_the_same_content_is_published_not_added_again(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)

    outcome = load_approved_item(engine, approved(example_item()), embedder)

    assert (outcome.action, outcome.version) == ("published", 1)
    assert versions_of(engine, "catastrophising-example") == [(1, "published", "owner")]
    with engine.connect() as connection:
        statuses = set(
            connection.execute(select(claim_evidence.c.review_status)).scalars()
        )
    assert statuses == {"reviewed"}


def test_an_earlier_draft_of_other_content_is_replaced(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    draft = example_item()
    draft["version"]["definition"] = "An older wording."
    load_item(engine, draft, embedder)

    load_approved_item(engine, approved(example_item()), embedder)

    assert versions_of(engine, "catastrophising-example") == [(1, "published", "owner")]


def test_a_source_stored_with_a_capitalised_doi_is_reused(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    with engine.begin() as connection:
        connection.execute(
            insert(sources).values(
                title="Stored by an older seed",
                publication_year=2016,
                type="journal_article",
                doi="10.1007/S10608-016-9763-3",
                url="https://doi.org/10.1007/S10608-016-9763-3",
            )
        )

    load_approved_item(engine, approved(example_item()), embedder)

    with engine.connect() as connection:
        matching = connection.execute(
            select(func.count())
            .select_from(sources)
            .where(func.lower(sources.c.doi) == "10.1007/s10608-016-9763-3")
        ).scalar_one()
    assert matching == 1
    passed, report = final_checks(engine)
    assert passed, report


def test_corrected_author_names_reach_a_source_already_stored(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_approved_item(engine, approved(example_item()), embedder)
    corrected = example_item()
    corrected["sources"][0]["authors"] = ["Corrected Name", "Second Author"]

    load_approved_item(engine, approved(corrected), embedder)

    with engine.connect() as connection:
        stored = connection.execute(
            select(sources.c.authors).where(
                sources.c.doi == corrected["sources"][0]["doi"].lower()
            )
        ).scalar_one()
    assert stored == ["Corrected Name", "Second Author"]


def test_two_loaders_at_once_add_it_once(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    errors: list[BaseException] = []

    def load() -> None:
        try:
            load_approved_item(engine, approved(example_item()), embedder)
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=load) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert versions_of(engine, "catastrophising-example") == [(1, "published", "owner")]


def test_a_folder_loads_frameworks_then_items(
    engine: Engine, embedder: FakeEmbedder, tmp_path: Path
) -> None:
    (tmp_path / "items").mkdir()
    (tmp_path / "frameworks.json").write_text(
        json.dumps([example_item()["framework"]]), "utf-8"
    )
    (tmp_path / "items" / "catastrophising-example.json").write_text(
        json.dumps(approved(example_item())), "utf-8"
    )

    outcomes = load_approved_knowledge(engine, tmp_path, embedder)

    assert [(o.slug, o.action) for o in outcomes] == [
        ("catastrophising-example", "added")
    ]
    with engine.connect() as connection:
        assert (
            connection.execute(
                select(func.count()).select_from(frameworks)
            ).scalar_one()
            == 1
        )


def test_the_repos_approved_knowledge_loads_cleanly(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    seed(engine, embedder)

    outcomes = load_approved_knowledge(engine, APPROVED_KNOWLEDGE_DIR, embedder)

    assert outcomes, "no approved items found"
    assert all(outcome.action == "added" for outcome in outcomes)
    assert load_approved_knowledge(engine, APPROVED_KNOWLEDGE_DIR, embedder) == [
        type(outcome)(outcome.slug, "unchanged", outcome.version)
        for outcome in outcomes
    ]
    passed, report = final_checks(engine)
    assert passed, report
