import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, delete, func, insert, select, text, update

from companion.adapters.fastembed.embedder import DEFAULT_MODEL
from companion.adapters.postgres.knowledge_base_seed import (
    VersionStatus,
    find_or_add_framework,
    search_text,
)
from companion.adapters.postgres.tables import (
    claim_evidence,
    frameworks,
    knowledge_claims,
    knowledge_items,
    knowledge_versions,
    sources,
)
from companion.core.ports import Embedder

FILE_HASH_KEY = "pipeline_file_hash"
EMBEDDING_WIDTH = 384


class PublishError(Exception):
    """Raised when an item has no draft that can be published."""


@dataclass(frozen=True)
class LoadOutcome:
    """What loading one item did.

    Attributes:
        slug: The item's slug.
        action: "added", "replaced" (an earlier pipeline draft) or
            "unchanged" (this exact file is already loaded).
        version: The version number it holds.
    """

    slug: str
    action: str
    version: int


def file_hash(item: dict[str, Any]) -> str:
    """Fingerprint an item JSON, so loading the same file twice adds nothing.

    Args:
        item: The parsed `item.json`.

    Returns:
        The SHA-256 of its canonical JSON.
    """
    canonical = json.dumps(item, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def version_search_text(item: dict[str, Any]) -> str:
    """Join what the version is searched by, the same way the app's seed does.

    That is its name, aliases, definition, mechanism and indicators.

    Args:
        item: The parsed `item.json`.

    Returns:
        The search text.
    """
    return search_text({"name": item["item"]["name"], **item["version"]})


def load_item(engine: Engine, item: dict[str, Any], embedder: Embedder) -> LoadOutcome:
    """Load one reviewed item JSON into the knowledge tables as a draft.

    All in one transaction: framework and sources (found by slug, DOI or URL,
    else added), the item (found by slug, else added), then a new draft
    version with its claims and evidence. Existing frameworks, items,
    sources and published versions are never changed. If this exact file
    was loaded before, nothing is added. If the item's latest version is an
    earlier pipeline draft, that draft is replaced in place.

    Args:
        engine: The local database.
        item: The parsed, linted `item.json`.
        embedder: Embeds the search text as a passage (fastembed, BGE small).

    Returns:
        What was done.
    """
    slug = item["item"]["slug"]
    fingerprint = file_hash(item)
    search = version_search_text(item)
    with engine.begin() as connection:
        framework_id = find_or_add_framework(connection, item["framework"])
        item_id = find_or_add_item(connection, item["item"], framework_id)
        versions = connection.execute(
            select(
                knowledge_versions.c.id,
                knowledge_versions.c.version,
                knowledge_versions.c.status,
                knowledge_versions.c.content[FILE_HASH_KEY].astext.label("file_hash"),
            )
            .where(knowledge_versions.c.knowledge_item_id == item_id)
            .order_by(knowledge_versions.c.version)
        ).all()
        for row in versions:
            if row.file_hash == fingerprint:
                return LoadOutcome(slug, "unchanged", row.version)
        latest = versions[-1] if versions else None
        action = "added"
        number = (latest.version if latest else 0) + 1
        if (
            latest
            and latest.status == VersionStatus.DRAFT
            and latest.file_hash is not None
        ):
            connection.execute(
                delete(knowledge_versions).where(knowledge_versions.c.id == latest.id)
            )
            action, number = "replaced", latest.version
        source_ids = {
            source["key"]: find_or_add_source(connection, source)
            for source in item["sources"]
        }
        [embedding] = embedder.embed_passages([search])
        version_id = add_draft_version(
            connection, item, item_id, number, search, embedding, fingerprint
        )
        add_claims(connection, item["claims"], version_id, source_ids)
    return LoadOutcome(slug, action, number)


def find_or_add_item(
    connection: Connection, knowledge_item: dict[str, Any], framework_id: UUID
) -> UUID:
    """Find a knowledge item by slug, or add it.

    Args:
        connection: The open transaction.
        knowledge_item: The JSON's `item` block: slug, name, type.
        framework_id: Its framework, used only when it is added.

    Returns:
        Its ID.
    """
    found: UUID | None = connection.execute(
        select(knowledge_items.c.id).where(
            knowledge_items.c.slug == knowledge_item["slug"]
        )
    ).scalar_one_or_none()
    if found is not None:
        return found
    added: UUID = connection.execute(
        insert(knowledge_items)
        .values(
            framework_id=framework_id,
            slug=knowledge_item["slug"],
            name=knowledge_item["name"],
            type=knowledge_item["type"],
        )
        .returning(knowledge_items.c.id)
    ).scalar_one()
    return added


def find_or_add_source(connection: Connection, source: dict[str, Any]) -> UUID:
    """Find a source by DOI, or by URL when it has none, or add it.

    Args:
        connection: The open transaction.
        source: One entry of the JSON's `sources`.

    Returns:
        Its ID.
    """
    doi = (source.get("doi") or "").lower() or None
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
            publication_status=source.get("publication_status", "published"),
            metadata=source.get("metadata", {}),
        )
        .returning(sources.c.id)
    ).scalar_one()
    return added


