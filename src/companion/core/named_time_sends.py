"""Named-time sends: a Promised Topic is sent at the time the User named.

Moment-to-journey issue 07 (grill Q6). A Promised Topic with a time of day
("tomorrow morning", "tonight after work") that no chat raised by then is
sent at that time, like a Journey Follow-up: past every Check-in limit,
inside Quiet Hours (they chose it), as their clock reads where they are now.
On each tick, before the Journey Follow-ups, code finds the ones due and
decides for each by `decide_named_time_send`. A model call writes the
message. It is saved as a Journey Follow-up for the Curiosity, which is
marked raised, before it is sent, so it is never sent twice; a Check-in due
soon after is skipped, and a reply links the Curiosity to its chat.
"""

import logging
from datetime import datetime
from uuid import uuid4

from companion.core.due_journey_check_ins import latest_is_overwhelmed
from companion.core.journey_follow_ups import read_follow_up_message
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    Curiosity,
    Feature,
    JourneyFollowUp,
    ModelStep,
    PlatformSettings,
    TraceKind,
    UserSnapshot,
)
from companion.core.named_time_rules import SendNamedTime, decide_named_time_send
from companion.core.platform_settings import (
    CONVERSATION_QUIET_GAP,
    JOURNEY_FOLLOW_UP_MODEL,
    JOURNEY_FOLLOW_UP_THINKING,
    PERSONA,
    PROMISED_TOPIC_FOLLOW_UP_PROMPT,
    thinking_to_use,
)
from companion.core.ports import (
    ChatBlockedError,
    ChatChannel,
    Clock,
    MessageRefusedError,
    Repositories,
)
from companion.core.usage import UsageRecordingChatModel
from companion.core.user_snapshot import UserSnapshotLoader

logger = logging.getLogger(__name__)

COVERED = "A Promised Topic they asked to come back to: {question}"


def describe_named_time_send(snapshot: UserSnapshot, promise: Curiosity) -> str:
    """Write what the call that writes a named-time send is told.

    Args:
        snapshot: The User it is for, with their local time.
        promise: The Promised Topic.

    Returns:
        What to call them, the time where they are, the time they asked
        for, the topic as a question, why Zeph wonders and what it wants to
        learn.
    """
    user = snapshot.user
    asked_for = format_local_time(promise.raise_from) if promise.raise_from else "now"
    lines = [
        f"What to call them: {user.name or 'unknown'}",
        f"Time where they are: {format_local_time(snapshot.local_now)}",
        f"The time they asked to come back to it: {asked_for}",
        f"The topic: {promise.question}",
        f"Why Zeph wonders: {promise.why}",
    ]
    if promise.goal:
        lines.append(f"What Zeph wants to learn: {promise.goal}")
    return "\n".join(lines)


def new_named_time_follow_up(
    promise: Curiosity, message: str, decided_at: datetime
) -> JourneyFollowUp:
    """Make the Journey Follow-up a named-time send is saved as.

    Args:
        promise: The Promised Topic.
        message: The message sent.
        decided_at: When it was sent.

    Returns:
        The Follow-up, for the Curiosity and no Journey step, with what it
        covered so later Check-ins don't ask it again.
    """
    return JourneyFollowUp(
        id=uuid4(),
        user_id=promise.user_id,
        journey_step_id=None,
        covered=COVERED.format(question=promise.question),
        decided_at=decided_at,
        message=message,
        curiosity_id=promise.id,
    )


class NamedTimeSends:
    """Sends the Promised Topics whose named time has come, on each tick."""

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
            repositories: Where Curiosities, Journey Follow-ups, Telegram
                Connections, Conversations and Understandings are stored.
            user_snapshots: Reads every due User at once on each tick.
            chat_model: Writes each message and records the tokens used.
            chat_channel: Sends the messages to Users.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._user_snapshots = user_snapshots
        self._chat_model = chat_model
        self._chat_channel = chat_channel
        self._clock = clock

    def send_due(self, platform_settings: PlatformSettings) -> None:
        """Decide on every Promised Topic whose named time has come today.

        Facts about every User due one are read together in a few queries.
        A send that fails before it is saved is logged and tried again on
        the next tick; the others still go ahead.

        Args:
            platform_settings: The platform settings, read once for the tick.
        """
        now = self._clock.now()
        repositories = self._repositories
        promises = repositories.curiosities.list_named_times_due(now)
        if not promises:
            return
        user_ids = list(dict.fromkeys(promise.user_id for promise in promises))
        snapshots = {
            snapshot.user.id: snapshot
            for snapshot in self._user_snapshots.load_many(
                user_ids, platform_settings, TraceKind.JOURNEY_FOLLOW_UP
            )
        }
        connections = repositories.telegram_connections.list_for_users(user_ids)
        conversations = repositories.conversations.list_latest_for_users(user_ids)
        quiet_gap = platform_settings.get(CONVERSATION_QUIET_GAP)
        for promise in promises:
            snapshot = snapshots.get(promise.user_id)
            if snapshot is None or not snapshot.works(Feature.CURIOSITIES):
                continue
            connection = connections.get(promise.user_id)
            latest = conversations.get(promise.user_id)
            overwhelmed = latest is not None and latest_is_overwhelmed(
                repositories.understandings.list_for_conversation(latest.id)
            )
            plan = decide_named_time_send(
                promise,
                snapshot.user.time_zone,
                snapshot.user.check_ins,
                connection.telegram_chat_id if connection is not None else None,
                latest,
                overwhelmed,
                now,
                quiet_gap,
            )
            if not isinstance(plan, SendNamedTime):
                continue
            try:
                self._send(snapshot, promise, plan.telegram_chat_id, now)
            except Exception:
                logger.exception("Could not send a Promised Topic at its named time")

    def _send(
        self, snapshot: UserSnapshot, promise: Curiosity, chat_id: int, now: datetime
    ) -> None:
        """Write the message, save it with the Curiosity raised, then send it.

        Nothing is saved or sent if the Curiosity was raised or changed
        since it was read. If the User blocked the Companion, or the chat
        channel clearly refuses it, it is taken back: the Curiosity waits
        again for the next chat or Check-in, with no named time, so it is
        not tried on every tick. Any other failure may still have delivered
        it, so it counts as sent.

        Args:
            snapshot: The User it is for.
            promise: The Promised Topic.
            chat_id: Their Telegram chat.
            now: The current time.

        Raises:
            InvalidFollowUpAnswerError: If the model gave no message.
        """
        message = self._write(snapshot, promise)
        follow_up = new_named_time_follow_up(promise, message, now)
        store = self._repositories.curiosities
        if not store.raise_with_follow_up(follow_up, now):
            return
        try:
            self._chat_channel.send_text(chat_id, message)
        except ChatBlockedError:
            store.undo_follow_up_raise(follow_up.id, promise.id)
        except MessageRefusedError as error:
            logger.warning("The chat channel refused a named-time send: %s", error)
            store.undo_follow_up_raise(follow_up.id, promise.id)
        except Exception:
            logger.exception(
                "Could not tell if a named-time send arrived; it counts as sent"
            )

    def _write(self, snapshot: UserSnapshot, promise: Curiosity) -> str:
        """Ask the model to write the message.

        Args:
            snapshot: The User it is for.
            promise: The Promised Topic.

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
                f"{settings.get(PERSONA)}\n\n"
                f"{settings.get(PROMISED_TOPIC_FOLLOW_UP_PROMPT)}"
            ),
            history=[
                ChatLine(
                    role=ChatRole.USER,
                    text=describe_named_time_send(snapshot, promise),
                )
            ],
        )
        return read_follow_up_message(answer)
