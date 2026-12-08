"""Journey evidence kept with its Conversation context (ADR-0045, GRILL Q4a).

Each piece of Journey evidence keeps the User's quote, word for word, with
the exchange around it and a one-line note on what it shows, so later steps
read what was said in context, never a bare quote. The context is a copy,
so it outlives Message Retention.
"""

from collections.abc import Callable, Sequence

from companion.core.models import (
    ConversationMessage,
    EvidenceContext,
    ExchangeMessage,
    MessageDirection,
)

NO_CONTEXT = "(no context: kept before the exchange around it was saved)"
WITH_CONTEXT = "each with what it shows and the exchange it was said in"
SPEAKERS = {
    MessageDirection.INCOMING: "Person",
    MessageDirection.OUTGOING: "Companion",
}


def exchange_around(
    messages: Sequence[ConversationMessage], quote: str, size: int
) -> tuple[ExchangeMessage, ...]:
    """Pick the messages around a quote, as a copy.

    The exchange always holds the User's message with the quote and the
    Zeph message it answered, with the messages between them. When those
    are more than the size, the ones in between nearest the quote are kept.
    Otherwise the messages just after and just before are added in turn
    until it reaches the size.

    Args:
        messages: The Conversation's messages, oldest first.
        quote: The User's words, as found in one of their messages.
        size: The most messages to keep.

    Returns:
        The messages, oldest first, from the latest of the User's messages
        holding the quote; none when no message of theirs holds it.
    """
    quoted_at = latest_index(
        messages,
        lambda message: (
            message.direction == MessageDirection.INCOMING and quote in message.content
        ),
        before=len(messages),
    )
    if quoted_at is None or size < 1:
        return ()
    answered_at = latest_index(
        messages,
        lambda message: message.direction == MessageDirection.OUTGOING,
        before=quoted_at,
    )
    if answered_at is None:
        answered_at = quoted_at
    if size == 1:
        kept = [quoted_at]
    elif quoted_at - answered_at + 1 > size:
        kept = [answered_at, *range(quoted_at - size + 2, quoted_at + 1)]
    else:
        kept = widen(answered_at, quoted_at, size, len(messages))
    return tuple(
        ExchangeMessage(
            direction=messages[index].direction,
            text=messages[index].content,
            sent_at=messages[index].sent_at,
        )
        for index in kept
    )


def latest_index(
    messages: Sequence[ConversationMessage],
    matches: Callable[[ConversationMessage], bool],
    before: int,
) -> int | None:
    """Find the latest message before a position that matches.

    Args:
        messages: The messages, oldest first.
        matches: Says whether a message is the one wanted.
        before: The position to look before.

    Returns:
        Its position; None when none matches.
    """
    return next(
        (index for index in range(before - 1, -1, -1) if matches(messages[index])),
        None,
    )


def widen(first: int, last: int, size: int, count: int) -> list[int]:
    """Widen a run of message positions to the size, one after, one before.

    Args:
        first: The run's first position.
        last: The run's last position.
        size: The most positions to end with.
        count: How many messages there are.

    Returns:
        The positions in order, at most the size, never past either end.
    """
    while last - first + 1 < size:
        can_go_after = last < count - 1
        can_go_before = first > 0
        if not can_go_after and not can_go_before:
            break
        if can_go_after:
            last += 1
        if can_go_before and last - first + 1 < size:
            first -= 1
    return list(range(first, last + 1))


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
