from collections.abc import Sequence
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import yaml

from companion.core.knowledge_cards import KnowledgeCard, KnowledgeCards
from companion.core.knowledge_fit_check import KnowledgeFitCheck
from companion.core.knowledge_retrieval import (
    KnowledgeRetrieval,
    earlier_texts_for_fit_check,
)
from companion.core.models import (
    ConversationMessage,
    Feature,
    KnowledgeEntry,
    KnowledgeType,
    MessageDirection,
    MessageKind,
    PlatformSettings,
    User,
    UserRole,
    UserSnapshot,
)
from companion.core.ports import Embedder, KnowledgeBaseRepository, Repositories
from tests.conftest import SEED_FILE
from tests.test_reply_tools import snapshot_for

SENT_AT = datetime(2026, 12, 10, 18, tzinfo=UTC)


def entry(name: str) -> KnowledgeEntry:
    """Make a published knowledge entry.

    Args:
        name: Its name.

    Returns:
        The entry.
    """
    return KnowledgeEntry(
        version_id=uuid4(),
        slug=name,
        name=name,
        type=KnowledgeType.MECHANISM,
        version=1,
        framework=None,
        definition=f"{name} defined.",
        explanation="",
        mechanism=None,
    )


class RecordingKnowledgeBase:
    """A knowledge base with fixed entries that records the searches asked."""

    def __init__(
        self, entries: list[KnowledgeEntry], by_meaning: list[KnowledgeEntry]
    ) -> None:
        """Keep the entries and what the meaning search gives.

        Args:
            entries: Every published entry, by item name.
            by_meaning: What the meaning search gives.
        """
        self.entries = entries
        self.by_meaning = by_meaning
        self.searches = 0

    def published_version_ids(self) -> list[UUID]:
        """The published versions' IDs."""
        return [found.version_id for found in self.entries]

    def published(self, version_ids: Sequence[UUID]) -> list[KnowledgeEntry]:
        """The entries asked for."""
        return [found for found in self.entries if found.version_id in version_ids]

    def closest_in_meaning(
        self, embedding: list[float], min_closeness: float, limit: int
    ) -> list[KnowledgeEntry]:
        """Record the search; give the meaning list."""
        self.searches += 1
        return self.by_meaning[:limit]

    def matching_words(self, text: str, limit: int) -> list[KnowledgeEntry]:
        """No word matches."""
        return []


class RecordingFitCheck:
    """A Fit Check that picks the entries it is told to and records its input."""

    def __init__(self, pick_names: Sequence[str] | None = None) -> None:
        """Keep the names to pick; None picks everything shown.

        Args:
            pick_names: The names to pick, best first.
        """
        self.pick_names = pick_names
        self.calls: list[tuple[str, list[str], list[str], list[str]]] = []

    def pick(
        self,
        snapshot: UserSnapshot,
        means: str,
        earlier_texts: Sequence[str],
        message_texts: Sequence[str],
        cards: Sequence[KnowledgeCard],
    ) -> list[KnowledgeEntry]:
        """Record the call and pick the named entries."""
        self.calls.append(
            (
                means,
                list(earlier_texts),
                list(message_texts),
                [shown.entry.name for shown in cards],
            )
        )
        if self.pick_names is None:
            return [shown.entry for shown in cards]
        by_name = {shown.entry.name: shown.entry for shown in cards}
        return [by_name[name] for name in self.pick_names if name in by_name]


class StillEmbedder:
    """An embedder that gives the same vector for any text."""

    def embed_query(self, text: str) -> list[float]:
        """A fixed vector."""
        return [0.0]


def snapshot(**settings: Any) -> UserSnapshot:
    """A snapshot where Knowledge works, with some settings changed.

    Args:
        settings: The Platform settings to change.

    Returns:
        The snapshot.
    """
    user = User(
        id=uuid4(), auth_id="user_x", email=None, created_at=SENT_AT, role=UserRole.USER
    )
    base = snapshot_for(user, Feature.KNOWLEDGE)
    values = {**yaml.safe_load(SEED_FILE.read_text()), **settings}
    return UserSnapshot(
        user=base.user,
        local_now=base.local_now,
        today=base.today,
        features=base.features,
        settings=PlatformSettings(values),
        trace=base.trace,
        tier=base.tier,
    )


