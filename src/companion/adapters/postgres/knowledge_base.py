import re
from collections import defaultdict
from collections.abc import Sequence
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
    knowledge_versions,
    sources,
)
from companion.core.models import KnowledgeClaim, KnowledgeEntry

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database

SEARCH_LANGUAGE = "english"
WORD = re.compile(r"[a-z0-9]+")
MIN_SHARED_WORDS = 2


def published_versions() -> Select[Any]:
    """Select the published versions of active knowledge items.

    Returns:
        The query, with each version's item name and its framework's name,
        description, purpose and limitations.
    """
    return (
        select(
            knowledge_versions.c.id,
            knowledge_versions.c.version,
            knowledge_versions.c.definition,
            knowledge_versions.c.explanation,
            knowledge_versions.c.mechanism,
            knowledge_versions.c.limitations,
            knowledge_items.c.slug,
            knowledge_items.c.name,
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
    return [
        KnowledgeEntry(
            version_id=row.id,
            slug=row.slug,
            name=row.name,
            version=row.version,
            framework=row.framework,
            definition=row.definition,
            explanation=row.explanation,
            mechanism=row.mechanism,
            limitations=tuple(row.limitations),
            claims=tuple(claims[row.id]),
            sources=tuple(cited[row.id]),
            framework_description=row.framework_description or "",
            framework_purpose=row.framework_purpose or "",
            framework_limitations=row.framework_limitations or "",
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
        self, embedding: list[float], min_closeness: float, limit: int
    ) -> list[KnowledgeEntry]:
        """Find the published versions closest in meaning to an embedding.

        Closeness is cosine similarity with each version's embedding.

        Args:
            embedding: What to search with.
            min_closeness: How close a version must be, from 0 to 1.
            limit: The most versions to return.

        Returns:
            The closest versions, best match first.
        """
        if limit < 1:
            return []
        distance = knowledge_versions.c.embedding.cosine_distance(embedding)
        with self._database.connect() as connection:
            rows = connection.execute(
                published_versions()
                .where(distance <= 1 - min_closeness)
                .order_by(distance, knowledge_versions.c.id)
                .limit(limit)
            ).all()
            return with_claims_and_sources(connection, rows)

    def matching_words(self, text: str, limit: int) -> list[KnowledgeEntry]:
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
                published_versions()
                .where(shared >= min(MIN_SHARED_WORDS, len(stems)))
                .order_by(shared.desc(), rank.desc(), knowledge_versions.c.id)
                .limit(limit)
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

    def last_published_at(self) -> datetime | None:
        """Tell when a knowledge version was last published.

        Returns:
            When the newest published version was reviewed, or written if
            it has no review time; None if nothing is published.
        """
        published_at = func.coalesce(
            knowledge_versions.c.reviewed_at, knowledge_versions.c.created_at
        )
        with self._database.connect() as connection:
            newest: datetime | None = connection.execute(
                select(func.max(published_at)).where(
                    knowledge_versions.c.status == VersionStatus.PUBLISHED
                )
            ).scalar_one()
        return newest
