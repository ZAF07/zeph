import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, text

from companion.adapters.postgres.knowledge_base_seed import (
    VersionStatus,
    add_knowledge_version,
    search_text,
)
from tests.fakes import FakeClock, FakeEmbedder

BREATH_DEFINITION = (
    "Noticing the breath entering and leaving, and gently coming back to it "
    "when attention wanders."
)


def knowledge_version(
    name: str,
    definition: str,
    explanation: str = "It is a simple practice.",
    mechanism: str = "",
    indicators: tuple[str, ...] = (),
    type: str = "mechanism",
) -> dict[str, Any]:
    """Write a knowledge version the way the knowledge pipeline would."""
    return {
        "type": type,
        "name": name,
        "definition": definition,
        "explanation": explanation,
        "mechanism": mechanism,
        "indicators": list(indicators),
        "limitations": ["It is not a fix for everything."],
    }


def add_knowledge(
    engine: Engine,
    embedder: FakeEmbedder,
    version: dict[str, Any],
    status: VersionStatus = VersionStatus.PUBLISHED,
) -> UUID:
    """Add a knowledge version, embedded with the fake embedder.

    Publishing it retires its item's published version, if any.
    """
    [embedding] = embedder.embed_passages([search_text(version)])
    return add_knowledge_version(
        engine, version, embedding, status, FakeClock(datetime(2026, 12, 1, tzinfo=UTC))
    )


def publish_breath_entry(engine: Engine, embedder: FakeEmbedder) -> UUID:
    """Publish one knowledge entry about noticing the breath."""
    return add_knowledge(
        engine,
        embedder,
        knowledge_version(
            "Mindful breathing",
            BREATH_DEFINITION,
            indicators=("says the breath helps them settle",),
        ),
    )


def published_names(engine: Engine) -> list[str]:
    """The published items' names, in the order the Fit Check's cards come."""
    with engine.connect() as connection:
        return list(
            connection.execute(
                text(
                    "SELECT i.name FROM knowledge_versions v JOIN knowledge_items i "
                    "ON i.id = v.knowledge_item_id WHERE v.status = 'published' "
                    "AND i.is_active ORDER BY i.name, v.id"
                )
            ).scalars()
        )


def fit_check_picks(engine: Engine, *names: str) -> str:
    """The Knowledge Fit Check's answer picking the named items, best first."""
    order = published_names(engine)
    return json.dumps({"fits": [order.index(name) + 1 for name in names]})
