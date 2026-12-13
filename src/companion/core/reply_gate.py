from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from companion.core.conversations import ConversationService
from companion.core.models import (
    ConversationMessage,
    MessageToAnswer,
    PlatformSettings,
    RiskType,
    SavedText,
    TextToScreen,
    UserSnapshot,
)
from companion.core.platform_settings import (
    REPLY_DATA_DELETION_CANCELLED_NOTE,
    REPLY_DATA_DELETION_WORD_NOT_ALONE_NOTE,
)
from companion.core.safeguard import Safeguard
from companion.core.usage import UsageLimiter
from companion.core.user_data import ChatDataDeletion, DataDeletionAnswer


class StopReason(StrEnum):
    """Why a Message gets no composed reply."""

    DATA_DELETED = "data_deleted"
    OVER_LIMIT = "over_limit"


@dataclass(frozen=True)
class Stopped:
    """The Message was handled without a composed reply.

    Attributes:
        reason: Why no reply is composed.
    """

    reason: StopReason


@dataclass(frozen=True)
class ReplyNeeded:
    """The Message passed the house rules and needs a composed reply.

    Attributes:
        data_deletion_note: What the reply is told when the Message cancelled
            a pending Delete My Data, so it can say so and why; "" if it
            didn't.
    """

    data_deletion_note: str


def data_deletion_note(answer: DataDeletionAnswer, settings: PlatformSettings) -> str:
    """Pick the note that tells the reply a Delete My Data was cancelled.

    Args:
        answer: What the Message did to a pending Delete My Data.
        settings: The platform settings, which hold the notes.

    Returns:
        The note for a cancelled request, or the one for the word sent with
        other texts; "" when nothing was cancelled.
    """
    if answer == DataDeletionAnswer.CANCELLED_WORD_NOT_ALONE:
        return settings.get(REPLY_DATA_DELETION_WORD_NOT_ALONE_NOTE)
    if answer == DataDeletionAnswer.CANCELLED:
        return settings.get(REPLY_DATA_DELETION_CANCELLED_NOTE)
    return ""


class ReplyGate:
    """Saves a User's texts and applies the house rules before any reply.

    Each text is saved as it arrives. Once the User pauses, their Message is
    checked by the Safeguard, then goes through a pending Delete My Data,
    then the Daily Message Limit.
    """

    def __init__(
        self,
        conversations: ConversationService,
        safeguard: Safeguard,
        data_deletion: ChatDataDeletion,
        usage_limiter: UsageLimiter,
    ) -> None:
        """Set up the gate.

        Args:
            conversations: Saves messages and sends replies.
            safeguard: Checks each Message for crisis and writes the Crisis
                Reply.
            data_deletion: Settles a Delete My Data the User asked for in chat.
            usage_limiter: Keeps each User within the Daily Message Limit.
        """
        self._conversations = conversations
        self._safeguard = safeguard
        self._data_deletion = data_deletion
        self._usage_limiter = usage_limiter

    def save(self, text: TextToScreen, snapshot: UserSnapshot) -> ConversationMessage:
        """Save one text of a Message as it arrives.

        Args:
            text: The text, as it arrived.
            snapshot: The User who sent it.

        Returns:
            The saved message, with the Conversation it was saved into.
        """
        return self._conversations.record_incoming(
            text.user_id,
            text.chat_id,
            text.text,
            snapshot.settings,
            text.kind,
            text.photos,
            text.sticker,
            text.replied_to,
            text.chat_message_id,
        )

    def assess(
        self, conversation_id: UUID, snapshot: UserSnapshot, texts: Sequence[SavedText]
    ) -> RiskType:
        """Check a Message's texts for crisis, in the light of the Conversation.

        Args:
            conversation_id: The Conversation the texts were saved into.
            snapshot: The User who sent them.
            texts: The texts the Safeguard hasn't checked yet.

        Returns:
            The risk type, or `RiskType.NONE` if it is not a crisis.
        """
        return self._safeguard.assess(conversation_id, snapshot, texts)

    def answer_crisis(
        self,
        conversation_id: UUID,
        chat_id: int,
        snapshot: UserSnapshot,
        risk_type: RiskType,
    ) -> None:
        """Answer a Message the Safeguard found a crisis in.

        The Crisis Reply is sent at once, unless one already went out in the
        same run of texts, then any pending Delete My Data is cancelled.
        Every crisis records a Safeguard Event. A crisis never counts toward
        the Daily Message Limit.

        Args:
            conversation_id: The Conversation the Message was saved into.
            chat_id: The chat to reply in.
            snapshot: The User who sent it.
            risk_type: The crisis found.
        """
        crisis_reply_sent_this_run = self._safeguard.crisis_reply_just_sent(
            conversation_id, snapshot.settings
        )
        crisis_reply = self._safeguard.respond_to_crisis(snapshot, risk_type)
        if not crisis_reply_sent_this_run:
            self._conversations.deliver_at_once(conversation_id, chat_id, crisis_reply)
        self._data_deletion.cancel(snapshot)

    def check(
        self, message: MessageToAnswer, snapshot: UserSnapshot
    ) -> Stopped | ReplyNeeded:
        """Decide whether a screened Message needs a composed reply.

        A pending Delete My Data is settled first: the confirmation word
        deletes the User's data, anything else cancels the request. Then the
        Message counts once toward the Daily Message Limit; over it, the
        Limit Reply is sent.

        Args:
            message: The Message, which passed the Safeguard.
            snapshot: The User who sent it, as read when the reply started.

        Returns:
            `Stopped` with the reason no reply is composed, or `ReplyNeeded`.
        """
        data_deletion_answer = self._data_deletion.settle(
            snapshot, message.chat_id, message.text
        )
        if data_deletion_answer == DataDeletionAnswer.CONFIRMED:
            return Stopped(StopReason.DATA_DELETED)
        if not self._usage_limiter.claim_message(snapshot):
            self._conversations.deliver_at_once(
                message.conversation_id,
                message.chat_id,
                self._usage_limiter.limit_reply(snapshot.settings),
            )
            return Stopped(StopReason.OVER_LIMIT)
        return ReplyNeeded(data_deletion_note(data_deletion_answer, snapshot.settings))
