"""Journey memory in Postgres: questions, matching words and knowledge offered.

Every row belongs to one Journey and is deleted with it, so Delete My Data
and Account Deletion remove it when they delete the User's Journeys.
"""

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert

from companion.adapters.postgres.journeys import context_from_json, context_to_json
from companion.adapters.postgres.tables import (
    journey_knowledge_offered,
    journey_matching_words,
    journey_questions,
)
from companion.core.models import (
    EvidenceContext,
    HowItLanded,
    JourneyMemory,
    JourneyQuestion,
    JourneyStepName,
    KnowledgeOffered,
    MatchingWords,
    QuestionStatus,
    WordsFit,
)

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database

MEMORY_TABLES = (journey_questions, journey_matching_words, journey_knowledge_offered)


def question_from_row(row: Any) -> JourneyQuestion:
    """Read one Journey question from its row.

    Args:
        row: A `journey_questions` row.

    Returns:
        The question.
    """
    return JourneyQuestion(
        id=row.id,
        user_id=row.user_id,
        journey_id=row.journey_id,
        question=row.question,
        why=row.why,
        state=JourneyStepName(row.state),
        status=QuestionStatus(row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
        held_reason=row.held_reason,
        asked_at=row.asked_at,
        answer=row.answer,
        answer_context=context_from_json(row.answer_context),
    )


def words_from_row(row: Any) -> MatchingWords:
    """Read one piece of matching words from its row.

    Args:
        row: A `journey_matching_words` row.

    Returns:
        The words.
    """
    context = context_from_json(row.context)
    return MatchingWords(
        id=row.id,
        user_id=row.user_id,
        journey_id=row.journey_id,
        quote=row.quote,
        context=context if context is not None else EvidenceContext((), ""),
        fit=WordsFit(row.fit),
        part=row.part,
        kept_at=row.kept_at,
    )


def offered_from_row(row: Any) -> KnowledgeOffered:
    """Read one piece of knowledge offered from its row.

    Args:
        row: A `journey_knowledge_offered` row.

    Returns:
        The knowledge offered.
    """
    return KnowledgeOffered(
        id=row.id,
        user_id=row.user_id,
        journey_id=row.journey_id,
        knowledge_version_id=row.knowledge_version_id,
        name=row.name,
        said=row.said,
        landed=HowItLanded(row.landed),
        offered_at=row.offered_at,
    )


class PostgresJourneyMemoryRepository:
    """Stores each Journey's memory in Postgres."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def read(self, journey_id: UUID) -> JourneyMemory:
        """Read a Journey's memory.

        Args:
            journey_id: The Journey's ID.

        Returns:
            Its questions, matching words and knowledge offered, each
            oldest first.
        """
        with self._database.connect() as connection:
            questions, words, offered = (
                connection.execute(
                    select(table)
                    .where(table.c.journey_id == journey_id)
                    .order_by(table.c.position)
                ).all()
                for table in MEMORY_TABLES
            )
        return JourneyMemory(
            questions=tuple(question_from_row(row) for row in questions),
            words=tuple(words_from_row(row) for row in words),
            offered=tuple(offered_from_row(row) for row in offered),
        )

    def save_question(self, question: JourneyQuestion) -> None:
        """Save a Journey question, new or changed.

        Args:
            question: The question as it should be stored.
        """
        values = {
            "id": question.id,
            "user_id": question.user_id,
            "journey_id": question.journey_id,
            "question": question.question,
            "why": question.why,
            "state": question.state.value,
            "status": question.status.value,
            "held_reason": question.held_reason,
            "asked_at": question.asked_at,
            "answer": question.answer,
            "answer_context": (
                context_to_json(question.answer_context)
                if question.answer_context is not None
                else None
            ),
            "created_at": question.created_at,
            "updated_at": question.updated_at,
        }
        statement = insert(journey_questions).values(**values)
        with self._database.begin() as connection:
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[journey_questions.c.id],
                    set_={
                        key: statement.excluded[key]
                        for key in values
                        if key not in ("id", "user_id", "journey_id", "created_at")
                    },
                )
            )

    def add_words(self, words: Sequence[MatchingWords]) -> None:
        """Save matching words.

        Args:
            words: The words to save.
        """
        if not words:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(journey_matching_words).values(
                    [
                        {
                            "id": item.id,
                            "user_id": item.user_id,
                            "journey_id": item.journey_id,
                            "quote": item.quote,
                            "context": context_to_json(item.context),
                            "fit": item.fit.value,
                            "part": item.part,
                            "kept_at": item.kept_at,
                        }
                        for item in words
                    ]
                )
            )

    def delete_question(self, question_id: UUID) -> None:
        """Delete one Journey question, which a dropped reply saved.

        Args:
            question_id: Its ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(journey_questions).where(journey_questions.c.id == question_id)
            )

    def delete_words(self, word_ids: Sequence[UUID]) -> None:
        """Delete matching words, which a dropped reply saved.

        Args:
            word_ids: Their IDs.
        """
        if not word_ids:
            return
        with self._database.begin() as connection:
            connection.execute(
                delete(journey_matching_words).where(
                    journey_matching_words.c.id.in_(list(word_ids))
                )
            )

    def add_offered(self, offered: Sequence[KnowledgeOffered]) -> None:
        """Save knowledge offered in a sent reply.

        Args:
            offered: The knowledge offered.
        """
        if not offered:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(journey_knowledge_offered).values(
                    [
                        {
                            "id": item.id,
                            "user_id": item.user_id,
                            "journey_id": item.journey_id,
                            "knowledge_version_id": item.knowledge_version_id,
                            "name": item.name,
                            "said": item.said,
                            "landed": item.landed.value,
                            "offered_at": item.offered_at,
                        }
                        for item in offered
                    ]
                )
            )

    def set_landed(self, offered_id: UUID, landed: HowItLanded) -> None:
        """Keep how a piece of knowledge offered landed.

        Args:
            offered_id: The knowledge offered.
            landed: How it landed.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(journey_knowledge_offered)
                .where(journey_knowledge_offered.c.id == offered_id)
                .values(landed=landed.value)
            )

    def move(self, from_journey_id: UUID, to_journey_id: UUID) -> None:
        """Move one Journey's memory to another Journey.

        Args:
            from_journey_id: The Journey it was kept on.
            to_journey_id: The Journey that carries it on.
        """
        with self._database.begin() as connection:
            for table in MEMORY_TABLES:
                connection.execute(
                    update(table)
                    .where(table.c.journey_id == from_journey_id)
                    .values(journey_id=to_journey_id)
                )
