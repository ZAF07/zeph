from collections.abc import Sequence
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import insert, select

from companion.adapters.postgres.journeys import context_from_json, context_to_json
from companion.adapters.postgres.tables import gap_notes
from companion.core.models import EvidenceContext, GapKind, GapNote

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database


def gap_note_from_row(row: Any) -> GapNote:
    """Read one Gap note from its row.

    Args:
        row: A `gap_notes` row.

    Returns:
        The note.
    """
    context = context_from_json(row.context)
    return GapNote(
        id=row.id,
        user_id=row.user_id,
        journey_id=row.journey_id,
        journey_step_id=row.journey_step_id,
        conversation_id=row.conversation_id,
        direction_id=row.direction_id,
        kind=GapKind(row.kind),
        gap=row.gap,
        quote=row.quote,
        context=context if context is not None else EvidenceContext((), ""),
        made_at=row.made_at,
    )


class PostgresGapNoteRepository:
    """Stores Gap notes in Postgres, each with a copy of its context."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, note: GapNote) -> None:
        """Save a Gap note.

        Args:
            note: The note to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(gap_notes).values(
                    id=note.id,
                    user_id=note.user_id,
                    journey_id=note.journey_id,
                    journey_step_id=note.journey_step_id,
                    conversation_id=note.conversation_id,
                    direction_id=note.direction_id,
                    kind=note.kind.value,
                    gap=note.gap,
                    quote=note.quote,
                    context=context_to_json(note.context),
                    made_at=note.made_at,
                )
            )

    def list_for_conversation(self, conversation_id: UUID) -> list[GapNote]:
        """List the Gap notes kept in a Conversation, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The notes.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(gap_notes)
                .where(gap_notes.c.conversation_id == conversation_id)
                .order_by(gap_notes.c.position)
            ).all()
        return [gap_note_from_row(row) for row in rows]

    def list_for_journeys(self, journey_ids: Sequence[UUID]) -> list[GapNote]:
        """List the Gap notes kept on some Journeys, oldest first.

        Args:
            journey_ids: The Journeys' IDs.

        Returns:
            The notes.
        """
        if not journey_ids:
            return []
        with self._database.connect() as connection:
            rows = connection.execute(
                select(gap_notes)
                .where(gap_notes.c.journey_id.in_(list(journey_ids)))
                .order_by(gap_notes.c.position)
            ).all()
        return [gap_note_from_row(row) for row in rows]
