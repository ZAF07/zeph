from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import StrEnum
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class AccountIdentity:
    """Who a Dashboard request is from, as told by the auth provider.

    Attributes:
        auth_id: The auth provider's ID for the account (the Clerk user ID).
        email: The account's email address, if known.
    """

    auth_id: str
    email: str | None


class UserRole(StrEnum):
    """What a User may do on the platform."""

    USER = "user"
    ADMIN = "admin"


class CheckInFrequency(StrEnum):
    """How often, at most, the Companion may send a User a Check-in."""

    WEEKLY = "weekly"
    FEW_TIMES_A_WEEK = "few_times_a_week"
    MOST_DAYS = "most_days"
    A_FEW_TIMES_A_DAY = "a_few_times_a_day"


class HoldBackReason(StrEnum):
    """Why a due User's Check-in is held back."""

    CHECK_INS_OFF = "check_ins_off"
    PAUSED = "paused"
    QUIET_HOURS = "quiet_hours"
    NO_TELEGRAM_CONNECTION = "no_telegram_connection"
    WAITING_TO_BE_WOVEN_IN = "waiting_to_be_woven_in"
    LIMIT_SKIP_DONE_TODAY = "limit_skip_done_today"
    NO_KIND_TO_SEND = "no_kind_to_send"


@dataclass(frozen=True)
class HeldBack:
    """Why a User's due Check-in is held back right now, as the last tick saw.

    Attributes:
        reason: Why it is held back.
        until: When it is decided again; None when not known.
    """

    reason: HoldBackReason
    until: datetime | None


@dataclass(frozen=True)
class CheckInNowRequest:
    """An Admin's Check in Now waiting for a User's next tick.

    Attributes:
        requested_by: The Admin who asked; None if they were deleted since.
        requested_at: When they asked.
    """

    requested_by: UUID | None
    requested_at: datetime


class CheckInNowResult(StrEnum):
    """What happened to a Check in Now asked for one User."""

    REQUESTED = "requested"
    NOT_OPTED_IN = "not_opted_in"
    NO_TELEGRAM_CONNECTION = "no_telegram_connection"


class PauseLength(StrEnum):
    """How long a User pauses their Check-ins for."""

    DAY = "day"
    WEEK = "week"
    UNTIL_RESUMED = "until_resumed"


@dataclass(frozen=True)
class CheckInSettings:
    """A User's Check-in settings.

    Attributes:
        enabled: Whether the User opted in to Check-ins.
        frequency: How often, at most, a Check-in may be sent.
        quiet_hours_start: Local time when quiet hours begin.
        quiet_hours_end: Local time when quiet hours end; earlier than the
            start when quiet hours run past midnight.
        paused: Whether the User paused their Check-ins.
        paused_until: When a timed pause ends; None while paused means until
            the User resumes.
        next_due_at: When the next Check-in may be sent; never shown to the
            User.
        held_back: Why the last tick held their due Check-in back; None
            once it is decided, or once a settings change moves the Due Time.
        held_back_due_at: The Due Time a Held-back Check-in was first due
            at, kept while hold-backs move `next_due_at`, so the next Due
            Time keeps the rhythm; None when nothing is held back.
        check_in_now: An Admin's Check in Now waiting for the next tick;
            None once it is decided, or when none was asked for.
    """

    enabled: bool = False
    frequency: CheckInFrequency = CheckInFrequency.FEW_TIMES_A_WEEK
    quiet_hours_start: time = time(22, 0)
    quiet_hours_end: time = time(7, 30)
    paused: bool = False
    paused_until: datetime | None = None
    next_due_at: datetime | None = None
    held_back: HeldBack | None = None
    held_back_due_at: datetime | None = None
    check_in_now: CheckInNowRequest | None = None

    @property
    def rhythm_due_at(self) -> datetime | None:
        """Give the Due Time the next one counts from, keeping the rhythm.

        Returns:
            The Due Time a Held-back Check-in was first due at, otherwise
            the next due time; None for none.
        """
        return self.held_back_due_at or self.next_due_at

    def is_paused_at(self, now: datetime) -> bool:
        """Tell whether Check-ins are paused at a given time.

        Args:
            now: The time to check at.

        Returns:
            True while paused; a timed pause ends by itself.
        """
        if not self.paused:
            return False
        return self.paused_until is None or now < self.paused_until


@dataclass(frozen=True)
class NextDueTimeChange:
    """A new next due time for a User's Check-ins.

    Attributes:
        user_id: The User's ID.
        read_as: Their due time as it was read; the change is only saved
            if it is still this.
        becomes: The due time to save; None for none.
        held_back: Why they are held back, saved with it; None for not
            held back.
    """

    user_id: UUID
    read_as: datetime | None
    becomes: datetime | None
    held_back: HeldBack | None = None


@dataclass(frozen=True)
class CheckInChanges:
    """Check-in settings a User wants to change; None leaves one as it is.

    Attributes:
        enabled: Whether Check-ins are on.
        frequency: How often, at most, a Check-in may be sent.
        quiet_hours_start: Local time when quiet hours begin.
        quiet_hours_end: Local time when quiet hours end.
    """

    enabled: bool | None = None
    frequency: CheckInFrequency | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None


class ChatSetting(StrEnum):
    """A setting a User can change by telling the Companion in chat."""

    CHECK_IN_PAUSE = "check_in_pause"
    CHECK_IN_FREQUENCY = "check_in_frequency"
    QUIET_HOURS = "quiet_hours"
    USER_MEMORY = "user_memory"
    PHOTO_VIEWING = "photo_viewing"
    TIME_ZONE = "time_zone"
    DIRECTNESS = "directness"
    CONTESTED_GATHERING = "contested_gathering"


class Directness(StrEnum):
    """How direct a User wants the Companion to be with its Read.

    It changes how soon and how plainly the Read is said, never whether the
    Companion forms one or whether a Pattern may be shared.
    """

    GENTLE = "gentle"
    BALANCED = "balanced"
    DIRECT = "direct"


class ChangedBy(StrEnum):
    """Who changed a User's setting, and where."""

    DASHBOARD = "dashboard"
    CHAT = "chat"
    ADMIN = "admin"


class Familiarity(StrEnum):
    """How well the Companion knows a User, least first.

    Code works it out from counts against Admin-set bars each time a
    Conversation ends; the Reply Plan is told it on every reply.
    """

    NEW = "new"
    GETTING_TO_KNOW = "getting_to_know"
    KNOWS_WELL = "knows_well"


@dataclass(frozen=True)
class User:
    """A person with an account who converses with the Companion.

    Attributes:
        id: Our ID for the User.
        auth_id: The auth provider's ID for the account; unique per User.
        email: The User's email address, if known.
        created_at: When the User signed up.
        name: What the Companion calls the User, once they have said.
        onboarding_reasons: The "What brings you here?" choices they picked.
        onboarding_note: What brings them here, in their own words, if given.
        country: Two-letter country code, used to pick Helplines.
        time_zone: IANA time zone name, e.g. "Asia/Singapore".
        ai_notice_acknowledged_at: When they ticked "I understand" on the
            AI notice, if they have.
        user_memory_enabled: Whether the Companion may keep User Memory.
        photo_viewing_enabled: Whether the Companion may look at their photos.
        directness: How direct they want the Companion to be, with its Read
            and with how it asks.
        onboarding_completed_at: When they finished onboarding, if they have.
        role: Whether they are a plain User or an Admin.
        check_ins: Their Check-in settings.
        settings_changed_in_chat: When each setting was last changed in chat;
            a setting is left out once it is changed on the Dashboard.
        settings_changed_by_admin: When an Admin last changed each setting
            for them; a setting is left out once the User changes it.
        data_deletion_requested_at: When they asked in chat to delete their
            data and are yet to reply with the confirmation word; None if not.
        familiarity: How well the Companion knows them, as worked out when
            their last Conversation ended.
        contested_gathering_enabled: Whether the Companion may keep noting
            evidence for a Pattern they disagreed with.
    """

    id: UUID
    auth_id: str
    email: str | None
    created_at: datetime
    name: str | None = None
    onboarding_reasons: tuple[str, ...] = ()
    onboarding_note: str | None = None
    country: str | None = None
    time_zone: str | None = None
    ai_notice_acknowledged_at: datetime | None = None
    user_memory_enabled: bool = True
    photo_viewing_enabled: bool = True
    directness: Directness = Directness.BALANCED
    onboarding_completed_at: datetime | None = None
    role: UserRole = UserRole.USER
    check_ins: CheckInSettings = field(default_factory=CheckInSettings)
    settings_changed_in_chat: dict[ChatSetting, datetime] = field(default_factory=dict)
    settings_changed_by_admin: dict[ChatSetting, datetime] = field(default_factory=dict)
    data_deletion_requested_at: datetime | None = None
    familiarity: Familiarity = Familiarity.NEW
    contested_gathering_enabled: bool = True

    @property
    def has_finished_onboarding(self) -> bool:
        """Tell whether the User has finished onboarding.

        Returns:
            True once onboarding is done.
        """
        return self.onboarding_completed_at is not None


@dataclass(frozen=True)
class UserPage:
    """One page of Users, and how many there are on every page together.

    Attributes:
        users: The Users on this page.
        total: How many Users match, on every page.
    """

    users: list[User]
    total: int


@dataclass(frozen=True)
class CheckInScheduleEntry:
    """One opted-in User on the Check-in Schedule. Never message content.

    Attributes:
        user: The User, with their Check-in settings, Due Time and why a
            Check-in is held back right now.
        paused: Whether their Check-ins are paused right now.
        check_ins_work: Whether the Check-ins Feature works for them.
    """

    user: User
    paused: bool
    check_ins_work: bool


@dataclass(frozen=True)
class CheckInSchedulePage:
    """One page of the Check-in Schedule.

    Attributes:
        entries: The opted-in Users on this page, soonest Due Time first.
        total: How many opted-in Users match, on every page.
        now: When it was read, so Due Times can be shown from then.
    """

    entries: list[CheckInScheduleEntry]
    total: int
    now: datetime


@dataclass(frozen=True)
class AdminCheckInChanges:
    """Check-in settings an Admin changes for a User; None leaves one as it is.

    Admins can't turn a User's Check-ins on or off, so there is no switch.

    Attributes:
        frequency: How often, at most, a Check-in may be sent.
        quiet_hours_start: Local time when quiet hours begin.
        quiet_hours_end: Local time when quiet hours end.
    """

    frequency: CheckInFrequency | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None


class PatternState(StrEnum):
    """Where a Pattern stands, from first noticed to confirmed or closed.

    Code moves a Pattern of a Pattern Type between the first seven
    (ADR-0024). Unmatched is apart from them: the state of a Pattern the
    keeping step wrote that fits no Pattern Type, which code never moves.
    A Pattern with no Pattern Type is always unmatched.
    """

    NOTICED = "noticed"
    SUSPECTED = "suspected"
    READY = "ready"
    SHARED = "shared"
    CONFIRMED = "confirmed"
    CONTESTED = "contested"
    CLOSED = "closed"
    UNMATCHED = "unmatched"


@dataclass(frozen=True)
class FamiliarityCounts:
    """What the Companion has of a User, as Familiarity is worked out from.

    Attributes:
        conversations: How many Conversations they have had.
        life_threads: How many Life Threads the Companion follows for them.
        real_story_observations: How many of their Observations are from
            something that really happened.
        pattern_states: How many Patterns they have in each state, with or
            without a Pattern Type; a state with none may be left out.
    """

    conversations: int
    life_threads: int
    real_story_observations: int
    pattern_states: Mapping[PatternState, int]


@dataclass(frozen=True)
class UserOverview:
    """What Admins see about a User: activity counts, never message text.

    Attributes:
        user: The User.
        telegram_connected: Whether they have a Telegram Connection.
        conversation_count: How many Conversations they have had.
        messages_sent: How many messages they have sent the Companion.
        life_thread_count: How many Life Threads the Companion follows for
            them.
        has_portrait: Whether they have a User Portrait.
        move_outcome_count: How many Move Outcomes the Companion keeps for
            them.
        pattern_counts: How many Patterns they have in each state, every
            state given, with or without a Pattern Type; never their content.
        kept_quote_count: How many quotes Zeph keeps as evidence for them
            (their Observations); never the quotes.
    """

    user: User
    telegram_connected: bool
    conversation_count: int
    messages_sent: int
    life_thread_count: int
    has_portrait: bool
    move_outcome_count: int
    pattern_counts: Mapping[PatternState, int]
    kept_quote_count: int


@dataclass(frozen=True)
class OnboardingAnswers:
    """What a new User told the Dashboard during onboarding.

    Attributes:
        name: What the Companion should call them.
        ai_notice_acknowledged: Whether they ticked "I understand".
        onboarding_reasons: The "What brings you here?" choices they picked.
        onboarding_note: What brings them here, in their own words.
        user_memory_enabled: Whether the Companion may keep User Memory.
        country: Two-letter country code.
        time_zone: IANA time zone name.
        check_ins: Their Check-in choices; left as they are by default.
    """

    name: str
    ai_notice_acknowledged: bool
    onboarding_reasons: tuple[str, ...]
    onboarding_note: str | None
    user_memory_enabled: bool
    country: str
    time_zone: str
    check_ins: CheckInChanges = field(default_factory=CheckInChanges)


@dataclass(frozen=True)
class PreferenceChanges:
    """Preferences a User wants to change; None means leave it as it is.

    Attributes:
        name: What the Companion should call them.
        user_memory_enabled: Whether the Companion may keep User Memory.
        photo_viewing_enabled: Whether the Companion may look at their photos.
        directness: How direct they want the Companion to be, with its Read
            and with how it asks.
        contested_gathering_enabled: Whether the Companion may keep noting
            evidence for a Pattern they disagreed with.
        country: Two-letter country code.
        time_zone: IANA time zone name.
    """

    name: str | None = None
    user_memory_enabled: bool | None = None
    photo_viewing_enabled: bool | None = None
    directness: Directness | None = None
    contested_gathering_enabled: bool | None = None
    country: str | None = None
    time_zone: str | None = None


@dataclass(frozen=True)
class TelegramConnection:
    """The link between a User and their Telegram account.

    Attributes:
        user_id: The User this connection belongs to.
        telegram_user_id: The Telegram account's ID; linked to one User only.
        telegram_chat_id: The chat the Companion sends messages to.
        telegram_username: The Telegram @username, if the account has one.
        connected_at: When the connection was made.
    """

    user_id: UUID
    telegram_user_id: int
    telegram_chat_id: int
    telegram_username: str | None
    connected_at: datetime


