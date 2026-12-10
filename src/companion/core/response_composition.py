import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from companion.core.companion_reactions import Reaction, friendly_reaction
from companion.core.features import FeatureService
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    ConversationMessage,
    LibrarySticker,
    MessageDirection,
    ModelStep,
    PersonalSticker,
    ReplyPart,
    SharedPhoto,
    UserSnapshot,
)
from companion.core.platform_settings import (
    PERSONA,
    RESPONSE_MODEL,
    RESPONSE_PROMPT,
    RESPONSE_THINKING,
    thinking_to_use,
)
from companion.core.ports import ChatTool, Repositories
from companion.core.recent_messages import (
    RecentMessages,
    describe_stand_ins,
    split_off_latest_message,
    starts_new_conversation,
)
from companion.core.reply_brief import (
    EMPTY_REPLY_BRIEF,
    ReplyBrief,
    guidance_from_brief,
)
from companion.core.reply_tools import (
    ReplyContext,
    ReplyOffer,
    ReplyToolProvider,
)
from companion.core.transcripts import readable_content, time_stamp
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

BLANK_LINE = re.compile(r"\n\s*\n")
REPLY_TO_TEXT_MARKER = re.compile(r"\[\s*re\s*(\d+)\s*\]", re.IGNORECASE)
LINE_START_TAGS = re.compile(r"^(?:[ \t]*\[[^\[\]\n]*\](?!\()[ \t]*)+", re.MULTILINE)
COPIED_TIME_STAMP = re.compile(
    r"\[\s*(?:\d{1,2}\s+[a-z]+\s+\d{4}\s+)?\d{1,2}:\d{2}(?::\d{2})?\s*\]",
    re.IGNORECASE,
)
TIME_STAMP_WITH_SPACES = re.compile(
    r"[ \t]*" + COPIED_TIME_STAMP.pattern + r"[ \t]*", re.IGNORECASE
)
TRAILING_SPACES = re.compile(r"[ \t]+$", re.MULTILINE)
TIME_NOW_NOTE = (
    "Time where they are now: {time_now}. Every message in the conversation "
    "starts with when it was sent, in square brackets, e.g. [9 Nov 2026 "
    "17:02]. Use those times to know how long ago things were said and what "
    "time of day it is for them. They are for you only: never write one in "
    "your reply."
)
MOST_REPLIES_TO_TEXTS = 2
PRIORITY_ORDER = (
    "Everything below is in order of priority. When two things clash, the "
    "higher one wins:\n"
    "1. Safety, privacy and their own boundaries.\n"
    "2. What they just asked or need right now.\n"
    "3. Today's guidance: what they need from you, the Moves and how to make "
    "them, and a question you planned to ask them.\n"
    "4. What you remember about them, used accurately. Never state something "
    "you only suspect as fact.\n"
    "5. Your voice, as described at the top.\n"
    "6. Optional extras: a Check-in, a sticker, a photo of theirs. Leave out "
    "any that doesn't fit what they need right now."
)
BOUNDARIES_HEADING = "## 1. Safety, privacy and their boundaries"
ASKED_NOW_HEADING = "## 2. What they just asked or need right now"
ANSWER_THE_QUESTION = (
    "If their message asks you something directly, answer it first, before "
    "anything else."
)
GUIDANCE_HEADING = "## 3. Today's guidance"
MEMORY_HEADING = "## 4. What you remember"
OPTIONAL_EXTRAS_HEADING = (
    "## 6. Optional extras: use one only if it fits what they need right now"
)


@dataclass(frozen=True)
class ReplyInstructions:
    """The reply's instructions, in the two parts the chat model is given.

    They are kept apart so a provider's prompt cache can keep the fixed
    part and read it back for the next reply.

    Attributes:
        fixed: The part that is the same for every reply: the Persona, the
            response prompt and the priority order.
        for_this_message: The part made for this User and Message: one
            section per priority level that has something in it.
    """

    fixed: str
    for_this_message: str


class EmptyReplyError(Exception):
    """Raised when the chat model's reply has no text, sticker or photo."""


class UnbackedClaimError(Exception):
    """Raised when a reply written twice still says it did what it never did."""


def corrections_for(offers: Sequence[ReplyOffer], reply: str) -> list[str]:
    """Ask each offer whether the reply as written needs writing again.

    Args:
        offers: The offers the reply was given.
        reply: The reply as written.

    Returns:
        What to tell the model before it writes the reply again; empty when
        the reply may go as it is.
    """
    corrections = [
        offer.correction(reply) for offer in offers if offer.correction is not None
    ]
    return [correction for correction in corrections if correction]


