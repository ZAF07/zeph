from datetime import UTC, datetime, timedelta
from uuid import uuid4

from companion.core.journey_evidence import (
    NO_CONTEXT,
    describe_evidence,
    evidence_context_for,
    exchange_around,
)
from companion.core.models import (
    ConversationMessage,
    EvidenceContext,
    ExchangeMessage,
    MessageDirection,
    MessageKind,
)

START = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
CONVERSATION_ID = uuid4()
QUOTE = "it's always Dave, and honestly my mum too"


def message(
    position: int, direction: MessageDirection, text: str
) -> ConversationMessage:
    """A saved text message, a minute after the one before."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=CONVERSATION_ID,
        direction=direction,
        kind=MessageKind.TEXT,
        content=text,
        sent_at=START + timedelta(minutes=position),
    )


def conversation(*lines: tuple[MessageDirection, str]) -> list[ConversationMessage]:
    """Messages in order, from (direction, text) pairs."""
    return [message(position, *line) for position, line in enumerate(lines)]


THEM = MessageDirection.INCOMING
ZEPH = MessageDirection.OUTGOING


def texts(exchange: tuple[ExchangeMessage, ...]) -> list[str]:
    """The exchange's texts, in order."""
    return [line.text for line in exchange]


def test_the_exchange_is_the_message_answered_then_the_ones_after_and_before() -> None:
    messages = conversation(
        (THEM, "morning"),
        (ZEPH, "morning! how was the weekend?"),
        (THEM, "busy, said yes to too much again"),
        (ZEPH, "who do you find it hardest to say no to?"),
        (THEM, f"hmm, {QUOTE}"),
        (ZEPH, "that sounds like a lot to carry"),
        (THEM, "yeah"),
        (ZEPH, "what happens when you picture saying no to Dave?"),
    )

    exchange = exchange_around(messages, QUOTE, 6)

    assert texts(exchange) == [
        "morning! how was the weekend?",
        "busy, said yes to too much again",
        "who do you find it hardest to say no to?",
        f"hmm, {QUOTE}",
        "that sounds like a lot to carry",
        "yeah",
    ]
    assert [line.direction for line in exchange] == [ZEPH, THEM, ZEPH, THEM, ZEPH, THEM]
    assert exchange[3].sent_at == messages[4].sent_at


def test_a_short_conversation_gives_every_message() -> None:
    messages = conversation(
        (ZEPH, "who do you find it hardest to say no to?"),
        (THEM, QUOTE),
    )

    assert texts(exchange_around(messages, QUOTE, 6)) == [
        "who do you find it hardest to say no to?",
        QUOTE,
    ]


def test_the_size_limits_the_exchange_keeping_the_question_and_the_quote() -> None:
    messages = conversation(
        (THEM, "morning"),
        (ZEPH, "who do you find it hardest to say no to?"),
        (THEM, QUOTE),
        (ZEPH, "that sounds like a lot to carry"),
    )

    assert texts(exchange_around(messages, QUOTE, 2)) == [
        "who do you find it hardest to say no to?",
        QUOTE,
    ]


def test_with_no_zeph_message_before_it_the_exchange_starts_at_the_quote() -> None:
    messages = conversation(
        (THEM, QUOTE),
        (ZEPH, "that sounds like a lot to carry"),
    )

    assert texts(exchange_around(messages, QUOTE, 6)) == [
        QUOTE,
        "that sounds like a lot to carry",
    ]


def test_trimmed_to_the_size_the_question_answered_is_always_kept() -> None:
    messages = conversation(
        (ZEPH, "who do you find it hardest to say no to?"),
        (THEM, "hmm"),
        (THEM, "let me think"),
        (THEM, QUOTE),
    )

    assert texts(exchange_around(messages, QUOTE, 3)) == [
        "who do you find it hardest to say no to?",
        "let me think",
        QUOTE,
    ]
    assert texts(exchange_around(messages, QUOTE, 1)) == [QUOTE]


def test_the_latest_message_of_theirs_with_the_quote_is_the_one_used() -> None:
    messages = conversation(
        (ZEPH, "first question"),
        (THEM, QUOTE),
        (ZEPH, "second question"),
        (THEM, f"like I said, {QUOTE}"),
    )

    assert texts(exchange_around(messages, QUOTE, 2)) == [
        "second question",
        f"like I said, {QUOTE}",
    ]


def test_a_quote_not_in_their_messages_has_no_exchange() -> None:
    messages = conversation(
        (ZEPH, f"so {QUOTE}?"),
        (THEM, "maybe"),
    )

    assert exchange_around(messages, QUOTE, 6) == ()


def test_the_context_keeps_the_exchange_and_the_note() -> None:
    messages = conversation(
        (ZEPH, "who do you find it hardest to say no to?"),
        (THEM, QUOTE),
    )

    context = evidence_context_for(messages, QUOTE, "names who it happens with", 6)

    assert context is not None
    assert context.note == "names who it happens with"
    assert texts(context.exchange) == [
        "who do you find it hardest to say no to?",
        QUOTE,
    ]


def test_with_no_quote_or_no_exchange_there_is_no_context() -> None:
    messages = conversation((THEM, "hi"))

    assert evidence_context_for(messages, None, "a note", 6) is None
    assert evidence_context_for(messages, QUOTE, "a note", 6) is None


def test_evidence_is_described_as_quote_note_and_exchange() -> None:
    context = EvidenceContext(
        exchange=(
            ExchangeMessage(ZEPH, "who do you find it hardest to say no to?", START),
            ExchangeMessage(THEM, QUOTE, START),
        ),
        note="names who it happens with",
    )

    assert describe_evidence("Meaning", QUOTE, context) == (
        f'- Meaning: "{QUOTE}"\n'
        "  What it shows: names who it happens with\n"
        "  The exchange around it:\n"
        "    Companion: who do you find it hardest to say no to?\n"
        f"    Person: {QUOTE}"
    )


def test_evidence_with_no_note_leaves_the_note_out() -> None:
    context = EvidenceContext(exchange=(ExchangeMessage(THEM, QUOTE, START),), note="")

    assert describe_evidence("Meaning", QUOTE, context) == (
        f'- Meaning: "{QUOTE}"\n  The exchange around it:\n    Person: {QUOTE}'
    )


def test_evidence_kept_before_its_context_was_saved_says_so() -> None:
    assert describe_evidence("Meaning", QUOTE, None) == (
        f'- Meaning: "{QUOTE}" {NO_CONTEXT}'
    )
