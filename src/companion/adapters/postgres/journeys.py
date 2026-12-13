from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Connection, bindparam, delete, select, update
from sqlalchemy.dialects.postgresql import insert

from companion.adapters.postgres.tables import (
    change_plans,
    declined_journeys,
    journey_asks,
    journey_follow_ups,
    journey_steps,
    journeys,
    reflections,
)
from companion.core.models import (
    ChangePlan,
    ChangePlanStatus,
    ChangePlanTry,
    EvidenceContext,
    ExchangeMessage,
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyFollowUp,
    JourneyStage,
    JourneyStatus,
    JourneyStep,
    JourneyStepName,
    JourneyStepStatus,
    MessageDirection,
    Reflection,
    ReviewResult,
)

if TYPE_CHECKING:
    from companion.adapters.postgres.repositories import Database


def context_to_json(context: EvidenceContext | None) -> dict[str, Any] | None:
    """Write a piece of evidence's context as JSON, to store.

    Args:
        context: The exchange and note; None for none.

    Returns:
        {"note": ..., "exchange": [{"direction", "text", "sent_at"}]}; None
        for none.
    """
    if context is None:
        return None
    return {
        "note": context.note,
        "exchange": [
            {
                "direction": line.direction.value,
                "text": line.text,
                "sent_at": line.sent_at.isoformat(),
            }
            for line in context.exchange
        ],
    }


def context_from_json(value: Any) -> EvidenceContext | None:
    """Read a piece of evidence's context as stored.

    Args:
        value: The stored JSON; None for none.

    Returns:
        The exchange and note; None for none ("no context").
    """
    if value is None:
        return None
    return EvidenceContext(
        exchange=tuple(
            ExchangeMessage(
                direction=MessageDirection(line["direction"]),
                text=line["text"],
                sent_at=datetime.fromisoformat(line["sent_at"]),
            )
            for line in value["exchange"]
        ),
        note=value["note"],
    )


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
        outcome_context=context_from_json(row.outcome_context),
        follow_up_held=row.follow_up_held,
        follow_up_retry_at=row.follow_up_retry_at,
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
        paused_at=row.paused_at,
        no_count=row.no_count,
        brush_offs=row.brush_offs,
        observation_id=row.observation_id,
        due_conversations=row.due_conversations,
        inconclusive_at=row.inconclusive_at,
    )


def follow_up_from_row(row: Any) -> JourneyFollowUp:
    """Read one Journey Follow-up from its row.

    Args:
        row: A `journey_follow_ups` row.

    Returns:
        The Follow-up.
    """
    return JourneyFollowUp(
        id=row.id,
        user_id=row.user_id,
        journey_step_id=row.journey_step_id,
        covered=row.covered,
        decided_at=row.decided_at,
        message=row.message,
        woven_in=row.woven_in,
        conversation_id=row.conversation_id,
        replied_at=row.replied_at,
        curiosity_id=row.curiosity_id,
    )


def follow_up_values(follow_up: JourneyFollowUp) -> dict[str, Any]:
    """Write a Journey Follow-up as its row's values.

    Args:
        follow_up: The Follow-up.

    Returns:
        The `journey_follow_ups` values.
    """
    return {
        "id": follow_up.id,
        "user_id": follow_up.user_id,
        "journey_step_id": follow_up.journey_step_id,
        "covered": follow_up.covered,
        "decided_at": follow_up.decided_at,
        "message": follow_up.message,
        "woven_in": follow_up.woven_in,
        "conversation_id": follow_up.conversation_id,
        "replied_at": follow_up.replied_at,
        "curiosity_id": follow_up.curiosity_id,
    }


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
        starts_journey=row.starts_journey,
    )