@dataclass(frozen=True)
class ComposedReply:
    """The Companion's reply, ready to send.

    Attributes:
        parts: The short text messages, in order; may be empty when the
            reply is just a sticker, a photo or a reaction.
        sticker: The one sticker to send after the text, if any, from the
            Sticker Library or the User's Personal Stickers.
        shared_photo: The one Shared Photo of the User's to send back after
            the text, if any.
        reaction: The emoji reaction to put on the User's newest text before
            the texts, if any.
    """

    parts: list[ReplyPart]
    sticker: LibrarySticker | PersonalSticker | None
    shared_photo: SharedPhoto | None = None
    reaction: Reaction | None = None

    @property
    def texts(self) -> list[str]:
        """The parts' texts, in order."""
        return [part.text for part in self.parts]


def leading_tags(text: str) -> str:
    """Find the bracketed tags at the very start of a text.

    Args:
        text: A line or part of the reply.

    Returns:
        The tags, e.g. "[19:48] [re 2] "; "" if it starts with none.
    """
    tags = LINE_START_TAGS.match(text)
    return tags.group() if tags else ""


def without_time_stamps(text: str) -> str:
    """Take every copied time stamp out of a text, keeping its spacing tidy.

    A stamp like "[10 Dec 2026 17:44]" or "[17:44]" and the spaces around
    it become one space, so "plainer.[17:44] You" reads "plainer. You".
    Other brackets and markdown links are kept.

    Args:
        text: A part of the reply.

    Returns:
        The text with no time stamps in it.
    """
    spaced = TIME_STAMP_WITH_SPACES.sub(" ", text)
    return TRAILING_SPACES.sub("", spaced)


def starts_new_text(line: str) -> bool:
    """Say whether a line of a reply begins a new short message.

    It does when its tags at the start hold a time stamp copied from the
    history, e.g. "[1 Dec 2026 19:48]" or "[19:48]", or a "[re 2]" marker.

    Args:
        line: One line of the reply.

    Returns:
        True when the line begins a new message.
    """
    tags = leading_tags(line)
    return bool(COPIED_TIME_STAMP.search(tags) or REPLY_TO_TEXT_MARKER.search(tags))


def split_into_messages(reply: str) -> list[str]:
    """Split a reply into short messages.

    A new message starts after a blank line, and at any line that starts
    with a time stamp or a "[re 2]" marker (see `starts_new_text`), as the
    model often writes its texts the way the history shows them. Other
    single line breaks stay inside a message.

    Args:
        reply: The reply text from the chat model.

    Returns:
        The non-empty messages, in order.
    """
    lines_of_each_message: list[list[str]] = []
    for block in BLANK_LINE.split(reply):
        lines_of_each_message.append([])
        for line in block.split("\n"):
            if lines_of_each_message[-1] and starts_new_text(line):
                lines_of_each_message.append([])
            lines_of_each_message[-1].append(line)
    parts = ("\n".join(lines).strip() for lines in lines_of_each_message)
    return [part for part in parts if part]


def link_to_texts(
    parts: Sequence[str], message_texts: Sequence[ConversationMessage]
) -> list[ReplyPart]:
    """Turn parts that start with a marker like "[re 2]" into replies to that text.

    The number is a text of the Message being answered, counted from 1.
    Only the first `MOST_REPLIES_TO_TEXTS` markers that name an earlier
    text of the Message, not its latest, with a known chat channel ID
    become replies; any other marker is dropped and its part sent on its
    own. A part that was only a marker is left out.

    Every other bracketed tag at the start of a line, such as a time
    "[11:46]" or a note "[re your other thing]" the model wrote like the
    chat history's tags, is taken out too, as is a time stamp anywhere else
    in a text, so one never reaches a User. A markdown link like
    "[this](https://...)" is kept.

    Args:
        parts: The reply's short texts, in order.
        message_texts: The texts of the Message being answered, oldest first.

    Returns:
        The parts with the markers and tags taken out, each with the ID it
        replies to.
    """
    earlier_texts = message_texts[:-1]
    linked: list[ReplyPart] = []
    replies_used = 0
    for part in parts:
        replied_to = None
        marker = REPLY_TO_TEXT_MARKER.search(leading_tags(part))
        if marker is not None:
            number = int(marker.group(1))
            if (
                1 <= number <= len(earlier_texts)
                and replies_used < MOST_REPLIES_TO_TEXTS
            ):
                replied_to = earlier_texts[number - 1].chat_message_id
            if replied_to is not None:
                replies_used += 1
        text = without_time_stamps(LINE_START_TAGS.sub("", part)).strip()
        if text:
            linked.append(ReplyPart(text, replied_to))
    return linked


