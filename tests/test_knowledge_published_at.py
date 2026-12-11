from datetime import UTC, datetime
from uuid import UUID

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, func, select, text

from companion.adapters.postgres.approved_knowledge import load_approved_item
from companion.adapters.postgres.database import MIGRATIONS_DIR, migrate
from companion.adapters.postgres.knowledge_base import PostgresKnowledgeBaseRepository
from companion.adapters.postgres.knowledge_base_seed import VersionStatus
from companion.adapters.postgres.tables import knowledge_items, knowledge_versions
from knowledge_pipeline.scripts.knowledge_writer import load_item
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.knowledge_pipeline.helpers import example_item
from tests.test_approved_knowledge import approved

KEEP = "knowledge_versions_published_are_kept"
EARLY = datetime(2026, 12, 6, 3, 50, tzinfo=UTC)
LATE = datetime(2026, 12, 6, 9, 30, tzinfo=UTC)


def published_at_of(engine: Engine, slug: str) -> list[tuple[str, datetime | None]]:
    """Each version of an item: its status and when it went live, oldest first."""
    with engine.connect() as connection:
        rows = connection.execute(
            select(knowledge_versions.c.status, knowledge_versions.c.published_at)
            .join(knowledge_items)
            .where(knowledge_items.c.slug == slug)
            .order_by(knowledge_versions.c.version)
        ).all()
    return [(row.status, row.published_at) for row in rows]


def database_now(engine: Engine) -> datetime:
    """The database's current time."""
    with engine.connect() as connection:
        now: datetime = connection.execute(select(func.now())).scalar_one()
    return now


def test_an_approved_item_goes_live_when_it_is_loaded_not_when_it_was_approved(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    before = database_now(engine)

    load_approved_item(engine, approved(example_item()), embedder)

    [(status, published_at)] = published_at_of(engine, "catastrophising-example")
    assert status == "published"
    assert published_at is not None and published_at >= before


def test_a_draft_goes_live_when_it_is_published(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_item(engine, example_item(), embedder)
    assert published_at_of(engine, "catastrophising-example") == [("draft", None)]
    before = database_now(engine)

    load_approved_item(engine, approved(example_item()), embedder)

    [(status, published_at)] = published_at_of(engine, "catastrophising-example")
    assert status == "published"
    assert published_at is not None and published_at >= before


def test_a_new_version_of_an_item_goes_live_at_its_own_time(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_approved_item(engine, approved(example_item()), embedder)
    changed = example_item()
    changed["version"]["definition"] = "Leaping to the worst case."

    load_approved_item(engine, approved(changed), embedder)

    [(_, first), (status, second)] = published_at_of(engine, "catastrophising-example")
    assert status == "published"
    assert first is not None and second is not None and second >= first


def test_last_published_is_the_newest_go_live_time_not_the_approval_time(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    load_approved_item(engine, approved(example_item()), embedder)
    with engine.connect() as connection:
        version_id = connection.execute(select(knowledge_versions.c.id)).scalar_one()
    set_times(engine, version_id, reviewed_at=EARLY, published_at=LATE)

    assert PostgresKnowledgeBaseRepository(engine).last_published_at() == LATE


def test_search_results_carry_when_each_entry_went_live(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    version_id = add_knowledge(
        engine, embedder, knowledge_version("Rumination", "Going over it again.")
    )
    assert published_at_of(engine, "rumination")[0][1] is not None
    set_times(engine, version_id, published_at=LATE)

    [entry] = PostgresKnowledgeBaseRepository(engine).published([version_id])

    assert entry.published_at == LATE


def downgrade_to_0174(database_url: str) -> None:
    """Go back to just before knowledge versions had a go-live time."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0174")


def set_times(engine: Engine, version_id: UUID, **times: datetime | None) -> None:
    """Set a version's times, even a published one's (tests only)."""
    with engine.begin() as connection:
        connection.execute(
            text(f"ALTER TABLE knowledge_versions DISABLE TRIGGER {KEEP}")
        )
        connection.execute(
            knowledge_versions.update()
            .where(knowledge_versions.c.id == version_id)
            .values(**times)
        )
        connection.execute(
            text(f"ALTER TABLE knowledge_versions ENABLE TRIGGER {KEEP}")
        )


def test_existing_published_versions_go_live_at_the_later_of_approval_and_writing(
    engine: Engine, database_url: str, embedder: FakeEmbedder
) -> None:
    approved_before_loading = add_knowledge(
        engine, embedder, knowledge_version("Rumination", "Going over it again.")
    )
    approved_after_writing = add_knowledge(
        engine, embedder, knowledge_version("Avoidance", "Keeping away from it.")
    )
    draft = add_knowledge(
        engine,
        embedder,
        knowledge_version("Draft idea", "Not live yet."),
        VersionStatus.DRAFT,
    )
    downgrade_to_0174(database_url)
    try:
        set_times(engine, approved_before_loading, reviewed_at=EARLY, created_at=LATE)
        set_times(engine, approved_after_writing, reviewed_at=LATE, created_at=EARLY)
        set_times(engine, draft, reviewed_at=None, created_at=EARLY)
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        published_at = dict(
            connection.execute(
                select(knowledge_versions.c.id, knowledge_versions.c.published_at)
            ).all()
        )
    assert published_at == {
        approved_before_loading: LATE,
        approved_after_writing: LATE,
        draft: None,
    }