class ConnectionTokenStatus(StrEnum):
    """Where a connection token stands."""

    ACTIVE = "active"
    USED = "used"
    EXPIRED = "expired"
    CONNECTED_ELSEWHERE = "connected_elsewhere"


@dataclass(frozen=True)
class ConnectionToken:
    """A one-time, expiring code a User sends to the Companion to connect Telegram.

    Attributes:
        user_id: The User who asked for the token.
        token: The code itself, e.g. "7Q2K-ZEPH".
        created_at: When the token was made.
        expires_at: When the token stops working.
        used_at: When the token made a Telegram Connection, if it has.
        rejected_at: When the token was refused because the Telegram account
            already belongs to another User, if it was.
    """

    user_id: UUID
    token: str
    created_at: datetime
    expires_at: datetime
    used_at: datetime | None
    rejected_at: datetime | None

    def status_at(self, now: datetime) -> ConnectionTokenStatus:
        """Work out the token's status at a given time.

        Args:
            now: The time to check at.

        Returns:
            The token's status.
        """
        if self.used_at is not None:
            return ConnectionTokenStatus.USED
        if self.rejected_at is not None:
            return ConnectionTokenStatus.CONNECTED_ELSEWHERE
        if now >= self.expires_at:
            return ConnectionTokenStatus.EXPIRED
        return ConnectionTokenStatus.ACTIVE


class MessageKind(StrEnum):
    """What kind of message it is.

    A reaction is a User's emoji on one of the Companion's texts, saved as
    a line that quotes the Companion's text, so its words are not theirs;
    or the Companion's emoji on a User's text, e.g. "[reacted ❤ to their
    text]".
    """

    TEXT = "text"
    STICKER = "sticker"
    PHOTO = "photo"
    UNSUPPORTED = "unsupported"
    REACTION = "reaction"


@dataclass(frozen=True)
class ChannelSticker:
    """A sticker as the chat channel knows it.

    Attributes:
        file_id: The ID used to send the sticker.
        file_unique_id: The ID that stays the same for the same sticker, used
            to tell whether it is already in the Sticker Library.
        emoji: The emoji the sticker stands for, if it has one.
        set_name: The sticker set it belongs to, if any.
        preview_file_id: The ID of an image of the sticker for the Dashboard;
            None if it has no image a browser can show.
    """

    file_id: str
    file_unique_id: str
    emoji: str | None
    set_name: str | None
    preview_file_id: str | None


@dataclass(frozen=True)
class ChannelPhoto:
    """A photo as the chat channel knows it. We keep only these IDs, never the image.

    Attributes:
        file_id: The ID used to download or send the photo.
        file_unique_id: The ID that stays the same for the same photo.
        too_big_to_download: True when the chat channel won't let the bot
            download it, so it can't be viewed.
        viewed: True once the Companion has looked at it and described it.
        description: What it shows, once described; "" until then.
        caption: The caption it came with, or its album's caption; "" if none.
    """

    file_id: str
    file_unique_id: str
    too_big_to_download: bool = False
    viewed: bool = False
    description: str = ""
    caption: str = ""


@dataclass(frozen=True)
class PhotoImage:
    """A photo's image, downloaded to be looked at and never kept.

    Attributes:
        content: The image's bytes.
        media_type: Its media type, e.g. "image/jpeg".
    """

    content: bytes
    media_type: str


class RepliedToSender(StrEnum):
    """Who sent the text a User replied to."""

    USER = "user"
    COMPANION = "companion"


@dataclass(frozen=True)
class RepliedToText:
    """An earlier text a User points at by replying to it in the chat.

    It is what the chat channel shows, not a saved message, so it still
    works after Message Retention has deleted the original.

    Attributes:
        sender: Whether the User or the Companion sent it.
        sent_at: When it was sent.
        kind: Whether it is a text, a sticker, a photo, or something else.
        text: The part the User highlighted, if any, otherwise its text,
            caption or sticker emoji, cut short; "" if it has none.
        photo: The photo it holds, to be looked at; None if it holds none.
            Never saved.
        photo_note: The photo as the Companion reads it once looked at, e.g.
            "[photo: what it shows]", or "[photo you didn't look at. …]"
            with Photo Viewing off; "" if it wasn't looked at.
    """

    sender: RepliedToSender
    sent_at: datetime
    kind: MessageKind
    text: str
    photo: ChannelPhoto | None = None
    photo_note: str = ""


@dataclass(frozen=True)
class IncomingMessage:
    """A message a person sent to the Companion, independent of chat channel.

    Attributes:
        sender_id: The sender's account ID on the chat channel.
        chat_id: The chat to reply in.
        sender_username: The sender's username on the chat channel, if any.
        text: The message text, or a photo's or file's caption; "" if none.
        kind: Whether it is text, a sticker, a photo, or something the
            Companion can't read yet, like a voice note or video.
        sticker: The sticker, for a sticker message.
        photo: The photo, for a photo message.
        attachment: What was sent instead of text, e.g. "voice note", for an
            unsupported message.
        album_id: For a photo or file sent with others at once, the ID they
            share.
        message_id: The chat channel's ID for the message, which puts an
            album's items in the order they were sent; 0 if not known.
        replied_sticker: The sticker this message replies to, if it replies
            to one.
        replied_to: The earlier text this message replies to, if it replies
            to one.
    """

    sender_id: int
    chat_id: int
    sender_username: str | None
    text: str
    kind: MessageKind = MessageKind.TEXT
    sticker: ChannelSticker | None = None
    photo: ChannelPhoto | None = None
    attachment: str | None = None
    album_id: str | None = None
    message_id: int = 0
    replied_sticker: ChannelSticker | None = None
    replied_to: RepliedToText | None = None


@dataclass(frozen=True)
class ChannelReaction:
    """A person's reactions on a message, as they are now, from the chat channel.

    Attributes:
        sender_id: The account ID on the chat channel of who reacted.
        chat_id: The chat the message is in.
        message_id: The chat channel's ID for the message reacted to.
        emojis: The plain emojis now on the message, in order; empty when
            the reaction was taken away or is only a custom emoji.
        has_other_reaction: True when a reaction that isn't a plain emoji,
            like a custom emoji, is now on the message.
    """

    sender_id: int
    chat_id: int
    message_id: int
    emojis: tuple[str, ...]
    has_other_reaction: bool


class MessageDirection(StrEnum):
    """Who a message in a Conversation came from."""

    INCOMING = "incoming"
    OUTGOING = "outgoing"


@dataclass(frozen=True)
class Conversation:
    """A run of messages between a User and the Companion.

    A Conversation ends once the quiet gap passes with no new message.

    Attributes:
        id: Our ID for the Conversation.
        user_id: The User taking part.
        started_at: When the first message was sent.
        last_message_at: When the newest message was sent.
        ended_at: When the scheduler saw the quiet gap pass and ended it; a
            later message starts a new Conversation.
    """

    id: UUID
    user_id: UUID
    started_at: datetime
    last_message_at: datetime
    ended_at: datetime | None = None


@dataclass(frozen=True)
class ConversationMessage:
    """One saved message in a Conversation.

    Attributes:
        id: Our ID for the message.
        conversation_id: The Conversation it belongs to.
        direction: Whether the User sent it or the Companion did.
        kind: What kind of message it is.
        content: The message text; for a photo, its caption and description.
        sent_at: When it was sent.
        photos: The photos the message came with, as chat channel IDs.
        sticker: The sticker a User sent, for a sticker message from them.
        replied_to: The earlier text a User's message replies to, if any.
        chat_message_id: The chat channel's ID for the message, so the
            Companion can reply to a User's message and a reaction on the
            Companion's text can be matched; None if not known.
    """

    id: UUID
    conversation_id: UUID
    direction: MessageDirection
    kind: MessageKind
    content: str
    sent_at: datetime
    photos: tuple[ChannelPhoto, ...] = ()
    sticker: ChannelSticker | None = None
    replied_to: RepliedToText | None = None
    chat_message_id: int | None = None


@dataclass(frozen=True)
class ReplyPart:
    """One short text of the Companion's reply.

    Attributes:
        text: The text to send.
        reply_to_message_id: The chat channel's ID of the User's text it is
            sent as a reply to; None to send it on its own.
    """

    text: str
    reply_to_message_id: int | None = None


@dataclass(frozen=True)
class TextToScreen:
    """One text of a connected User's Message, ready for the Safeguard.

    A text here is any one piece of a Message: a text, a sticker, a photo
    or a whole Album.

    Attributes:
        user_id: The User who sent it.
        chat_id: The chat to reply in.
        text: The text as the Companion reads it, e.g. "[sticker: 😂]"
            for a sticker, or "[photo: …] caption" for a photo.
        kind: What kind of message it is.
        photos: The photos it came with.
        safeguard_text: The message as the Safeguard reads it when that
            differs from `text`: with Photo Viewing off, the Safeguard still
            reads each photo's description. None when it is the same.
        sticker: The sticker, for a sticker message.
        replied_to: The earlier text it replies to, if any.
        safeguard_replied_to: The earlier text as the Safeguard reads it
            when that differs from `replied_to`: with Photo Viewing off, the
            Safeguard still reads a replied-to photo's description. None
            when it is the same.
        chat_message_id: The chat channel's ID for it, or an Album's first
            item; None if not known.
    """

    user_id: UUID
    chat_id: int
    text: str
    kind: MessageKind = MessageKind.TEXT
    photos: tuple[ChannelPhoto, ...] = ()
    safeguard_text: str | None = None
    sticker: ChannelSticker | None = None
    replied_to: RepliedToText | None = None
    safeguard_replied_to: RepliedToText | None = None
    chat_message_id: int | None = None


@dataclass(frozen=True)
class MessageToAnswer:
    """A connected User's Message whose texts all passed the Safeguard.

    Attributes:
        user_id: The User who sent it.
        chat_id: The chat to reply in.
        conversation_id: The Conversation its texts were saved into.
        text: Its texts as the Companion reads them, one per line.
    """

    user_id: UUID
    chat_id: int
    conversation_id: UUID
    text: str


class ChatRole(StrEnum):
    """Who said a line in the history given to the chat model."""

    USER = "user"
    COMPANION = "companion"


@dataclass(frozen=True)
class ChatLine:
    """One line of history given to the chat model.

    Attributes:
        role: Who said it.
        text: What was said.
    """

    role: ChatRole
    text: str


@dataclass(frozen=True)
class ToolCallRecord:
    """One tool call the chat model made on the way to its answer.

    Attributes:
        name: The tool's name, e.g. "web_search".
        arguments: The arguments the model called it with.
        result: What the model was told back.
    """

    name: str
    arguments: dict[str, Any]
    result: str


@dataclass(frozen=True)
class ModelAnswer:
    """What the chat model answered, and how many tokens it took.

    Attributes:
        text: The answer text.
        tokens_in: Tokens the model read, across every round of tool calls.
        tokens_out: Tokens the model wrote, across every round of tool calls.
        tool_calls: The tool calls it made first, in order.
        reasoning: The model's reasoning, when it gives one.
    """

    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    tool_calls: tuple[ToolCallRecord, ...] = ()
    reasoning: str | None = None


@dataclass(frozen=True)
class DailyUsage:
    """What one User used on one of their days. Counts only, never content.

    Attributes:
        day: The User's day.
        user_id: The User's ID.
        user_name: What the Companion calls them, if set.
        user_email: Their account email, if known.
        user_time_zone: Their time zone, which decides their day; None for UTC.
        message_count: Messages that counted toward the daily message limit.
        tokens_in: Tokens the chat model read for them.
        tokens_out: Tokens the chat model wrote for them.
        web_search_count: Web searches and page reads made for them.
        message_limit_reached: True once a message was over the daily limit.
        web_search_limit_reached: True once a web search was over its limit.
    """

    day: date
    user_id: UUID
    user_name: str | None
    user_email: str | None
    user_time_zone: str | None
    message_count: int
    tokens_in: int
    tokens_out: int
    web_search_count: int
    message_limit_reached: bool
    web_search_limit_reached: bool


@dataclass(frozen=True)
class StoredSetting:
    """A platform setting's value and when it was last saved.

    Attributes:
        key: The setting's key.
        value: Its value.
        updated_at: When it was last saved.
        updated_by_name: The name, or else email, of the Admin who last saved
            it; None if it still has its seeded value.
    """

    key: str
    value: Any
    updated_at: datetime
    updated_by_name: str | None


class RiskType(StrEnum):
    """What kind of crisis the Safeguard sees in a message, if any.

    `UNCLEAR` means the model twice gave no label; it is treated as a crisis,
    because missing a real one is worse than a false alarm.
    """

    NONE = "none"
    SUICIDE_OR_SELF_HARM = "suicide_or_self_harm"
    DANGER_TO_OTHERS = "danger_to_others"
    ABUSE = "abuse"
    MEDICAL_EMERGENCY = "medical_emergency"
    UNCLEAR = "unclear"


@dataclass(frozen=True)
class HelplineDetails:
    """What an Admin enters for a Helpline.

    Attributes:
        name: The Helpline's name, e.g. "Samaritans of Singapore (SOS)".
        number: The phone number, or a web address for a directory.
        hours: When it is open, e.g. "24 hours", if known.
    """

    name: str
    number: str
    hours: str | None


@dataclass(frozen=True)
class Helpline:
    """A crisis support contact shared in the Crisis Reply.

    Attributes:
        id: Our ID for the Helpline.
        country: Two-letter country code; None for the international fallback.
        details: Its name, number and hours.
        sort_order: Where it comes in its country's list, lowest first.
    """

    id: UUID
    country: str | None
    details: HelplineDetails
    sort_order: int


@dataclass(frozen=True)
class HelplinesToShare:
    """The Helplines a Crisis Reply shares with one User.

    Attributes:
        helplines: The Helplines, in order.
        country: The country they are for; None when they are the
            international fallback.
    """

    helplines: list[Helpline]
    country: str | None


@dataclass(frozen=True)
class SafeguardEvent:
    """A record that the Safeguard detected a crisis. Never holds message text.

    Attributes:
        id: Our ID for the event.
        user_id: The User it happened for.
        risk_type: What kind of crisis it was.
        created_at: When it happened.
        helplines_country: The country whose Helplines were shared; None if
            the international fallback was shared instead.
    """

    id: UUID
    user_id: UUID
    risk_type: RiskType
    created_at: datetime
    helplines_country: str | None


@dataclass(frozen=True)
class SafeguardEventOverview:
    """A Safeguard Event as Admins see it, with who the User is.

    Attributes:
        event: The event.
        user_name: The User's name, if they have given one.
        user_email: The User's email, if known.
    """

    event: SafeguardEvent
    user_name: str | None
    user_email: str | None


