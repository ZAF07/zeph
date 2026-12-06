"""Journey Follow-ups: sent at the exact time the User agreed (GRILL D18).

On each tick, before Check-ins, code finds the Journey steps whose agreed
time has come and decides for each by `journey_follow_up_rules`: held for a
Check-in Pause, waiting for Telegram or to be woven into a reply, or sent.
A model call writes the message. It is saved with its step started before it
is sent, so it is never sent twice.
"""

import logging
from collections.abc import Mapping
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.journey_follow_up_rules import (
    HoldForPause,
    SendFollowUp,
    decide_follow_up,
    describe_covered,
    retry_after_refusal,
)
from companion.core.journey_rules import (
    STEP_NAMES,
    follow_up_step_of,
    formulation_of,
    hold_follow_up,
    start_step,
    wait_to_retry_follow_up,
)
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    Formulation,
    Journey,
    JourneyFollowUp,
    JourneyStep,
    JourneyStepStatus,
    ModelStep,
    PlatformSettings,
    TraceKind,
    UserSnapshot,
)
from companion.core.platform_settings import (
    CONVERSATION_QUIET_GAP,
    JOURNEY_FOLLOW_UP_MODEL,
    JOURNEY_FOLLOW_UP_PROMPT,
    JOURNEY_FOLLOW_UP_THINKING,
    PERSONA,
    thinking_to_use,
)
from companion.core.ports import (
    ChatBlockedError,
    ChatChannel,
    Clock,
    MessageRefusedError,
    Repositories,
)
from companion.core.timing import local_now
from companion.core.usage import UsageRecordingChatModel
from companion.core.user_snapshot import UserSnapshotLoader

logger = logging.getLogger(__name__)


class InvalidFollowUpAnswerError(Exception):
    """The Journey Follow-up call gave no message."""


def describe_follow_up(
    snapshot: UserSnapshot,
    journey: Journey,
    step: JourneyStep,
    formulation: Formulation | None,
) -> str:
    """Write what the Journey Follow-up call is told.

    Args:
        snapshot: The User it is for, with their local time.
        journey: The Journey.
        step: The step whose agreed time has come.
        formulation: The Journey's Formulation; None for none.

    Returns:
        What to call them, the time where they are, when they agreed to come
        back to it, the possible reason, the step and its goal, then what
        they said at earlier steps, in their own words.
    """
    user = snapshot.user
    agreed = (
        format_local_time(local_now(user.time_zone, step.scheduled_at))
        if step.scheduled_at is not None
        else "now"
    )
    lines = [
        f"What to call them: {user.name or 'unknown'}",
        f"Time where they are: {format_local_time(snapshot.local_now)}",
        f"When they agreed to come back to it: {agreed}",
    ]
    if formulation is not None:
        lines.append(f"The possible reason they recognised: {formulation.hypothesis}")
    lines.append(
        f"The step: {journey.stage.value.capitalize()}, {STEP_NAMES[step.step]}. "
        f"Its goal: {step.goal}"
    )
    earlier = [
        f'- {STEP_NAMES[earlier_step.step]}: "{earlier_step.outcome}"'
        for earlier_step in journey.steps
        if earlier_step.status == JourneyStepStatus.REACHED and earlier_step.outcome
    ]
    if earlier:
        lines.append(
            "What they said at earlier steps, in their own words:\n"
            + "\n".join(earlier)
        )
    return "\n".join(lines)


def read_follow_up_message(answer: str) -> str:
    """Read the Journey Follow-up call's message.

    Args:
        answer: The model's answer.

    Returns:
        The message, without surrounding space or quotes.

    Raises:
        InvalidFollowUpAnswerError: If there is no message.
    """
    message = answer.strip().strip('"').strip()
    if not message:
        raise InvalidFollowUpAnswerError("The Journey Follow-up call gave no message")
    return message


