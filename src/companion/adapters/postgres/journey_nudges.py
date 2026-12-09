from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from companion.adapters.postgres.tables import journey_nudges
from companion.core.models import JourneyNudge, NudgeState

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database


def journey_nudge_from_row(row: Any) -> JourneyNudge:
    """Read one Journey nudge from its row.

    Args:
        row: A `journey_nudges` row.

    Returns:
        The nudge.
    """
    return JourneyNudge(
        id=row.id,
        user_id=row.user_id,
        conversation_id=row.conversation_id,
        direction_id=row.direction_id,
        state=NudgeState(row.state),
        journey_ids=tuple(UUID(journey_id) for journey_id in row.journey_ids),
        picked_journey_id=row.picked_journey_id,
        offered_at=row.offered_at,
        updated_at=row.updated_at,
    )


class PostgresJourneyNudgeRepository:
    """Stores the Journey nudges the Casual Planner makes, one per Conversation."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def save(self, nudge: JourneyNudge) -> None:
        """Save a Journey nudge, new or changed.

        Args:
            nudge: The nudge as it should be stored.
        """
        values = {
            "id": nudge.id,
            "user_id": nudge.user_id,
            "conversation_id": nudge.conversation_id,
            "direction_id": nudge.direction_id,
            "state": nudge.state.value,
            "journey_ids": [str(journey_id) for journey_id in nudge.journey_ids],
            "picked_journey_id": nudge.picked_journey_id,
            "offered_at": nudge.offered_at,
            "updated_at": nudge.updated_at,
        }
        statement = insert(journey_nudges).values(**values)
        with self._database.begin() as connection:
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[journey_nudges.c.id],
                    set_={key: statement.excluded[key] for key in values},
                )
            )

    def get_for_conversation(self, conversation_id: UUID) -> JourneyNudge | None:
        """Find a Conversation's Journey nudge.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            Its nudge; None when none was made.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(journey_nudges).where(
                    journey_nudges.c.conversation_id == conversation_id
                )
            ).first()
        return journey_nudge_from_row(row) if row is not None else None

    def list_since(self, user_id: UUID, since: datetime) -> list[JourneyNudge]:
        """List a User's Journey nudges offered since a time, oldest first.

        Args:
            user_id: The User's ID.
            since: The earliest offer time to include.

        Returns:
            The nudges.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(journey_nudges)
                .where(
                    journey_nudges.c.user_id == user_id,
                    journey_nudges.c.offered_at > since,
                )
                .order_by(journey_nudges.c.offered_at)
            ).all()
        return [journey_nudge_from_row(row) for row in rows]
