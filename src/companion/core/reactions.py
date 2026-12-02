from collections.abc import Sequence
from uuid import UUID, uuid4

from companion.core.incoming_messages import texts_line_key
from companion.core.models import (
    ChannelReaction,
    ConversationMessage,
    MessageDirection,
    MessageKind,
)
from companion.core.platform_settings import CONVERSATION_QUIET_GAP
from companion.core.ports import Clock, Repositories, UserWorkQueue
from companion.core.timing import is_open

REACTED_TEXT_MAX_CHARACTERS = 100


def reaction_line(
    emojis: Sequence[str], has_other_reaction: bool, reacted_text: str
) -> str:
    """Write a User's reaction on the Companion's text as the Companion reads it.

    Args:
        emojis: The plain emojis on the text, in order.
        has_other_reaction: True when a reaction that isn't a plain emoji,
            like a custom emoji, is on the text too.
        reacted_text: The Companion's text that was reacted to.

    Returns:
        E.g. `[reacted 😢 to your text "that sounds rough"]`; with no plain
        emoji, `[reacted to your text "that sounds rough"]`. A long text is
        cut short.
    """
    quoted = reacted_text
    if len(quoted) > REACTED_TEXT_MAX_CHARACTERS:
        quoted = f"{quoted[:REACTED_TEXT_MAX_CHARACTERS]}…"
    reacted = f"reacted {''.join(emojis)}" if emojis else "reacted"
    return f'[{reacted} to your text "{quoted}"]'


class ReactionKeeper:
    """Keeps a User's emoji reactions on the Companion's texts as context.

    A reaction is saved as one of the User's messages in their open
    Conversation, so the next reply, the Understanding and the
    Conversation-end steps see it. It is never a turn: it starts no reply,
    shows no typing and leaves the Message wait alone. It runs on the
    sender's line of the work queue, so it lands in order with their texts.
    """

    def __init__(
        self, repositories: Repositories, work_queue: UserWorkQueue, clock: Clock
    ) -> None:
        """Set up the keeper.

        Args:
            repositories: Where Telegram Connections and Conversations are
                stored.
            work_queue: Runs each sender's messages in order.
            clock: Tells the time a reaction is saved at.
        """
        self._repositories = repositories
        self._work_queue = work_queue
        self._clock = clock

    def handle(self, reaction: ChannelReaction) -> None:
        """Add a reaction to its sender's line of work, and return at once.

        A reaction from someone without a Telegram Connection is ignored.

        Args:
            reaction: The reaction from the chat channel.
        """
        connection = self._repositories.telegram_connections.get_by_telegram_user(
            reaction.sender_id
        )
        if connection is None:
            return
        user_id = connection.user_id
        self._work_queue.add(
            texts_line_key(reaction.sender_id), lambda: self._keep(user_id, reaction)
        )

    def _keep(self, user_id: UUID, reaction: ChannelReaction) -> None:
        """Save a reaction on one of the Companion's texts in the open Conversation.

        A taken-away reaction, a reaction on a text that isn't the
        Companion's or isn't in the open Conversation, and a reaction when
        no Conversation is open are ignored.

        Args:
            user_id: The User who reacted.
            reaction: The reaction.
        """
        if not reaction.emojis and not reaction.has_other_reaction:
            return
        conversation = self._repositories.conversations.get_latest_for_user(user_id)
        quiet_gap = self._repositories.platform_settings.load().get(
            CONVERSATION_QUIET_GAP
        )
        if conversation is None or not is_open(
            conversation, self._clock.now(), quiet_gap
        ):
            return
        reacted_text = next(
            (
                message
                for message in self._repositories.conversations.list_messages(
                    conversation.id
                )
                if message.direction == MessageDirection.OUTGOING
                and message.chat_message_id == reaction.message_id
            ),
            None,
        )
        if reacted_text is None:
            return
        self._repositories.conversations.add_message_if_open(
            ConversationMessage(
                id=uuid4(),
                conversation_id=conversation.id,
                direction=MessageDirection.INCOMING,
                kind=MessageKind.TEXT,
                content=reaction_line(
                    reaction.emojis, reaction.has_other_reaction, reacted_text.content
                ),
                sent_at=self._clock.now(),
            )
        )
