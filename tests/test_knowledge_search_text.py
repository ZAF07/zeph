from datetime import UTC, datetime
from uuid import uuid4

import pytest

from companion.core.knowledge_retrieval import (
    KnowledgeSearchText,
    casual_min_closeness,
    casual_search_text,
    message_texts_to_search,
)
from companion.core.models import (
    ConversationMessage,
    MessageDirection,
    MessageKind,
    RepliedToSender,
    RepliedToText,
)


def test_meaning_is_they_mean_plus_the_latest_message_and_words_the_message_only() -> (
    None
):
    search = casual_search_text(
        "They hold their girlfriend to a standard they don't meet.", ["Hmm say more"]
    )

    assert search == KnowledgeSearchText(
        meaning="They hold their girlfriend to a standard they don't meet.\n"
        "Hmm say more",
        words="Hmm say more",
    )


def test_the_replied_to_text_is_searched_with_the_latest_message() -> None:
    search = casual_search_text(
        "They mean the plan to call mum.", ["call mum tonight?", "not yet"]
    )

    assert (
        search.meaning == "They mean the plan to call mum.\ncall mum tonight?\nnot yet"
    )
    assert search.words == "call mum tonight?\nnot yet"


def test_with_no_they_mean_the_latest_message_alone_is_searched() -> None:
    search = casual_search_text("", ["the 'i' was just a typo 😁"])

    assert search == KnowledgeSearchText(
        meaning="the 'i' was just a typo 😁", words="the 'i' was just a typo 😁"
    )


def test_a_blank_they_mean_is_left_out() -> None:
    assert casual_search_text("  ", ["hello"]).meaning == "hello"


def test_with_no_latest_message_nothing_is_searched_by_words() -> None:
    assert casual_search_text("They're saying hi.", []) == KnowledgeSearchText(
        meaning="They're saying hi.", words=""
    )


def test_an_item_must_stand_out_from_the_average_by_the_set_points() -> None:
    assert casual_min_closeness(60, average_closeness=0.58, stand_out_points=6) == (
        pytest.approx(0.64)
    )


def test_the_closeness_bar_stays_the_floor_when_the_average_is_low() -> None:
    assert casual_min_closeness(60, average_closeness=0.40, stand_out_points=6) == (
        pytest.approx(0.60)
    )


def test_zero_stand_out_points_turns_the_check_off() -> None:
    assert casual_min_closeness(60, average_closeness=0.70, stand_out_points=0) == (
        pytest.approx(0.60)
    )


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