def reaction_to_send(
    emoji: str | None, message_texts: Sequence[ConversationMessage]
) -> Reaction | None:
    """Put a reaction on the newest text of the Message.

    Args:
        emoji: The reaction; None if there is none.
        message_texts: The texts of the Message being answered, oldest first.

    Returns:
        The reaction on the newest text with a known chat channel ID (an
        Album is one text, with its first item's ID); None if there is no
        emoji or no text has a known ID.
    """
    if emoji is None:
        return None
    for text in reversed(message_texts):
        if text.chat_message_id is not None:
            return Reaction(emoji=emoji, message_id=text.chat_message_id)
    return None


def pick_reaction(
    offers: Sequence[ReplyOffer],
    reply_parts: list[ReplyPart],
    message_texts: Sequence[ConversationMessage],
) -> tuple[Reaction | None, list[ReplyPart]]:
    """Find the reply's reaction, and turn a lone friendly emoji into one.

    The reaction a tool picked is used. With none picked, a reply that is
    just one emoji from the friendly set is sent as a reaction instead of a
    text, as `response_prompt` asks, when there is a text to put it on.

    Args:
        offers: The reply's offers; the first reaction one picked is used.
        reply_parts: The reply's short texts, in order.
        message_texts: The texts of the Message being answered, oldest first.

    Returns:
        The reaction, if any, and the texts left to send.
    """
    picked = next((offer.reaction for offer in offers if offer.reaction), None)
    if picked is not None:
        return reaction_to_send(picked, message_texts), reply_parts
    if len(reply_parts) != 1:
        return None, reply_parts
    reaction = reaction_to_send(friendly_reaction(reply_parts[0].text), message_texts)
    if reaction is None:
        return None, reply_parts
    return reaction, []


def numbered_message_line(
    message_texts: Sequence[ConversationMessage], time_zone: str | None
) -> ChatLine:
    """Write the Message being answered as one line, its texts numbered.

    A Message of one text is written with no number. Every text starts
    with when it was sent.

    Args:
        message_texts: The Message's texts, oldest first.
        time_zone: The User's IANA time zone, for when each text and a
            Replied-to Text were sent.

    Returns:
        The User's line, with each text on its own line after its number,
        e.g. "[1] [12 Nov 2026 00:10] work was rough".
    """
    contents = [
        f"{time_stamp(text, time_zone)} "
        f"{readable_content(text, time_zone, read_by_companion=True)}"
        for text in message_texts
    ]
    if len(contents) == 1:
        return ChatLine(role=ChatRole.USER, text=contents[0])
    numbered = (f"[{number}] {content}" for number, content in enumerate(contents, 1))
    return ChatLine(role=ChatRole.USER, text="\n".join(numbered))


def write_instructions(
    voice: str,
    response_prompt: str,
    boundaries: Sequence[str],
    asked_now: Sequence[str],
    guidance: str,
    memory: str,
    optional_extras: Sequence[str],
    time_now: str,
) -> ReplyInstructions:
    """Write the reply's instructions in their priority order.

    The voice and response prompt come first, then the priority order with
    its clash rule, then the time where the User is now, then one section
    per level that has something in it. The "what they just asked" section
    always tells the reply to answer a direct question first. Everything
    before the time is the fixed part; the time and the sections are the
    part for this message.

    Args:
        voice: The Persona.
        response_prompt: The Admin-set response prompt.
        boundaries: What keeps them safe and respects their boundaries,
            e.g. Threads to leave alone or a data deletion note.
        asked_now: The tools' instructions and notes on what they may ask for.
        guidance: Today's guidance from the Understanding; "" if none.
        memory: The User Memory that matters; "" if none.
        optional_extras: The extras the reply may leave out, e.g. a
            Woven-in Check-in.
        time_now: The time where the User is now, e.g. "Wednesday 11 Nov
            2026, 17:00".

    Returns:
        The instructions, in their fixed part and their part for this message.
    """
    levels = (
        (BOUNDARIES_HEADING, list(boundaries)),
        (ASKED_NOW_HEADING, [ANSWER_THE_QUESTION, *asked_now]),
        (GUIDANCE_HEADING, [guidance]),
        (MEMORY_HEADING, [memory]),
        (OPTIONAL_EXTRAS_HEADING, list(optional_extras)),
    )
    fixed_parts = (voice, response_prompt, PRIORITY_ORDER)
    filled_levels = [TIME_NOW_NOTE.format(time_now=time_now)]
    for heading, sections in levels:
        filled = [section for section in sections if section]
        if filled:
            filled_levels.append("\n\n".join([heading, *filled]))
    return ReplyInstructions(
        fixed="\n\n".join(part for part in fixed_parts if part),
        for_this_message="\n\n".join(filled_levels),
    )


