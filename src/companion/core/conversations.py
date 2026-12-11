import logging
from collections.abc import Callable, Sequence
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.companion_reactions import Reaction, reaction_message_text
from companion.core.direction_rules import (
    answers_check_in,
    check_in_direction,
    follow_up_direction,
)
from companion.core.journey_rules import ask_for, next_step
from companion.core.models import (
    ChannelPhoto,
    ChannelSticker,
    CheckIn,
    Conversation,
    ConversationMessage,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyFollowUp,
    LibrarySticker,
    MessageDirection,
    MessageKind,
    PersonalSticker,
    PlatformSettings,
    RepliedToText,
    ReplyPart,
)
from companion.core.photos import sent_shared_photo_text
from companion.core.platform_settings import (
    CHECK_IN_REPLY_WINDOW,
    CONVERSATION_QUIET_GAP,
    MAX_TYPING_SECONDS,
    MIN_TYPING_SECONDS,
    TYPING_SECONDS_PER_CHARACTER,
)
from companion.core.ports import ChatChannel, Clock, Repositories
from companion.core.stickers import sticker_message_text
from companion.core.timing import is_open

logger = logging.getLogger(__name__)


class ReplyPartlySentError(Exception):
    """Raised when sending a reply failed after part of it was sent."""


def typing_pause_seconds(text: str, settings: PlatformSettings) -> float:
    """Work out how long to show typing before sending a message.

    Longer messages take longer to "type", within the range set by Admins.

    Args:
        text: The message about to be sent.
        settings: Holds the typing pace and its lower and upper limits.

    Returns:
        The pause in seconds.
    """
    pause = len(text) * settings.get(TYPING_SECONDS_PER_CHARACTER)
    shortest = settings.get(MIN_TYPING_SECONDS)
    longest = settings.get(MAX_TYPING_SECONDS)
    return min(max(pause, shortest), longest)


