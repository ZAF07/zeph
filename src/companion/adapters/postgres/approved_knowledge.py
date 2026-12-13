import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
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
    knowledge_links,
    knowledge_versions,
    sources,
)
from companion.core.models import KnowledgeLinkKind, KnowledgeType
from companion.core.ports import Embedder

FILE_HASH_KEY = "pipeline_file_hash"
APPROVAL_KEY = "approval"
FRAMEWORKS_FILE_NAME = "frameworks.json"
ITEMS_DIR_NAME = "items"
FRAMEWORK_TEXT_FIELDS = ("description", "purpose", "limitations")
LOCK_STATEMENT = text("SELECT pg_advisory_xact_lock(hashtext('approved_knowledge'))")
LINKS_KEY = "links"
TYPED_FIELDS = (
    "origins",
    "reflection_questions",
    "misreadings",
    "steps",
    "dose",
    "signs_its_working",
    "obstacles",
    "not_when",
    "examples",
    "look_alike_questions",
)
LINKING_TYPE = {
    KnowledgeLinkKind.PAIRS_WITH: KnowledgeType.CONCEPT,
    KnowledgeLinkKind.TARGETS: KnowledgeType.PRACTICE,
}
LINKED_TO_TYPES = (KnowledgeType.CONSTRUCT, KnowledgeType.MECHANISM)


class KnowledgeLinkError(ValueError):
    """Raised when an item's link can't be written: unknown slug or wrong type."""


@dataclass(frozen=True)
class LoadOutcome:
    """What loading one item did.

    Attributes:
        slug: The item's slug.
        action: What happened: "added", "replaced", "published" or "unchanged".
        version: The version number it holds.
    """

    slug: str
    action: str
    version: int


@dataclass(frozen=True)
class KnownVersion:
    """A version already in the database, as the loader needs it.

    Attributes:
        id: The version's ID.
        version: Its number.
        status: draft, published or retired.
        file_hash: The fingerprint of the file it came from, or None if it
            didn't come from the pipeline.
    """

    id: UUID
    version: int
    status: str
    file_hash: str | None


