from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.approved_knowledge import (
    LoadOutcome,
    add_claims,
    add_sources,
    add_version,
    file_hash,
    find_or_add_item,
    known_versions,
    remove_version,
    version_search_text,
    write_links,
)
from companion.adapters.postgres.knowledge_base_seed import (
    VersionStatus,
    find_or_add_framework,
)
from companion.core.ports import Embedder

EMBEDDING_WIDTH = 384


class ItemTypeChangedError(ValueError):
    """Raised when a draft's type differs from its item's type in the database."""


def load_item(engine: Engine, item: dict[str, Any], embedder: Embedder) -> LoadOutcome:
    """Load one item JSON into the local database as a draft, to try it out.

    Drafts are hidden from Zeph and never reach production; approving an
    item (`./kp approve`) is what publishes it. All in one transaction:
    framework, item and sources are found or added, then a new draft
    version with its claims and unreviewed evidence. If this exact content
    is loaded already, nothing is added. If the item's latest version is an
    earlier pipeline draft, that draft is replaced in place.

    Args:
        engine: The local database.
        item: The parsed, linted `item.json`.
        embedder: Embeds the search text as a passage (fastembed, BGE small).

    Returns:
        What was done.

    Raises:
        ItemTypeChangedError: If the file gives the item another type than
            the database holds; only an approval retypes an item.
    """
    slug = item["item"]["slug"]
    fingerprint = file_hash(item)
    search = version_search_text(item)
    with engine.begin() as connection:
        framework_id = find_or_add_framework(connection, item["framework"])
        item_id = find_or_add_item(connection, item["item"], framework_id)
        stored_type = connection.execute(
            text("SELECT type FROM knowledge_items WHERE id = :id"), {"id": item_id}
        ).scalar_one()
        if stored_type != item["item"]["type"]:
            raise ItemTypeChangedError(
                f"'{slug}' is a {stored_type} in the database and a "
                f"{item['item']['type']} in its file. A draft can't change an "
                "item's type; approve the item to retype it."
            )
        versions = known_versions(connection, item_id)
        for known in versions:
            if known.file_hash == fingerprint:
                return LoadOutcome(slug, "unchanged", known.version)
        latest = versions[-1] if versions else None
        action = "added"
        number = (latest.version if latest else 0) + 1
        if latest and latest.status == VersionStatus.DRAFT and latest.file_hash:
            remove_version(connection, latest.id)
            action, number = "replaced", latest.version
        [embedding] = embedder.embed_passages([search])
        version_id = add_version(
            connection,
            item,
            item_id,
            number,
            search,
            embedding,
            VersionStatus.DRAFT,
            None,
            None,
        )
        source_ids = add_sources(connection, item["sources"])
        add_claims(connection, item["claims"], version_id, source_ids, "unreviewed")
    return LoadOutcome(slug, action, number)


def load_links(engine: Engine, items: list[dict[str, Any]]) -> None:
    """Write the links of items already loaded, so they can link each other.

    Links are between items, not versions, so a draft's links replace its
    item's links at once (local database only).

    Args:
        engine: The local database.
        items: The parsed item JSONs, each loaded with `load_item`.

    Raises:
        KnowledgeLinkError: If a link names an item that isn't in the
            database, or joins types it can't. No link is written then.
    """
    with engine.begin() as connection:
        for item in items:
            write_links(connection, item)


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
    "knowledge_links",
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
