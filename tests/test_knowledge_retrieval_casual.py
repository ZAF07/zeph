from collections.abc import Sequence
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest
import yaml

from companion.core.knowledge_fit_check import KnowledgeFitCheck
from companion.core.knowledge_retrieval import FIT_CHECK_POOL, KnowledgeRetrieval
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
from companion.core.ports import Embedder, Repositories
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
    """A knowledge base with fixed results that records what it was asked."""

    def __init__(
        self,
        by_meaning: list[KnowledgeEntry],
        by_words: list[KnowledgeEntry],
        average: float = 0.5,
    ) -> None:
        """Keep the results to give.

        Args:
            by_meaning: What the meaning search gives.
            by_words: What the word search gives.
            average: The average closeness to give.
        """
        self.by_meaning = by_meaning
        self.by_words = by_words
        self.average = average
        self.min_closeness: list[float] = []
        self.limits: list[int] = []
        self.averages_asked = 0

    def average_closeness(self, embedding: list[float]) -> float:
        """Give the set average."""
        self.averages_asked += 1
        return self.average

    def closest_in_meaning(
        self, embedding: list[float], min_closeness: float, limit: int
    ) -> list[KnowledgeEntry]:
        """Record the floor and limit; give the meaning list."""
        self.min_closeness.append(min_closeness)
        self.limits.append(limit)
        return self.by_meaning[:limit]

    def matching_words(self, text: str, limit: int) -> list[KnowledgeEntry]:
        """Give the word list."""
        return self.by_words[:limit]


class RecordingFitCheck:
    """A Fit Check that keeps the entries it is told to and records its input."""

    def __init__(self, keep_names: Sequence[str] | None = None) -> None:
        """Keep the names to keep; None keeps everything.

        Args:
            keep_names: The names to keep, best first.
        """
        self.keep_names = keep_names
        self.calls: list[tuple[str, list[str], list[str]]] = []

    def keep(
        self,
        snapshot: UserSnapshot,
        means: str,
        message_texts: Sequence[str],
        entries: Sequence[KnowledgeEntry],
    ) -> list[KnowledgeEntry]:
        """Record the call and keep the named entries."""
        self.calls.append(
            (means, list(message_texts), [found.name for found in entries])
        )
        if self.keep_names is None:
            return list(entries)
        by_name = {found.name: found for found in entries}
        return [by_name[name] for name in self.keep_names if name in by_name]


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
    text_message(MessageDirection.OUTGOING, "how was it?"),
    text_message(MessageDirection.INCOMING, "my friends never ask"),
    text_message(MessageDirection.INCOMING, "anyway lol"),
]


def retrieval(
    knowledge_base: RecordingKnowledgeBase, fit_check: RecordingFitCheck
) -> KnowledgeRetrieval:
    """Build the retrieval on the fakes.

    Args:
        knowledge_base: The knowledge base.
        fit_check: The Fit Check.

    Returns:
        The retrieval.
    """
    repositories = SimpleNamespace(
        knowledge_base=knowledge_base,
        conversations=SimpleNamespace(list_messages=lambda conversation_id: MESSAGES),
    )
    return KnowledgeRetrieval(
        cast(Repositories, repositories),
        cast(Embedder, StillEmbedder()),
        cast(KnowledgeFitCheck, fit_check),
    )


def test_an_entry_must_stand_out_from_the_average_as_well_as_pass_the_bar() -> None:
    knowledge_base = RecordingKnowledgeBase([], [], average=0.58)

    retrieval(knowledge_base, RecordingFitCheck()).candidates(
        snapshot(knowledge_closeness_percent=60, knowledge_stand_out_points=6),
        uuid4(),
        "They feel left out.",
    )

    assert knowledge_base.min_closeness == [pytest.approx(0.64)]


def test_with_no_stand_out_points_the_average_is_never_asked_for() -> None:
    knowledge_base = RecordingKnowledgeBase([], [], average=0.58)

    retrieval(knowledge_base, RecordingFitCheck()).candidates(
        snapshot(knowledge_closeness_percent=60, knowledge_stand_out_points=0),
        uuid4(),
        "They feel left out.",
    )

    assert knowledge_base.min_closeness == [pytest.approx(0.60)]
    assert knowledge_base.averages_asked == 0


def test_the_fit_check_reads_a_wide_pool_and_the_message_and_keeps_what_fits() -> None:
    found = [entry(f"item {number}") for number in range(1, 13)]
    knowledge_base = RecordingKnowledgeBase(found, [])
    fit_check = RecordingFitCheck(keep_names=["item 7", "item 2"])

    kept = retrieval(knowledge_base, fit_check).candidates(
        snapshot(knowledge_entries_per_reply=3), uuid4(), "They feel left out."
    )

    assert knowledge_base.limits == [FIT_CHECK_POOL]
    [(means, texts, shown)] = fit_check.calls
    assert means == "They feel left out."
    assert texts == ["my friends never ask", "anyway lol"]
    assert shown == [f"item {number}" for number in range(1, FIT_CHECK_POOL + 1)]
    assert [found.name for found in kept] == ["item 7", "item 2"]


def test_what_the_fit_check_keeps_is_cut_to_the_entries_per_reply() -> None:
    found = [entry(f"item {number}") for number in range(1, 5)]
    knowledge_base = RecordingKnowledgeBase(found, [])

    kept = retrieval(knowledge_base, RecordingFitCheck()).candidates(
        snapshot(knowledge_entries_per_reply=2), uuid4(), ""
    )

    assert [found.name for found in kept] == ["item 1", "item 2"]
