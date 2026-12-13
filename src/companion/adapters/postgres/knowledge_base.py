import re
from collections import defaultdict
from collections.abc import Collection, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Connection, Row, Select, case, func, literal, select

from companion.adapters.postgres.knowledge_base_seed import VersionStatus
from companion.adapters.postgres.tables import (
    claim_evidence,
    frameworks,
    knowledge_claims,
    knowledge_items,
    knowledge_links,
    knowledge_versions,
    sources,
)
from companion.core.models import (
    KNOWLEDGE_FIT_FIELDS,
    KnowledgeClaim,
    KnowledgeComponent,
    KnowledgeEntry,
    KnowledgeExample,
    KnowledgeLinkKind,
    KnowledgeMisreading,
    KnowledgeNotWhen,
    KnowledgeOrigin,
    KnowledgeType,
    LookAlikeQuestion,
    PracticeDose,
    PracticeObstacle,
    PracticeStep,
    ReflectionQuestion,
)

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database

SEARCH_LANGUAGE = "english"
WORD = re.compile(r"[a-z0-9]+")
MIN_SHARED_WORDS = 2


def published_versions(types: Collection[KnowledgeType] | None = None) -> Select[Any]:
    """Select the published versions of active knowledge items.

    Args:
        types: The only knowledge types to select; None for every type.

    Returns:
        The query, with each version's item name and type and its
        framework's name, description, purpose and limitations.
    """
    query = (
        select(
            knowledge_versions.c.id,
            knowledge_versions.c.version,
            knowledge_versions.c.definition,
            knowledge_versions.c.explanation,
            knowledge_versions.c.mechanism,
            knowledge_versions.c.limitations,
            knowledge_versions.c.applicability,
            knowledge_versions.c.indicators,
            knowledge_versions.c.components,
            knowledge_versions.c.origins,
            knowledge_versions.c.reflection_questions,
            knowledge_versions.c.misreadings,
            knowledge_versions.c.steps,
            knowledge_versions.c.dose,
            knowledge_versions.c.signs_its_working,
            knowledge_versions.c.obstacles,
            knowledge_versions.c.not_when,
            knowledge_versions.c.examples,
            knowledge_versions.c.look_alike_questions,
            knowledge_versions.c.published_at,
            knowledge_versions.c.knowledge_item_id,
            knowledge_items.c.slug,
            knowledge_items.c.name,
            knowledge_items.c.type,
            frameworks.c.name.label("framework"),
            frameworks.c.description.label("framework_description"),
            frameworks.c.purpose.label("framework_purpose"),
            frameworks.c.limitations.label("framework_limitations"),
        )
        .select_from(
            knowledge_versions.join(
                knowledge_items,
                knowledge_items.c.id == knowledge_versions.c.knowledge_item_id,
            ).outerjoin(frameworks, frameworks.c.id == knowledge_items.c.framework_id)
        )
        .where(
            knowledge_versions.c.status == VersionStatus.PUBLISHED,
            knowledge_items.c.is_active.is_(True),
        )
    )
    if types is None:
        return query
    return query.where(knowledge_items.c.type.in_(list(types)))


def any_word_query(text: str) -> str:
    """Write a Postgres text-search query matching any word of a text.

    Args:
        text: The text, e.g. "Why do I redo work?".

    Returns:
        E.g. "why | do | i | redo | work"; "" if it has no words.
    """
    return " | ".join(WORD.findall(text.lower()))


def describe_source(row: Row[Any, Any, Any, Any]) -> str:
    """Write a source the way a reply names it.

    Args:
        row: The source's title, authors and publication year.

    Returns:
        E.g. "Self-Compassion (Kristin Neff, 2003)".
    """
    authors = ", ".join(row.authors)
    byline = f"{authors}, {row.publication_year}" if authors else row.publication_year
    return f"{row.title} ({byline})"