def text_message(direction: MessageDirection, content: str) -> ConversationMessage:
    """A saved text.

    Args:
        direction: Who sent it.
        content: Its text.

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
    )


MESSAGES = [
    text_message(MessageDirection.INCOMING, "back from lunch"),
    text_message(MessageDirection.OUTGOING, "nice, what did you have?"),
    text_message(MessageDirection.INCOMING, "I shouldn't be setting expectations"),
    text_message(MessageDirection.INCOMING, "gotta let them be"),
    text_message(MessageDirection.OUTGOING, "how was it?"),
    text_message(MessageDirection.INCOMING, "my friends never ask"),
    text_message(MessageDirection.INCOMING, "anyway lol"),
]


def retrieval(
    knowledge_base: RecordingKnowledgeBase,
    fit_check: RecordingFitCheck,
    messages: list[ConversationMessage] = MESSAGES,
) -> KnowledgeRetrieval:
    """Build the retrieval on the fakes.

    Args:
        knowledge_base: The knowledge base.
        fit_check: The Fit Check.
        messages: The Conversation's messages.

    Returns:
        The retrieval.
    """
    repositories = SimpleNamespace(
        knowledge_base=knowledge_base,
        conversations=SimpleNamespace(list_messages=lambda conversation_id: messages),
    )
    return KnowledgeRetrieval(
        cast(Repositories, repositories),
        cast(Embedder, StillEmbedder()),
        cast(KnowledgeFitCheck, fit_check),
        KnowledgeCards(cast(KnowledgeBaseRepository, knowledge_base)),
    )


def test_the_fit_check_reads_every_card_and_what_they_are_going_through() -> None:
    published = [entry(f"item {number}") for number in range(1, 13)]
    knowledge_base = RecordingKnowledgeBase(published, [])
    fit_check = RecordingFitCheck(pick_names=["item 7", "item 2"])

    picked = retrieval(knowledge_base, fit_check).candidates(
        snapshot(knowledge_entries_per_reply=3), uuid4(), "They feel left out."
    )

    [(means, earlier, texts, shown)] = fit_check.calls
    assert means == "They feel left out."
    assert earlier == [
        "back from lunch",
        "I shouldn't be setting expectations",
        "gotta let them be",
    ]
    assert texts == ["my friends never ask", "anyway lol"]
    assert shown == [f"item {number}" for number in range(1, 13)]
    assert knowledge_base.searches == 0
    assert [found.name for found in picked] == ["item 7", "item 2"]


def test_what_the_fit_check_picks_is_cut_to_the_entries_per_reply() -> None:
    published = [entry(f"item {number}") for number in range(1, 5)]

    picked = retrieval(
        RecordingKnowledgeBase(published, []), RecordingFitCheck()
    ).candidates(snapshot(knowledge_entries_per_reply=2), uuid4(), "")

    assert [found.name for found in picked] == ["item 1", "item 2"]


def test_past_the_setting_search_trims_the_cards_first() -> None:
    published = [entry(f"item {number}") for number in range(1, 6)]
    knowledge_base = RecordingKnowledgeBase(published, [published[3], published[0]])
    fit_check = RecordingFitCheck()

    retrieval(knowledge_base, fit_check).candidates(
        snapshot(knowledge_cards_trim_past=4), uuid4(), "They feel left out."
    )

    [(_, _, _, shown)] = fit_check.calls
    assert shown == ["item 4", "item 1"]
    assert knowledge_base.searches == 1


def test_with_no_words_in_the_message_no_fit_check_is_made() -> None:
    fit_check = RecordingFitCheck()
    messages = [*MESSAGES, text_message(MessageDirection.OUTGOING, "how so?")]

    picked = retrieval(
        RecordingKnowledgeBase([entry("item 1")], []), fit_check, messages
    ).candidates(snapshot(), uuid4(), "")

    assert picked == []
    assert fit_check.calls == []


def test_the_earlier_texts_are_the_last_few_before_zephs_last_reply() -> None:
    assert earlier_texts_for_fit_check(MESSAGES, count=2) == [
        "I shouldn't be setting expectations",
        "gotta let them be",
    ]
    assert earlier_texts_for_fit_check(MESSAGES, count=0) == []
    assert earlier_texts_for_fit_check(MESSAGES[-2:]) == []
