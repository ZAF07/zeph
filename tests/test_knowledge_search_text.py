from datetime import UTC, datetime
from uuid import uuid4

from companion.core.knowledge_retrieval import (
    KnowledgeSearchText,
    fit_search_text,
    message_texts_to_search,
)
from companion.core.models import (
    ConversationMessage,
    MessageDirection,
    MessageKind,
    RepliedToSender,
    RepliedToText,
)


def test_the_trim_search_reads_they_mean_and_their_texts_and_words_the_texts() -> None:
    search = fit_search_text(
        "They wonder if expecting friends to reach out is wrong.",
        ["I shouldn't be setting expectations on them"],
        ["if you can help then great"],
    )

    assert search == KnowledgeSearchText(
        meaning="They wonder if expecting friends to reach out is wrong.\n"
        "I shouldn't be setting expectations on them\nif you can help then great",
        words="I shouldn't be setting expectations on them\nif you can help then great",
    )


def test_a_blank_they_mean_is_left_out_of_the_trim_search() -> None:
    assert fit_search_text("  ", [], ["hello"]).meaning == "hello"


SENT_AT = datetime(2026, 12, 10, 18, tzinfo=UTC)


def chat_message(
    direction: MessageDirection, content: str, replied_to: str | None = None
) -> ConversationMessage:
    """Make a saved text message.

    Args:
        direction: Who sent it.
        content: Its text.
        replied_to: The text it replies to, if any.

    Returns:
        The message.
    """
    return ConversationMessage(
        id=uuid4(),
        conversation_id=uuid4(),
        direction=direction,
        kind=MessageKind.TEXT,
        content=content,
        sent_at=SENT_AT,
        replied_to=(
            RepliedToText(
                sender=RepliedToSender.COMPANION,
                sent_at=SENT_AT,
                kind=MessageKind.TEXT,
                text=replied_to,
            )
            if replied_to
            else None
        ),
    )


def test_every_text_since_zephs_last_reply_is_the_message() -> None:
    messages = [
        chat_message(MessageDirection.INCOMING, "hey"),
        chat_message(MessageDirection.OUTGOING, "hey you"),
        chat_message(MessageDirection.INCOMING, "my friends never ask how i'm doing"),
        chat_message(MessageDirection.INCOMING, "like i always have to reach out"),
        chat_message(MessageDirection.INCOMING, "anyway lol"),
    ]

    assert message_texts_to_search(messages) == [
        "my friends never ask how i'm doing",
        "like i always have to reach out",
        "anyway lol",
    ]


def test_each_text_comes_after_the_text_it_replies_to() -> None:
    messages = [
        chat_message(MessageDirection.OUTGOING, "call mum tonight?"),
        chat_message(MessageDirection.INCOMING, "not yet", replied_to="call mum?"),
        chat_message(MessageDirection.INCOMING, "maybe sunday"),
    ]

    assert message_texts_to_search(messages) == ["call mum?", "not yet", "maybe sunday"]


def test_with_no_reply_yet_every_text_is_the_message() -> None:
    messages = [
        chat_message(MessageDirection.INCOMING, "hi"),
        chat_message(MessageDirection.INCOMING, "you there?"),
    ]

    assert message_texts_to_search(messages) == ["hi", "you there?"]


def test_a_message_with_no_words_has_nothing_to_search() -> None:
    messages = [
        chat_message(MessageDirection.INCOMING, "hi"),
        chat_message(MessageDirection.OUTGOING, "hey"),
    ]

    assert message_texts_to_search(messages) == []