def add_draft_version(
    connection: Connection,
    item: dict[str, Any],
    item_id: UUID,
    number: int,
    search: str,
    embedding: list[float],
    fingerprint: str,
) -> UUID:
    """Insert the item's version as a draft, unreviewed.

    Args:
        connection: The open transaction.
        item: The parsed `item.json`.
        item_id: The knowledge item.
        number: The version number.
        search: Its search text.
        embedding: The embedding of the search text.
        fingerprint: The file's hash, kept in `content` to spot re-runs.

    Returns:
        The new version's ID.
    """
    version = item["version"]
    version_id: UUID = connection.execute(
        insert(knowledge_versions)
        .values(
            knowledge_item_id=item_id,
            version=number,
            definition=version["definition"].strip(),
            explanation=version["explanation"].strip(),
            mechanism=(version.get("mechanism") or "").strip() or None,
            components=version.get("components", []),
            indicators=version["indicators"],
            applicability=version.get("applicability", []),
            limitations=version["limitations"],
            aliases=version.get("aliases", []),
            content={**version.get("content", {}), FILE_HASH_KEY: fingerprint},
            search_text=search,
            embedding=embedding,
            embedding_model=DEFAULT_MODEL,
            status=VersionStatus.DRAFT,
        )
        .returning(knowledge_versions.c.id)
    ).scalar_one()
    return version_id


def add_claims(
    connection: Connection,
    claims: list[dict[str, Any]],
    version_id: UUID,
    source_ids: dict[str, UUID],
) -> None:
    """Insert the version's claims and their evidence, evidence unreviewed.

    Args:
        connection: The open transaction.
        claims: The JSON's `claims`.
        version_id: The draft version.
        source_ids: Source IDs by the JSON's source key.
    """
    for claim in claims:
        claim_id = connection.execute(
            insert(knowledge_claims)
            .values(
                knowledge_version_id=version_id,
                type=claim["type"],
                statement=claim["statement"].strip(),
                scope=claim.get("scope", ""),
                epistemic_status=claim["epistemic_status"],
                limitations=claim.get("limitations", []),
            )
            .returning(knowledge_claims.c.id)
        ).scalar_one()
        for evidence in claim["evidence"]:
            connection.execute(
                insert(claim_evidence).values(
                    claim_id=claim_id,
                    source_id=source_ids[evidence["source"]],
                    stance=evidence["stance"],
                    source_locator=evidence["source_locator"],
                    evidence_summary=evidence.get("evidence_summary", ""),
                    source_excerpt=evidence.get("source_excerpt") or None,
                    review_status="unreviewed",
                )
            )


def publish_item(engine: Engine, slug: str, reviewer: str, now: datetime) -> int:
    """Publish an item's latest draft, retiring its published version first.

    The order matters: the database allows one published version per item
    and checks it on every statement. The draft's evidence is marked
    reviewed.

    Args:
        engine: The local database.
        slug: The item's slug.
        reviewer: Who reviewed it, kept in `reviewed_by`.
        now: When it was reviewed.

    Returns:
        The version number now published.

    Raises:
        PublishError: When the item is missing or its latest version is not
            a draft.
    """
    with engine.begin() as connection:
        item_id = connection.execute(
            select(knowledge_items.c.id).where(knowledge_items.c.slug == slug)
        ).scalar_one_or_none()
        if item_id is None:
            raise PublishError(f"No knowledge item '{slug}'.")
        latest = connection.execute(
            select(
                knowledge_versions.c.id,
                knowledge_versions.c.version,
                knowledge_versions.c.status,
            )
            .where(knowledge_versions.c.knowledge_item_id == item_id)
            .order_by(knowledge_versions.c.version.desc())
            .limit(1)
        ).one()
        if latest.status != VersionStatus.DRAFT:
            raise PublishError(
                f"'{slug}' v{latest.version} is {latest.status}, not a draft."
            )
        connection.execute(
            update(knowledge_versions)
            .where(
                knowledge_versions.c.knowledge_item_id == item_id,
                knowledge_versions.c.status == VersionStatus.PUBLISHED,
            )
            .values(status=VersionStatus.RETIRED)
        )
        connection.execute(
            update(knowledge_versions)
            .where(knowledge_versions.c.id == latest.id)
            .values(
                status=VersionStatus.PUBLISHED, reviewed_by=reviewer, reviewed_at=now
            )
        )
        connection.execute(
            update(claim_evidence)
            .where(
                claim_evidence.c.claim_id.in_(
                    select(knowledge_claims.c.id).where(
                        knowledge_claims.c.knowledge_version_id == latest.id
                    )
                )
            )
            .values(review_status="reviewed")
        )
    version: int = latest.version
    return version