class ConversationService:
    """Saves messages into Conversations and sends the Companion's replies."""

    def __init__(
        self, repositories: Repositories, chat_channel: ChatChannel, clock: Clock
    ) -> None:
        """Set up the service.

        Args:
            repositories: Where Conversations and settings are stored.
            chat_channel: Sends messages to the User.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_channel = chat_channel
        self._clock = clock

    def record_incoming(
        self,
        user_id: UUID,
        chat_id: int,
        text: str,
        settings: PlatformSettings,
        kind: MessageKind = MessageKind.TEXT,
        photos: tuple[ChannelPhoto, ...] = (),
        sticker: ChannelSticker | None = None,
        replied_to: RepliedToText | None = None,
        chat_message_id: int | None = None,
    ) -> UUID:
        """Save a User's message and show that the Companion is typing.

        The message joins the User's open Conversation, or starts a new one if
        the quiet gap has passed since the last message. If the scheduler ends
        the Conversation just before the message is saved, the message is
        refused and tried again; it then starts a new Conversation, which
        cannot already be ended. So the message is never left out of a
        Conversation's processing. Within the reply window, it is the reply
        to a Woven-in Check-in that is the User's newest sent Check-in.

        Args:
            user_id: The User who sent it.
            chat_id: The chat it came from.
            text: The message as the Companion reads it.
            settings: The platform settings, read once for the reply.
            kind: What kind of message it is.
            photos: The photos it came with, kept as chat channel IDs.
            sticker: The sticker, for a sticker message.
            replied_to: The earlier text it replies to, if any.
            chat_message_id: The chat channel's ID for it, if known.

        Returns:
            The ID of the Conversation the message was added to.
        """
        saved = False
        while not saved:
            conversation_id = self._open_conversation_id(user_id, settings)
            saved = self._repositories.conversations.add_message_if_open(
                ConversationMessage(
                    id=uuid4(),
                    conversation_id=conversation_id,
                    direction=MessageDirection.INCOMING,
                    kind=kind,
                    content=text,
                    sent_at=self._clock.now(),
                    photos=photos,
                    sticker=sticker,
                    replied_to=replied_to,
                    chat_message_id=chat_message_id,
                )
            )
        now = self._clock.now()
        self._repositories.check_ins.claim_reply(
            user_id,
            conversation_id,
            replied_at=now,
            sent_since=now - settings.get(CHECK_IN_REPLY_WINDOW),
            woven_in_only=True,
        )
        self._chat_channel.show_typing(chat_id)
        return conversation_id

    def deliver_reply(
        self,
        user_id: UUID,
        conversation_id: UUID,
        chat_id: int,
        reply_parts: Sequence[ReplyPart],
        settings: PlatformSettings,
        sticker_id: UUID | None = None,
        shared_photo_id: UUID | None = None,
        before_sending: Callable[[], None] = lambda: None,
        reaction: Reaction | None = None,
    ) -> None:
        """Send the Companion's reply, one short message at a time.

        The reaction, if any, goes on the User's text first, as a person
        would, and is saved as e.g. "[reacted ❤ to their text]"; if the
        chat channel refuses it, the error is logged and the texts still
        go; when the reaction was the whole reply, its emoji is sent as a
        text instead, so the User isn't left without an answer. Before each
        message the Companion shows typing for a while, as a
        person would. A message may go as a reply to one of the User's
        texts. Each message is saved as soon as it is sent. The
        Shared Photo, if any, comes next, then the sticker. The Shared Photo
        is looked up by the User's own ID and skipped if it was deleted
        meanwhile; if the chat channel refuses it, the error is logged and
        the rest of the reply still goes. The sticker is found in the
        Sticker Library or the User's own Personal Stickers, and skipped if
        it was removed meanwhile; one of theirs is noted as just used.

        Args:
            user_id: The User being answered.
            conversation_id: The Conversation being answered.
            chat_id: The chat to send to.
            reply_parts: The short messages that make up the reply, in order,
                each with the User's text it replies to, if any.
            settings: The platform settings, read once for the reply.
            sticker_id: The sticker to send after them, from the Sticker
                Library or the User's Personal Stickers.
            shared_photo_id: The User's Shared Photo to send back after them.
            before_sending: Run just before the reaction and each message,
                photo or sticker is sent; it may raise to stop the reply
                before any of it goes out.
            reaction: The emoji reaction to put on one of the User's texts.

        Raises:
            ReplyPartlySentError: If a message failed after the reaction or
                an earlier message was sent; any other error means none of
                the reply was sent.
        """
        reacted = False
        if reaction is not None:
            before_sending()
            reacted = self._react(conversation_id, chat_id, reaction)
            nothing_else = shared_photo_id is None and sticker_id is None
            if not reacted and not reply_parts and nothing_else:
                reply_parts = [ReplyPart(reaction.emoji)]
        for number, part in enumerate(reply_parts):
            self._chat_channel.show_typing(chat_id)
            self._clock.sleep(typing_pause_seconds(part.text, settings))
            before_sending()
            try:
                chat_message_id = self._chat_channel.send_text(
                    chat_id, part.text, part.reply_to_message_id
                )
            except Exception as error:
                if number > 0 or reacted:
                    raise ReplyPartlySentError from error
                raise
            self._save(
                conversation_id,
                MessageDirection.OUTGOING,
                part.text,
                chat_message_id=chat_message_id,
            )
        if shared_photo_id is not None:
            before_sending()
            self._send_shared_photo(user_id, conversation_id, chat_id, shared_photo_id)
        sticker = self._find_sticker(user_id, sticker_id) if sticker_id else None
        if sticker is not None:
            before_sending()
            self._chat_channel.send_sticker(chat_id, sticker.file_id)
            if isinstance(sticker, PersonalSticker):
                self._repositories.personal_stickers.mark_used(
                    user_id, sticker.id, self._clock.now()
                )
            self._save(
                conversation_id,
                MessageDirection.OUTGOING,
                sticker_message_text(sticker.emoji),
                MessageKind.STICKER,
            )

    def _react(self, conversation_id: UUID, chat_id: int, reaction: Reaction) -> bool:
        """Put a reaction on one of the User's texts and save it.

        Args:
            conversation_id: The Conversation being answered.
            chat_id: The chat the text is in.
            reaction: The emoji and the text it goes on.

        Returns:
            True if it was put on; False if the chat channel refused it,
            which is logged.
        """
        try:
            self._chat_channel.react(chat_id, reaction.message_id, reaction.emoji)
        except Exception:
            logger.exception("Could not react to a User's text")
            return False
        self._save(
            conversation_id,
            MessageDirection.OUTGOING,
            reaction_message_text(reaction.emoji),
            MessageKind.REACTION,
        )
        return True

    def _find_sticker(
        self, user_id: UUID, sticker_id: UUID
    ) -> LibrarySticker | PersonalSticker | None:
        """Find a sticker in the Sticker Library or the User's Personal Stickers.

        Args:
            user_id: The User whose Personal Stickers may hold it.
            sticker_id: The sticker's ID.

        Returns:
            The sticker, or None if it is in neither.
        """
        library_sticker = self._repositories.stickers.get(sticker_id)
        if library_sticker is not None:
            return library_sticker
        return self._repositories.personal_stickers.get(user_id, sticker_id)

    def _send_shared_photo(
        self, user_id: UUID, conversation_id: UUID, chat_id: int, photo_id: UUID
    ) -> None:
        """Send one of the User's Shared Photos back and save it.

        Args:
            user_id: The User whose Shared Photo it must be.
            conversation_id: The Conversation being answered.
            chat_id: The chat to send to.
            photo_id: The Shared Photo's ID.
        """
        photo = self._repositories.user_memory.get_shared_photo(user_id, photo_id)
        if photo is None:
            return
        try:
            self._chat_channel.send_photo(chat_id, photo.file_id)
        except Exception:
            logger.exception("Could not send a Shared Photo")
            return
        self._save(
            conversation_id,
            MessageDirection.OUTGOING,
            sent_shared_photo_text(photo.description),
            MessageKind.PHOTO,
        )

    def deliver_at_once(self, conversation_id: UUID, chat_id: int, text: str) -> None:
        """Send one message straight away, without a typing pause, and save it.

        Used for the Crisis Reply, which must never wait, and the daily
        limit reply.

        Args:
            conversation_id: The Conversation being answered.
            chat_id: The chat to send to.
            text: The message, sent whole even if it has blank lines.
        """
        chat_message_id = self._chat_channel.send_text(chat_id, text)
        self._save(
            conversation_id,
            MessageDirection.OUTGOING,
            text,
            chat_message_id=chat_message_id,
        )

    def deliver_notice(self, user_id: UUID, chat_id: int, text: str) -> None:
        """Send a message the Companion wasn't asked to write, and save it.

        It joins the User's open Conversation, or starts one, so later
        replies know it was said. Used for the summary after an Admin adds
        stickers in chat.

        Args:
            user_id: The User it is for.
            chat_id: The chat to send to.
            text: The message.
        """
        chat_message_id = self._chat_channel.send_text(chat_id, text)
        conversation_id = self._open_conversation_id(
            user_id, self._repositories.platform_settings.load()
        )
        self._save(
            conversation_id,
            MessageDirection.OUTGOING,
            text,
            chat_message_id=chat_message_id,
        )

    def _open_conversation_id(self, user_id: UUID, settings: PlatformSettings) -> UUID:
        """Find the User's open Conversation, or start a new one.

        A Conversation is open until it is ended or the quiet gap passes. A
        new Conversation started within the reply window of the User's
        newest Check-in answers it: it starts with that Check-in and any
        Shared Photo sent with it, so the reply has them as context, and the
        Check-in is marked replied. Likewise for their newest Journey
        Follow-up sent on its own, whose step then counts as raised in it.

        Args:
            user_id: The User.
            settings: Holds the quiet gap and the reply window.

        Returns:
            The open Conversation's ID.
        """
        now = self._clock.now()
        latest = self._repositories.conversations.get_latest_for_user(user_id)
        if latest is not None and is_open(
            latest, now, settings.get(CONVERSATION_QUIET_GAP)
        ):
            return latest.id
        conversation = Conversation(
            id=uuid4(), user_id=user_id, started_at=now, last_message_at=now
        )
        self._repositories.conversations.add(conversation)
        check_in = self._repositories.check_ins.claim_reply(
            user_id,
            conversation.id,
            replied_at=now,
            sent_since=now - settings.get(CHECK_IN_REPLY_WINDOW),
        )
        if check_in is not None:
            self._start_with_check_in(conversation.id, check_in, now)
        follow_up = self._repositories.journeys.claim_follow_up_reply(
            user_id,
            conversation.id,
            replied_at=now,
            sent_since=now - settings.get(CHECK_IN_REPLY_WINDOW),
        )
        if follow_up is not None:
            self._start_with_follow_up(conversation.id, follow_up, now)
        return conversation.id

    def _start_with_follow_up(
        self, conversation_id: UUID, follow_up: JourneyFollowUp, now: datetime
    ) -> None:
        """Save a Journey Follow-up to the new Conversation that answers it.

        Its step counts as raised in this Conversation by the Follow-up, so
        the Journey is judged when it ends. A named-time send's Promised
        Topic counts as raised in this Conversation, so it is judged when
        it ends. Its text gets a Direction record
        for its Journey and stage, so the User's reply starts there.

        Args:
            conversation_id: The Conversation that answers it.
            follow_up: The Follow-up it answers.
            now: When the User replied.
        """
        message_id = (
            self._save(
                conversation_id,
                MessageDirection.OUTGOING,
                follow_up.message,
                sent_at=follow_up.decided_at,
            )
            if follow_up.message is not None
            else None
        )
        if follow_up.curiosity_id is not None:
            self._repositories.curiosities.link_to_conversation(
                follow_up.curiosity_id, conversation_id
            )
        if follow_up.journey_step_id is None:
            return
        if message_id is not None:
            record = follow_up_direction(
                self._repositories.journeys.list_for_user(follow_up.user_id),
                follow_up,
                conversation_id,
                message_id,
                now,
            )
            if record is not None:
                self._repositories.directions.add(record)
        self._repositories.journeys.record_ask(
            follow_up.user_id,
            JourneyAsk(
                journey_step_id=follow_up.journey_step_id,
                conversation_id=conversation_id,
                asked_at=now,
                raised_by=JourneyAskRaiser.FOLLOW_UP,
            ),
        )

    def _start_with_check_in(
        self, conversation_id: UUID, check_in: CheckIn, now: datetime
    ) -> None:
        """Save a Check-in and any Shared Photo sent with it to a new Conversation.

        A Curiosity the Check-in asked is noted as raised in this
        Conversation. A Check-in on the Due Journey starts the Conversation
        on that Journey (`_start_on_due_journey`).

        Args:
            conversation_id: The Conversation that answers the Check-in.
            check_in: The Check-in it answers.
            now: When the User replied.
        """
        if check_in.curiosity_id is not None:
            self._repositories.curiosities.link_to_conversation(
                check_in.curiosity_id, conversation_id
            )
        if check_in.message is not None:
            message_id = self._save(
                conversation_id,
                MessageDirection.OUTGOING,
                check_in.message,
                sent_at=check_in.decided_at,
            )
            if check_in.journey_id is not None:
                self._start_on_due_journey(conversation_id, check_in, message_id, now)
        if check_in.shared_photo_id is None:
            return
        photo = self._repositories.user_memory.get_shared_photo(
            check_in.user_id, check_in.shared_photo_id
        )
        if photo is not None:
            self._save(
                conversation_id,
                MessageDirection.OUTGOING,
                sent_shared_photo_text(photo.description),
                MessageKind.PHOTO,
                sent_at=check_in.decided_at,
            )

    def _start_on_due_journey(
        self,
        conversation_id: UUID,
        check_in: CheckIn,
        message_id: UUID,
        now: datetime,
    ) -> None:
        """Start a Conversation that answers a Due Journey Check-in on its Journey.

        Its text gets a Direction record for the Journey and stage, so the
        Director holds it for the User's reply. Its next step counts as
        raised in this Conversation by Zeph, so Journey judging reads their
        answer when it ends, and on a Journey not started yet it counts as a
        start toward the weekly cap. Nothing is kept when the Journey is
        gone, resting, ended or has no step left.

        Args:
            conversation_id: The Conversation that answers the Check-in.
            check_in: The Check-in it answers, about a Journey.
            message_id: The Check-in's text, saved in the Conversation.
            now: When the User replied.
        """
        journey = next(
            (
                item
                for item in self._repositories.journeys.list_for_user(check_in.user_id)
                if item.id == check_in.journey_id
            ),
            None,
        )
        step = next_step(journey) if journey is not None else None
        if journey is None or step is None or not answers_check_in(journey):
            return
        self._repositories.directions.add(
            check_in_direction(journey, conversation_id, message_id, now)
        )
        self._repositories.journeys.record_ask(
            check_in.user_id,
            ask_for(journey, step, conversation_id, now, JourneyAskRaiser.ZEPH),
        )

    def _save(
        self,
        conversation_id: UUID,
        direction: MessageDirection,
        text: str,
        kind: MessageKind = MessageKind.TEXT,
        sent_at: datetime | None = None,
        photos: tuple[ChannelPhoto, ...] = (),
        chat_message_id: int | None = None,
    ) -> UUID:
        """Save one message to a Conversation.

        Args:
            conversation_id: The Conversation.
            direction: Who sent it.
            text: The message as the Companion reads it.
            kind: What kind of message it is.
            sent_at: When it was sent; now if not given.
            photos: The photos it came with.
            chat_message_id: The chat channel's ID for it, if known.

        Returns:
            The saved message's ID.
        """
        message_id = uuid4()
        self._repositories.conversations.add_message(
            ConversationMessage(
                id=message_id,
                conversation_id=conversation_id,
                direction=direction,
                kind=kind,
                content=text,
                sent_at=sent_at or self._clock.now(),
                photos=photos,
                chat_message_id=chat_message_id,
            )
        )
        return message_id
