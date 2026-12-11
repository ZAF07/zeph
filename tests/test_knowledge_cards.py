from collections.abc import Sequence
from typing import cast
from uuid import UUID, uuid4

from companion.core.knowledge_cards import (
    TRIMMED_CARDS,
    KnowledgeCard,
    KnowledgeCards,
    build_card,
    needs_trimming,
    trimmed_cards,
)
from companion.core.models import KnowledgeEntry, KnowledgeType
from companion.core.ports import KnowledgeBaseRepository


def entry(
    name: str,
    definition: str = "Defined. More about it.",
    *applicability: str,
    knowledge_type: KnowledgeType = KnowledgeType.CONCEPT,
) -> KnowledgeEntry:
    """Make a published knowledge entry.

    Args:
        name: Its name.
        definition: What it is.
        applicability: Its "When it fits" lines.
        knowledge_type: Its type.

    Returns:
        The entry.
    """
    return KnowledgeEntry(
        version_id=uuid4(),
        slug=name.lower().replace(" ", "-"),
        name=name,
        type=knowledge_type,
        version=1,
        framework=None,
        definition=definition,
        explanation="",
        mechanism=None,
        applicability=applicability,
    )


def card(found: KnowledgeEntry) -> KnowledgeCard:
    """Make the card of an entry."""
    return KnowledgeCard(found, build_card(found))


DICHOTOMY = entry(
    "Dichotomy of control",
    'Some things are "up to us" and some are not. As a lens, it asks a person '
    "to judge how they did only by the first.",
    "When someone grades themselves on an outcome they could not decide.",
    "When someone keeps measuring their worth by what others decide.",
)


def test_a_card_holds_the_name_type_first_sentence_and_first_fit_line() -> None:
    assert build_card(DICHOTOMY) == (
        'Dichotomy of control (concept): Some things are "up to us" and some are '
        "not. When it fits: When someone grades themselves on an outcome they "
        "could not decide."
    )


def test_a_card_with_no_fit_lines_has_no_when_it_fits_part() -> None:
    practice = entry(
        "Musts to preferences",
        "Turning a demand into a wish!  Then testing it.",
        knowledge_type=KnowledgeType.PRACTICE,
    )

    assert build_card(practice) == (
        "Musts to preferences (practice): Turning a demand into a wish!"
    )


def test_cards_are_trimmed_only_past_the_setting() -> None:
    assert needs_trimming(published_count=300, trim_past=300) is False
    assert needs_trimming(published_count=301, trim_past=300) is True
    assert needs_trimming(published_count=89, trim_past=300) is False


def test_trimming_keeps_the_cards_search_found_in_its_order_at_most_100() -> None:
    cards = [card(entry(f"item {number}")) for number in range(150)]
    found = [cards[7].entry.version_id, uuid4(), cards[2].entry.version_id]

    trimmed = trimmed_cards(cards, found + found)

    assert [kept.entry.name for kept in trimmed] == ["item 7", "item 2"]
    every = trimmed_cards(cards, [kept.entry.version_id for kept in cards])
    assert len(every) == TRIMMED_CARDS


class CountingKnowledgeBase:
    """A knowledge base that records each version it reads in full."""

    def __init__(self, entries: Sequence[KnowledgeEntry]) -> None:
        """Keep the published entries.

        Args:
            entries: The published entries, by item name.
        """
        self.entries = list(entries)
        self.read_in_full: list[list[UUID]] = []

    def published_version_ids(self) -> list[UUID]:
        """The published versions' IDs."""
        return [found.version_id for found in self.entries]

    def published(self, version_ids: Sequence[UUID]) -> list[KnowledgeEntry]:
        """Record the read and give the entries asked for."""
        self.read_in_full.append(list(version_ids))
        return [found for found in self.entries if found.version_id in version_ids]


def test_cards_are_built_once_per_version_not_on_every_reply() -> None:
    first, second = entry("A"), entry("B")
    knowledge_base = CountingKnowledgeBase([first, second])
    cards = KnowledgeCards(cast(KnowledgeBaseRepository, knowledge_base))

    cards.current()
    cards.current()
    newly_published = entry("C")
    knowledge_base.entries.append(newly_published)
    after_publish = cards.current()

    assert knowledge_base.read_in_full == [
        [first.version_id, second.version_id],
        [],
        [newly_published.version_id],
    ]
    assert [kept.entry.name for kept in after_publish] == ["A", "B", "C"]


def test_a_version_no_longer_published_loses_its_card() -> None:
    kept_entry, retired = entry("A"), entry("B")
    knowledge_base = CountingKnowledgeBase([kept_entry, retired])
    cards = KnowledgeCards(cast(KnowledgeBaseRepository, knowledge_base))
    cards.current()

    knowledge_base.entries.remove(retired)

    assert [kept.entry.name for kept in cards.current()] == ["A"]