FRAMEWORK_TEXT_FIELDS = ("description", "purpose", "limitations")


def update_frameworks(
    engine: Engine, framework_blocks: list[dict[str, Any]]
) -> list[tuple[str, str]]:
    """Bring the frameworks table in line with `frameworks.json`.

    A framework found by slug gets the file's description, purpose and
    limitations (the owner allowed this for seeded frameworks too); its
    slug, name and domain are left alone. A missing one is added. All in
    one transaction.

    Args:
        engine: The local database.
        framework_blocks: The entries of `frameworks.json`.

    Returns:
        Each slug with "added", "updated" or "unchanged".
    """
    outcomes: list[tuple[str, str]] = []
    with engine.begin() as connection:
        for block in framework_blocks:
            current = connection.execute(
                select(*(frameworks.c[name] for name in FRAMEWORK_TEXT_FIELDS)).where(
                    frameworks.c.slug == block["slug"]
                )
            ).one_or_none()
            if current is None:
                find_or_add_framework(connection, block)
                outcomes.append((block["slug"], "added"))
                continue
            wanted = {name: block[name].strip() for name in FRAMEWORK_TEXT_FIELDS}
            if current._asdict() == wanted:
                outcomes.append((block["slug"], "unchanged"))
                continue
            connection.execute(
                update(frameworks)
                .where(frameworks.c.slug == block["slug"])
                .values(**wanted, updated_at=func.now())
            )
            outcomes.append((block["slug"], "updated"))
    return outcomes


FINAL_CHECKS = {
    "published versions breaking a rule (384-wide embedding, 3+ indicators, "
    "1+ limitation, reviewed_at set)": """
        SELECT count(*) FROM knowledge_versions
        WHERE status = 'published' AND (
            vector_dims(embedding) <> :width
            OR jsonb_array_length(indicators) < 3
            OR cardinality(limitations) < 1
            OR reviewed_at IS NULL)""",
    "drafts without a 384-wide embedding": """
        SELECT count(*) FROM knowledge_versions
        WHERE status = 'draft' AND vector_dims(embedding) <> :width""",
    "claims without a 'supports' evidence row": """
        SELECT count(*) FROM knowledge_claims c
        WHERE NOT EXISTS (SELECT 1 FROM claim_evidence e
                          WHERE e.claim_id = c.id AND e.stance = 'supports')""",
    "items with 2+ published versions": """
        SELECT count(*) FROM (SELECT knowledge_item_id FROM knowledge_versions
            WHERE status = 'published' GROUP BY knowledge_item_id
            HAVING count(*) > 1) twice""",
    "duplicate item slugs": """
        SELECT count(*) FROM (SELECT slug FROM knowledge_items
            GROUP BY slug HAVING count(*) > 1) d""",
    "duplicate source DOIs": """
        SELECT count(*) FROM (SELECT lower(doi) FROM sources WHERE doi IS NOT NULL
            GROUP BY lower(doi) HAVING count(*) > 1) d""",
}
COUNTED_TABLES = (
    "frameworks",
    "knowledge_items",
    "knowledge_versions",
    "knowledge_claims",
    "claim_evidence",
    "sources",
)


def final_checks(engine: Engine) -> tuple[bool, list[str]]:
    """Run the knowledge pipeline note's checks and count each table.

    Args:
        engine: The local database.

    Returns:
        Whether every check found nothing wrong, and the report lines.
    """
    lines: list[str] = []
    passed = True
    with engine.connect() as connection:
        for name, query in FINAL_CHECKS.items():
            found = connection.execute(
                text(query), {"width": EMBEDDING_WIDTH}
            ).scalar_one()
            passed = passed and found == 0
            lines.append(f"{'OK  ' if found == 0 else 'FAIL'}  {found} {name}")
        for table in COUNTED_TABLES:
            count = connection.execute(
                text(f"SELECT count(*) FROM {table}")
            ).scalar_one()
            lines.append(f"      {table}: {count}")
        by_status = connection.execute(
            text(
                "SELECT status, count(*) FROM knowledge_versions "
                "GROUP BY status ORDER BY status"
            )
        ).all()
        lines.append(
            "      versions by status: "
            + ", ".join(f"{status} {count}" for status, count in by_status)
        )
    return passed, lines