def typed_fields(row: Row[Any]) -> dict[str, Any]:
    """Read a version row's per-type fields as `KnowledgeEntry` takes them.

    Args:
        row: The version, with the per-type columns; each is None on a type
            that doesn't have it and on versions written before they existed.

    Returns:
        The `KnowledgeEntry` fields from `origins` on, and its `components`.
    """
    return {
        "components": tuple(
            KnowledgeComponent(entry["name"], entry["description"])
            for entry in row.components or []
        ),
        "origins": tuple(
            KnowledgeOrigin(
                entry["route"], entry["looked_like"], entry.get("fact_check_id") or ""
            )
            for entry in row.origins or []
        ),
        "reflection_questions": tuple(
            ReflectionQuestion(entry["question"], entry["about"])
            for entry in row.reflection_questions or []
        ),
        "misreadings": tuple(
            KnowledgeMisreading(entry["misreading"], entry["correction"])
            for entry in row.misreadings or []
        ),
        "steps": tuple(
            PracticeStep(entry["do"], entry["how_long"], entry["notice"])
            for entry in row.steps or []
        ),
        "dose": (
            PracticeDose(
                row.dose["how_long"], row.dose["how_often"], row.dose["try_for"]
            )
            if row.dose
            else None
        ),
        "signs_its_working": tuple(row.signs_its_working or []),
        "obstacles": tuple(
            PracticeObstacle(
                entry["obstacle"], entry["feels_like"], entry["way_through"]
            )
            for entry in row.obstacles or []
        ),
        "not_when": tuple(
            KnowledgeNotWhen(entry["situation"], entry["why"])
            for entry in row.not_when or []
        ),
        "examples": tuple(
            KnowledgeExample(
                entry["move"], entry["user"], entry["good"], entry["bad"], entry["why"]
            )
            for entry in row.examples or []
        ),
        "look_alike_questions": tuple(
            LookAlikeQuestion(entry["question"], entry["tells_apart_from"])
            for entry in row.look_alike_questions or []
        ),
    }


def fit_changed_times(
    connection: Connection, item_ids: Collection[UUID]
) -> dict[UUID, datetime | None]:
    """Tell, for each version that went live, when its fit last changed.

    A version's fit is its `KNOWLEDGE_FIT_FIELDS`. A version whose fit is
    the same as the item's version before it keeps that version's time; any
    other takes its own `published_at`. Only versions that went live
    (published or retired) count; drafts are left out. A version retired
    before go-live times were kept has none, so a later version with its
    fit gets None too.

    Args:
        connection: The open database connection.
        item_ids: The knowledge items whose versions to read.

    Returns:
        The time by version ID.
    """
    times: dict[UUID, datetime | None] = {}
    last_fit: dict[UUID, tuple[Any, ...]] = {}
    last_time: dict[UUID, datetime | None] = {}
    for row in connection.execute(
        select(
            knowledge_versions.c.id,
            knowledge_versions.c.knowledge_item_id,
            knowledge_versions.c.published_at,
            *(knowledge_versions.c[field] for field in KNOWLEDGE_FIT_FIELDS),
        )
        .where(
            knowledge_versions.c.knowledge_item_id.in_(list(item_ids)),
            knowledge_versions.c.status != VersionStatus.DRAFT,
        )
        .order_by(knowledge_versions.c.knowledge_item_id, knowledge_versions.c.version)
    ):
        item_id = row.knowledge_item_id
        fit = tuple(getattr(row, field) for field in KNOWLEDGE_FIT_FIELDS)
        if last_fit.get(item_id) != fit:
            last_time[item_id] = row.published_at
        last_fit[item_id] = fit
        times[row.id] = last_time[item_id]
    return times


