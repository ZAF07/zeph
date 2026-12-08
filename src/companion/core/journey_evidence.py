"""Journey evidence kept with its Conversation context (ADR-0045, GRILL Q4a).

Each piece of Journey evidence keeps the User's quote, word for word, with
the exchange around it and a one-line note on what it shows, so later steps
read what was said in context, never a bare quote. The context is a copy,
so it outlives Message Retention.
"""

from collections.abc import Sequence

from companion.core.models import (
    ConversationMessage,
    EvidenceContext,
    ExchangeMessage,
    MessageDirection,
)

NO_CONTEXT = "(no context: kept before the exchange around it was saved)"
SPEAKERS = {
    MessageDirection.INCOMING: "Person",
    MessageDirection.OUTGOING: "Companion",
}


def exchange_around(
    messages: Sequence[ConversationMessage], quote: str, size: int
) -> tuple[ExchangeMessage, ...]:
    """Pick the messages around a quote, as a copy.

    The exchange is the Zeph message the quote answered through to the
    User's message with the quote; when that is more than the size, the
    messages closest to the quote. Then the messages just after and just
    before are added in turn until it reaches the size.

    Args:
        messages: The Conversation's messages, oldest first.
        quote: The User's words, as found in one of their messages.
        size: The most messages to keep.

    Returns:
        The messages, oldest first, from the latest of the User's messages
        holding the quote; none when no message of theirs holds it.
    """
    quoted_at = next(
        (
            index
            for index in range(len(messages) - 1, -1, -1)
            if messages[index].direction == MessageDirection.INCOMING
            and quote in messages[index].content
        ),
        None,
    )
    if quoted_at is None or size < 1:
        return ()
    answered_at = next(
        (
            index
            for index in range(quoted_at - 1, -1, -1)
            if messages[index].direction == MessageDirection.OUTGOING
        ),
        quoted_at,
    )
    start = max(answered_at, quoted_at - size + 1)
    end = quoted_at
    while end - start + 1 < size and (start > 0 or end < len(messages) - 1):
        if end < len(messages) - 1:
            end += 1
        if end - start + 1 < size and start > 0:
            start -= 1
    return tuple(
        ExchangeMessage(
            direction=message.direction, text=message.content, sent_at=message.sent_at
        )
        for message in messages[start : end + 1]
    )


def evidence_context_for(
    messages: Sequence[ConversationMessage],
    quote: str | None,
    note: str | None,
    size: int,
) -> EvidenceContext | None:
    """Keep the context of a quote: the exchange around it and the note.

    Args:
        messages: The Conversation's messages, oldest first.
        quote: The User's words; None for none.
        note: One line on what the quote shows; None for none given.
        size: The most messages the exchange keeps (Admin-set).

    Returns:
        The context; None when there is no quote or no message of theirs
        holds it.
    """
    if quote is None:
        return None
    exchange = exchange_around(messages, quote, size)
    if not exchange:
        return None
    return EvidenceContext(exchange=exchange, note=(note or "").strip())


def describe_evidence(label: str, quote: str, context: EvidenceContext | None) -> str:
    """Write a piece of Journey evidence for a model to read.

    Args:
        label: What it is evidence of, e.g. a step's name.
        quote: The User's words.
        context: Its context; None for evidence kept before context was.

    Returns:
        The quote, then the note and the exchange around it, indented; or
        the quote marked as having no context.
    """
    if context is None:
        return f'- {label}: "{quote}" {NO_CONTEXT}'
    lines = [f'- {label}: "{quote}"']
    if context.note:
        lines.append(f"  What it shows: {context.note}")
    lines.append("  The exchange around it:")
    lines.extend(
        f"    {SPEAKERS[line.direction]}: {line.text}" for line in context.exchange
    )
    return "\n".join(lines)
