import logging
from collections.abc import Sequence
from uuid import UUID

from companion.core.life_threads import recent_texts_to_search
from companion.core.models import (
    Feature,
    KnowledgeEntry,
    KnowledgeLookup,
    UserSnapshot,
)
from companion.core.platform_settings import (
    KNOWLEDGE_CLOSENESS_PERCENT,
    KNOWLEDGE_ENTRIES_PER_REPLY,
    LIFE_THREADS_TEXTS_TO_SEARCH,
    REPLY_KNOWLEDGE_INTRO,
)
from companion.core.ports import Embedder, Repositories

logger = logging.getLogger(__name__)

RANK_FUSION_OFFSET = 60


def fuse_rankings(
    rankings: Sequence[Sequence[KnowledgeEntry]], limit: int
) -> list[KnowledgeEntry]:
    """Merge several best-first lists of knowledge entries into one.

    Uses reciprocal rank fusion: an entry scores 1 / (60 + its rank) in each
    list it is in, and the scores add up. An entry high in both the meaning
    and the keyword search comes first; ties keep the order they were first
    seen in.

    Args:
        rankings: The lists, each best match first.
        limit: The most entries to return.

    Returns:
        Each entry once, best first.
    """
    scores: dict[UUID, float] = {}
    entries: dict[UUID, KnowledgeEntry] = {}
    for ranking in rankings:
        for rank, entry in enumerate(ranking, start=1):
            entries.setdefault(entry.version_id, entry)
            scores[entry.version_id] = scores.get(entry.version_id, 0.0) + 1 / (
                RANK_FUSION_OFFSET + rank
            )
    best_first = sorted(entries, key=lambda version_id: -scores[version_id])
    return [entries[version_id] for version_id in best_first[: max(limit, 0)]]


def format_knowledge_entry(entry: KnowledgeEntry) -> str:
    """Write one knowledge entry as the reply reads it.

    It names the knowledge version, so the Model Call Log shows which one a
    reply used.

    Args:
        entry: The published knowledge version.

    Returns:
        Its name, type, version, definition, explanation, mechanism,
        limitations, claims and sources, one per line.
    """
    framework = f", {entry.framework}" if entry.framework else ""
    lines = [
        f"{entry.name} ({entry.type.value}, knowledge version {entry.version_id}, "
        f"v{entry.version}{framework})",
        f"What it is: {entry.definition}",
        f"More about it: {entry.explanation}",
    ]
    if entry.mechanism:
        lines.append(f"How it works: {entry.mechanism}")
    if entry.limitations:
        lines.append(f"When it doesn't fit: {' '.join(entry.limitations)}")
    if entry.claims:
        lines.append("Claims:")
        lines.extend(
            f"- {claim.statement} ({claim.type}, "
            f"{claim.epistemic_status.replace('_', ' ')})"
            for claim in entry.claims
        )
    if entry.sources:
        lines.append(f"Sources: {'; '.join(entry.sources)}")
    return "\n".join(lines)


def format_knowledge(entries: Sequence[KnowledgeEntry], intro: str) -> str:
    """Write the Knowledge part of the reply instructions.

    Args:
        entries: The chosen, still published knowledge entries.
        intro: The Admin-set line that tells the model how to use them.

    Returns:
        The Knowledge section, or "" if there is nothing to give.
    """
    if not entries:
        return ""
    return (
        intro + "\n\n" + "\n\n".join(format_knowledge_entry(entry) for entry in entries)
    )


class KnowledgeRetrieval:
    """Finds knowledge entries for a reply, by meaning and by keyword.

    Only published knowledge versions are ever found.
    """

    def __init__(self, repositories: Repositories, embedder: Embedder) -> None:
        """Set up knowledge retrieval.

        Args:
            repositories: Where the knowledge base is stored.
            embedder: Embeds the text searched with.
        """
        self._repositories = repositories
        self._embedder = embedder

    def candidates(
        self, snapshot: UserSnapshot, conversation_id: UUID, meaning: str
    ) -> list[KnowledgeEntry]:
        """Find the knowledge entries the Reply Plan may choose from.

        The search uses the same texts as Recall: what the User means and
        the Admin-set number of their latest texts in the Conversation, each
        after the text it replies to. Published versions are matched by
        meaning (at least as close as the Admin-set bar) and by the words
        they share with the User's own texts, and the two lists are merged;
        at most `knowledge_entries_per_reply` are kept. Nothing is found when
        Knowledge doesn't work for the User or they sent no words. If the
        search fails the reply goes ahead without them.

        Args:
            snapshot: The User being replied to.
            conversation_id: The Conversation the Message is in.
            meaning: What the Understanding says they mean; "" if it failed.

        Returns:
            The entries, best match first.
        """
        if not snapshot.works(Feature.KNOWLEDGE):
            return []
        texts = recent_texts_to_search(
            self._repositories.conversations.list_messages(conversation_id),
            snapshot.settings.get(LIFE_THREADS_TEXTS_TO_SEARCH),
        )
        joined_texts = "\n".join(texts)
        if not joined_texts.strip():
            return []
        settings = snapshot.settings
        limit = settings.get(KNOWLEDGE_ENTRIES_PER_REPLY)
        if limit < 1:
            return []
        knowledge_base = self._repositories.knowledge_base
        try:
            by_meaning = knowledge_base.closest_in_meaning(
                self._embedder.embed_query(
                    "\n".join([meaning, *texts] if meaning else texts)
                ),
                min_closeness=settings.get(KNOWLEDGE_CLOSENESS_PERCENT) / 100,
                limit=limit,
            )
            by_words = knowledge_base.matching_words(joined_texts, limit=limit)
        except Exception:
            logger.exception("Knowledge retrieval could not search the knowledge base")
            return []
        return fuse_rankings([by_meaning, by_words], limit)

    def recall(self, snapshot: UserSnapshot, lookup: KnowledgeLookup | None) -> str:
        """Write the knowledge entries the Reply Plan chose, in full.

        An entry no longer published since it was chosen is left out.

        Args:
            snapshot: The User being replied to.
            lookup: The entries the Reply Plan chose; None for none.

        Returns:
            The Knowledge section for the reply instructions; "" if none.
        """
        if lookup is None or not snapshot.works(Feature.KNOWLEDGE):
            return ""
        entries = self._repositories.knowledge_base.published(
            [chosen.version_id for chosen in lookup.entries]
        )
        return format_knowledge(entries, snapshot.settings.get(REPLY_KNOWLEDGE_INTRO))