def save_journey(connection: Connection, journey: Journey) -> None:
    """Save a Journey and its steps, new or changed, in an open transaction.

    Args:
        connection: The transaction.
        journey: The Journey as it should be stored.
    """
    journey_values = {
        "id": journey.id,
        "user_id": journey.user_id,
        "formulation_id": journey.formulation_id,
        "stage": journey.stage.value,
        "status": journey.status.value,
        "pause_until": journey.pause_until,
        "paused_at": journey.paused_at,
        "no_count": journey.no_count,
        "brush_offs": journey.brush_offs,
        "due_conversations": journey.due_conversations,
        "inconclusive_at": journey.inconclusive_at,
        "observation_id": journey.observation_id,
        "created_at": journey.created_at,
        "updated_at": journey.updated_at,
    }
    journey_statement = insert(journeys).values(**journey_values)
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
    changing = (
        "status",
        "goal",
        "scheduled_at",
        "reached_at",
        "outcome",
        "outcome_context",
        "updated_at",
        "follow_up_held",
        "follow_up_retry_at",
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
            "outcome_context": context_to_json(step.outcome_context),
            "updated_at": step.updated_at,
            "follow_up_held": step.follow_up_held,
            "follow_up_retry_at": step.follow_up_retry_at,
        }
        step_statement = insert(journey_steps).values(**step_values)
        connection.execute(
            step_statement.on_conflict_do_update(
                index_elements=[journey_steps.c.id],
                set_={key: step_statement.excluded[key] for key in changing},
            )
        )


def step_time_is_still(
    connection: Connection, step_id: UUID, read_at: datetime
) -> bool:
    """Lock a step and say whether its agreed time is still the one read.

    Args:
        connection: The transaction.
        step_id: The step.
        read_at: Its agreed time as read.

    Returns:
        True if the step is still there with that time.
    """
    scheduled_at = connection.execute(
        select(journey_steps.c.scheduled_at)
        .where(journey_steps.c.id == step_id)
        .with_for_update()
    ).scalar_one_or_none()
    return scheduled_at == read_at


