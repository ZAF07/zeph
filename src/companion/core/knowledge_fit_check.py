"""The Knowledge Fit Check: a quick model call keeps only the entries that fit.

The real embedder puts most published items fairly close to any emotional
text, and can't link e.g. "a standard they don't meet themselves" to
"Should" statements. So after the Casual search, a cheap model reads the
Message and each entry's "When it fits" lines and keeps the ones that fit,
best first, or none (knowledge-steering issue 07, fix E).
"""

import logging
from collections.abc import Sequence

from companion.core.json_answer import read_json_object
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


def describe_entry_for_fit_check(number: int, entry: KnowledgeEntry) -> str:
    """Write one entry as the Fit Check reads it.

    Args:
        number: The number the model names it by.
        entry: The published entry.

    Returns:
        E.g. "[1] Keeping score (mechanism): <what it is> When it fits: ...".
    """
    line = f"[{number}] {entry.name} ({entry.type.value}): {entry.definition}"
    if entry.applicability:
        line += f" When it fits: {' '.join(entry.applicability)}"
    return line


def describe_for_fit_check(
    means: str, message_texts: Sequence[str], entries: Sequence[KnowledgeEntry]
) -> str:
    """Write what the Fit Check is given.

    Args:
        means: The Understanding's "They mean" line; "" if it failed.
        message_texts: The texts of the User's current Message, each after
            its Replied-to Text.
        entries: The entries the search found, numbered from 1.

    Returns:
        What they seem to mean, their Message and the numbered entries.
    """
    parts = [f"What they seem to mean: {means.strip()}"] if means.strip() else []
    parts.append("Their latest message:\n" + "\n".join(message_texts))
    parts.append(
        "Knowledge items:\n"
        + "\n".join(
            describe_entry_for_fit_check(number, entry)
            for number, entry in enumerate(entries, start=1)
        )
    )
    return "\n\n".join(parts)


def read_fit_check(answer: str, shown: int) -> list[int] | None:
    """Read the numbers of the entries the Fit Check kept.

    Args:
        answer: The model's answer, e.g. '{"fits": [2, 1]}'.
        shown: How many entries it was shown.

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
    """Keeps only the Casual search's entries that fit the Message."""

    def __init__(self, chat_model: UsageRecordingChatModel) -> None:
        """Set up the Fit Check.

        Args:
            chat_model: Checks the fit and records the tokens used.
        """
        self._chat_model = chat_model

    def keep(
        self,
        snapshot: UserSnapshot,
        means: str,
        message_texts: Sequence[str],
        entries: Sequence[KnowledgeEntry],
    ) -> list[KnowledgeEntry]:
        """Ask the model which entries fit, and keep those.

        No entries cost no call. A failed call or an answer that can't be
        read keeps none, so an unfitting entry never reaches the planner.

        Args:
            snapshot: The User being replied to.
            means: The Understanding's "They mean" line; "" if it failed.
            message_texts: The texts of the current Message.
            entries: What the search found, best first.

        Returns:
            The entries that fit, best first, at most `MOST_FITS`.
        """
        if not entries:
            return []
        description = describe_for_fit_check(means, message_texts, entries)
        try:
            answer = ask_knowledge_fit_check_model(
                self._chat_model, snapshot, description
            )
        except Exception:
            logger.exception("The Knowledge Fit Check call failed; keeping none")
            return []
        numbers = read_fit_check(answer, len(entries))
        if numbers is None:
            logger.warning("The Knowledge Fit Check's answer couldn't be read")
            return []
        return [entries[number - 1] for number in numbers]
