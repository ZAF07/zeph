from datetime import UTC, datetime

from sqlalchemy import Engine, select

from companion.adapters.postgres.knowledge_base_seed import seed_knowledge_base
from companion.adapters.postgres.tables import frameworks
from knowledge_pipeline.scripts.knowledge_writer import update_frameworks
from tests.conftest import KNOWLEDGE_BASE_SEED_FILE
from tests.fakes import FakeClock, FakeEmbedder

CBT = {
    "slug": "cognitive-behavioural-therapy",
    "name": "Cognitive behavioural therapy",
    "domain": "psychology",
    "description": "New description.",
    "purpose": "New purpose.",
    "limitations": "New limitations.",
}
NEW = {
    "slug": "existentialism",
    "name": "Existentialism",
    "domain": "philosophy",
    "description": "d",
    "purpose": "p",
    "limitations": "l",
}


def framework_texts(engine: Engine, slug: str) -> tuple[str, str, str]:
    with engine.connect() as connection:
        row = connection.execute(
            select(
                frameworks.c.description, frameworks.c.purpose, frameworks.c.limitations
            ).where(frameworks.c.slug == slug)
        ).one()
    return (row.description, row.purpose, row.limitations)


def test_seeded_frameworks_get_the_new_text_and_new_ones_are_added(
    engine: Engine, embedder: FakeEmbedder
) -> None:
    seed_knowledge_base(
        engine,
        KNOWLEDGE_BASE_SEED_FILE,
        embedder,
        FakeClock(datetime(2026, 12, 1, tzinfo=UTC)),
    )

    outcomes = update_frameworks(engine, [CBT, NEW])

    assert outcomes == [
        ("cognitive-behavioural-therapy", "updated"),
        ("existentialism", "added"),
    ]
    assert framework_texts(engine, "cognitive-behavioural-therapy") == (
        "New description.",
        "New purpose.",
        "New limitations.",
    )


def test_running_it_again_changes_nothing(engine: Engine) -> None:
    update_frameworks(engine, [CBT])

    assert update_frameworks(engine, [CBT]) == [
        ("cognitive-behavioural-therapy", "unchanged")
    ]