def with_claims_and_sources(
    connection: Connection, rows: Sequence[Row[Any]]
) -> list[KnowledgeEntry]:
    """Turn version rows into knowledge entries with their claims and sources.

    A source counts when it supports one of the version's claims and its
    evidence was not rejected.

    Args:
        connection: The open database connection.
        rows: The versions, in the order wanted.

    Returns:
        One entry per row, in the same order.
    """
    version_ids = [row.id for row in rows]
    if not version_ids:
        return []
    claims: dict[UUID, list[KnowledgeClaim]] = defaultdict(list)
    for claim in connection.execute(
        select(knowledge_claims)
        .where(knowledge_claims.c.knowledge_version_id.in_(version_ids))
        .order_by(
            knowledge_claims.c.type,
            knowledge_claims.c.created_at,
            knowledge_claims.c.id,
        )
    ):
        claims[claim.knowledge_version_id].append(
            KnowledgeClaim(
                type=claim.type,
                statement=claim.statement,
                epistemic_status=claim.epistemic_status,
                fact_check_id=claim.fact_check_id,
            )
        )
    cited: dict[UUID, list[str]] = defaultdict(list)
    for source in connection.execute(
        select(
            knowledge_claims.c.knowledge_version_id,
            sources.c.title,
            sources.c.authors,
            sources.c.publication_year,
        )
        .distinct()
        .select_from(
            knowledge_claims.join(
                claim_evidence, claim_evidence.c.claim_id == knowledge_claims.c.id
            ).join(sources, sources.c.id == claim_evidence.c.source_id)
        )
        .where(
            knowledge_claims.c.knowledge_version_id.in_(version_ids),
            claim_evidence.c.stance == "supports",
            claim_evidence.c.review_status != "rejected",
            sources.c.publication_status != "retracted",
        )
        .order_by(
            knowledge_claims.c.knowledge_version_id,
            sources.c.title,
            sources.c.authors,
            sources.c.publication_year,
        )
    ):
        cited[source.knowledge_version_id].append(describe_source(source))
    fit_changed_at = fit_changed_times(
        connection, {row.knowledge_item_id for row in rows}
    )
    return [
        KnowledgeEntry(
            version_id=row.id,
            slug=row.slug,
            name=row.name,
            type=KnowledgeType(row.type),
            version=row.version,
            framework=row.framework,
            definition=row.definition,
            explanation=row.explanation,
            mechanism=row.mechanism,
            limitations=tuple(row.limitations),
            applicability=tuple(row.applicability),
            indicators=tuple(row.indicators),
            claims=tuple(claims[row.id]),
            sources=tuple(cited[row.id]),
            framework_description=row.framework_description or "",
            framework_purpose=row.framework_purpose or "",
            framework_limitations=row.framework_limitations or "",
            **typed_fields(row),
            published_at=row.published_at,
            fit_changed_at=fit_changed_at.get(row.id),
        )
        for row in rows
    ]


