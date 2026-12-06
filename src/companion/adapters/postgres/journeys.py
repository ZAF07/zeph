from collections import defaultdict
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from companion.adapters.postgres.tables import (
    curiosities,
    declined_journeys,
    journey_asks,
    journey_steps,
    journeys,
)
from companion.core.models import (
    CuriosityAim,
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyStage,
    JourneyStatus,
    JourneyStep,
    JourneyStepName,
    JourneyStepStatus,
)

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database


def step_from_row(row: Any) -> JourneyStep:
    """Read one Journey Step from its row.

    Args:
        row: A `journey_steps` row.

    Returns:
        The step.
    """
    return JourneyStep(
        id=row.id,
        journey_id=row.journey_id,
        stage=JourneyStage(row.stage),
        step=JourneyStepName(row.step),
        status=JourneyStepStatus(row.status),
        goal=row.goal,
        updated_at=row.updated_at,
        scheduled_at=row.scheduled_at,
        reached_at=row.reached_at,
        outcome=row.outcome,
    )


def journey_from_row(row: Any, steps: list[JourneyStep]) -> Journey:
    """Read one Journey from its row and its steps.

    Args:
        row: A `journeys` row.
        steps: Its steps, in order.

    Returns:
        The Journey.
    """
    return Journey(
        id=row.id,
        user_id=row.user_id,
        formulation_id=row.formulation_id,
        stage=JourneyStage(row.stage),
        status=JourneyStatus(row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
        steps=tuple(steps),
        pause_until=row.pause_until,
        no_count=row.no_count,
        brush_offs=row.brush_offs,
    )


def ask_from_row(row: Any) -> JourneyAsk:
    """Read one Journey ask from its row.

    Args:
        row: A `journey_asks` row.

    Returns:
        The ask.
    """
    return JourneyAsk(
        journey_step_id=row.journey_step_id,
        conversation_id=row.conversation_id,
        asked_at=row.asked_at,
        raised_by=JourneyAskRaiser(row.raised_by),
    )


class PostgresJourneyRepository:
    """Stores each User's Journeys, their steps and their asks in Postgres."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_for_user(self, user_id: UUID) -> list[Journey]:
        """List a User's Journeys with their steps.

        Args:
            user_id: The User's ID.

        Returns:
            Their Journeys, the first made first, each with its steps in
            order.
        """
        with self._database.connect() as connection:
            journey_rows = connection.execute(
                select(journeys)
                .where(journeys.c.user_id == user_id)
                .order_by(journeys.c.created_at, journeys.c.id)
            ).all()
            step_rows = connection.execute(
                select(journey_steps)
                .join(journeys, journeys.c.id == journey_steps.c.journey_id)
                .where(journeys.c.user_id == user_id)
                .order_by(journey_steps.c.position)
            ).all()
        steps_by_journey: dict[UUID, list[JourneyStep]] = defaultdict(list)
        for row in step_rows:
            steps_by_journey[row.journey_id].append(step_from_row(row))
        return [journey_from_row(row, steps_by_journey[row.id]) for row in journey_rows]

    def save(self, journey: Journey) -> None:
        """Save a Journey and its steps, new or changed.

        Args:
            journey: The Journey as it should be stored.
        """
        journey_values = {
            "id": journey.id,
            "user_id": journey.user_id,
            "formulation_id": journey.formulation_id,
            "stage": journey.stage.value,
            "status": journey.status.value,
            "pause_until": journey.pause_until,
            "no_count": journey.no_count,
            "brush_offs": journey.brush_offs,
            "created_at": journey.created_at,
            "updated_at": journey.updated_at,
        }
        journey_statement = insert(journeys).values(**journey_values)
        with self._database.begin() as connection:
            connection.execute(
                journey_statement.on_conflict_do_update(
                    index_elements=[journeys.c.id],
                    set_={
                        key: journey_statement.excluded[key]
                        for key in journey_values
                        if key not in ("id", "user_id", "created_at")
                    },
                )
            )
            for position, step in enumerate(journey.steps):
                step_values = {
                    "id": step.id,
                    "journey_id": journey.id,
                    "position": position,
                    "stage": step.stage.value,
                    "step": step.step.value,
                    "status": step.status.value,
                    "goal": step.goal,
                    "scheduled_at": step.scheduled_at,
                    "reached_at": step.reached_at,
                    "outcome": step.outcome,
                    "updated_at": step.updated_at,
                }
                step_statement = insert(journey_steps).values(**step_values)
                connection.execute(
                    step_statement.on_conflict_do_update(
                        index_elements=[journey_steps.c.id],
                        set_={
                            key: step_statement.excluded[key]
                            for key in (
                                "status",
                                "goal",
                                "scheduled_at",
                                "reached_at",
                                "outcome",
                                "updated_at",
                            )
                        },
                    )
                )

    def delete_declined(self, journey: Journey, declined_at: datetime) -> None:
        """Delete a Journey the User said a second "no" to, and remember the "no".

        Its steps and any Curiosity about them go with it. Its Formulation
        and stage are kept, with no content, so that stage is never offered
        again for that Formulation.

        Args:
            journey: The Journey.
            declined_at: When they said it.
        """
        with self._database.begin() as connection:
            if journey.formulation_id is not None:
                connection.execute(
                    insert(declined_journeys)
                    .values(
                        formulation_id=journey.formulation_id,
                        stage=journey.stage.value,
                        user_id=journey.user_id,
                        declined_at=declined_at,
                    )
                    .on_conflict_do_nothing()
                )
            connection.execute(delete(journeys).where(journeys.c.id == journey.id))

    def list_declined(self, user_id: UUID) -> set[tuple[UUID, JourneyStage]]:
        """List the Formulations and stages a User declined for good.

        Args:
            user_id: The User's ID.

        Returns:
            Each declined Formulation's ID with its stage.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(declined_journeys).where(declined_journeys.c.user_id == user_id)
            ).all()
        return {(row.formulation_id, JourneyStage(row.stage)) for row in rows}

    def record_ask(self, user_id: UUID, ask: JourneyAsk) -> None:
        """Keep that a step was raised in a Conversation; once per Conversation.

        Args:
            user_id: The User.
            ask: The step raised, where, when and by whom; a step already
                raised in that Conversation keeps its first ask.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(journey_asks)
                .values(
                    journey_step_id=ask.journey_step_id,
                    conversation_id=ask.conversation_id,
                    user_id=user_id,
                    asked_at=ask.asked_at,
                    raised_by=ask.raised_by.value,
                )
                .on_conflict_do_nothing()
            )

    def list_asks_since(self, user_id: UUID, since: datetime) -> list[JourneyAsk]:
        """List a User's Journey asks since a time.

        Args:
            user_id: The User.
            since: The earliest time to include.

        Returns:
            The asks, oldest first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(journey_asks)
                .where(
                    journey_asks.c.user_id == user_id,
                    journey_asks.c.asked_at >= since,
                )
                .order_by(journey_asks.c.asked_at)
            ).all()
        return [ask_from_row(row) for row in rows]

    def list_asked_in(self, conversation_id: UUID) -> list[JourneyAsk]:
        """List the Journey steps raised in a Conversation.

        Args:
            conversation_id: The Conversation.

        Returns:
            Its asks, oldest first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(journey_asks)
                .where(journey_asks.c.conversation_id == conversation_id)
                .order_by(journey_asks.c.asked_at)
            ).all()
        return [ask_from_row(row) for row in rows]

    def list_invitations_raised_since(
        self, user_id: UUID, since: datetime
    ) -> list[datetime]:
        """List when a User's stage invitation Curiosities were asked since a time.

        Args:
            user_id: The User.
            since: The earliest time to include.

        Returns:
            When each was raised, oldest first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities.c.raised_at)
                .where(
                    curiosities.c.user_id == user_id,
                    curiosities.c.aim == CuriosityAim.JOURNEY_INVITATION.value,
                    curiosities.c.raised_at >= since,
                )
                .order_by(curiosities.c.raised_at)
            ).all()
        return [row.raised_at for row in rows]

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete all of a User's Journeys.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(declined_journeys).where(declined_journeys.c.user_id == user_id)
            )
            connection.execute(delete(journeys).where(journeys.c.user_id == user_id))
