from collections.abc import Sequence
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import insert, select

from companion.adapters.postgres.journeys import context_from_json, context_to_json
from companion.adapters.postgres.tables import recognition_points
from companion.core.models import EvidenceContext, RecognitionPoint, RecognitionPointMet

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database


def recognition_point_from_row(row: Any) -> RecognitionPointMet:
    """Read one Recognition point from its row.

    Args:
        row: A `recognition_points` row.

    Returns:
        The point met.
    """
    context = context_from_json(row.context)
    return RecognitionPointMet(
        id=row.id,
        user_id=row.user_id,
        formulation_id=row.formulation_id,
        conversation_id=row.conversation_id,
        point=RecognitionPoint(row.point),
        quote=row.quote,
        context=context if context is not None else EvidenceContext((), ""),
        met_at=row.met_at,
    )


class PostgresRecognitionPointRepository:
    """Stores Recognition points in Postgres, each with a copy of its context."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, points: Sequence[RecognitionPointMet]) -> None:
        """Save Recognition points met.

        Args:
            points: The points to save.
        """
        if not points:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(recognition_points).values(
                    [
                        {
                            "id": point.id,
                            "user_id": point.user_id,
                            "formulation_id": point.formulation_id,
                            "conversation_id": point.conversation_id,
                            "point": point.point.value,
                            "quote": point.quote,
                            "context": context_to_json(point.context),
                            "met_at": point.met_at,
                        }
                        for point in points
                    ]
                )
            )

    def list_for_formulation(self, formulation_id: UUID) -> list[RecognitionPointMet]:
        """List the Recognition points kept for a Formulation, oldest first.

        Args:
            formulation_id: The Formulation's ID.

        Returns:
            The points.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(recognition_points)
                .where(recognition_points.c.formulation_id == formulation_id)
                .order_by(recognition_points.c.position)
            ).all()
        return [recognition_point_from_row(row) for row in rows]
