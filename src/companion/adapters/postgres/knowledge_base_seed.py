import re
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, func, insert, select, update

from companion.adapters.fastembed.embedder import DEFAULT_MODEL
from companion.adapters.postgres.tables import (
    claim_evidence,
    frameworks,
    knowledge_claims,
    knowledge_items,
    knowledge_versions,
    sources,
)
from companion.adapters.seed_yaml import read_seed_yaml
from companion.core.ports import Clock, Embedder

SEED_REVIEWER = "dev knowledge seed"
DEFAULT_ADDED_TYPE = "mechanism"
NOT_SLUG_CHARACTERS = re.compile(r"[^a-z0-9]+")


class VersionStatus(StrEnum):
    """Where a knowledge version is: the `knowledge_version_status` enum."""

    DRAFT = "draft"
    PUBLISHED = "published"
    RETIRED = "retired"


def slug_for(name: str) -> str:
    """Make a knowledge item's slug from its name.

    Args:
        name: The item's name, e.g. "The Lantern Breath".

    Returns:
        Lowercase kebab-case, e.g. "the-lantern-breath".
    """
    return NOT_SLUG_CHARACTERS.sub("-", name.lower()).strip("-")


def version_row(
    entry: dict[str, Any],
    embedding: list[float],
    status: VersionStatus,
    clock: Clock,
) -> dict[str, Any]:
    """Write a knowledge version's row, reviewed by the seed.

    Args:
        entry: The version: `name`, `definition`, `explanation` and
            optionally `mechanism`, `indicators`, `limitations`, `aliases`,
            `components`, `applicability`, `examples`,
            `look_alike_questions` and, for a practice, `steps` and
            `not_when`.
        embedding: The embedding of its search text.
        status: Whether it goes in as a draft or published.
        clock: Tells when it was reviewed, and when it went live if it
            is published.

    Returns:
        The `knowledge_versions` columns, without its item and number.
    """
    return {
        "definition": entry["definition"].strip(),
        "explanation": entry["explanation"].strip(),
        "mechanism": (entry.get("mechanism") or "").strip() or None,
        "components": entry.get("components", []),
        "indicators": list(entry.get("indicators", [])),
        "applicability": entry.get("applicability", []),
        "limitations": list(entry.get("limitations", [])),
        "aliases": entry.get("aliases", []),
        "steps": entry.get("steps") or None,
        "not_when": entry.get("not_when") or None,
        "examples": entry.get("examples") or None,
        "look_alike_questions": entry.get("look_alike_questions") or None,
        "content": {},
        "search_text": search_text(entry),
        "embedding": embedding,
        "embedding_model": DEFAULT_MODEL,
        "status": status,
        "reviewed_by": SEED_REVIEWER,
        "reviewed_at": clock.now(),
        "published_at": clock.now() if status == VersionStatus.PUBLISHED else None,
    }


def search_text(item: dict[str, Any]) -> str:
    """Join what a knowledge version is searched by into one text.

    Args:
        item: The seed item: its name, aliases, definition, mechanism and
            indicators.

    Returns:
        Each part on its own line.
    """
    parts = [
        item["name"],
        *item.get("aliases", []),
        item["definition"],
        item.get("mechanism") or "",
        *item.get("indicators", []),
    ]
    return "\n".join(part.strip() for part in parts if part.strip())


def find_or_add_framework(connection: Connection, framework: dict[str, Any]) -> UUID:
    """Find a framework by slug, or add it.

    Args:
        connection: The open transaction.
        framework: The seed framework.

    Returns:
        Its ID.
    """
    found: UUID | None = connection.execute(
        select(frameworks.c.id).where(frameworks.c.slug == framework["slug"])
    ).scalar_one_or_none()
    if found is not None:
        return found
    added: UUID = connection.execute(
        insert(frameworks)
        .values(
            slug=framework["slug"],
            name=framework["name"],
            domain=framework["domain"],
            description=framework.get("description", "").strip(),
            purpose=framework.get("purpose", "").strip(),
            limitations=framework.get("limitations", "").strip(),
        )
        .returning(frameworks.c.id)
    ).scalar_one()
    return added


def find_or_add_source(connection: Connection, source: dict[str, Any]) -> UUID:
    """Find a source by DOI, or by URL when it has none, or add it.

    Args:
        connection: The open transaction.
        source: The seed source.

    Returns:
        Its ID.
    """
    doi = source.get("doi")
    match = sources.c.doi == doi if doi else sources.c.url == source["url"]
    found: UUID | None = connection.execute(
        select(sources.c.id).where(match)
    ).scalar_one_or_none()
    if found is not None:
        return found
    added: UUID = connection.execute(
        insert(sources)
        .values(
            title=source["title"].strip(),
            authors=source.get("authors", []),
            publication_year=source["publication_year"],
            type=source["type"],
            doi=doi,
            url=source["url"],
            publisher=source.get("publisher", ""),
            access_level=source.get("access_level", "unknown"),
        )
        .returning(sources.c.id)
    ).scalar_one()
    return added


