"""The Knowledge Fit Check: a quick model call picks the items that fit.

The real embedder ranks items poorly against emotional text, and can't link
e.g. "a standard they don't meet themselves" to "Should" statements. So a
cheap model reads a short card for every published item (`knowledge_cards`)
and what the User is going through, and picks up to 3, best first, or none.
The Casual Planner and the Understand Stage Planner both think with what it
picks (ADR-0050, knowledge-led-replies issue 02).
"""

import logging
from collections.abc import Sequence

from companion.core.json_answer import read_json_object
from companion.core.knowledge_cards import KnowledgeCard
from companion.core.models import (
    ChatLine,
    ChatRole,
    KnowledgeEntry,
    ModelStep,
    UserSnapshot,
)
from companion.core.platform_settings import (
    KNOWLEDGE_FIT_CHECK_MODEL,
    KNOWLEDGE_FIT_CHECK_PROMPT,
    KNOWLEDGE_FIT_CHECK_THINKING,
    thinking_to_use,
)
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

MOST_FITS = 3


def describe_for_fit_check(
    means: str,
    earlier_texts: Sequence[str],
    message_texts: Sequence[str],
    cards: Sequence[KnowledgeCard],
) -> str:
    """Write what the Fit Check is given: what they go through, and the cards.

    Args:
        means: The Understanding's "They mean" line; "" if it failed.
        earlier_texts: The User's last few texts in this Conversation
            before the current Message, oldest first.
        message_texts: The texts of the User's current Message, each after
            its Replied-to Text.
        cards: The cards to choose from, numbered from 1.

    Returns:
        What they seem to mean, their earlier texts, their Message and the
        numbered cards; a part with nothing in it is left out.
    """
    parts = [f"What they seem to mean: {means.strip()}"] if means.strip() else []
    if earlier_texts:
        parts.append(
            "Their texts just before, oldest first:\n" + "\n".join(earlier_texts)
        )
    parts.append("Their latest message:\n" + "\n".join(message_texts))
    parts.append(
        "Knowledge items:\n"
        + "\n".join(
            f"[{number}] {card.text}" for number, card in enumerate(cards, start=1)
        )
    )
    return "\n\n".join(parts)


def read_fit_check(answer: str, shown: int) -> list[int] | None:
    """Read the numbers of the cards the Fit Check picked.

    Args:
        answer: The model's answer, e.g. '{"fits": [2, 1]}'.
        shown: How many cards it was shown.

    Returns:
        The numbers it was shown, each once, best first, at most
        `MOST_FITS`; None when the answer can't be read.
    """
    parsed = read_json_object(answer)
    if parsed is None or not isinstance(parsed.get("fits"), list):
        return None
    numbers = [
        number
        for number in parsed["fits"]
        if isinstance(number, int)
        and not isinstance(number, bool)
        and 1 <= number <= shown
    ]
    return list(dict.fromkeys(numbers))[:MOST_FITS]


def picked_entries(
    answer: str, cards: Sequence[KnowledgeCard]
) -> list[KnowledgeEntry] | None:
    """Read which cards' items the Fit Check picked.

    Args:
        answer: The model's answer.
        cards: The cards it was shown, numbered from 1.

    Returns:
        The items picked, best first, at most `MOST_FITS`; None when the
        answer can't be read.
    """
    numbers = read_fit_check(answer, len(cards))
    if numbers is None:
        return None
    return [cards[number - 1].entry for number in numbers]


def ask_knowledge_fit_check_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Fit Check's model call.

    Args:
        chat_model: Checks the fit and records the tokens used.
        snapshot: The User being replied to.
        description: What the Fit Check is given.

    Returns:
        The model's answer, not yet read.
    """
    settings = snapshot.settings
    return chat_model.generate(
        snapshot=snapshot,
        step=ModelStep.KNOWLEDGE_FIT_CHECK,
        model=settings.get(KNOWLEDGE_FIT_CHECK_MODEL),
        thinking=thinking_to_use(
            settings, KNOWLEDGE_FIT_CHECK_MODEL, KNOWLEDGE_FIT_CHECK_THINKING
        ),
        instructions=settings.get(KNOWLEDGE_FIT_CHECK_PROMPT),
        history=[ChatLine(role=ChatRole.USER, text=description)],
    )


class KnowledgeFitCheck:
    """Picks the items that fit what the User is going through, from their cards."""

    def __init__(self, chat_model: UsageRecordingChatModel) -> None:
        """Set up the Fit Check.

        Args:
            chat_model: Checks the fit and records the tokens used.
        """
        self._chat_model = chat_model

    def pick(
        self,
        snapshot: UserSnapshot,
        means: str,
        earlier_texts: Sequence[str],
        message_texts: Sequence[str],
        cards: Sequence[KnowledgeCard],
    ) -> list[KnowledgeEntry]:
        """Ask the model which cards fit, and give their items in full.

        No cards cost no call. A failed call or an answer that can't be read
        picks none, so an unfitting item never reaches the planner.

        Args:
            snapshot: The User being replied to.
            means: The Understanding's "They mean" line; "" if it failed.
            earlier_texts: Their last few texts before the current Message.
            message_texts: The texts of the current Message.
            cards: The cards to choose from.

        Returns:
            The items picked, best first, at most `MOST_FITS`.
        """
        if not cards:
            return []
        description = describe_for_fit_check(means, earlier_texts, message_texts, cards)
        try:
            answer = ask_knowledge_fit_check_model(
                self._chat_model, snapshot, description
            )
        except Exception:
            logger.exception("The Knowledge Fit Check call failed; picking none")
            return []
        picked = picked_entries(answer, cards)
        if picked is None:
            logger.warning("The Knowledge Fit Check's answer couldn't be read")
            return []
        return picked
