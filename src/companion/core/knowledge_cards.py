"""Knowledge cards: the short card the Knowledge Fit Check reads for each item.

Each published Knowledge Version gets a card: its name, its type, what it is
(the definition's first sentence) and when it fits (its first "When it fits"
line). A published version never changes (an edit is a new version), so a
card is built once, when its version is first seen, and kept for every later
reply (ADR-0050, knowledge-led-replies issue 02).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from companion.core.models import KnowledgeEntry
from companion.core.ports import KnowledgeBaseRepository

SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
TRIMMED_CARDS = 100


@dataclass(frozen=True)
class KnowledgeCard:
    """One published item, as the Fit Check reads it.

    Attributes:
        entry: The published version, in full, for the planner.
        text: The card, e.g. "Keeping score (mechanism): ... When it fits: ...".
    """

    entry: KnowledgeEntry
    text: str


def first_sentence(text: str) -> str:
    """Take the first sentence of a text.

    Args:
        text: E.g. "Judging by rules. It hurts.".

    Returns:
        E.g. "Judging by rules."; the whole text when it has one sentence.
    """
    return SENTENCE_END.split(text.strip(), maxsplit=1)[0]


def build_card(entry: KnowledgeEntry) -> str:
    """Write an item's card: name, type, what it is and when it fits.

    Args:
        entry: The published version.

    Returns:
        E.g. "Keeping score (mechanism): Feeling you give more than you
        get. When it fits: When they count favours.", with no "When it
        fits" part when it has none.
    """
    card = f"{entry.name} ({entry.type.value}): {first_sentence(entry.definition)}"
    if entry.applicability:
        card += f" When it fits: {entry.applicability[0]}"
    return card


def needs_trimming(published_count: int, trim_past: int) -> bool:
    """Say whether search must trim the cards before the Fit Check reads them.

    Args:
        published_count: How many items are published.
        trim_past: The Admin-set count past which cards are trimmed.

    Returns:
        True when more items are published than `trim_past`.
    """
    return published_count > trim_past


def trimmed_cards(
    cards: Sequence[KnowledgeCard], best_version_ids: Sequence[UUID]
) -> list[KnowledgeCard]:
    """Keep only the cards search found, in its order.

    Args:
        cards: Every published item's card.
        best_version_ids: The versions search found, best first.

    Returns:
        The cards of those versions, best first, at most `TRIMMED_CARDS`.
    """
    by_version = {card.entry.version_id: card for card in cards}
    found = [
        by_version[version_id]
        for version_id in dict.fromkeys(best_version_ids)
        if version_id in by_version
    ]
    return found[:TRIMMED_CARDS]


class KnowledgeCards:
    """Keeps a card for every published item, built once per version.

    Each reply reads only the published versions' IDs. A card is built when
    its version is first seen, and dropped once it is no longer published.
    Each process keeps its own cards; the database stays the one record of
    what is published, so many processes can serve replies at once.
    """

    def __init__(self, knowledge_base: KnowledgeBaseRepository) -> None:
        """Set up with no cards built yet.

        Args:
            knowledge_base: Where the published knowledge is stored.
        """
        self._knowledge_base = knowledge_base
        self._built: dict[UUID, KnowledgeCard] = {}

    def current(self) -> list[KnowledgeCard]:
        """Give a card for every published item, building only new ones.

        Returns:
            The cards, in the knowledge base's order (by item name).
        """
        version_ids = self._knowledge_base.published_version_ids()
        built = dict(self._built)
        new_ids = [version_id for version_id in version_ids if version_id not in built]
        for entry in self._knowledge_base.published(new_ids):
            built[entry.version_id] = KnowledgeCard(entry, build_card(entry))
        self._built = {
            version_id: built[version_id]
            for version_id in version_ids
            if version_id in built
        }
        return list(self._built.values())