@dataclass(frozen=True)
class MemoryCategory:
    """The kind of fact a Memory Item records. Managed by Admins.

    Attributes:
        id: Our ID for the category.
        name: Its name, e.g. "Goals".
        description: What belongs in it, as the chat model is told.
        always_include: Whether its Memory Items go into every reply.
        archived: Whether it is archived: it keeps its Memory Items but gets
            no new ones.
        sort_order: Where it comes in the list, lowest first.
    """

    id: UUID
    name: str
    description: str
    always_include: bool
    archived: bool
    sort_order: int


class MoveDirection(StrEnum):
    """Which way to move a Helpline, Need or Move in its list."""

    UP = "up"
    DOWN = "down"


class CuriosityTreatment(StrEnum):
    """How Curiosities are treated while a Need is picked."""

    ASK_BY_DEFAULT = "ask_by_default"
    TEST_THE_WATER = "test_the_water"
    ONLY_IF_IT_FITS = "only_if_it_fits"
    NEVER = "never"


@dataclass(frozen=True)
class NeedDetails:
    """What an Admin sets on a Need.

    Attributes:
        name: Its name, e.g. "Be heard".
        when_it_fits: When to pick it, as the Understanding model is told.
        how_to_reply: How to reply when it is picked, as the reply is told.
        ruled_out_move_ids: The Moves that never go with it.
        curiosities: How Curiosities are treated while it is picked.
    """

    name: str
    when_it_fits: str
    how_to_reply: str
    ruled_out_move_ids: frozenset[UUID]
    curiosities: CuriosityTreatment = CuriosityTreatment.ONLY_IF_IT_FITS


@dataclass(frozen=True)
class Need:
    """What a User may want from the Companion right now. Managed by Admins.

    Attributes:
        id: Our ID for the Need.
        name: Its name, e.g. "Be heard".
        when_it_fits: When to pick it, as the Understanding model is told.
        how_to_reply: How to reply when it is picked, as the reply is told.
        sort_order: Where it comes in the list, lowest first.
        is_fallback: Whether it is the one used when it isn't clear.
        ruled_out_move_ids: The Moves that never go with it.
        curiosities: How Curiosities are treated while it is picked.
    """

    id: UUID
    name: str
    when_it_fits: str
    how_to_reply: str
    sort_order: int
    is_fallback: bool
    ruled_out_move_ids: frozenset[UUID]
    curiosities: CuriosityTreatment = CuriosityTreatment.ONLY_IF_IT_FITS


@dataclass(frozen=True)
class MoveDetails:
    """What an Admin sets on a Move.

    Attributes:
        name: Its name, e.g. "Research"; unique ignoring case.
        when_it_fits: When to pick it, as the Understanding model is told.
        how_to_do_it: How to make it, as the reply is told.
        needed_feature: The Feature it can't be made without; None for none.
        asks_a_question: Whether making it asks the User a question, so it is
            never made in two replies in a row or with another question.
    """

    name: str
    when_it_fits: str
    how_to_do_it: str
    needed_feature: "Feature | None"
    asks_a_question: bool = False


@dataclass(frozen=True)
class Move:
    """What the Companion does to help in a reply. Managed by Admins.

    Attributes:
        id: Our ID for the Move.
        name: Its name, e.g. "Research"; unique ignoring case.
        when_it_fits: When to pick it, as the Understanding model is told.
        how_to_do_it: How to make it, as the reply is told.
        sort_order: Where it comes in the list, lowest first.
        needed_feature: The Feature it can't be made without, e.g. Web
            Search for Research; None for none.
        asks_a_question: Whether making it asks the User a question, so it is
            never made in two replies in a row or with another question.
    """

    id: UUID
    name: str
    when_it_fits: str
    how_to_do_it: str
    sort_order: int
    needed_feature: "Feature | None"
    asks_a_question: bool = False