def to_chat_history(
    messages: list[ConversationMessage],
    time_zone: str | None,
    read_by_companion: bool = False,
    with_times: bool = False,
) -> list[ChatLine]:
    """Turn a Conversation's saved messages into history for the chat model.

    The User's messages in a row in one Conversation are one Message, so
    they become one line with each text on its own line, a text's
    Replied-to Text noted before it.

    Args:
        messages: The messages, oldest first.
        time_zone: The User's IANA time zone, for when a message or a
            Replied-to Text was sent; UTC if they have none.
        read_by_companion: True when the Companion itself reads the
            history, so a Replied-to Text it sent is "your" text.
        with_times: True to start every message with when it was sent,
            e.g. "[12 Nov 2026 00:10] hi".

    Returns:
        One line per Message or Companion message, saying who said it.
    """
    history: list[ChatLine] = []
    previous: ConversationMessage | None = None
    for message in messages:
        content = readable_content(message, time_zone, read_by_companion)
        if with_times:
            content = f"{time_stamp(message, time_zone)} {content}"
        if message.direction == MessageDirection.OUTGOING:
            history.append(ChatLine(role=ChatRole.COMPANION, text=content))
        elif (
            previous is not None
            and previous.direction == MessageDirection.INCOMING
            and not starts_new_conversation(previous, message)
        ):
            history[-1] = ChatLine(
                role=ChatRole.USER, text=f"{history[-1].text}\n{content}"
            )
        else:
            history.append(ChatLine(role=ChatRole.USER, text=content))
        previous = message
    return history