def file_hash(item: dict[str, Any]) -> str:
    """Fingerprint an item's content, so the same content is never added twice.

    The approval is left out, so a draft and the approved file it became
    have the same fingerprint.

    Args:
        item: The parsed item JSON.

    Returns:
        The SHA-256 of its canonical JSON, without the approval.
    """
    content = {key: value for key, value in item.items() if key != APPROVAL_KEY}
    canonical = json.dumps(content, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def version_search_text(item: dict[str, Any]) -> str:
    """Join what the version is searched by, the same way the dev seed does.

    That is its name, aliases, definition, mechanism and indicators.

    Args:
        item: The parsed item JSON.

    Returns:
        The search text.
    """
    return search_text({"name": item["item"]["name"], **item["version"]})


def load_approved_knowledge(
    engine: Engine, folder: Path, embedder: Embedder
) -> list[LoadOutcome]:
    """Load the owner's approved knowledge: frameworks, then each item.

    Run on every start, in every environment. Frameworks are synced from
    `frameworks.json`. Each item in `items/` that isn't loaded yet goes in
    as the next published version, retiring the old one, in its own
    transaction. Then each item's links are written, so two new items can
    link whatever their file order. A link to a slug that is neither in the
    folder nor in the database, or between types it can't join, is refused
    before anything is written. Safe to run again and from several backends
    at once.

    Args:
        engine: The database.
        folder: The approved knowledge folder, with `frameworks.json` and
            `items/<slug>.json`.
        embedder: Embeds each new version's search text as a passage.

    Returns:
        What happened to each item, in file name order.

    Raises:
        KnowledgeLinkError: If an item links a slug that doesn't exist, or
            an item of a type the link can't join.
    """
    framework_blocks = json.loads((folder / FRAMEWORKS_FILE_NAME).read_text("utf-8"))
    sync_frameworks(engine, framework_blocks)
    item_files = sorted((folder / ITEMS_DIR_NAME).glob("*.json"))
    items = [json.loads(path.read_text("utf-8")) for path in item_files]
    refuse_links_that_cannot_be_written(engine, items)
    outcomes = [load_approved_item(engine, item, embedder) for item in items]
    with engine.begin() as connection:
        connection.execute(LOCK_STATEMENT)
        for item in items:
            write_links(connection, item)
    return outcomes


def linked_slugs(item: dict[str, Any]) -> list[tuple[KnowledgeLinkKind, str]]:
    """List the links an item JSON asks for.

    Args:
        item: The parsed item JSON; its `links` block holds `pairs_with`
            and `targets`, each a list of slugs.

    Returns:
        Each link's kind and the slug it points to.
    """
    links = item.get(LINKS_KEY) or {}
    return [(kind, slug) for kind in KnowledgeLinkKind for slug in links.get(kind, [])]


def link_refusals(item: dict[str, Any], item_types: Mapping[str, str]) -> list[str]:
    """Say why each of an item's links that can't be written is refused.

    A concept may pair with, and a practice may target, a construct or
    mechanism that exists; nothing else.

    Args:
        item: The parsed item JSON.
        item_types: The type of every item that exists or is about to, by
            slug, this item included.

    Returns:
        One line per refused link; empty when every link can be written.
    """
    slug = item["item"]["slug"]
    item_type = item_types[slug]
    refusals: list[str] = []
    for kind, linked_slug in linked_slugs(item):
        if linked_slug not in item_types:
            refusals.append(
                f"'{slug}' links '{linked_slug}' ({kind.value}), which doesn't exist."
            )
        elif (
            item_type != LINKING_TYPE[kind]
            or item_types[linked_slug] not in LINKED_TO_TYPES
        ):
            refusals.append(
                f"'{slug}' ({item_type}) can't link '{linked_slug}' "
                f"({item_types[linked_slug]}) with {kind.value}: only a "
                f"{LINKING_TYPE[kind].value} may, and only to a construct or "
                "mechanism."
            )
    return refusals


def refuse_links_that_cannot_be_written(
    engine: Engine, items: list[dict[str, Any]]
) -> None:
    """Refuse the whole load if any item has a link that can't be written.

    Checked before anything is written, against the items in the database
    and the ones about to be loaded, each with the type its file gives it.

    Args:
        engine: The database.
        items: Every approved item JSON about to be loaded.

    Raises:
        KnowledgeLinkError: Naming each refused link.
    """
    with engine.connect() as connection:
        item_types = {
            row.slug: row.type
            for row in connection.execute(
                select(knowledge_items.c.slug, knowledge_items.c.type)
            )
        }
    item_types.update((item["item"]["slug"], item["item"]["type"]) for item in items)
    refusals = [
        refusal for item in items for refusal in link_refusals(item, item_types)
    ]
    if refusals:
        raise KnowledgeLinkError(
            "Approved knowledge has links that can't be written; nothing was "
            "loaded: " + " ".join(refusals)
        )


def write_links(connection: Connection, item: dict[str, Any]) -> None:
    """Make an item's links in the database the ones its JSON asks for.

    Nothing is written when they are the same already.

    Args:
        connection: The open transaction.
        item: The parsed item JSON, whose item is in the database.

    Raises:
        KnowledgeLinkError: If a linked slug isn't in the database, or the
            link joins types it can't.
    """
    slug = item["item"]["slug"]
    wanted_slugs = linked_slugs(item)
    stored_items = {
        row.slug: row
        for row in connection.execute(
            select(
                knowledge_items.c.id, knowledge_items.c.slug, knowledge_items.c.type
            ).where(
                knowledge_items.c.slug.in_(
                    [slug, *(linked for _, linked in wanted_slugs)]
                )
            )
        )
    }
    refusals = link_refusals(
        item, {stored.slug: stored.type for stored in stored_items.values()}
    )
    if refusals:
        raise KnowledgeLinkError(" ".join(refusals))
    item_id = stored_items[slug].id
    wanted = {(stored_items[linked].id, kind.value) for kind, linked in wanted_slugs}
    stored_links = {
        (row.to_item_id, row.kind)
        for row in connection.execute(
            select(knowledge_links.c.to_item_id, knowledge_links.c.kind).where(
                knowledge_links.c.from_item_id == item_id
            )
        )
    }
    if stored_links == wanted:
        return
    connection.execute(
        delete(knowledge_links).where(knowledge_links.c.from_item_id == item_id)
    )
    if wanted:
        connection.execute(
            insert(knowledge_links),
            [
                {"from_item_id": item_id, "to_item_id": linked_id, "kind": kind}
                for linked_id, kind in sorted(wanted, key=str)
            ],
        )


def load_approved_item(
    engine: Engine, item: dict[str, Any], embedder: Embedder
) -> LoadOutcome:
    """Publish one approved item, unless its exact content is published already.

    If the same content is a draft, that draft is published. Otherwise it is
    added as the next version and published; an earlier pipeline draft in
    the way is removed. The old published version is retired first, and the
    item then takes the file's type, so an approved file can retype an item.

    Args:
        engine: The database.
        item: The approved item JSON, with its `approval`.
        embedder: Embeds the search text as a passage.

    Returns:
        What was done.
    """
    slug = item["item"]["slug"]
    fingerprint = file_hash(item)
    reviewer = item[APPROVAL_KEY]["approved_by"]
    reviewed_at = datetime.fromisoformat(item[APPROVAL_KEY]["approved_at"])
    with engine.connect() as connection:
        already = matching_version(connection, slug, fingerprint)
    if already is not None and already.status == VersionStatus.PUBLISHED:
        return LoadOutcome(slug, "unchanged", already.version)
    search = version_search_text(item)
    [embedding] = embedder.embed_passages([search])
    with engine.begin() as connection:
        connection.execute(LOCK_STATEMENT)
        framework_id = find_or_add_framework(connection, item["framework"])
        item_id = find_or_add_item(connection, item["item"], framework_id)
        versions = known_versions(connection, item_id)
        same = next((v for v in versions if v.file_hash == fingerprint), None)
        if same is not None and same.status == VersionStatus.PUBLISHED:
            return LoadOutcome(slug, "unchanged", same.version)
        if same is not None and same.status == VersionStatus.DRAFT:
            publish_version(connection, item_id, same.id, reviewer, reviewed_at)
            return LoadOutcome(slug, "published", same.version)
        latest = versions[-1] if versions else None
        number = (latest.version if latest else 0) + 1
        if latest and latest.status == VersionStatus.DRAFT and latest.file_hash:
            remove_version(connection, latest.id)
            number = latest.version
        retire_published(connection, item_id)
        retype_item(connection, item_id, item["item"]["type"])
        version_id = add_version(
            connection,
            item,
            item_id,
            number,
            search,
            embedding,
            VersionStatus.PUBLISHED,
            reviewer,
            reviewed_at,
        )
        source_ids = add_sources(connection, item["sources"])
        add_claims(connection, item["claims"], version_id, source_ids, "reviewed")
    return LoadOutcome(slug, "added", number)


def matching_version(
    connection: Connection, slug: str, fingerprint: str
) -> KnownVersion | None:
    """Find a version of an item that came from exactly this content.

    Args:
        connection: An open connection.
        slug: The item's slug.
        fingerprint: The content's fingerprint.

    Returns:
        The version, or None if there is none.
    """
    item_id = connection.execute(
        select(knowledge_items.c.id).where(knowledge_items.c.slug == slug)
    ).scalar_one_or_none()
    if item_id is None:
        return None
    return next(
        (v for v in known_versions(connection, item_id) if v.file_hash == fingerprint),
        None,
    )


def known_versions(connection: Connection, item_id: UUID) -> list[KnownVersion]:
    """List an item's versions, oldest first.

    Args:
        connection: An open connection.
        item_id: The knowledge item.

    Returns:
        Its versions with status and file fingerprint.
    """
    rows = connection.execute(
        select(
            knowledge_versions.c.id,
            knowledge_versions.c.version,
            knowledge_versions.c.status,
            knowledge_versions.c.content[FILE_HASH_KEY].astext.label("file_hash"),
        )
        .where(knowledge_versions.c.knowledge_item_id == item_id)
        .order_by(knowledge_versions.c.version)
    ).all()
    return [
        KnownVersion(row.id, row.version, row.status, row.file_hash) for row in rows
    ]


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


def retype_item(connection: Connection, item_id: UUID, item_type: str) -> None:
    """Give an item the type its approved file states, if it differs.

    Run after the old published version is retired: the database refuses a
    type that a draft or published version's fields don't fit.

    Args:
        connection: The open transaction.
        item_id: The knowledge item.
        item_type: The type in the approved file.
    """
    connection.execute(
        update(knowledge_items)
        .where(knowledge_items.c.id == item_id, knowledge_items.c.type != item_type)
        .values(type=item_type)
    )


def add_sources(
    connection: Connection, source_blocks: list[dict[str, Any]]
) -> dict[str, UUID]:
    """Find or add each source.

    Args:
        connection: The open transaction.
        source_blocks: The JSON's `sources`.

    Returns:
        Source IDs by the JSON's source key.
    """
    return {
        source["key"]: find_or_add_source(connection, source)
        for source in source_blocks
    }


def find_or_add_source(connection: Connection, source: dict[str, Any]) -> UUID:
    """Find a source by DOI, or by URL when it has none, or add it.

    DOIs are matched ignoring case, so a source an older seed stored with
    capitals is reused rather than added a second time. A found source takes
    the approved file's author names, so a corrected name reaches a database
    that already holds the source.

    Args:
        connection: The open transaction.
        source: One entry of the JSON's `sources`.

    Returns:
        Its ID.
    """
    doi = (source.get("doi") or "").lower() or None
    match = func.lower(sources.c.doi) == doi if doi else sources.c.url == source["url"]
    found: UUID | None = connection.execute(
        select(sources.c.id).where(match)
    ).scalar_one_or_none()
    if found is not None:
        if source.get("authors"):
            connection.execute(
                update(sources)
                .where(sources.c.id == found, sources.c.authors != source["authors"])
                .values(authors=source["authors"])
            )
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


def add_version(
    connection: Connection,
    item: dict[str, Any],
    item_id: UUID,
    number: int,
    search: str,
    embedding: list[float],
    status: VersionStatus,
    reviewer: str | None,
    reviewed_at: datetime | None,
) -> UUID:
    """Insert one version of an item, with the per-type fields it carries.

    Args:
        connection: The open transaction.
        item: The parsed item JSON.
        item_id: The knowledge item.
        number: The version number.
        search: Its search text.
        embedding: The embedding of the search text.
        status: Draft or published.
        reviewer: Who reviewed it, or None for a draft.
        reviewed_at: When it was reviewed, or None for a draft.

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
            content={**version.get("content", {}), FILE_HASH_KEY: file_hash(item)},
            **{field: version.get(field) for field in TYPED_FIELDS},
            search_text=search,
            embedding=embedding,
            embedding_model=DEFAULT_MODEL,
            status=status,
            reviewed_by=reviewer,
            reviewed_at=reviewed_at,
            published_at=func.now() if status == VersionStatus.PUBLISHED else None,
        )
        .returning(knowledge_versions.c.id)
    ).scalar_one()
    return version_id


def add_claims(
    connection: Connection,
    claims: list[dict[str, Any]],
    version_id: UUID,
    source_ids: dict[str, UUID],
    review_status: str,
) -> None:
    """Insert a version's claims and their evidence.

    Args:
        connection: The open transaction.
        claims: The JSON's `claims`.
        version_id: The version.
        source_ids: Source IDs by the JSON's source key.
        review_status: The evidence's review status: "unreviewed" for a
            draft, "reviewed" once approved.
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
                fact_check_id=claim.get("fact_check_id") or "",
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
                    review_status=review_status,
                )
            )