def add_item(
    connection: Connection,
    item: dict[str, Any],
    framework_ids: dict[str, UUID],
    source_ids: dict[str, UUID],
    embedding: list[float],
    clock: Clock,
) -> None:
    """Add a knowledge item with its published version 1, claims and evidence.

    Args:
        connection: The open transaction.
        item: The seed item.
        framework_ids: The frameworks' IDs, by slug.
        source_ids: The sources' IDs, by their key in the seed.
        embedding: The embedding of the item's search text.
        clock: Tells when it was reviewed.
    """
    item_id = connection.execute(
        insert(knowledge_items)
        .values(
            framework_id=framework_ids.get(item.get("framework", "")),
            slug=item["slug"],
            name=item["name"],
            type=item["type"],
        )
        .returning(knowledge_items.c.id)
    ).scalar_one()
    version_id = connection.execute(
        insert(knowledge_versions)
        .values(
            knowledge_item_id=item_id,
            version=1,
            **version_row(item, embedding, VersionStatus.PUBLISHED, clock),
        )
        .returning(knowledge_versions.c.id)
    ).scalar_one()
    for claim in item["claims"]:
        claim_id = connection.execute(
            insert(knowledge_claims)
            .values(
                knowledge_version_id=version_id,
                type=claim["type"],
                statement=claim["statement"].strip(),
                epistemic_status=claim["epistemic_status"],
            )
            .returning(knowledge_claims.c.id)
        ).scalar_one()
        for evidence in claim["evidence"]:
            connection.execute(
                insert(claim_evidence).values(
                    claim_id=claim_id,
                    source_id=source_ids[evidence["source"]],
                    stance="supports",
                    source_locator=evidence["locator"],
                    evidence_summary=evidence["summary"],
                    review_status="reviewed",
                )
            )


def seed_knowledge_base(
    engine: Engine, seed_file: Path, embedder: Embedder, clock: Clock
) -> None:
    """Load the dev knowledge seed: frameworks, sources and published items.

    Safe to run on every start: frameworks and items are found by slug and
    sources by DOI or URL, and an item already there is left as it is. Each
    new item goes in with its version, claims and evidence in one
    transaction. Its search text is embedded as a passage.

    Args:
        engine: The database engine.
        seed_file: The YAML seed with `frameworks`, `sources` and `items`.
        embedder: Embeds each new item's search text.
        clock: Tells when the seed versions were reviewed.
    """
    seed = read_seed_yaml(seed_file)
    with engine.begin() as connection:
        framework_ids = {
            framework["slug"]: find_or_add_framework(connection, framework)
            for framework in seed["frameworks"]
        }
        source_ids = {
            source["key"]: find_or_add_source(connection, source)
            for source in seed["sources"]
        }
        existing = set(connection.execute(select(knowledge_items.c.slug)).scalars())
    new_items = [item for item in seed["items"] if item["slug"] not in existing]
    if not new_items:
        return
    embeddings = embedder.embed_passages([search_text(item) for item in new_items])
    for item, embedding in zip(new_items, embeddings, strict=True):
        with engine.begin() as connection:
            add_item(connection, item, framework_ids, source_ids, embedding, clock)


def add_knowledge_version(
    engine: Engine,
    entry: dict[str, Any],
    embedding: list[float],
    status: VersionStatus,
    clock: Clock,
) -> UUID:
    """Add the next version of a knowledge item, making the item if needed.

    The item is found by the slug made from the entry's name. Publishing a
    version retires the item's published one first, so at most one is
    published. Used by Evals to change the knowledge base the way the
    owner's pipeline does.

    Args:
        engine: The database engine.
        entry: The version: `name`, `definition`, `explanation` and
            optionally `mechanism`, `indicators`, `limitations` and the
            item's `type` (a mechanism if not given, used only when the
            item is made).
        embedding: The embedding of its search text.
        status: Whether it goes in as a draft or published.
        clock: Tells when it was reviewed.

    Returns:
        The new version's ID.
    """
    slug = slug_for(entry["name"])
    with engine.begin() as connection:
        item_id = connection.execute(
            select(knowledge_items.c.id).where(knowledge_items.c.slug == slug)
        ).scalar_one_or_none()
        if item_id is None:
            item_id = connection.execute(
                insert(knowledge_items)
                .values(
                    slug=slug,
                    name=entry["name"],
                    type=entry.get("type", DEFAULT_ADDED_TYPE),
                )
                .returning(knowledge_items.c.id)
            ).scalar_one()
        latest = connection.execute(
            select(func.max(knowledge_versions.c.version)).where(
                knowledge_versions.c.knowledge_item_id == item_id
            )
        ).scalar_one()
        if status == VersionStatus.PUBLISHED:
            connection.execute(
                update(knowledge_versions)
                .where(
                    knowledge_versions.c.knowledge_item_id == item_id,
                    knowledge_versions.c.status == VersionStatus.PUBLISHED,
                )
                .values(status=VersionStatus.RETIRED)
            )
        version_id: UUID = connection.execute(
            insert(knowledge_versions)
            .values(
                knowledge_item_id=item_id,
                version=(latest or 0) + 1,
                **version_row(entry, embedding, status, clock),
            )
            .returning(knowledge_versions.c.id)
        ).scalar_one()
    return version_id
