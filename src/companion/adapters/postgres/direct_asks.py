from dataclasses import asdict
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import insert, select

from companion.adapters.postgres.tables import direct_asks
from companion.core.models import (
    ActAsk,
    ActAskCase,
    ActAskUnderstand,
    DirectAskRecord,
    Direction,
    ObservationType,
)

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database


def act_ask_to_json(act_ask: ActAsk | None) -> dict[str, Any] | None:
    """Write a Direct ask as JSON.

    Args:
        act_ask: The ask; None for none.

    Returns:
        Its fields, the theory's ID as text; None for none.
    """
    if act_ask is None:
        return None
    values = asdict(act_ask)
    values["theory_id"] = str(act_ask.theory_id) if act_ask.theory_id else None
    return values


def act_ask_from_json(stored: dict[str, Any] | None) -> ActAsk | None:
    """Read a Direct ask saved as JSON.

    Args:
        stored: The ask as saved; None for none.

    Returns:
        The ask; None for none.
    """
    if stored is None:
        return None
    return ActAsk(
        case=ActAskCase(stored["case"]),
        about=stored["about"],
        quote=stored["quote"],
        observation_type=ObservationType(stored["observation_type"]),
        understand=(
            ActAskUnderstand(stored["understand"]) if stored["understand"] else None
        ),
        practices_now=stored["practices_now"],
        theory_id=UUID(stored["theory_id"]) if stored["theory_id"] else None,
    )


def direct_ask_from_row(row: Any) -> DirectAskRecord:
    """Read one Direct ask record from its row.

    Args:
        row: A `direct_asks` row.

    Returns:
        The record.
    """
    return DirectAskRecord(
        id=row.id,
        user_id=row.user_id,
        conversation_id=row.conversation_id,
        message_id=row.message_id,
        act_ask=act_ask_from_json(row.act_ask),
        step_aim=row.step_aim,
        next_direction=Direction(row.next_direction) if row.next_direction else None,
        next_journey_id=row.next_journey_id,
        made_at=row.made_at,
    )


class PostgresDirectAskRepository:
    """Stores the Act Stage Planner's Direct ask forms in Postgres."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, record: DirectAskRecord) -> None:
        """Save a Direct ask record.

        Args:
            record: The record to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(direct_asks).values(
                    id=record.id,
                    user_id=record.user_id,
                    conversation_id=record.conversation_id,
                    message_id=record.message_id,
                    act_ask=act_ask_to_json(record.act_ask),
                    step_aim=record.step_aim,
                    next_direction=(
                        record.next_direction.value if record.next_direction else None
                    ),
                    next_journey_id=record.next_journey_id,
                    made_at=record.made_at,
                )
            )

    def list_for_conversation(self, conversation_id: UUID) -> list[DirectAskRecord]:
        """List a Conversation's Direct ask records, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The records.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(direct_asks)
                .where(direct_asks.c.conversation_id == conversation_id)
                .order_by(direct_asks.c.position)
            ).all()
        return [direct_ask_from_row(row) for row in rows]