def remove_version(connection: Connection, version_id: UUID) -> None:
    """Delete a draft version; its claims and evidence go with it.

    Args:
        connection: The open transaction.
        version_id: The draft.
    """
    connection.execute(
        delete(knowledge_versions).where(knowledge_versions.c.id == version_id)
    )


def retire_published(connection: Connection, item_id: UUID) -> None:
    """Retire an item's published version, if it has one.

    Must run before another version is published: the database allows one
    published version per item and checks it on every statement.

    Args:
        connection: The open transaction.
        item_id: The knowledge item.
    """
    connection.execute(
        update(knowledge_versions)
        .where(
            knowledge_versions.c.knowledge_item_id == item_id,
            knowledge_versions.c.status == VersionStatus.PUBLISHED,
        )
        .values(status=VersionStatus.RETIRED)
    )


def publish_version(
    connection: Connection,
    item_id: UUID,
    version_id: UUID,
    reviewer: str,
    reviewed_at: datetime,
) -> None:
    """Publish a draft: retire the old published version, then mark it reviewed.

    It goes live now, by the database's clock.

    Its evidence is marked reviewed too.

    Args:
        connection: The open transaction.
        item_id: The knowledge item.
        version_id: The draft to publish.
        reviewer: Who approved it.
        reviewed_at: When.
    """
    retire_published(connection, item_id)
    connection.execute(
        update(knowledge_versions)
        .where(knowledge_versions.c.id == version_id)
        .values(
            status=VersionStatus.PUBLISHED,
            reviewed_by=reviewer,
            reviewed_at=reviewed_at,
            published_at=func.now(),
        )
    )
    connection.execute(
        update(claim_evidence)
        .where(
            claim_evidence.c.claim_id.in_(
                select(knowledge_claims.c.id).where(
                    knowledge_claims.c.knowledge_version_id == version_id
                )
            )
        )
        .values(review_status="reviewed")
    )


def sync_frameworks(
    engine: Engine, framework_blocks: list[dict[str, Any]]
) -> list[tuple[str, str]]:
    """Bring the frameworks table in line with `frameworks.json`.

    A framework found by slug gets the file's description, purpose and
    limitations (the owner allowed this for seeded frameworks too); its
    slug, name and domain are left alone. A missing one is added.

    Args:
        engine: The database.
        framework_blocks: The entries of `frameworks.json`.

    Returns:
        Each slug with "added", "updated" or "unchanged".
    """
    outcomes: list[tuple[str, str]] = []
    with engine.begin() as connection:
        connection.execute(LOCK_STATEMENT)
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