class PostgresKnowledgeBaseRepository:
    """Reads the published knowledge base from Postgres with pgvector.

    The owner's knowledge pipeline writes the tables straight into Postgres;
    Zeph only reads them.
    """

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def closest_in_meaning(
        self,
        embedding: list[float],
        min_closeness: float,
        limit: int,
        types: Collection[KnowledgeType] | None = None,
    ) -> list[KnowledgeEntry]:
        """Find the published versions closest in meaning to an embedding.

        Closeness is cosine similarity with each version's embedding.

        Args:
            embedding: What to search with.
            min_closeness: How close a version must be, from 0 to 1.
            limit: The most versions to return.
            types: The only knowledge types to return; None for every type.

        Returns:
            The closest versions, best match first.
        """
        if limit < 1:
            return []
        distance = knowledge_versions.c.embedding.cosine_distance(embedding)
        with self._database.connect() as connection:
            rows = connection.execute(
                published_versions(types)
                .where(distance <= 1 - min_closeness)
                .order_by(distance, knowledge_versions.c.id)
                .limit(limit)
            ).all()
            return with_claims_and_sources(connection, rows)

    def matching_words(
        self,
        text: str,
        limit: int,
        types: Collection[KnowledgeType] | None = None,
    ) -> list[KnowledgeEntry]:
        """Find the published versions whose search text shares words with a text.

        Words are matched by their English stems, and common words like
        "the" never match. Each stem is matched as plain text, so a word with
        query symbols in it (e.g. from a link) can't break the search. A
        version must share at least two of the text's words (one when the
        text has only one), so a single everyday word
        like "stop" doesn't bring up an unrelated idea. More shared words,
        then a better text-search rank, come first.

        Args:
            text: What to search with.
            limit: The most versions to return.
            types: The only knowledge types to return; None for every type.

        Returns:
            The matching versions, best match first.
        """
        words = any_word_query(text)
        if limit < 1 or not words:
            return []
        with self._database.connect() as connection:
            stems: list[str] = connection.execute(
                select(func.tsvector_to_array(func.to_tsvector(SEARCH_LANGUAGE, text)))
            ).scalar_one()
            if not stems:
                return []
            shared = sum(
                (
                    case(
                        (
                            knowledge_versions.c.search_vector.bool_op("@@")(
                                func.plainto_tsquery("simple", stem)
                            ),
                            1,
                        ),
                        else_=0,
                    )
                    for stem in stems
                ),
                start=literal(0),
            )
            rank = func.ts_rank(
                knowledge_versions.c.search_vector,
                func.to_tsquery(SEARCH_LANGUAGE, words),
            )
            rows = connection.execute(
                published_versions(types)
                .where(shared >= min(MIN_SHARED_WORDS, len(stems)))
                .order_by(shared.desc(), rank.desc(), knowledge_versions.c.id)
                .limit(limit)
            ).all()
            return with_claims_and_sources(connection, rows)

    def linked_to(self, slug: str, kind: KnowledgeLinkKind) -> list[KnowledgeEntry]:
        """Read the published items linked to a construct or mechanism.

        Args:
            slug: The slug of the construct or mechanism linked to.
            kind: `pairs_with` for its concepts, `targets` for its practices.

        Returns:
            The published versions of the active items linked to it with
            that kind, by item name.
        """
        linked_item_ids = (
            select(knowledge_links.c.from_item_id)
            .join(knowledge_items, knowledge_items.c.id == knowledge_links.c.to_item_id)
            .where(knowledge_items.c.slug == slug, knowledge_links.c.kind == kind)
        )
        with self._database.connect() as connection:
            rows = connection.execute(
                published_versions()
                .where(knowledge_items.c.id.in_(linked_item_ids))
                .order_by(knowledge_items.c.name, knowledge_versions.c.id)
            ).all()
            return with_claims_and_sources(connection, rows)

    def published(self, version_ids: Sequence[UUID]) -> list[KnowledgeEntry]:
        """Read the given versions that are still published, with their claims.

        Args:
            version_ids: The knowledge versions' IDs.

        Returns:
            Those still published, in the order asked for.
        """
        if not version_ids:
            return []
        with self._database.connect() as connection:
            rows = connection.execute(
                published_versions().where(knowledge_versions.c.id.in_(version_ids))
            ).all()
            by_id = {row.id: row for row in rows}
            ordered = [
                by_id[version_id] for version_id in version_ids if version_id in by_id
            ]
            return with_claims_and_sources(connection, ordered)

    def current_versions_of(self, version_ids: Sequence[UUID]) -> list[KnowledgeEntry]:
        """Read the published version of each given version's item.

        A version that is still published is its own current version; one
        that was retired gives the version that replaced it.

        Args:
            version_ids: Knowledge versions' IDs, published or not.

        Returns:
            Each item's published version once, in the order asked for;
            none for an item with no published version or that isn't active.
        """
        if not version_ids:
            return []
        with self._database.connect() as connection:
            item_of = dict(
                connection.execute(
                    select(
                        knowledge_versions.c.id, knowledge_versions.c.knowledge_item_id
                    ).where(knowledge_versions.c.id.in_(version_ids))
                ).all()
            )
            rows = connection.execute(
                published_versions().where(
                    knowledge_versions.c.knowledge_item_id.in_(set(item_of.values()))
                )
            ).all()
            by_item = {row.knowledge_item_id: row for row in rows}
            ordered: list[Row[Any]] = []
            seen_items: set[UUID] = set()
            for version_id in version_ids:
                if version_id not in item_of:
                    continue
                item_id = item_of[version_id]
                if item_id in by_item and item_id not in seen_items:
                    seen_items.add(item_id)
                    ordered.append(by_item[item_id])
            return with_claims_and_sources(connection, ordered)

    def published_version_ids(self) -> list[UUID]:
        """List the published versions of active items, without their fields.

        Returns:
            Their IDs, by item name.
        """
        with self._database.connect() as connection:
            return list(
                connection.execute(
                    select(knowledge_versions.c.id)
                    .select_from(
                        knowledge_versions.join(
                            knowledge_items,
                            knowledge_items.c.id
                            == knowledge_versions.c.knowledge_item_id,
                        )
                    )
                    .where(
                        knowledge_versions.c.status == VersionStatus.PUBLISHED,
                        knowledge_items.c.is_active.is_(True),
                    )
                    .order_by(knowledge_items.c.name, knowledge_versions.c.id)
                ).scalars()
            )

    def last_published_at(self) -> datetime | None:
        """Tell when a knowledge version was last published.

        Returns:
            When the newest published version went live; None if nothing
            is published.
        """
        with self._database.connect() as connection:
            newest: datetime | None = connection.execute(
                select(func.max(knowledge_versions.c.published_at)).where(
                    knowledge_versions.c.status == VersionStatus.PUBLISHED
                )
            ).scalar_one()
        return newest
