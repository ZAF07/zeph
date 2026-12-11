from uuid import uuid4

import pytest

from companion.core.knowledge_cards import KnowledgeCard, build_card
from companion.core.knowledge_fit_check import (
    MOST_FITS,
    describe_for_fit_check,
    read_fit_check,
)
from companion.core.models import KnowledgeEntry, KnowledgeType


def entry(name: str, definition: str, *applicability: str) -> KnowledgeEntry:
    """Make a published knowledge entry.

    Args:
        name: Its name.
        definition: What it is.
        applicability: Its "When it fits" lines.

    Returns:
        The entry.
    """
    return KnowledgeEntry(
        version_id=uuid4(),
        slug=name.lower().replace(" ", "-"),
        name=name,
        type=KnowledgeType.MECHANISM,
        version=1,
        framework=None,
        definition=definition,
        explanation="",
        mechanism=None,
        applicability=applicability,
    )


SHOULDS = entry(
    '"Should" statements',
    "Judging by how things should be.",
    "When they hold someone to a rule.",
    "When a result others see as fine upsets them.",
)
SCORE = entry("Keeping score", "Feeling you give more than you get.")


def card(found: KnowledgeEntry) -> KnowledgeCard:
    """Make the card of an entry."""
    return KnowledgeCard(found, build_card(found))


def test_the_fit_check_reads_what_they_go_through_and_numbered_cards() -> None:
    description = describe_for_fit_check(
        "They wonder if expecting friends to reach out is wrong.",
        ["I shouldn't be setting expectations on them", "Gotta let them be"],
        ["I'm still inconclusive", "if you can help then great"],
        [card(SHOULDS), card(SCORE)],
    )

    assert description == (
        "What they seem to mean: They wonder if expecting friends to reach out "
        "is wrong.\n\n"
        "Their texts just before, oldest first:\n"
        "I shouldn't be setting expectations on them\nGotta let them be\n\n"
        "Their latest message:\nI'm still inconclusive\nif you can help then "
        "great\n\n"
        "Knowledge items:\n"
        '[1] "Should" statements (mechanism): Judging by how things should be. '
        "When it fits: When they hold someone to a rule.\n"
        "[2] Keeping score (mechanism): Feeling you give more than you get."
    )


def test_with_no_they_mean_and_no_earlier_texts_those_parts_are_left_out() -> None:
    description = describe_for_fit_check("", [], ["ok"], [card(SCORE)])

    assert description.startswith("Their latest message:\nok\n\n")


@pytest.mark.parametrize(
    ("answer", "fits"),
    [
        ('{"fits": [2, 1]}', [2, 1]),
        ('{"fits": []}', []),
        ('```json\n{"fits": [1]}\n```', [1]),
        ('{"fits": [1, 1, 2]}', [1, 2]),
        ('{"fits": [5, 1]}', [1]),
        ('{"fits": [0, "2"]}', []),
        ('{"fits": [1, 2, 3, 4]}', [1, 2, 3]),
    ],
)
def test_the_answer_keeps_shown_numbers_once_best_first_at_most_three(
    answer: str, fits: list[int]
) -> None:
    assert MOST_FITS == 3
    assert read_fit_check(answer, shown=4) == fits


@pytest.mark.parametrize("answer", ["", "no idea", '{"fit": [1]}', '{"fits": 1}'])
def test_an_unreadable_answer_reads_as_none(answer: str) -> None:
    assert read_fit_check(answer, shown=2) is None