def delete_follow_up(connection: Connection, follow_up_id: UUID) -> None:
    """Delete one Follow-up in an open transaction.

    Args:
        connection: The transaction.
        follow_up_id: The Follow-up.
    """
    connection.execute(
        delete(journey_follow_ups).where(journey_follow_ups.c.id == follow_up_id)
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
        with self._database.begin() as connection:
            save_journey(connection, journey)

    def delete(self, journey_id: UUID) -> None:
        """Delete one Journey, with its steps and memory, which a dropped reply made.

        Args:
            journey_id: Its ID.
        """
        with self._database.begin() as connection:
            connection.execute(delete(journeys).where(journeys.c.id == journey_id))

    def set_due_conversations(self, counts: Mapping[UUID, int]) -> None:
        """Save how many Conversations each Journey was due in, and nothing else.

        Args:
            counts: Each Journey's new count, by its ID; a Journey gone is
                skipped.
        """
        if not counts:
            return
        with self._database.begin() as connection:
            connection.execute(
                update(journeys)
                .where(journeys.c.id == bindparam("journey_id"))
                .values(due_conversations=bindparam("count")),
                [
                    {"journey_id": journey_id, "count": count}
                    for journey_id, count in counts.items()
                ],
            )

    def delete_and_remember_decline(
        self, journey: Journey, declined_at: datetime
    ) -> None:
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
                    starts_journey=ask.starts_journey,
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

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete all of a User's Journeys and their Follow-ups.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(declined_journeys).where(declined_journeys.c.user_id == user_id)
            )
            connection.execute(
                delete(journey_follow_ups).where(
                    journey_follow_ups.c.user_id == user_id
                )
            )
            connection.execute(delete(journeys).where(journeys.c.user_id == user_id))

    def end_rests_over(self, now: datetime) -> int:
        """Make every Journey whose rest is over active again, in one update.

        A rest follows a first "no" or two brush-offs. The Journey loses
        its rest times and brush-offs and keeps its "no" count, so a
        second "no" still ends it.

        Args:
            now: The current time.

        Returns:
            How many Journeys it made active.
        """
        with self._database.begin() as connection:
            result = connection.execute(
                update(journeys)
                .where(
                    journeys.c.status == JourneyStatus.PAUSED.value,
                    journeys.c.pause_until <= now,
                )
                .values(
                    status=JourneyStatus.ACTIVE.value,
                    pause_until=None,
                    paused_at=None,
                    brush_offs=0,
                    updated_at=now,
                )
            )
        return result.rowcount

    def list_with_due_follow_ups(self, now: datetime) -> list[Journey]:
        """List the active Journeys with a step whose agreed time has come.

        Held steps and steps waiting to retry are left out.

        Args:
            now: The current time.

        Returns:
            Those Journeys with all their steps, the first made first.
        """
        due_journey_ids = (
            select(journey_steps.c.journey_id)
            .where(
                journey_steps.c.scheduled_at <= now,
                journey_steps.c.follow_up_held.is_(False),
                (journey_steps.c.follow_up_retry_at.is_(None))
                | (journey_steps.c.follow_up_retry_at <= now),
                journey_steps.c.status.in_(
                    [
                        JourneyStepStatus.PENDING.value,
                        JourneyStepStatus.IN_PROGRESS.value,
                    ]
                ),
            )
            .scalar_subquery()
        )
        with self._database.connect() as connection:
            journey_rows = connection.execute(
                select(journeys)
                .where(
                    journeys.c.id.in_(due_journey_ids),
                    journeys.c.status == JourneyStatus.ACTIVE.value,
                )
                .order_by(journeys.c.created_at, journeys.c.id)
            ).all()
            step_rows = connection.execute(
                select(journey_steps)
                .where(journey_steps.c.journey_id.in_([row.id for row in journey_rows]))
                .order_by(journey_steps.c.position)
            ).all()
        steps_by_journey: dict[UUID, list[JourneyStep]] = defaultdict(list)
        for row in step_rows:
            steps_by_journey[row.journey_id].append(step_from_row(row))
        return [journey_from_row(row, steps_by_journey[row.id]) for row in journey_rows]

    def hold_follow_up(
        self, journey: Journey, step_id: UUID, read_at: datetime
    ) -> None:
        """Save a Journey whose step's Follow-up is held, if its time is unchanged.

        Args:
            journey: The Journey with the step held.
            step_id: The step.
            read_at: The step's agreed time as read; nothing is saved if it
                changed since.
        """
        with self._database.begin() as connection:
            if step_time_is_still(connection, step_id, read_at):
                save_journey(connection, journey)

    def add_follow_up(
        self, follow_up: JourneyFollowUp, journey: Journey, read_at: datetime
    ) -> bool:
        """Save a Follow-up, sent on its own or woven in, with its step started.

        Args:
            follow_up: The Follow-up.
            journey: Its Journey with the step started.
            read_at: The step's agreed time as read; nothing is saved if it
                changed since, e.g. because a reply took the step already.

        Returns:
            True if it was saved.
        """
        if follow_up.journey_step_id is None:
            return False
        with self._database.begin() as connection:
            if not step_time_is_still(connection, follow_up.journey_step_id, read_at):
                return False
            save_journey(connection, journey)
            connection.execute(
                insert(journey_follow_ups).values(**follow_up_values(follow_up))
            )
        return True

    def undo_follow_up(self, follow_up_id: UUID, journey: Journey) -> None:
        """Take back a Follow-up the chat channel refused, its step as it should be.

        Args:
            follow_up_id: The Follow-up.
            journey: Its Journey, with the step's agreed time back and a
                time to retry.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(journey_follow_ups).where(
                    journey_follow_ups.c.id == follow_up_id
                )
            )
            save_journey(connection, journey)

    def remove_follow_up(self, follow_up_id: UUID) -> None:
        """Delete a Follow-up that never arrived, e.g. the User blocked the bot.

        Args:
            follow_up_id: The Follow-up.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(journey_follow_ups).where(
                    journey_follow_ups.c.id == follow_up_id
                )
            )

    def list_follow_ups_for_users(
        self, user_ids: Sequence[UUID], since: datetime
    ) -> dict[UUID, list[JourneyFollowUp]]:
        """List each User's Follow-ups since a time, in one query.

        Args:
            user_ids: The Users.
            since: The earliest time to include.

        Returns:
            Each User's Follow-ups, newest first; a User with none is left
            out.
        """
        if not user_ids:
            return {}
        with self._database.connect() as connection:
            rows = connection.execute(
                select(journey_follow_ups)
                .where(
                    journey_follow_ups.c.user_id.in_(list(user_ids)),
                    journey_follow_ups.c.decided_at >= since,
                )
                .order_by(journey_follow_ups.c.decided_at.desc())
            ).all()
        by_user: dict[UUID, list[JourneyFollowUp]] = defaultdict(list)
        for row in rows:
            by_user[row.user_id].append(follow_up_from_row(row))
        return dict(by_user)

    def claim_follow_up_reply(
        self,
        user_id: UUID,
        conversation_id: UUID,
        replied_at: datetime,
        sent_since: datetime,
    ) -> JourneyFollowUp | None:
        """Mark the User's newest Follow-up sent on its own replied, if it can be.

        Args:
            user_id: The User.
            conversation_id: The new Conversation that answers it.
            replied_at: When they replied.
            sent_since: One sent at or before this can't get a reply.

        Returns:
            The Follow-up they replied to; None if their newest one sent on
            its own was replied to already, sent too long ago, or they have
            none.
        """
        newest_id = (
            select(journey_follow_ups.c.id)
            .where(
                journey_follow_ups.c.user_id == user_id,
                journey_follow_ups.c.woven_in.is_(False),
            )
            .order_by(journey_follow_ups.c.decided_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        with self._database.begin() as connection:
            row = connection.execute(
                update(journey_follow_ups)
                .where(
                    journey_follow_ups.c.id == newest_id,
                    journey_follow_ups.c.replied_at.is_(None),
                    journey_follow_ups.c.decided_at > sent_since,
                )
                .values(replied_at=replied_at, conversation_id=conversation_id)
                .returning(*journey_follow_ups.c)
            ).one_or_none()
        return follow_up_from_row(row) if row is not None else None


def reflection_from_row(row: Any) -> Reflection:
    """Read one Reflection from its row.

    Args:
        row: A `reflections` row.

    Returns:
        The Reflection.
    """
    return Reflection(
        id=row.id,
        user_id=row.user_id,
        journey_id=row.journey_id,
        text=row.text,
        created_at=row.created_at,
    )


class PostgresReflectionRepository:
    """Stores each User's Reflections in Postgres."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, reflection: Reflection) -> bool:
        """Keep a Reflection, unless its Journey already has one.

        Args:
            reflection: The Reflection.

        Returns:
            True if it was kept; False if its Journey already had one.
        """
        with self._database.begin() as connection:
            kept = connection.execute(
                insert(reflections)
                .values(
                    id=reflection.id,
                    user_id=reflection.user_id,
                    journey_id=reflection.journey_id,
                    text=reflection.text,
                    created_at=reflection.created_at,
                )
                .on_conflict_do_nothing(index_elements=[reflections.c.journey_id])
                .returning(reflections.c.id)
            ).first()
        return kept is not None

    def list_for_user(self, user_id: UUID) -> list[Reflection]:
        """List a User's Reflections.

        Args:
            user_id: The User's ID.

        Returns:
            Their Reflections, newest first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(reflections)
                .where(reflections.c.user_id == user_id)
                .order_by(reflections.c.created_at.desc(), reflections.c.id)
            ).all()
        return [reflection_from_row(row) for row in rows]

    def delete(self, user_id: UUID, reflection_id: UUID) -> bool:
        """Delete one of a User's Reflections.

        Args:
            user_id: The User's ID.
            reflection_id: The Reflection's ID.

        Returns:
            True if it was deleted; False if they have no such Reflection.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(reflections)
                .where(
                    reflections.c.user_id == user_id,
                    reflections.c.id == reflection_id,
                )
                .returning(reflections.c.id)
            ).first()
        return deleted is not None

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete all of a User's Reflections.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(reflections).where(reflections.c.user_id == user_id)
            )


def change_plan_from_row(row: Any) -> ChangePlan:
    """Read one Change Plan from its row.

    Args:
        row: A `change_plans` row.

    Returns:
        The Change Plan.
    """
    return ChangePlan(
        id=row.id,
        user_id=row.user_id,
        journey_id=row.journey_id,
        goal=row.goal,
        goal_context=context_from_json(row.goal_context),
        created_at=row.created_at,
        updated_at=row.updated_at,
        practice_version_id=row.practice_version_id,
        practice_name=row.practice_name,
        plan_when=row.plan_when,
        plan_where=row.plan_where,
        plan_how_often=row.plan_how_often,
        follow_up_times=tuple(row.follow_up_times),
        review_at=row.review_at,
        tries=tuple(
            ChangePlanTry(
                at=datetime.fromisoformat(item["at"]),
                how_it_went=item["how_it_went"],
                context=context_from_json(item.get("context")),
            )
            for item in row.tries
        ),
        review_result=ReviewResult(row.review_result) if row.review_result else None,
        status=ChangePlanStatus(row.status),
    )


def change_plan_values(change_plan: ChangePlan) -> dict[str, Any]:
    """Write a Change Plan's columns, all but its ID.

    Args:
        change_plan: The Change Plan.

    Returns:
        Its column values.
    """
    return {
        "user_id": change_plan.user_id,
        "journey_id": change_plan.journey_id,
        "goal": change_plan.goal,
        "goal_context": context_to_json(change_plan.goal_context),
        "practice_version_id": change_plan.practice_version_id,
        "practice_name": change_plan.practice_name,
        "plan_when": change_plan.plan_when,
        "plan_where": change_plan.plan_where,
        "plan_how_often": change_plan.plan_how_often,
        "follow_up_times": list(change_plan.follow_up_times),
        "review_at": change_plan.review_at,
        "tries": [
            {
                "at": item.at.isoformat(),
                "how_it_went": item.how_it_went,
                "context": context_to_json(item.context),
            }
            for item in change_plan.tries
        ],
        "review_result": change_plan.review_result,
        "status": change_plan.status,
        "created_at": change_plan.created_at,
        "updated_at": change_plan.updated_at,
    }


class PostgresChangePlanRepository:
    """Stores each User's Change Plans in Postgres."""

    def __init__(self, database: "Database") -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def save(self, change_plan: ChangePlan) -> None:
        """Keep a Change Plan, new or changed.

        Args:
            change_plan: The Change Plan as it should be stored.
        """
        values = change_plan_values(change_plan)
        with self._database.begin() as connection:
            connection.execute(
                insert(change_plans)
                .values(id=change_plan.id, **values)
                .on_conflict_do_update(index_elements=[change_plans.c.id], set_=values)
            )

    def get_for_journey(self, journey_id: UUID) -> ChangePlan | None:
        """Read the Change Plan of an Act Journey.

        Args:
            journey_id: The Journey's ID.

        Returns:
            Its Change Plan; None when it has none yet.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(change_plans).where(change_plans.c.journey_id == journey_id)
            ).first()
        return change_plan_from_row(row) if row is not None else None

    def list_for_user(self, user_id: UUID) -> list[ChangePlan]:
        """List a User's Change Plans.

        Args:
            user_id: The User's ID.

        Returns:
            Their Change Plans, newest first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(change_plans)
                .where(change_plans.c.user_id == user_id)
                .order_by(change_plans.c.created_at.desc(), change_plans.c.id)
            ).all()
        return [change_plan_from_row(row) for row in rows]

    def delete(self, user_id: UUID, change_plan_id: UUID) -> bool:
        """Delete one of a User's Change Plans.

        Args:
            user_id: The User's ID.
            change_plan_id: The Change Plan's ID.

        Returns:
            True if it was deleted; False if they have no such Change Plan.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(change_plans)
                .where(
                    change_plans.c.user_id == user_id,
                    change_plans.c.id == change_plan_id,
                )
                .returning(change_plans.c.id)
            ).first()
        return deleted is not None

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete all of a User's Change Plans.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(change_plans).where(change_plans.c.user_id == user_id)
            )