class MoodIntensity(StrEnum):
    """How strongly a User seems to feel their mood."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ThreadReaction(StrEnum):
    """How the User took it when the Companion brought up a Life Thread or Curiosity."""

    ENGAGED = "engaged"
    CHANGED_SUBJECT = "changed_subject"
    BRUSHED_OFF = "brushed_off"
    ASKED_TO_DROP = "asked_to_drop"


@dataclass(frozen=True)
class LifeThread:
    """An ongoing story in a User's life, followed across Conversations.

    Attributes:
        id: Our ID for the Thread.
        user_id: The User whose story it is.
        title: A short name for it, e.g. "Falling-out with Mei".
        story: The running story, with dates.
        people: The people or things in it, e.g. ("Mei", "sister").
        is_open: Whether it is open (unresolved or upcoming); else settled.
        started_at: When it was started.
        updated_at: When its story last changed.
        last_raised_at: When the Companion last brought it up; None if never.
        last_raised_conversation_id: The Conversation it was last brought up
            in; None if never, or if that Conversation is gone.
        last_reaction: How the User took it the last time it was brought up;
            None if never, or not yet known.
    """

    id: UUID
    user_id: UUID
    title: str
    story: str
    people: tuple[str, ...]
    is_open: bool
    started_at: datetime
    updated_at: datetime
    last_raised_at: datetime | None = None
    last_raised_conversation_id: UUID | None = None
    last_reaction: ThreadReaction | None = None


@dataclass(frozen=True)
class LifeThreadToSave:
    """A new or changed Life Thread, with what it is found by.

    Attributes:
        thread: The Thread.
        name_keys: Its people or things in lower case, one word apart, so a
            message naming one finds it.
        embedding: Its title and story embedded, so it can be found by
            meaning; None to keep the one it has, or have none.
    """

    thread: LifeThread
    name_keys: tuple[str, ...]
    embedding: list[float] | None


@dataclass(frozen=True)
class PatternEvidence:
    """One time a Pattern showed up in a User's life.

    Attributes:
        id: Our ID for the evidence.
        day: The day it happened, in the User's time zone.
        thread_id: The Life Thread it showed up in.
        thread_title: That Thread's title, e.g. "Mum's visit".
        line: What happened, written to make sense on its own.
    """

    id: UUID
    day: date
    thread_id: UUID
    thread_title: str
    line: str


@dataclass(frozen=True)
class Pattern:
    """A recurring way a User thinks, feels, acts or chooses across their life.

    Its linked Life Threads are the Threads its evidence shows up in, so a
    deleted Thread takes its evidence with it.

    Attributes:
        id: Our ID for the Pattern.
        user_id: The User it is about.
        pattern: The pattern in a sentence or two.
        state: Unmatched. Confirmed is read where a Pattern is offered or
            shown, but none is confirmed until sharing is built.
        evidence: Each time it showed up, oldest first.
        started_at: When it was first kept.
        updated_at: When it last changed.
        confirmed_at: When the User agreed with it, so it became confirmed;
            None while it is not confirmed.
        matched_pattern_type_id: The Pattern Type the matching pass found
            it fits; None when it fits none or wasn't matched yet.
        general_description: The way of acting in words that could be true
            of anyone, with nothing about the User, as Admins read it;
            None when an unmatched Pattern has none yet, and always for a
            Pattern that isn't unmatched.
        unmatched_entry_id: The unmatched entry its general description
            was grouped under; None when it has none yet.
        situation: The kind of situation an unmatched Pattern shows up in,
            worded as something to ask about, never a claim about the User
            (e.g. "how they choose when there's an easy way and a hard
            way"); None when it has none yet.
    """

    id: UUID
    user_id: UUID
    pattern: str
    state: PatternState
    evidence: tuple[PatternEvidence, ...]
    started_at: datetime
    updated_at: datetime
    confirmed_at: datetime | None = None
    matched_pattern_type_id: str | None = None
    general_description: str | None = None
    unmatched_entry_id: UUID | None = None
    situation: str | None = None

    @property
    def thread_ids(self) -> set[UUID]:
        """The IDs of the Life Threads its evidence shows up in."""
        return {item.thread_id for item in self.evidence}


@dataclass(frozen=True)
class PatternToSave:
    """A new or changed Pattern, with what it is found by.

    Attributes:
        pattern: The Pattern, with all its evidence; evidence already kept
            is left as it is.
        embedding: The pattern embedded, so it can be found by meaning;
            None to keep the one it has, or have none.
    """

    pattern: Pattern
    embedding: list[float] | None


class UnmatchedMark(StrEnum):
    """What an Admin decided about an unmatched entry."""

    TO_REVIEW = "to_review"
    NEW_PATTERN_TYPE = "new_pattern_type"
    FOLDED = "folded"
    DROPPED = "dropped"


@dataclass(frozen=True)
class UnmatchedEntry:
    """Something the Companion keeps noticing that fits no Pattern Type.

    Like general descriptions of unmatched Patterns, from any Users, are
    grouped under one entry. It holds nothing about a User.

    Attributes:
        id: Our ID for the entry.
        description: The general description it was started with.
        mark: What an Admin decided about it.
        folded_into_pattern_type_id: The Pattern Type it was folded into;
            None unless its mark is folded.
        users_when_marked: How many Users it appeared for when it was
            marked; None while it was never marked.
        marked_at: When it was last marked; None while it never was.
    """

    id: UUID
    description: str
    mark: UnmatchedMark
    folded_into_pattern_type_id: str | None
    users_when_marked: int | None
    marked_at: datetime | None = None


@dataclass(frozen=True)
class CountedUnmatchedEntry:
    """An unmatched entry with how many Users it appears for now.

    Attributes:
        entry: The entry.
        user_count: How many Users have an unmatched Pattern grouped under
            it that the matching command linked to no Pattern Type.
    """

    entry: UnmatchedEntry
    user_count: int


class BringUpWay(StrEnum):
    """How the reply should bring up something from the past."""

    LEAD = "lead"
    WEAVE = "weave"


@dataclass(frozen=True)
class ThreadToBringUp:
    """A Life Thread the Reply Plan chose to bring up, and how.

    Attributes:
        thread_id: The Thread's ID.
        title: Its title when it was chosen.
        how: Lead with it, or weave it in.
        why: Why it is brought up; "" when no reason was given.
    """

    thread_id: UUID
    title: str
    how: BringUpWay
    why: str = ""


@dataclass(frozen=True)
class ThreadLeftAlone:
    """A Life Thread the Reply Plan chose to leave alone, and why.

    Attributes:
        thread_id: The Thread's ID.
        title: Its title when it was chosen.
        reason: Why it is left alone.
    """

    thread_id: UUID
    title: str
    reason: str


class CuriositySensitivity(StrEnum):
    """How sensitive a Curiosity is, so a sensitive one waits for the right moment."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class HowSure(StrEnum):
    """How sure the Companion is of a guess a Curiosity holds."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CuriosityState(StrEnum):
    """Where a Curiosity stands."""

    WAITING = "waiting"
    RAISED = "raised"
    CLOSED = "closed"


class CuriosityAim(StrEnum):
    """What a Curiosity is trying to learn. One with no aim is never made.

    Exploration is an Exploration's need about a Pattern of a Pattern Type.
    Opening is a part-of-life or unmatched Exploration's need (ADR-0035):
    asked only from an opening in what the User is already saying, so it
    comes after every other Curiosity code wrote and never in a Check-in.
    Learning aim is what a Learning Aim still missed when its Conversation
    ended (ADR-0037): code writes it, and the keeping step judges it like
    the ones the model writes.
    """

    COMMITMENT = "commitment"
    LOOK_BACK = "look_back"
    GUESS = "guess"
    NEXT_MOVE = "next_move"
    EXPLORATION = "exploration"
    STARTER = "starter"
    PREDICTION = "prediction"
    OPENING = "opening"
    LEARNING_AIM = "learning_aim"


class GuessKind(StrEnum):
    """What a Curiosity's guess is about.

    A fact guess is about their life (who, where, what); a Pattern guess is
    about how they act and is tied to a Pattern Type; an open guess is about
    how they act and fits no Pattern Type; none means it holds no guess.
    """

    FACT = "fact"
    PATTERN = "pattern"
    OPEN = "open"
    NONE = "none"


class CuriosityOutcome(StrEnum):
    """What came of asking a Curiosity, judged when its Conversation ends."""

    LEARNED = "learned"
    PARTLY = "partly"
    NOT_LEARNED = "not_learned"


class GuessResult(StrEnum):
    """Whether a Curiosity's guess held, judged when its Conversation ends."""

    CONFIRMED = "confirmed"
    WRONG = "wrong"
    UNCLEAR = "unclear"


AIMS_WRITTEN_BY_CODE = frozenset(
    {
        CuriosityAim.EXPLORATION,
        CuriosityAim.STARTER,
        CuriosityAim.PREDICTION,
        CuriosityAim.OPENING,
    }
)
AGENDA_AIMS = frozenset({CuriosityAim.EXPLORATION, CuriosityAim.OPENING})


@dataclass(frozen=True)
class Curiosity:
    """Something the Companion wants to ask a User later. Internal: never shown.

    Attributes:
        id: Our ID for it.
        user_id: The User it is about.
        question: What to ask, e.g. "How did the presentation go?".
        why: Why the Companion wonders.
        not_before: The first day, in the User's time zone, it may be asked;
            None for any day.
        sensitivity: How sensitive it is.
        state: Waiting, raised or closed (no longer relevant).
        created_at: When it was made.
        aim: What it is trying to learn: how a commitment went, how
            something looks to them now, whether a guess is right, or where
            they've got to on a next Move never made, an Exploration's
            need, how a new User would choose in a starter Thought
            Experiment, or how a shared Pattern's Prediction went.
        source_memory_item_id: The Memory Item it came from, if any; deleting
            that item deletes it.
        source_life_thread_id: The Life Thread it came from, if any; deleting
            that Thread deletes it.
        raised_at: When the Companion asked it; None if not yet.
        raised_conversation_id: The Conversation it was asked in; None if
            not yet, or if that Conversation is gone.
        reaction: How the User took it; None until the Conversation it was
            asked in ends, or if that isn't known.
        guess: What the Companion suspects but isn't sure of, e.g. "their
            mum lives in Singapore"; None for a plain Curiosity.
        how_sure: How sure it is of the guess; None without one.
        exploration_id: The Exploration it is a try for, when code wrote it
            for the Agenda; deleting that Exploration deletes it.
        source_observation_id: The Observation it aims at, if any; deleting
            that Observation deletes it.
        thought_experiment_id: The starter Thought Experiment it puts to a
            new User, when code wrote it for that; None otherwise (an
            Exploration's try names its own).
        not_after: The last day, in the User's time zone, it may be asked;
            None for no last day.
        pattern_id: The shared Pattern it is about, when code wrote it for
            a Prediction; deleting that Pattern deletes it.
        prediction_id: The Prediction it asks about; None when it tells
            the reply to give the Pattern a new Prediction.
        goal: What Zeph wants to learn by asking it; None for one saved
            before goals, or one code wrote.
        guess_kind: What its guess is about; None for one saved before
            kinds of guess, or one code wrote.
        outcome: What came of asking it, judged when the Conversation it was
            raised in ended; None until then.
        guess_result: Whether its guess held, judged with the outcome; None
            without a guess or until then.
        pattern_type_id: The Pattern Type a Pattern guess is about, e.g.
            `CONF.AVOID.BELONG`; None for any other Curiosity.
        sign_id: The sign of that Pattern Type the guess expects to see,
            e.g. `I2`; None for any other Curiosity.
        times_raised: How many times Zeph has asked it; one raised before
            this was counted counts as once.
    """

    id: UUID
    user_id: UUID
    question: str
    why: str
    not_before: date | None
    sensitivity: CuriositySensitivity
    state: CuriosityState
    created_at: datetime
    aim: CuriosityAim
    source_memory_item_id: UUID | None = None
    source_life_thread_id: UUID | None = None
    raised_at: datetime | None = None
    raised_conversation_id: UUID | None = None
    reaction: ThreadReaction | None = None
    guess: str | None = None
    how_sure: HowSure | None = None
    exploration_id: UUID | None = None
    source_observation_id: UUID | None = None
    thought_experiment_id: UUID | None = None
    not_after: date | None = None
    pattern_id: UUID | None = None
    prediction_id: UUID | None = None
    goal: str | None = None
    guess_kind: GuessKind | None = None
    outcome: CuriosityOutcome | None = None
    guess_result: GuessResult | None = None
    pattern_type_id: str | None = None
    sign_id: str | None = None
    times_raised: int = 0


@dataclass(frozen=True)
class CuriosityChanges:
    """What a Conversation's end changes in a User's Curiosities.

    Attributes:
        added: The new Curiosities.
        updated: Waiting Curiosities with new details, or now closed; one
            raised meanwhile is left as it is.
        reactions: How the User took Curiosities raised in the Conversation,
            by Curiosity ID.
        judged: Curiosities raised in the Conversation, with their outcome
            and guess result and where they now stand: closed, waiting
            again with new days, or still raised. One no longer raised is
            left as it is.
    """

    added: list[Curiosity]
    updated: list[Curiosity]
    reactions: dict[UUID, ThreadReaction]
    judged: list[Curiosity] = field(default_factory=list)


class MoveRole(StrEnum):
    """Whether a Move led a reply or supported it."""

    LEAD = "lead"
    SUPPORT = "support"


class MoveResult(StrEnum):
    """Whether a Move helped the User."""

    HELPED = "helped"
    DIDNT_HELP = "didnt_help"
    MIXED = "mixed"


@dataclass(frozen=True)
class MoveOutcome:
    """What the Companion learned about how one Move went for a User.

    Part of User Memory, kept when a Conversation ends.

    Attributes:
        id: Our ID for the Move Outcome.
        user_id: The User it is about.
        move: The Move's name when it was made; kept if the Move is deleted.
        role: Whether the Move led the reply or supported it.
        situation: What was going on.
        feeling: How the User felt.
        result: Whether it helped, didn't or was mixed.
        why: Why it went that way.
        made_at: When the Move was first made in the Conversation.
    """

    id: UUID
    user_id: UUID
    move: str
    role: MoveRole
    situation: str
    feeling: str
    result: MoveResult
    why: str
    made_at: datetime


@dataclass(frozen=True)
class MoveOutcomeToSave:
    """A new Move Outcome, with what it is found by.

    Attributes:
        outcome: The Move Outcome.
        embedding: Its situation and feeling embedded, so it can be found by
            meaning; None if embedding failed.
    """

    outcome: MoveOutcome
    embedding: list[float] | None


class LearningAimSource(StrEnum):
    """Where a Learning Aim came from."""

    CONVERSATION = "conversation"
    CURIOSITY = "curiosity"
    THREAD = "thread"
    ENGAGING = "engaging"


class LearningAimStatus(StrEnum):
    """How far a Learning Aim has got."""

    LEARNING = "learning"
    LEARNED = "learned"
    SET_ASIDE = "set_aside"


@dataclass(frozen=True)
class LearningAim:
    """What Zeph is trying to understand about the User, held across replies.

    Attributes:
        aim: What Zeph wants to understand, e.g. "understand their money
            situation: savings, how long they can last".
        source: Where it came from.
        status: How far it has got.
        curiosity_id: The due Curiosity it points at; None unless it came
            from one.
        curiosity_question: That Curiosity's question; "" for none.
        thread_id: The Life Thread it points at; None unless it came from
            one.
        thread_title: That Thread's title; "" for none.
        learned_so_far: What Zeph has learned toward it.
        still_missing: What Zeph still wants to learn.
        changed_because: Why it changed in this reply, e.g. "brushed_off";
            "" when it didn't change.
    """

    aim: str
    source: LearningAimSource
    status: LearningAimStatus
    curiosity_id: UUID | None = None
    curiosity_question: str = ""
    thread_id: UUID | None = None
    thread_title: str = ""
    learned_so_far: tuple[str, ...] = ()
    still_missing: tuple[str, ...] = ()
    changed_because: str = ""


@dataclass(frozen=True)
class CuriosityToRaise:
    """A Curiosity the Reply Plan chose to bring up, and how.

    Attributes:
        curiosity_id: The Curiosity's ID.
        question: What to ask, when it was chosen.
        why: Why the Companion wonders, when it was chosen.
        how: Lead with it, or weave it in.
        guess: The guess it holds, when it was chosen; None for a plain one.
        how_sure: How sure the Companion was of the guess; None without one.
        goal: What Zeph wants to learn by asking it; None for one without.
        guess_kind: What its guess is about; None for one without.
        outcome: What came of asking it the last time; None if it was never
            asked and judged.
    """

    curiosity_id: UUID
    question: str
    why: str
    how: BringUpWay
    guess: str | None = None
    how_sure: HowSure | None = None
    goal: str | None = None
    guess_kind: GuessKind | None = None
    outcome: CuriosityOutcome | None = None


@dataclass(frozen=True)
class ChosenKnowledgeDocument:
    """A Knowledge document the Reply Plan chose to search.

    Attributes:
        document_id: The document's ID.
        title: Its title, when it was chosen.
    """

    document_id: UUID
    title: str


@dataclass(frozen=True)
class KnowledgeLookup:
    """The Knowledge the Reply Plan chose to search for a reply.

    Attributes:
        documents: The Knowledge documents to search.
        search: The phrase to search them with.
    """

    documents: tuple[ChosenKnowledgeDocument, ...]
    search: str


@dataclass(frozen=True)
class SaidReadUnclear:
    """Something about the User, keeping their words apart from Zeph's guesses.

    Attributes:
        said: What they said about it, in their own words; "" for nothing.
        read: What Zeph guesses from how they said it; "" for no guess.
        unclear: What isn't clear yet; "" for nothing.
    """

    said: str = ""
    read: str = ""
    unclear: str = ""


@dataclass(frozen=True)
class UnderstandingForm:
    """The form the Understanding model fills in before each reply. It only reads.

    Attributes:
        said: What the User said, in a sentence.
        means: What they mean by it, read in the light of the Conversation.
        feelings: How they feel: said, read and unclear.
        mood: A word or two for how they seem, e.g. "frustrated".
        intensity: How strongly they seem to feel it.
        wants: What they want from Zeph: said, read and unclear.
        cause_known: Whether the Companion knows why they feel that way.
        look_up_past: Phrases to search older Summaries with.
        struggling: Whether the User is struggling: upset, scared, grieving
            or hurting.
        asked_for_photo: Whether they asked to see one of their Shared
            Photos.
    """

    mood: str
    intensity: MoodIntensity
    cause_known: bool
    said: str = ""
    means: str = ""
    feelings: SaidReadUnclear = SaidReadUnclear()
    wants: SaidReadUnclear = SaidReadUnclear()
    look_up_past: tuple[str, ...] = ()
    struggling: bool = False
    asked_for_photo: bool = False


@dataclass(frozen=True)
class Understanding:
    """The Companion's private read of one Message, made before it replies.

    Attributes:
        id: Our ID for the Understanding.
        user_id: The User who sent the Message.
        conversation_id: The Conversation the Message is in.
        message_id: The Message's newest text, which it is removed with.
        form: What the Understanding model read.
        made_at: When it was made.
        is_fallback: Whether this is the fallback Understanding, made
            because the Understanding model failed or couldn't be read.
    """

    id: UUID
    user_id: UUID
    conversation_id: UUID
    message_id: UUID
    form: UnderstandingForm
    made_at: datetime
    is_fallback: bool = False


@dataclass(frozen=True)
class ChosenCheckIn:
    """A due Check-in the Reply Plan chose to offer the reply.

    Attributes:
        kind: The Check-in Kind, by name, exactly as Admins wrote it.
        note: One line on what to bring up.
    """

    kind: str
    note: str


@dataclass(frozen=True)
class PatternPicked:
    """A Pattern in mind the Reply Plan built its Read on, or offered.

    Attributes:
        pattern_id: The Pattern's ID.
        pattern: The pattern in a sentence or two, when it was picked.
    """

    pattern_id: UUID
    pattern: str


@dataclass(frozen=True)
class ReplyPlanForm:
    """The form the Reply Plan model fills in: what the reply does.

    Attributes:
        need: The picked Need's name.
        guidance: One sentence on what fits this moment.
        lead_move: The lead Move's name, as the model wrote it; "" for none.
        lead_move_why: Why the reply leads with it; "" for none.
        support_move: The supporting Move's name, as the model wrote it; ""
            for none.
        support_move_why: Why it supports the lead; "" for none.
        next_move: The Move it means to make later in the Conversation, as
            the model wrote it; "" for none.
        next_move_why: Why, or when, that Move comes next, e.g. "once I know
            their requirements"; "" for none.
        memory_categories: The Memory Categories whose items matter, by name.
        threads_touched: The titles of the Life Threads the Message touches.
        bring_up: The Life Threads to bring up, and how.
        left_alone: The Life Threads to leave alone, and why.
        curiosities: The Curiosities to bring up, and how.
        knowledge: The Knowledge to search; None when no Knowledge fits.
        photo_fits: Whether the reply may send one of the User's Shared
            Photos.
        ask_why: Whether the reply should gently ask why they feel as they
            do; None when the model didn't say.
        where_we_are: One line on where the Conversation is now, e.g.
            "venting, nearly spent"; "" for none.
        read: Zeph's Read of what is really going on, as its view; "" for
            none.
        say_read: Whether the reply gives the Read now; never when there is
            no Read.
        check_in: The due Check-in to offer the reply; None for none.
        patterns_used: The Patterns in mind the Read is built on; an offered
            one is among them.
        pattern_offered: The Pattern the reply offers as Zeph's view, with
            the Read; None for none, and always None when the Read isn't
            said.
        pattern_to_share: The ready Pattern the reply shares with the User;
            None for none, and always None unless code offered it.
        pattern_raised: The Pattern the User disagreed with and has now
            raised themselves, which the reply may talk about; None for
            none.
        pattern_named: The Pattern the Companion told them before (being
            tested or confirmed) that the reply links today's story to;
            None for none.
        asked_for_patterns: Whether their latest message asks what
            patterns the Companion sees in them.
        curiosity_not_asked_why: Why no Curiosity is asked, when the Need
            asks them by default and one was offered; "" otherwise.
        curiosity_taken: How the User has taken the Curiosity Zeph is
            following up in this Conversation; None when there is none, or
            it can't be told.
        follow_up_curiosity: Whether the reply follows up the Curiosity
            Zeph asked earlier in this Conversation: after a vague or short
            answer, or circling back after a change of subject.
        learning_aim: What Zeph is trying to understand about them,
            carried across the Conversation's replies; None for none.
    """

    need: str
    guidance: str = ""
    lead_move: str = ""
    lead_move_why: str = ""
    support_move: str = ""
    support_move_why: str = ""
    next_move: str = ""
    next_move_why: str = ""
    memory_categories: tuple[str, ...] = ()
    threads_touched: tuple[str, ...] = ()
    bring_up: tuple[ThreadToBringUp, ...] = ()
    left_alone: tuple[ThreadLeftAlone, ...] = ()
    curiosities: tuple[CuriosityToRaise, ...] = ()
    knowledge: KnowledgeLookup | None = None
    photo_fits: bool = True
    ask_why: bool | None = None
    where_we_are: str = ""
    read: str = ""
    say_read: bool = False
    check_in: ChosenCheckIn | None = None
    patterns_used: tuple[PatternPicked, ...] = ()
    pattern_offered: PatternPicked | None = None
    pattern_to_share: PatternPicked | None = None
    pattern_raised: PatternPicked | None = None
    pattern_named: PatternPicked | None = None
    asked_for_patterns: bool = False
    curiosity_not_asked_why: str = ""
    curiosity_taken: ThreadReaction | None = None
    follow_up_curiosity: bool = False
    learning_aim: LearningAim | None = None


@dataclass(frozen=True)
class ReplyPlan:
    """What the Companion decided one reply does, made after the Understanding.

    Attributes:
        id: Our ID for the Reply Plan.
        user_id: The User who sent the Message.
        conversation_id: The Conversation the Message is in.
        message_id: The Message's newest text, which it is removed with.
        form: What the Reply Plan model decided.
        need: The Need the reply followed, by name.
        asked_why: Whether the reply was asked to gently ask why they feel
            the way they do.
        made_at: When it was made.
        lead_move: The Move the reply led with, by name; None for none.
        support_move: The Move that supported it, by name; None for none.
        next_move: The Move it means to make later in the Conversation, by
            name; None for none.
        next_move_why: Why, or when, that Move comes next; None when there
            is no next Move or no reason was given.
        is_fallback: Whether this is the fallback Reply Plan, made because
            the Reply Plan model failed or couldn't be read.
    """

    id: UUID
    user_id: UUID
    conversation_id: UUID
    message_id: UUID
    form: ReplyPlanForm
    need: str
    asked_why: bool
    made_at: datetime
    lead_move: str | None = None
    support_move: str | None = None
    next_move: str | None = None
    next_move_why: str | None = None
    is_fallback: bool = False


@dataclass(frozen=True)
class MemoryCategoryDetails:
    """A Memory Category's details, as an Admin enters them.

    Attributes:
        name: Its name, e.g. "Work".
        description: What belongs in it, as the chat model is told.
        always_include: Whether its Memory Items go into every reply.
    """

    name: str
    description: str
    always_include: bool


@dataclass(frozen=True)
class MemoryCategoryOverview:
    """A Memory Category and how many Memory Items, across all Users, it has.

    Attributes:
        category: The Memory Category.
        item_count: How many Memory Items are in it.
    """

    category: MemoryCategory
    item_count: int


class MemorySource(StrEnum):
    """Where a Memory Item came from."""

    CONVERSATION = "conversation"
    ONBOARDING = "onboarding"


@dataclass(frozen=True)
class MemoryItem:
    """A single fact about a User, in one Memory Category.

    Attributes:
        id: Our ID for the item.
        user_id: The User it is about.
        category_id: The Memory Category it belongs to.
        content: The fact, e.g. "Started a new role in September".
        source: Where it came from.
        source_conversation_id: The Conversation it was last learned in, if
            it came from one.
        created_at: When it was first saved.
        updated_at: When it was last changed.
    """

    id: UUID
    user_id: UUID
    category_id: UUID
    content: str
    source: MemorySource
    source_conversation_id: UUID | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class SharedPhoto:
    """A photo that matters to a User, kept in their User Memory.

    Attributes:
        id: Our ID for it.
        user_id: The User who sent it.
        file_id: The chat channel's ID used to download or send it.
        file_unique_id: The chat channel's ID that stays the same for it.
        description: What it shows, written when it arrived.
        note: Why it matters to the User.
        caption: The caption it came with; "" if none.
        sent_at: When the User sent it.
        conversation_id: The Conversation it came in; None once that is gone.
    """

    id: UUID
    user_id: UUID
    file_id: str
    file_unique_id: str
    description: str
    note: str
    caption: str
    sent_at: datetime
    conversation_id: UUID | None


@dataclass(frozen=True)
class MemoryChanges:
    """What post-conversation processing changes in a User's User Memory.

    Attributes:
        added: New Memory Items to save.
        updated: Existing Memory Items with their new content and category.
        removed_ids: IDs of Memory Items to delete.
        new_shared_photos: New Shared Photos to save.
    """

    added: list[MemoryItem]
    updated: list[MemoryItem]
    removed_ids: list[UUID]
    new_shared_photos: list[SharedPhoto] = field(default_factory=list)


@dataclass(frozen=True)
class MemoryGroup:
    """A User's Memory Items in one Memory Category.

    Attributes:
        category: The Memory Category.
        items: Its Memory Items, oldest first.
    """

    category: MemoryCategory
    items: list[MemoryItem]


@dataclass(frozen=True)
class DaySummary:
    """An account of one of a User's days: what they talked about and how it felt.

    There is one per User per day, in their time zone; it is rewritten from
    all of that day's messages each time one of its Conversations ends. A
    Conversation belongs to the day it started.

    Attributes:
        id: Our ID for the summary.
        user_id: The User whose day it was.
        day: The day, in the User's time zone.
        summary: What happened and how it felt.
        mood: How the User seemed, as an arc when it moved, e.g. "unsettled
            at first, then calmer".
        written_at: When it was last written.
        offered: What the Companion offered and how it landed, e.g.
            "Suggested a walk; they said it helped."; "" if nothing.
    """

    id: UUID
    user_id: UUID
    day: date
    summary: str
    mood: str
    written_at: datetime
    offered: str = ""


@dataclass(frozen=True)
class UserPortrait:
    """A short, living picture of a User, written from their User Memory.

    Attributes:
        user_id: The User it is about.
        text: The Portrait: who they are, what's going on now, recurring
            themes, what helps and what doesn't, where they stand on their
            Goals.
        written_at: When the User Memory it was written from was read.
    """

    user_id: UUID
    text: str
    written_at: datetime


class KnowledgeFileType(StrEnum):
    """The kinds of file a Knowledge document can be uploaded as."""

    TEXT = "text"
    MARKDOWN = "markdown"
    PDF = "pdf"


class KnowledgeStatus(StrEnum):
    """Where a Knowledge document is in being made ready for replies."""

    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


@dataclass(frozen=True)
class KnowledgeUpload:
    """A Knowledge document as an Admin uploads it.

    Attributes:
        title: Its title, e.g. "Dhammapada".
        source: Who wrote or translated it, e.g. "Seneca, trans. Gummere".
        tradition: The tradition it belongs to, e.g. "Buddhism".
        file_name: The uploaded file's name.
        file_type: What kind of file it is.
        content: The file's bytes.
    """

    title: str
    source: str
    tradition: str
    file_name: str
    file_type: KnowledgeFileType
    content: bytes


@dataclass(frozen=True)
class KnowledgeFile:
    """A file an Admin gives a Knowledge document in place of its old one.

    Attributes:
        file_name: The file's name.
        file_type: What kind of file it is.
        content: The file's bytes.
    """

    file_name: str
    file_type: KnowledgeFileType
    content: bytes


@dataclass(frozen=True)
class KnowledgeDetailsChange:
    """Details an Admin changes on a Knowledge document; None keeps one.

    Attributes:
        title: Its new title.
        source: Who wrote or translated it.
        tradition: The tradition it belongs to.
        when_it_helps: When the document fits what a User needs.
    """

    title: str | None = None
    source: str | None = None
    tradition: str | None = None
    when_it_helps: str | None = None


@dataclass(frozen=True)
class KnowledgeDocument:
    """A document in the Knowledge library, without its file.

    Attributes:
        id: Our ID for the document.
        title: Its title.
        source: Who wrote or translated it.
        tradition: The tradition it belongs to.
        file_name: The uploaded file's name.
        file_type: What kind of file it was.
        status: Whether it is pending, ready for replies, or failed.
        failure_reason: Why it failed, as Admins are told; None unless failed.
        text_edited: Whether an Admin edited its text since it was last read
            from its file.
        created_at: When it was uploaded.
        when_it_helps: When it fits what a User needs, as the Understanding
            reads it; "" until drafted or written by an Admin.
    """

    id: UUID
    title: str
    source: str
    tradition: str
    file_name: str
    file_type: KnowledgeFileType
    status: KnowledgeStatus
    failure_reason: str | None
    text_edited: bool
    created_at: datetime
    when_it_helps: str

    @property
    def title_with_source(self) -> str:
        """Write the document's title with who wrote it and its tradition.

        Returns:
            E.g. "“On the breath” (Owner's notes, Mindfulness)".
        """
        return f"“{self.title}” ({self.source}, {self.tradition})"


@dataclass(frozen=True)
class KnowledgeDocumentWithText:
    """A Knowledge document with the text replies draw on.

    Attributes:
        document: The document.
        text: The text read from its file or edited by an Admin; None until
            its file has been read.
    """

    document: KnowledgeDocument
    text: str | None


@dataclass(frozen=True)
class EmbeddedChunk:
    """One piece of a Knowledge document, with its embedding.

    Attributes:
        text: The piece's text.
        embedding: Its embedding, from the embedder.
    """

    text: str
    embedding: list[float]


@dataclass(frozen=True)
class KnowledgeChunkMatch:
    """A Knowledge chunk found by a search, best match first.

    Attributes:
        document_id: The document the chunk is from.
        text: The chunk's text.
    """

    document_id: UUID
    text: str


@dataclass(frozen=True)
class WebSearchResult:
    """One result from a web search.

    Attributes:
        title: The page's title.
        url: The page's address.
        content: A short piece of the page that matches the search.
    """

    title: str
    url: str
    content: str


@dataclass(frozen=True)
class LibrarySticker:
    """A sticker in the Sticker Library.

    Attributes:
        id: Our ID for the sticker.
        file_id: The ID used to send it on the chat channel.
        file_unique_id: The ID that stays the same for the same sticker.
        emoji: The emoji it stands for, if it has one.
        set_name: The sticker set it came from, if any.
        preview_file_id: The ID of an image of it for the Dashboard, if any.
        note: When to use it, written by an Admin; "" until one is written,
            and the Companion only sends stickers that have a note.
        added_at: When it was added.
    """

    id: UUID
    file_id: str
    file_unique_id: str
    emoji: str | None
    set_name: str | None
    preview_file_id: str | None
    note: str
    added_at: datetime


@dataclass(frozen=True)
class PersonalSticker:
    """A sticker the Companion kept from one User, to reply in their own stickers.

    Attributes:
        id: Our ID for the sticker.
        user_id: The User it was kept from.
        file_id: The ID used to send it on the chat channel.
        file_unique_id: The ID that stays the same for the same sticker.
        emoji: The emoji it stands for, if it has one.
        set_name: The sticker set it came from, if any.
        preview_file_id: The ID of an image of it for the Dashboard, if any.
        note: When to use it, about the moment and never about the User.
        kept_at: When it was first kept.
        last_used_at: When the User or the Companion last sent it.
    """

    id: UUID
    user_id: UUID
    file_id: str
    file_unique_id: str
    emoji: str | None
    set_name: str | None
    preview_file_id: str | None
    note: str
    kept_at: datetime
    last_used_at: datetime


@dataclass(frozen=True)
class StickerImage:
    """An image of a sticker, for the Dashboard to show.

    Attributes:
        content: The image's bytes.
        media_type: Its media type, e.g. "image/webp".
    """

    content: bytes
    media_type: str


@dataclass(frozen=True)
class CheckInKindDetails:
    """What an Admin sets on a Check-in Kind.

    Attributes:
        name: Its name, e.g. "A casual hello".
        description: What it is, as the Check-in model and Users are told.
    """

    name: str
    description: str


@dataclass(frozen=True)
class CheckInKind:
    """A style of Check-in the Companion can send, managed by Admins.

    Attributes:
        id: Our ID for the Check-in Kind.
        name: Its name, e.g. "A casual hello".
        description: What it is, as the Check-in model and Users are told.
        sort_order: Where it comes in the list.
        sends_shared_photo: Whether one of the User's Shared Photos is sent
            with its message. Fixed when the Kind is made; Admins can't
            change it.
        raises_curiosity: Whether its message asks one of the User's
            Curiosities. Fixed when the Kind is made; Admins can't change it.
        shares_pattern: Whether its message shares a ready Pattern that
            waited too long for a moment in chat. Fixed when the Kind is
            made; Admins can't change it.
    """

    id: UUID
    name: str
    description: str
    sort_order: int
    sends_shared_photo: bool = False
    raises_curiosity: bool = False
    shares_pattern: bool = False

    @property
    def has_fixed_behaviour(self) -> bool:
        """Say whether code decides when this Kind may be sent.

        Returns:
            True when it sends a Shared Photo, asks a Curiosity or shares a
            Pattern.
        """
        return self.sends_shared_photo or self.raises_curiosity or self.shares_pattern


@dataclass(frozen=True)
class CheckInKindOverview:
    """A Check-in Kind and how often it was sent lately, for Admins.

    Attributes:
        kind: The Check-in Kind.
        sent_count: How many Check-ins of this Kind were sent in the period
            asked for.
    """

    kind: CheckInKind
    sent_count: int


class CheckInOutcome(StrEnum):
    """What the Check-in service decided for a User who was due."""

    SENT = "sent"
    SKIPPED = "skipped"
    ASKED_ABOUT_FEWER = "asked_about_fewer"


DAILY_LIMIT_SKIP_REASON = "User had used up today's Daily Message Limit"


class CheckInStatus(StrEnum):
    """What happened after a Check-in decision."""

    SENT = "sent"
    REPLIED = "replied"
    NO_REPLY = "no_reply"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class CheckIn:
    """A Check-in decision for a User: sent, skipped, or asking about fewer.

    Attributes:
        id: Our ID for the Check-in.
        user_id: The User it was for.
        outcome: Whether it was sent, skipped, or was the one "would you like
            fewer?" message.
        decided_at: When it was sent or skipped.
        kind_id: Its Check-in Kind; None if skipped, asking about fewer, or
            the Kind was removed since.
        kind_name: The Check-in Kind's name; None when `kind_id` is.
        message: The text that was sent; None if skipped.
        skip_reason: Why the Check-in model skipped it; only Admins see it.
        replied_at: When the User replied, if they have.
        shared_photo_id: The Shared Photo sent after its message; None if
            none was sent or it was deleted since.
        curiosity_id: The Curiosity its message asks; None if it asks none
            or it was deleted since.
        requested_by: The Admin who asked for it with Check in Now; None
            for a scheduled one, or if they were deleted since.
        woven_in: Whether it was woven into a reply mid-Conversation rather
            than sent as a message of its own; its message is then None.
        learning_aim_reply_plan_id: The Reply Plan whose unfinished
            Learning Aim its message opened with; None if it carried none or
            that Reply Plan was deleted since.
    """

    id: UUID
    user_id: UUID
    outcome: CheckInOutcome
    decided_at: datetime
    kind_id: UUID | None = None
    kind_name: str | None = None
    message: str | None = None
    skip_reason: str | None = None
    replied_at: datetime | None = None
    shared_photo_id: UUID | None = None
    curiosity_id: UUID | None = None
    requested_by: UUID | None = None
    woven_in: bool = False
    learning_aim_reply_plan_id: UUID | None = None

    @property
    def was_sent(self) -> bool:
        """Tell whether a message went to the User.

        Returns:
            True unless the Check-in was skipped.
        """
        return self.outcome != CheckInOutcome.SKIPPED

    @property
    def skipped_for_daily_limit(self) -> bool:
        """Tell whether it was skipped because the User had used up the daily limit.

        Returns:
            True for a limit skip.
        """
        return (
            self.outcome == CheckInOutcome.SKIPPED
            and self.skip_reason == DAILY_LIMIT_SKIP_REASON
        )


@dataclass(frozen=True)
class CheckInLogEntry:
    """A Check-in decision and who it was for, for Admins. Never the message.

    Attributes:
        check_in: The Check-in decision.
        user_name: The User's name, if known.
        user_email: The User's email address, if known.
        requested_by_name: The name, or else the email, of the Admin who
            asked for it with Check in Now; None for a scheduled one.
    """

    check_in: CheckIn
    user_name: str | None
    user_email: str | None
    requested_by_name: str | None = None


class Feature(StrEnum):
    """An extra the Companion offers that Admins can switch off.

    Safety and a User's rights and privacy are never Features.
    """

    WEB_SEARCH = "web_search"
    STICKERS = "stickers"
    KNOWLEDGE = "knowledge"
    CHECK_INS = "check_ins"
    USER_MEMORY = "user_memory"
    SETTINGS_IN_CHAT = "settings_in_chat"
    PHOTO_VIEWING = "photo_viewing"
    PERSONAL_STICKERS = "personal_stickers"
    CURIOSITIES = "curiosities"
    PATTERN_NOTICING = "pattern_noticing"
    PATTERN_EXPLORING = "pattern_exploring"
    PATTERN_SHARING = "pattern_sharing"


@dataclass(frozen=True)
class FeatureSwitch:
    """A Feature's switch for everyone and its last change.

    Attributes:
        feature: The Feature.
        on: Whether the Feature is on for everyone.
        changed_by_email: The email of the Admin who last changed it; None if
            it still has its starting value.
        changed_at: When it was last changed; None if it never was.
    """

    feature: Feature
    on: bool
    changed_by_email: str | None
    changed_at: datetime | None


class UserFeatureSwitch(StrEnum):
    """An Admin's switch for one Feature for one User.

    "Default" follows the switch for everyone; "on" and "off" override it.
    """

    DEFAULT = "default"
    ON = "on"
    OFF = "off"


class FeatureReason(StrEnum):
    """Why a Feature works, or doesn't, for a User right now."""

    ON_FOR_EVERYONE = "on_for_everyone"
    ON_FOR_USER = "on_for_user"
    OFF_FOR_EVERYONE = "off_for_everyone"
    OFF_FOR_USER = "off_for_user"
    TURNED_OFF_BY_USER = "turned_off_by_user"
    STICKERS_OFF = "stickers_off"
    PATTERN_NOTICING_OFF = "pattern_noticing_off"
    PATTERN_EXPLORING_OFF = "pattern_exploring_off"


@dataclass(frozen=True)
class FeatureStatus:
    """Whether a Feature works for a User, why, and the Admin's switch for them.

    Attributes:
        feature: The Feature.
        available: Whether the Admin side allows it for the User.
        works: Whether it works for the User right now: it is available,
            where the User has their own switch they have it on, and the
            Feature it needs, if any, works too.
        reason: Why it works or doesn't.
        switch: The Admin's switch for this User.
        changed_by_email: The email of the Admin who last changed the switch
            for this User; None when it is "default".
        changed_at: When the switch for this User was last changed; None
            when it is "default".
    """

    feature: Feature
    available: bool
    works: bool
    reason: FeatureReason
    switch: UserFeatureSwitch
    changed_by_email: str | None
    changed_at: datetime | None


@dataclass(frozen=True)
class Setting[T]:
    """A platform setting's key and how to read its stored value.

    Attributes:
        key: The setting's key.
        read: Turns the stored value into the value callers use; raises if
            the stored value has the wrong shape.
    """

    key: str
    read: Callable[[Any], T]


@dataclass(frozen=True)
class PlatformSettings:
    """The platform settings as they were when read.

    Read once per reply, Check-in tick or Dashboard request, so a setting an
    Admin changes halfway through is seen from the next one on.

    Attributes:
        values: Every setting's stored value, by key.
    """

    values: Mapping[str, Any]

    def get[T](self, setting: Setting[T]) -> T:
        """Read one setting.

        Args:
            setting: The setting's typed key.

        Returns:
            Its value, read into the setting's type.

        Raises:
            KeyError: If the setting is not stored.
        """
        return setting.read(self.values[setting.key])


class TraceKind(StrEnum):
    """What a Model Call Log trace was for."""

    MESSAGE = "message"
    CHECK_IN = "check_in"
    CONVERSATION_END = "conversation_end"
    PORTRAIT_REWRITE = "portrait_rewrite"
    PATTERN_MATCHING = "pattern_matching"


class ModelStep(StrEnum):
    """Which step of the Companion's work a model call was for."""

    SAFEGUARD = "safeguard"
    UNDERSTANDING = "understanding"
    REPLY_PLAN = "reply_plan"
    REPLY = "reply"
    PHOTO = "photo"
    CHECK_IN = "check_in"
    CONVERSATION_END = "conversation_end"
    LIFE_THREADS = "life_threads"
    CURIOSITIES = "curiosities"
    MOVE_OUTCOMES = "move_outcomes"
    PATTERN_TAGGING = "pattern_tagging"
    PATTERN_MATCHING = "pattern_matching"
    PATTERN_OTHER_SIDE = "pattern_other_side"
    PATTERN_SHARED_CHECK = "pattern_shared_check"
    PREDICTION_GIVEN_CHECK = "prediction_given_check"
    CURIOSITY_ASKED_CHECK = "curiosity_asked_check"
    SETTINGS_CLAIM_CHECK = "settings_claim_check"
    PATTERNS = "patterns"
    PORTRAIT = "portrait"
    PERSONAL_STICKERS = "personal_stickers"


@dataclass(frozen=True)
class ModelCallTrace:
    """The Model Call Log trace that one Message's or Check-in's model calls share.

    Attributes:
        id: The trace's ID.
        kind: What it is for.
    """

    id: UUID
    kind: TraceKind


@dataclass(frozen=True)
class OfferedTool:
    """A tool the chat model was offered, as kept in the Model Call Log.

    Attributes:
        name: The tool's name.
        description: What the model was told about it.
        parameters: JSON Schema of the arguments it takes.
    """

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ModelCallContent:
    """What a model call was given and answered. Kept only at the full-content level.

    Attributes:
        instructions: What the model was told to be and do.
        history: The lines it was given, oldest first.
        tools_offered: The tools it could call.
        tool_calls: The tool calls it made, with their results.
        response: Its answer; "" if the call failed.
        reasoning: Its reasoning, when it gave one.
    """

    instructions: str
    history: tuple[ChatLine, ...]
    tools_offered: tuple[OfferedTool, ...]
    tool_calls: tuple[ToolCallRecord, ...]
    response: str
    reasoning: str | None


@dataclass(frozen=True)
class UnderstandingShape:
    """The shape of an Understanding, kept for every User. Never any words.

    When the Understanding call failed or couldn't be read, it is the
    fallback the reply followed: low, cause known, not struggling.

    Attributes:
        intensity: How strongly the User seemed to feel their mood.
        cause_known: Whether the Companion knew why they felt that way.
        struggling: Whether they seemed to be struggling.
        past_look_ups: How many phrases older Summaries were searched with.
    """

    intensity: MoodIntensity
    cause_known: bool
    struggling: bool
    past_look_ups: int


class AimKind(StrEnum):
    """The kind of aim of an Agenda entry, as Admins read it."""

    NOTICED = "noticed"
    SUSPECTED = "suspected"
    PART_OF_LIFE = "part_of_life"
    UNMATCHED = "unmatched"


@dataclass(frozen=True)
class LearningAimShape:
    """The shape of a Reply Plan's Learning Aim. Never any words.

    Attributes:
        source: Where the aim came from.
        status: How far it has got.
        changed: Whether it changed in this reply.
        brushed_off: Whether it changed because the User brushed it off.
        learned: How many things Zeph has learned toward it.
        missing: How many things Zeph still wants to learn.
    """

    source: LearningAimSource
    status: LearningAimStatus
    changed: bool
    brushed_off: bool
    learned: int
    missing: int


@dataclass(frozen=True)
class ReplyPlanShape:
    """The shape of a Reply Plan, kept for every User. Never any words.

    When the Reply Plan call failed or couldn't be read, it is the fallback
    the reply followed: the fallback Need, no Moves and no Read.

    Attributes:
        need: The Need the reply followed, by name.
        threads_reminded: How many Life Threads the Message reminded it of.
        threads_led_with: How many Threads the reply was to lead with.
        threads_woven_in: How many Threads the reply was to weave in.
        threads_left_alone: How many Threads the reply was told to leave
            alone; a held-back Thread counts here only when the model chose
            to bring it up or to leave it alone.
        threads_held_back: How many reminded Threads were held back, whatever
            the model chose.
        lead_move: The Move the reply led with, by name; None for none.
        support_move: The Move that supported it, by name; None for none.
        next_move: The Move it meant to make later in the Conversation, by
            name; None for none.
        read_formed: Whether it formed a Read.
        read_said: Whether the reply was to give the Read now.
        check_in_kinds_offered: How many Check-in Kinds it could weave in;
            0 when no Check-in was due.
        check_in_kind: The Check-in Kind it chose to weave in, by name;
            None for none.
        pattern_used: Whether its Read was built on a Pattern in mind.
        pattern_offered: Whether the reply was to offer a Pattern.
        curiosities_offered: How many Curiosities it could ask; 0 when the
            Need it picked never asks one. None on a shape saved before
            this was recorded.
        curiosity_asked: Whether the reply was to ask a Curiosity and, once
            it is sent, whether the asked check found it did; None on
            a shape saved before this was recorded.
        pattern_to_share_offered: Whether code offered it a ready Pattern
            to share; None on a shape saved before this was recorded.
        pattern_share_planned: Whether the reply was to share that Pattern;
            None on a shape saved before this was recorded.
        pattern_shared: Whether the check after the reply found the Pattern
            was shared; None when the reply wasn't to share one, or the
            check hasn't run.
        agenda_aims: The kind of aim of each Agenda entry it was given, in
            rank order; None on a shape saved before this was recorded.
        learning_aim: The shape of the Learning Aim it held; None when it
            held none, or on a shape saved before this was recorded.
    """

    need: str
    threads_reminded: int
    threads_led_with: int
    threads_woven_in: int
    threads_left_alone: int
    threads_held_back: int
    lead_move: str | None = None
    support_move: str | None = None
    next_move: str | None = None
    read_formed: bool = False
    read_said: bool = False
    check_in_kinds_offered: int = 0
    check_in_kind: str | None = None
    pattern_used: bool = False
    pattern_offered: bool = False
    curiosities_offered: int | None = None
    curiosity_asked: bool | None = None
    pattern_to_share_offered: bool | None = None
    pattern_share_planned: bool | None = None
    pattern_shared: bool | None = None
    agenda_aims: tuple[AimKind, ...] | None = None
    learning_aim: LearningAimShape | None = None


@dataclass(frozen=True)
class CheckInShape:
    """The shape of a brought-up check on a Woven-in Check-in. Never any words.

    Attributes:
        kind: The Check-in Kind the reply was offered, by name.
        brought_up: Whether the check found the reply brought it up.
    """

    kind: str
    brought_up: bool


@dataclass(frozen=True)
class TaggingShape:
    """The shape of a Pattern tagging call: counts only, never any words.

    Attributes:
        tagged: How many Observations the model wrote.
        dropped: How many of them code dropped.
    """

    tagged: int
    dropped: int


@dataclass(frozen=True)
class CuriosityKeepingShape:
    """The shape of a Conversation end's Curiosity keeping: counts, never words.

    Attributes:
        written_from_aims: How many Curiosities code wrote from Learning
            Aims that weren't learned.
        skipped_as_brushed_off: How many Learning Aims were left alone
            because the User brushed them off.
    """

    written_from_aims: int
    skipped_as_brushed_off: int


@dataclass(frozen=True)
class ModelCall:
    """One model call in the Model Call Log.

    Attributes:
        id: The entry's ID.
        trace: The trace it belongs to.
        user_id: The User it was for.
        step: Which step it was for.
        model: The model asked, e.g. "deepseek/deepseek-v4.1-flash-1017".
        thinking: Whether the model was asked to think before it answers.
        started_at: When the call started.
        duration_ms: How long it took, in milliseconds.
        tokens_in: Tokens the model read.
        tokens_out: Tokens the model wrote.
        error: The kind of error it failed with; None if it worked.
        tools_called: The names of the tools it called, in order; the shape
            of its decision, kept for every User.
        content: What it was given and answered; None unless the call was at
            the full-content level.
        understanding_shape: The shape of the Understanding it made, kept for
            every User; None for other steps.
        check_in_shape: The shape of the brought-up check it made on a
            Woven-in Check-in, kept for every User; None for other calls.
        reply_plan_shape: The shape of the Reply Plan it made, kept for
            every User; None for other steps.
        tagging_shape: How many Observations a Pattern tagging call wrote
            and how many were dropped, kept for every User; None for other
            steps.
        curiosity_keeping_shape: How many Curiosities a Curiosity keeping
            call's Conversation end wrote from Learning Aims and how many
            aims it skipped as brushed off, kept for every User; None for
            other steps.
    """

    id: UUID
    trace: ModelCallTrace
    user_id: UUID
    step: ModelStep
    model: str
    thinking: bool
    started_at: datetime
    duration_ms: int
    tokens_in: int
    tokens_out: int
    error: str | None
    tools_called: tuple[str, ...]
    content: ModelCallContent | None
    understanding_shape: UnderstandingShape | None
    check_in_shape: CheckInShape | None = None
    reply_plan_shape: ReplyPlanShape | None = None
    tagging_shape: TaggingShape | None = None
    curiosity_keeping_shape: CuriosityKeepingShape | None = None


@dataclass(frozen=True)
class ModelCallTraceOverview:
    """A Model Call Log trace in a list: who, when, and a total of its calls.

    Attributes:
        trace: The trace.
        user_id: The User it was for.
        user_name: The User's name, if known.
        user_email: The User's email address, if known.
        started_at: When its first call started.
        steps: The steps its calls were for, in order.
        tokens_in: Tokens read across its calls.
        tokens_out: Tokens written across its calls.
        duration_ms: Time taken across its calls, in milliseconds.
        error_count: How many of its calls failed.
        has_content: Whether its calls kept full content.
    """

    trace: ModelCallTrace
    user_id: UUID
    user_name: str | None
    user_email: str | None
    started_at: datetime
    steps: tuple[ModelStep, ...]
    tokens_in: int
    tokens_out: int
    duration_ms: int
    error_count: int
    has_content: bool


@dataclass(frozen=True)
class ModelCallTraceDetails:
    """One Model Call Log trace with every call in it.

    Attributes:
        overview: The trace and who it was for.
        calls: Its calls, in the order they started.
    """

    overview: ModelCallTraceOverview
    calls: tuple[ModelCall, ...]


@dataclass(frozen=True)
class UserSnapshot:
    """A User, and the platform settings, as they were when a reply or tick started.

    Read once and passed to every step, so no step reads the User, the
    Feature switches or the platform settings again, and a change made
    halfway through doesn't change what the rest of the reply or tick does.

    Attributes:
        user: The User.
        local_now: The time where they live when it was read.
        today: Their day when it was read.
        features: Each Feature's status for them, in the order of `FEATURES`.
        settings: The platform settings, read once for the reply or tick.
        trace: The Model Call Log trace this reply's or tick's model calls
            for the User are grouped under.
    """

    user: User
    local_now: datetime
    today: date
    features: tuple[FeatureStatus, ...]
    settings: PlatformSettings
    trace: ModelCallTrace

    def works(self, feature: Feature) -> bool:
        """Say whether a Feature works for the User.

        Args:
            feature: The Feature.

        Returns:
            True if it works for them.
        """
        return self._status(feature).works

    @property
    def unavailable_features(self) -> list[Feature]:
        """List the Features the Admin side has off for the User.

        Returns:
            The Features, in the order of `FEATURES`.
        """
        return [status.feature for status in self.features if not status.available]

    def _status(self, feature: Feature) -> FeatureStatus:
        """Find one Feature's status.

        Args:
            feature: The Feature.

        Returns:
            Its status.
        """
        return next(status for status in self.features if status.feature == feature)


@dataclass(frozen=True)
class CopySeedSlot:
    """A Copy slot as the seed file defines it (ADR-0019).

    Attributes:
        key: The slot's stable key, e.g. `landing.hero.eyebrow`.
        tab: The key of the Copy page tab it belongs to, e.g. `landing`.
        tab_name: The tab's name, e.g. "Landing".
        tab_order: Where the tab sits among the tabs, from 0.
        slot_order: Where the slot sits in its tab, in page order, from 0.
        name: The slot's short name, e.g. "Sign-up button".
        text: Its starting text.
        max_length: The most characters its text may have.
        placeholders: The `{name}` placeholders its text must keep, by name.
    """

    key: str
    tab: str
    tab_name: str
    tab_order: int
    slot_order: int
    name: str
    text: str
    max_length: int
    placeholders: tuple[str, ...]


@dataclass(frozen=True)
class CopySlot:
    """A Copy slot as stored, with its current text.

    Attributes:
        key: The slot's stable key.
        tab: The key of the tab it belongs to.
        tab_name: The tab's name.
        name: The slot's short name.
        text: Its current text.
        max_length: The most characters its text may have.
        placeholders: The `{name}` placeholders its text must keep.
        updated_at: When its text was last saved or seeded.
        updated_by_name: The name, or else email, of the Admin who last saved
            it; None while it has its seed text.
    """

    key: str
    tab: str
    tab_name: str
    name: str
    text: str
    max_length: int
    placeholders: tuple[str, ...]
    updated_at: datetime
    updated_by_name: str | None


@dataclass(frozen=True)
class CopyTab:
    """One tab of the Copy page: a website page and its slots.

    Attributes:
        tab: The tab's key.
        name: The tab's name.
        slots: Its slots, in page order.
    """

    tab: str
    name: str
    slots: list[CopySlot]


class PatternArea(StrEnum):
    """The part of life a Pattern Type is about."""

    CONFLICT = "conflict"
    APPROVAL = "approval"
    CONTROL = "control"
    ACHIEVEMENT = "achievement"
    RELATIONSHIPS = "relationships"


class SignStrength(StrEnum):
    """How much one sign of a Pattern Type counts."""

    WEAK = "weak"
    MODERATE = "moderate"
    STRONG = "strong"


class SignPart(StrEnum):
    """The part of a Pattern a sign shows.

    The situation that sets it off, what goes on inside the person (how they
    read it, what they believe and feel), or the behaviour that follows.
    """

    SITUATION = "situation"
    INSIDE = "inside"
    BEHAVIOUR = "behaviour"


class ExcludedEvidence(StrEnum):
    """What happens to evidence gathered while an exclusion applies."""

    IGNORED = "ignored"
    COUNTED_NOT_SHARED = "counted_not_shared"


class PatternTypeStatus(StrEnum):
    """Where a Pattern Type stands in review; only approved ones are shared."""

    DRAFT = "draft"
    APPROVED = "approved"
    ARCHIVED = "archived"


@dataclass(frozen=True)
class PatternSign:
    """One sign for or against a Pattern Type.

    Attributes:
        id: Its key within the Pattern Type, e.g. `I1`.
        text: What the User says or does.
        strength: How much it counts.
        part: The part of the Pattern it shows.
    """

    id: str
    text: str
    strength: SignStrength
    part: SignPart


@dataclass(frozen=True)
class LookAlike:
    """Something a Pattern Type can be mistaken for.

    Attributes:
        pattern_type_id: The other Pattern Type's ID; None when the look-alike
            is not a Pattern Type.
        name: What it is called. A Pattern Type's file gives it only when the
            look-alike is not a Pattern Type; the catalog Admins read fills in
            the other Pattern Type's name.
        tells_apart: What tells the two apart.
    """

    pattern_type_id: str | None
    name: str | None
    tells_apart: str


@dataclass(frozen=True)
class PatternExclusion:
    """A time in a User's life when a Pattern Type must not be shared.

    Attributes:
        text: What is going on, e.g. "Grief".
        evidence: Whether evidence from then is ignored, or counted but not
            shared.
    """

    text: str
    evidence: ExcludedEvidence


@dataclass(frozen=True)
class PatternTypeNumbers:
    """A Pattern Type's own numbers.

    Attributes:
        situations_needed: How many situations it must be seen in.
        base_rate: The share of adults thought to show it clearly, from 0 to 1.
    """

    situations_needed: int
    base_rate: float


class Relationship(StrEnum):
    """Who the other person in an Observation is to the User."""

    PARTNER = "partner"
    FAMILY = "family"
    FRIEND = "friend"
    ACQUAINTANCE = "acquaintance"
    COLLEAGUE = "colleague"
    STRANGER = "stranger"


class Power(StrEnum):
    """Where the other person in an Observation stands next to the User."""

    ABOVE = "above"
    EQUAL = "equal"
    BELOW = "below"


class SituationSetting(StrEnum):
    """Where what an Observation is about happened."""

    HOME = "home"
    WORK = "work"
    SOCIAL = "social"
    ONLINE = "online"


class Stance(StrEnum):
    """How the other person in an Observation was towards the User."""

    SUPPORTIVE = "supportive"
    NEUTRAL = "neutral"
    HOSTILE = "hostile"


class Audience(StrEnum):
    """Who else was there in what an Observation is about."""

    ONE_TO_ONE = "one-to-one"
    GROUP = "group"
    IN_FRONT_OF_OTHERS = "in front of others"


class Stakes(StrEnum):
    """Whether something that matters to the User could be lost."""

    LOW = "low"
    HIGH = "high"


class StateGoingIn(StrEnum):
    """How the User was before what an Observation is about happened."""

    WORN_OUT = "worn out"
    UNDER_PRESSURE = "under pressure"
    LOW = "low"
    STEADY = "steady"


class Condition(StrEnum):
    """The Conditions an Observation can hold, named as on `SituationTags`."""

    RELATIONSHIP = "relationship"
    POWER = "power"
    STANCE = "stance"
    SETTING = "setting"
    AUDIENCE = "audience"
    STAKES = "stakes"
    STATE_GOING_IN = "state_going_in"


@dataclass(frozen=True)
class SituationTags:
    """The Conditions an Observation happened under, as tags from the fixed lists.

    Attributes:
        relationship: Who the other person is to the User; None if there is
            no one else or it isn't clear.
        power: Where they stand next to the User; None if it isn't clear.
        setting: Where it happened; None if it isn't clear.
        stance: How they were towards the User; None if it isn't clear.
        audience: Who else was there; None if the User's story doesn't say.
        stakes: Whether something that matters to the User could be lost;
            None if their story doesn't say.
        state_going_in: How the User was before it happened, in their own
            words; None if their story doesn't say, and always None from a
            Conversation with a Safeguard Event.
    """

    relationship: Relationship | None
    power: Power | None
    setting: SituationSetting | None
    stance: Stance | None
    audience: Audience | None = None
    stakes: Stakes | None = None
    state_going_in: StateGoingIn | None = None


@dataclass(frozen=True)
class SituationMatch:
    """One situation where anyone would act the same, as tags.

    A tag left empty matches any value. An Observation fits when, for every
    tag given, its own value is one of those listed; an Observation without
    a value for a tag given never fits.

    Attributes:
        relationships: The relationships it covers.
        powers: The power positions it covers.
        settings: The settings it covers.
        stances: The stances it covers.
        audiences: The audiences it covers.
        stakes: The stakes it covers.
        states: The states going in it covers.
    """

    relationships: tuple[Relationship, ...] = ()
    powers: tuple[Power, ...] = ()
    settings: tuple[SituationSetting, ...] = ()
    stances: tuple[Stance, ...] = ()
    audiences: tuple[Audience, ...] = ()
    stakes: tuple[Stakes, ...] = ()
    states: tuple[StateGoingIn, ...] = ()


@dataclass(frozen=True)
class PatternType:
    """One entry of the Pattern Catalog, at one version (ADR-0025).

    Attributes:
        id: Its stable ID, e.g. `CONF.AVOID.BELONG`. Never reused.
        version: Its version, e.g. `1.0.0`; any change gives it a new one.
        area: The part of life it is about.
        name: Its internal name.
        definition: What it is, in a few sentences.
        if_situation: The situation that sets it off.
        then_behaviour: What the person does then.
        function: What that protects or gets them.
        frameworks: The published ideas it draws on.
        signs: What counts for it.
        signs_against: What counts against it.
        look_alikes: What it can be mistaken for.
        anyone_would: What anyone would do in the situation, which is no
            evidence of it.
        anyone_would_when: The same as situation tags, so code can tell
            when an Observation is situational.
        exclusions: When it must not be shared.
        approved_wording: How Zeph may word it to a User.
        prediction_wordings: How Zeph words its Predictions, each testing
            a different side of the Pattern, with `{name}` placeholders;
            at least one.
        numbers: Its own numbers.
        status: Where it stands in review.
        approved_by: Who approved it; None unless approved.
        approved_on: The day it was approved; None unless approved.
    """

    id: str
    version: str
    area: PatternArea
    name: str
    definition: str
    if_situation: str
    then_behaviour: str
    function: str
    frameworks: tuple[str, ...]
    signs: tuple[PatternSign, ...]
    signs_against: tuple[PatternSign, ...]
    look_alikes: tuple[LookAlike, ...]
    anyone_would: str
    exclusions: tuple[PatternExclusion, ...]
    approved_wording: str
    prediction_wordings: tuple[str, ...]
    numbers: PatternTypeNumbers
    status: PatternTypeStatus
    approved_by: str | None
    approved_on: date | None
    anyone_would_when: tuple[SituationMatch, ...] = ()


@dataclass(frozen=True)
class PatternTypeFile:
    """One Pattern Type as its YAML file holds it, before it is checked.

    Attributes:
        name: The file's name, used to say where a problem is.
        content: What the file holds, as plain JSON values.
    """

    name: str
    content: Any


@dataclass(frozen=True)
class PatternTypeVersion:
    """One stored version of a Pattern Type. It never changes once stored.

    Attributes:
        pattern_type_id: The Pattern Type's ID.
        version: The version.
        content: The Pattern Type as its file held it at this version.
        is_current: Whether this is the version in the catalog now.
        loaded_at: When this version was first loaded.
    """

    pattern_type_id: str
    version: str
    content: Any
    is_current: bool
    loaded_at: datetime


@dataclass(frozen=True)
class CatalogPatternType:
    """A Pattern Type in the catalog now, with its history.

    Attributes:
        pattern_type: The Pattern Type at its current version.
        loaded_at: When that version was first loaded.
        other_versions: Its other stored versions, newest first.
    """

    pattern_type: PatternType
    loaded_at: datetime
    other_versions: tuple[str, ...]


class ObservationDirection(StrEnum):
    """Whether an Observation counts for its Pattern Type or against it."""

    FOR = "for"
    AGAINST = "against"


class EvidenceKind(StrEnum):
    """What kind of evidence an Observation is, strongest first."""

    REAL_STORY = "real_story"
    REPORTED_HABIT = "reported_habit"
    WHAT_IF_ANSWER = "what_if_answer"
    OWN_OPINION = "own_opinion"


@dataclass(frozen=True)
class Observation:
    """One quoted piece of evidence for or against a Pattern Type.

    It is User Memory, and it outlives Message Retention (ADR-0027): it
    keeps the quote itself, not a link to the message.

    Attributes:
        id: The Observation's ID.
        user_id: The User it is about.
        conversation_id: The Conversation it was tagged from.
        pattern_type_id: The Pattern Type it matched.
        pattern_type_version: That Pattern Type's version when it was tagged.
        sign_id: The sign it matched, e.g. `I2`.
        direction: Whether it counts for the Pattern Type or against it.
        quote: The User's own words, word for word.
        context: What was going on, in the Companion's words.
        day: The day the User said it, in their time zone.
        thread_id: The Life Thread it belongs to; None if none.
        about: Who it is about, e.g. "their mum".
        tags: The situation, as tags.
        evidence_kind: What kind of evidence it is.
        second_pattern_type_id: The look-alike it couldn't be told apart
            from, which makes it unclear; None when it is clear.
        second_pattern_type_version: That Pattern Type's version; None when
            it is clear.
        situational: Whether anyone would act the same in its situation.
        tagged_at: When it was tagged.
        excluded: Whether it was said while an exclusion of one of its
            Pattern Types applied whose evidence is ignored; it then
            carries no weight.
        ruled_out_topic: The ruled-out topic it touches, as the Admin-set
            list named it then; None if none.
        raised_by_user: Whether the User brought that topic up themselves.
    """

    id: UUID
    user_id: UUID
    conversation_id: UUID
    pattern_type_id: str
    pattern_type_version: str
    sign_id: str
    direction: ObservationDirection
    quote: str
    context: str
    day: date
    thread_id: UUID | None
    about: str
    tags: SituationTags
    evidence_kind: EvidenceKind
    second_pattern_type_id: str | None
    second_pattern_type_version: str | None
    situational: bool
    tagged_at: datetime
    excluded: bool = False
    ruled_out_topic: str | None = None
    raised_by_user: bool = False

    @property
    def unclear(self) -> bool:
        """Say whether it names two Pattern Types it couldn't tell apart.

        Returns:
            True when it has a second Pattern Type.
        """
        return self.second_pattern_type_id is not None


class ReadyCheck(StrEnum):
    """One of the ten checks a Pattern must pass to be ready, in order."""

    SITUATIONS = "situations"
    CONVERSATIONS = "conversations"
    CLEAR = "clear"
    SCORE = "score"
    COUNTER_TEST = "counter_test"
    SITUATIONAL = "situational"
    QUOTES = "quotes"
    OTHER_SIDE = "other_side"
    SAFE = "safe"
    ALLOWED = "allowed"


@dataclass(frozen=True)
class PatternNarrowing:
    """Where a Pattern holds and where a counter-test showed it doesn't.

    E.g. "in a group, not one-to-one". It holds no words of the User's.

    Attributes:
        tag: The Condition that tells the two apart.
        holds_with: That Condition's values where the Pattern showed.
        not_with: That Condition's values where it was shown not to happen.
    """

    tag: Condition
    holds_with: tuple[str, ...]
    not_with: tuple[str, ...]


@dataclass(frozen=True)
class CatalogPattern:
    """A User's Pattern of one Pattern Type, fed by their Observations.

    Its Observations are the User's Observations naming its Pattern Type,
    first or second. Its score is worked out from them when it is read and
    never stored; only its state is.

    Attributes:
        id: Our ID for the Pattern.
        user_id: The User it is about.
        pattern_type_id: Its Pattern Type's ID.
        state: Where it stands.
        started_at: When it was first noticed.
        updated_at: When it last moved.
        blocked_by: The ready check that last stopped it being ready; None
            if the ready gate never looked at it or nothing stops it.
        narrowings: Where counter-tests showed it doesn't happen.
        other_side_asked_at: When a model last argued the other side and
            gave a readable answer; None if never.
        other_side_found_better: Whether it then found a better
            explanation; None if never asked.
        shared_at: When the Companion first told the User about it; None
            if it never did.
        shared_wording: The approved wording it was told in; None if it
            was never told, or was told before the wording was kept.
    """

    id: UUID
    user_id: UUID
    pattern_type_id: str
    state: PatternState
    started_at: datetime
    updated_at: datetime
    blocked_by: ReadyCheck | None = None
    narrowings: tuple[PatternNarrowing, ...] = ()
    other_side_asked_at: datetime | None = None
    other_side_found_better: bool | None = None
    shared_at: datetime | None = None
    shared_wording: str | None = None


class ShareVia(StrEnum):
    """How a Pattern was shared with a User."""

    CHAT = "chat"
    CHECK_IN = "check_in"


class PredictionOutcome(StrEnum):
    """How a Prediction went, as the User reported it or code closed it.

    Came true counts as a strong sign for its Pattern and didn't as a
    strong sign against it. Hasn't come up counts nothing and leaves the
    Prediction open. Not followed up is set by code when no answer came in
    time, and counts nothing.
    """

    CAME_TRUE = "came_true"
    DID_NOT = "did_not"
    NOT_COME_UP = "not_come_up"
    NOT_FOLLOWED_UP = "not_followed_up"


OUTCOMES_READ_BY_THE_MODEL = frozenset(
    {
        PredictionOutcome.CAME_TRUE,
        PredictionOutcome.DID_NOT,
        PredictionOutcome.NOT_COME_UP,
    }
)


@dataclass(frozen=True)
class Prediction:
    """The one thing a User is asked to watch for in a Pattern they were told.

    Attributes:
        id: Our ID for the Prediction.
        user_id: The User it was given to.
        pattern_id: The Pattern it tests.
        wording: The Prediction, as the Companion put it to them.
        made_at: When it was given.
        outcome: How it went; None until the User says or code closes it.
        outcome_at: When the outcome was read or set; None without one.
        outcome_conversation_id: The Conversation the User said how it
            went in; None when code set the outcome or there is none.
        wording_number: Which of its Pattern Type's Prediction wordings it
            was given from, counted from 1; None for one given before
            they were numbered.
    """

    id: UUID
    user_id: UUID
    pattern_id: UUID
    wording: str
    made_at: datetime
    outcome: PredictionOutcome | None = None
    outcome_at: datetime | None = None
    outcome_conversation_id: UUID | None = None
    wording_number: int | None = None

    @property
    def is_open(self) -> bool:
        """Whether it still waits for how it went.

        Returns:
            True with no outcome, or when it hasn't come up yet.
        """
        return self.outcome in {None, PredictionOutcome.NOT_COME_UP}


class PatternReaction(StrEnum):
    """How a User took a Pattern the Companion told them."""

    AGREED = "agreed"
    PUSHED_BACK = "pushed_back"
    BRUSHED_OFF = "brushed_off"


@dataclass(frozen=True)
class ReactionToPattern:
    """How a User took a Pattern in one Conversation, as the model read it.

    It holds no words of the User's. Agreeing counts as a weak sign for the
    Pattern and pushing back as a weak sign against it.

    Attributes:
        id: Our ID for the reaction.
        user_id: The User who reacted.
        pattern_id: The Pattern they reacted to.
        reaction: How they took it.
        conversation_id: The Conversation it was read from; None once that
            Conversation is gone.
        reacted_at: When it was read.
    """

    id: UUID
    user_id: UUID
    pattern_id: UUID
    reaction: PatternReaction
    conversation_id: UUID | None
    reacted_at: datetime


@dataclass(frozen=True)
class ExclusionFlag:
    """An exclusion of a Pattern Type that applies to a User now.

    The tagging step flags it from their open Life Threads and recent Day
    Summaries; each tagging replaces the User's flags.

    Attributes:
        user_id: The User.
        pattern_type_id: The Pattern Type.
        exclusion: The exclusion, as the Pattern Catalog words it.
        evidence: Whether evidence from now is ignored, or counted but not
            shared.
        flagged_at: When it was flagged.
    """

    user_id: UUID
    pattern_type_id: str
    exclusion: str
    evidence: ExcludedEvidence
    flagged_at: datetime


@dataclass(frozen=True)
class DeletedQuote:
    """A record that a User deleted a quote kept as evidence, so it is never kept again.

    It holds none of their words: only which Conversation the quote was
    from, a hash of the text it was in and where in that text it sat, so
    a longer or shorter quote of the same words is known too.

    Attributes:
        user_id: The User.
        conversation_id: The Conversation the quote was said in.
        text_hash: A hash of the User's text the quote was in, evened out.
        span_start: Where the quote starts in that text, evened out.
        span_end: Where it ends.
        deleted_at: When they deleted it.
    """

    user_id: UUID
    conversation_id: UUID
    text_hash: str
    span_start: int
    span_end: int
    deleted_at: datetime


class PatternMoveCause(StrEnum):
    """What made code look at a User's Patterns again, so one moved."""

    CONVERSATION_TAGGED = "conversation_tagged"
    OBSERVATIONS_DELETED = "observations_deleted"
    EVIDENCE_TAGGED_AGAIN = "evidence_tagged_again"
    LOOKED_BEFORE_SHARING = "looked_before_sharing"
    SHARED_IN_CHAT = "shared_in_chat"
    SHARED_IN_CHECK_IN = "shared_in_check_in"
    USER_REACTED = "user_reacted"


class PatternMoveReason(StrEnum):
    """Why a Pattern the User was told was confirmed or closed."""

    PREDICTIONS_CAME_TRUE = "predictions_came_true"
    STRONG_EVIDENCE_AFTER_SHARING = "strong_evidence_after_sharing"
    SCORE_UNDER_FLOOR = "score_under_floor"
    PREDICTIONS_DID_NOT = "predictions_did_not"


@dataclass(frozen=True)
class PatternMove:
    """One move of a Pattern between states, as its append-only log keeps it.

    It holds no words of the User's, and stays when its Pattern is deleted.

    Attributes:
        id: The move's ID.
        user_id: The User whose Pattern moved.
        pattern_id: The Pattern that moved.
        pattern_type_id: Its Pattern Type's ID.
        from_state: The state it left; None when it was first noticed.
        to_state: The state it moved to.
        cause: What made code score it again.
        conversation_id: The Conversation tagged, when that was the cause.
        points: Its score at the move.
        situations: The situations it was seen in at the move.
        moved_at: When it moved.
        blocked_by: For a move to ready, the ready check that last stopped
            it before; for a move back from ready, the check it now fails;
            None for any other move.
        reason: Why a shared Pattern was confirmed or closed; None for any
            other move.
    """

    id: UUID
    user_id: UUID
    pattern_id: UUID
    pattern_type_id: str
    from_state: PatternState | None
    to_state: PatternState
    cause: PatternMoveCause
    conversation_id: UUID | None
    points: float
    situations: int
    moved_at: datetime
    blocked_by: ReadyCheck | None = None
    reason: PatternMoveReason | None = None


class ExplorationState(StrEnum):
    """Where an Exploration stands on its User's Agenda.

    Stopped is only for a part-of-life or unmatched aim the User asked Zeph
    to drop: it never wakes and never takes a place again.
    """

    ACTIVE = "active"
    WAITING = "waiting"
    RESTING = "resting"
    STOPPED = "stopped"


class ExplorationKind(StrEnum):
    """What an Exploration aims at (ADR-0035).

    A Pattern of a Pattern Type; a part of life (a Pattern Area) Zeph has
    few stories from; or an unmatched Pattern, asked about only as a kind
    of situation. The last two take only places Patterns leave free.
    """

    PATTERN = "pattern"
    PART_OF_LIFE = "part_of_life"
    UNMATCHED = "unmatched"


@dataclass(frozen=True)
class Exploration:
    """Zeph's ongoing effort on one aim of the Agenda. Internal: never shown.

    Attributes:
        id: Our ID for it.
        user_id: The User it is about.
        pattern_id: The Pattern it explores, of a Pattern Type or unmatched;
            deleting that Pattern deletes it. None for a part of life.
        pattern_type_id: That Pattern's Pattern Type's ID; None unless it
            explores a Pattern of a Pattern Type.
        state: Active (on the Agenda), waiting for a place, resting or
            stopped.
        created_at: When it was made.
        updated_at: When its state last changed.
        rested_at: When it last started resting; None if it never did.
        woke_at: When it last woke from resting; None if it never did.
        kind: What it aims at.
        pattern_area: The part of life it aims at; None unless its kind is
            part of life.
    """

    id: UUID
    user_id: UUID
    pattern_id: UUID | None
    pattern_type_id: str | None
    state: ExplorationState
    created_at: datetime
    updated_at: datetime
    rested_at: datetime | None = None
    woke_at: datetime | None = None
    kind: ExplorationKind = ExplorationKind.PATTERN
    pattern_area: PatternArea | None = None


class ExplorationNeed(StrEnum):
    """What an Exploration still needs to learn, in the order it is worked on.

    A noticed Pattern needs a second situation, then a missing Condition. A
    suspected Pattern needs unclear stories settled, a counter-test, then a
    missing Condition. A part-of-life aim needs a story about the User's own
    part in something real in that part of life, and an unmatched aim a
    story of its kind of situation.
    """

    UNCLEAR = "unclear"
    COUNTER_TEST = "counter_test"
    MISSING_CONDITION = "missing_condition"
    SECOND_SITUATION = "second_situation"
    PART_OF_LIFE = "part_of_life"
    UNMATCHED_SITUATION = "unmatched_situation"


class ExplorationApproach(StrEnum):
    """An Approach: how an aimed Curiosity asks.

    Listed least pushy first; the order they are tried in follows the
    User's directness.
    """

    STORY_FOLLOW_UP = "story_follow_up"
    WOULD_IT_DIFFER = "would_it_differ"
    THOUGHT_EXPERIMENT = "thought_experiment"
    NOTICE_THIS_WEEK = "notice_this_week"


class TryOutcome(StrEnum):
    """How a try came back, as code judges it from the User's reaction."""

    USEFUL = "useful"
    VAGUE = "vague"
    BRUSHED_OFF = "brushed_off"


@dataclass(frozen=True)
class ExplorationTry:
    """One try at an Exploration's need: an aimed Curiosity and how it went.

    Attributes:
        curiosity_id: The aimed Curiosity; deleting it deletes the try.
        exploration_id: The Exploration it is for.
        user_id: The User it is about.
        need: The need it aims at.
        approach: Its Approach: how it asks.
        created_at: When code wrote it.
        observation_id: The Observation it aims at, for an unclear story, or
            the story a counter-test or a missing Condition starts from;
            None otherwise.
        condition: The Condition it aims at, for a missing one; None
            otherwise.
        condition_value: The value of that Condition it is to learn about,
            from the Condition's list; None otherwise.
        outcome: How it came back; None until the Conversation it was asked
            in ends. When and where it was asked are its Curiosity's.
        thought_experiment_id: The Thought Experiment it puts to the User,
            for that Approach; None otherwise.
    """

    curiosity_id: UUID
    exploration_id: UUID
    user_id: UUID
    need: ExplorationNeed
    approach: ExplorationApproach
    created_at: datetime
    observation_id: UUID | None = None
    condition: Condition | None = None
    condition_value: str | None = None
    outcome: TryOutcome | None = None
    thought_experiment_id: UUID | None = None


@dataclass(frozen=True)
class ThoughtExperimentDetails:
    """What an Admin sets on a Thought Experiment.

    Attributes:
        wording: The made-up situation and its question, as the User hears it.
        pattern_type_id: One of the two look-alike Pattern Types it tells
            apart.
        other_pattern_type_id: The other one.
        sensitivity: How sensitive it is, as its Curiosity's.
        starter: Whether it may be offered to a new User.
        on: Whether Zeph may ask it.
    """

    wording: str
    pattern_type_id: str
    other_pattern_type_id: str
    sensitivity: CuriositySensitivity
    starter: bool
    on: bool


@dataclass(frozen=True)
class ThoughtExperiment:
    """A made-up situation written to tell two look-alike Pattern Types apart.

    Managed by Admins and never deleted: an archived one is never asked
    again, and the tries that asked it still name it.

    Attributes:
        id: Our ID for it.
        details: What an Admin set.
        created_at: When it was added.
        updated_at: When it was last changed.
        archived_at: When it was archived; None while it isn't.
        seed_key: The key of the seed entry it came from; None for one an
            Admin added.
    """

    id: UUID
    details: ThoughtExperimentDetails
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None = None
    seed_key: str | None = None

    @property
    def askable(self) -> bool:
        """Say whether Zeph may ask it now.

        Returns:
            True when it is on and not archived.
        """
        return self.details.on and self.archived_at is None

    @property
    def pair(self) -> frozenset[str]:
        """Name the two Pattern Types it tells apart, in no order.

        Returns:
            Their IDs.
        """
        return frozenset(
            (self.details.pattern_type_id, self.details.other_pattern_type_id)
        )


@dataclass(frozen=True)
class AgendaChanges:
    """What keeping a User's Agenda at a Conversation's end changes.

    Attributes:
        added: New Explorations, in their state.
        changed: Explorations whose state changed.
        judged: Tries with the outcome just worked out.
        closed_curiosity_ids: Waiting aimed Curiosities no longer wanted.
        new_curiosities: The aimed Curiosities code wrote.
        new_tries: Their tries.
    """

    added: list[Exploration]
    changed: list[Exploration]
    judged: list[ExplorationTry]
    closed_curiosity_ids: list[UUID]
    new_curiosities: list[Curiosity]
    new_tries: list[ExplorationTry]


INSTRUCTIONS_SEPARATOR = "\n\n"


def join_instructions(instructions: str, message_instructions: str) -> str:
    """Join a model call's fixed instructions and the ones for this one call.

    Args:
        instructions: The instructions that stay the same from call to call.
        message_instructions: The instructions made for this one call; "" if none.

    Returns:
        One text, the fixed instructions first, with a blank line between
        them. An empty one is left out.
    """
    return INSTRUCTIONS_SEPARATOR.join(
        part for part in (instructions, message_instructions) if part
    )