class ResponseComposer:
    """Writes the Companion's reply to the current Conversation."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        features: FeatureService,
        tool_providers: Sequence[ReplyToolProvider],
    ) -> None:
        """Set up the composer.

        Args:
            repositories: Where Conversations and settings are stored.
            chat_model: Generates the reply and records the tokens used.
            features: Names the Features the User doesn't have, so the
                reply can say so.
            tool_providers: Offer the tools the reply may call, each for one
                Feature, in the order the tools are offered.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._features = features
        self._tool_providers = tool_providers

    def compose(
        self,
        recent: RecentMessages,
        snapshot: UserSnapshot,
        brief: ReplyBrief = EMPTY_REPLY_BRIEF,
        memory: str = "",
        data_deletion_note: str = "",
    ) -> ComposedReply:
        """Compose a reply to the Conversation's newest message.

        The instructions follow a strict priority order (see
        `write_instructions`): the Persona and response prompt, then safety
        and the User's boundaries, what they just asked, what the
        Understanding found they need, what the Companion remembers, and
        last the optional extras the reply may leave out. The model gets
        every message in the Recent Messages, across Conversations, and the Day
        Summaries standing in for any left out go with what it remembers.
        Each tool provider offers
        its tools and instructions, and a sticker or Shared Photo a tool
        picks is sent with the reply, after any fixed text a tool asked to
        close the reply with. A reaction a tool picks goes on the newest
        text of the Message, and may be the whole reply; a reply of just
        one friendly emoji is sent as a reaction. When a Feature doesn't
        work for the User, the instructions say so, so the reply can tell
        them plainly. The
        Message being answered is shown with its texts numbered, and a
        part the model starts with "[re 2]" is sent as a reply to that text
        (see `link_to_texts`).

        A reply an offer finds untrue as written (it says a setting was
        changed, but no settings tool was called) is written once more,
        told so, and a sticker, photo, reaction or closing text the first
        one picked is dropped; if the second one is no better, nothing of it
        is sent.

        Args:
            recent: The Recent Messages: the Conversation to reply in and every
                message from the last hours, across Conversations.
            snapshot: The User being replied to, as read when the reply started.
            brief: What the reply should do, from the Planner: the only
                thing the reply reads of the plan. Its knowledge point goes
                with today's guidance; its Woven-in Check-in (and a Stage
                Planner's raw Knowledge, until those write a point) go last,
                as optional extras, and it says which Shared Photos the reply
                may send.
            memory: The User Memory that matters for this message; "" if none.
            data_deletion_note: Tells the reply this Message cancelled the
                User's request to delete their data, and why; "" if it didn't.

        Returns:
            The reply as short messages, an optional sticker, an optional
            Shared Photo and an optional reaction.

        Raises:
            EmptyReplyError: If the reply has no text, sticker, photo or
                reaction.
            UnbackedClaimError: If the reply, written twice, still says it
                did what it never did.
        """
        settings = snapshot.settings
        guidance = guidance_from_brief(brief)
        optional_offers = (
            [ReplyOffer(instructions=brief.woven_check_in)]
            if brief.woven_check_in
            else []
        )
        context = ReplyContext(
            conversation_id=recent.conversation_id,
            shared_photo_ids=brief.shared_photo_ids,
        )
        offers = [
            provider.offer(snapshot, context) for provider in self._tool_providers
        ]
        remembered_parts = (
            memory,
            describe_stand_ins(recent.stand_ins),
            guidance.past_days,
        )
        remembered = "\n\n".join(part for part in remembered_parts if part)
        instructions = write_instructions(
            voice=settings.get(PERSONA),
            response_prompt=settings.get(RESPONSE_PROMPT),
            boundaries=(data_deletion_note, guidance.boundaries),
            asked_now=(
                *(offer.instructions for offer in offers),
                self._features.unavailable_note(
                    snapshot.unavailable_features, settings
                ),
            ),
            guidance=guidance.plan,
            memory=remembered,
            optional_extras=(
                *(offer.instructions for offer in optional_offers),
                brief.knowledge,
            ),
            time_now=format_local_time(snapshot.local_now),
        )
        offers += optional_offers
        earlier, message_texts = split_off_latest_message(recent)
        history = to_chat_history(
            earlier, snapshot.user.time_zone, read_by_companion=True, with_times=True
        )
        if message_texts:
            history.append(
                numbered_message_line(message_texts, snapshot.user.time_zone)
            )
        tools = [tool for offer in offers for tool in offer.tools]
        reply = self._write(snapshot, instructions, history, tools)
        corrections = corrections_for(offers, reply)
        if corrections:
            logger.warning("A reply said it did what it never did; writing it again")
            corrected = replace(
                instructions,
                for_this_message="\n\n".join(
                    [instructions.for_this_message, *corrections]
                ),
            )
            for offer in offers:
                offer.picked = None
                offer.reaction = None
            reply = self._write(snapshot, corrected, history, tools)
            if corrections_for(offers, reply):
                raise UnbackedClaimError
        reply_parts = link_to_texts(split_into_messages(reply), message_texts)
        sticker: LibrarySticker | PersonalSticker | None = None
        shared_photo: SharedPhoto | None = None
        for offer in offers:
            if isinstance(offer.picked, SharedPhoto):
                shared_photo = offer.picked
            elif offer.picked is not None:
                sticker = offer.picked
        reaction, reply_parts = pick_reaction(offers, reply_parts, message_texts)
        if (
            not reply_parts
            and sticker is None
            and shared_photo is None
            and reaction is None
        ):
            raise EmptyReplyError
        return ComposedReply(
            parts=reply_parts,
            sticker=sticker,
            shared_photo=shared_photo,
            reaction=reaction,
        )

    def _write(
        self,
        snapshot: UserSnapshot,
        instructions: ReplyInstructions,
        history: list[ChatLine],
        tools: Sequence[ChatTool],
    ) -> str:
        """Ask the reply model to write the reply once.

        Args:
            snapshot: The User being replied to.
            instructions: The reply's instructions, in their two parts.
            history: The Recent Messages as chat turns.
            tools: The tools the reply may call.

        Returns:
            The reply text.
        """
        settings = snapshot.settings
        return self._chat_model.generate(
            snapshot=snapshot,
            step=ModelStep.REPLY,
            model=settings.get(RESPONSE_MODEL),
            thinking=thinking_to_use(settings, RESPONSE_MODEL, RESPONSE_THINKING),
            instructions=instructions.fixed,
            history=history,
            tools=tools,
            message_instructions=instructions.for_this_message,
        )