class JourneyFollowUps:
    """Sends the Journey Follow-ups whose agreed time has come, on each tick."""

    def __init__(
        self,
        repositories: Repositories,
        user_snapshots: UserSnapshotLoader,
        chat_model: UsageRecordingChatModel,
        chat_channel: ChatChannel,
        clock: Clock,
    ) -> None:
        """Set up the service.

        Args:
            repositories: Where Journeys, Formulations, Telegram Connections
                and Conversations are stored.
            user_snapshots: Reads every due User at once on each tick.
            chat_model: Writes each Follow-up and records the tokens used.
            chat_channel: Sends Follow-ups to Users.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._user_snapshots = user_snapshots
        self._chat_model = chat_model
        self._chat_channel = chat_channel
        self._clock = clock

    def send_due(self, platform_settings: PlatformSettings) -> None:
        """Decide on every Follow-up whose agreed time has come.

        Facts about every User due one are read together in a few queries.
        A Follow-up that fails before it is saved is logged and tried again
        on the next tick; the others still go ahead.

        Args:
            platform_settings: The platform settings, read once for the tick.
        """
        now = self._clock.now()
        repositories = self._repositories
        journeys = repositories.journeys.list_with_due_follow_ups(now)
        if not journeys:
            return
        user_ids = list(dict.fromkeys(journey.user_id for journey in journeys))
        snapshots = {
            snapshot.user.id: snapshot
            for snapshot in self._user_snapshots.load_many(
                user_ids, platform_settings, TraceKind.JOURNEY_FOLLOW_UP
            )
        }
        connections = repositories.telegram_connections.list_for_users(user_ids)
        conversations = repositories.conversations.list_latest_for_users(user_ids)
        quiet_gap = platform_settings.get(CONVERSATION_QUIET_GAP)
        for journey in journeys:
            snapshot = snapshots.get(journey.user_id)
            if snapshot is None:
                continue
            step = follow_up_step_of(journey, snapshot.tier, now)
            if step is None or step.scheduled_at is None:
                continue
            connection = connections.get(journey.user_id)
            plan = decide_follow_up(
                snapshot.user.check_ins,
                connection.telegram_chat_id if connection is not None else None,
                conversations.get(journey.user_id),
                now,
                quiet_gap,
            )
            try:
                if isinstance(plan, HoldForPause):
                    repositories.journeys.hold_follow_up(
                        hold_follow_up(journey, step.id, now),
                        step.id,
                        step.scheduled_at,
                    )
                elif isinstance(plan, SendFollowUp):
                    self._send(snapshot, journey, step, plan.telegram_chat_id, now)
            except Exception:
                logger.exception("Could not send a Journey Follow-up")

    def _send(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step: JourneyStep,
        chat_id: int,
        now: datetime,
    ) -> None:
        """Write a Follow-up, save it with its step started, then send it.

        Nothing is saved or sent if the step's agreed time changed since it
        was read. If the User blocked the Companion, it is removed; if the
        chat channel clearly refuses it, it is taken back and tried again
        after the retry gap. Any other failure may still have delivered it,
        so it counts as sent.

        Args:
            snapshot: The User it is for.
            journey: Its Journey.
            step: The step whose agreed time has come.
            chat_id: Their Telegram chat.
            now: The current time.

        Raises:
            InvalidFollowUpAnswerError: If the model gave no message.
        """
        formulation = formulation_of(journey, self._formulations(journey.user_id))
        message = self._write(snapshot, journey, step, formulation)
        follow_up = JourneyFollowUp(
            id=uuid4(),
            user_id=journey.user_id,
            journey_step_id=step.id,
            covered=describe_covered(
                journey, step, formulation.hypothesis if formulation else None
            ),
            decided_at=now,
            message=message,
        )
        store = self._repositories.journeys
        if step.scheduled_at is None or not store.add_follow_up(
            follow_up, start_step(journey, step.id, now), step.scheduled_at
        ):
            return
        try:
            self._chat_channel.send_text(chat_id, message)
        except ChatBlockedError:
            store.remove_follow_up(follow_up.id)
        except MessageRefusedError as error:
            logger.warning("The chat channel refused a Journey Follow-up: %s", error)
            store.undo_follow_up(
                follow_up.id,
                wait_to_retry_follow_up(
                    journey, step.id, retry_after_refusal(now), now
                ),
            )
        except Exception:
            logger.exception("Could not tell if a Follow-up arrived; it counts as sent")

    def _formulations(self, user_id: UUID) -> Mapping[UUID, Formulation]:
        """Read a User's Formulations, by ID.

        Args:
            user_id: The User.

        Returns:
            Their Formulations, by ID.
        """
        return {
            formulation.id: formulation
            for formulation in self._repositories.formulations.list_for_user(user_id)
        }

    def _write(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step: JourneyStep,
        formulation: Formulation | None,
    ) -> str:
        """Ask the Journey Follow-up call to write the message.

        Args:
            snapshot: The User it is for.
            journey: Its Journey.
            step: The step whose agreed time has come.
            formulation: The Journey's Formulation; None for none.

        Returns:
            The message.

        Raises:
            InvalidFollowUpAnswerError: If the model gave no message.
        """
        settings = snapshot.settings
        answer = self._chat_model.generate(
            snapshot=snapshot,
            step=ModelStep.JOURNEY_FOLLOW_UP,
            model=settings.get(JOURNEY_FOLLOW_UP_MODEL),
            thinking=thinking_to_use(
                settings, JOURNEY_FOLLOW_UP_MODEL, JOURNEY_FOLLOW_UP_THINKING
            ),
            instructions=(
                f"{settings.get(PERSONA)}\n\n{settings.get(JOURNEY_FOLLOW_UP_PROMPT)}"
            ),
            history=[
                ChatLine(
                    role=ChatRole.USER,
                    text=describe_follow_up(snapshot, journey, step, formulation),
                )
            ],
        )
        return read_follow_up_message(answer)
