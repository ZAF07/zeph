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
    PHOTO_VIEWING = "photo_viewing"
    TIME_ZONE = "time_zone"
    DIRECTNESS = "directness"


class Directness(StrEnum):
    """How direct a User wants the Companion to be with its Read.

    It changes how soon and how plainly the Read is said, never whether the
    Companion forms one.
    """

    GENTLE = "gentle"
    BALANCED = "balanced"
    DIRECT = "direct"


class ChangedBy(StrEnum):
    """Who changed a User's setting, and where."""

    DASHBOARD = "dashboard"
    CHAT = "chat"
    ADMIN = "admin"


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
    photo_viewing_enabled: bool = True
    directness: Directness = Directness.BALANCED
    onboarding_completed_at: datetime | None = None
    role: UserRole = UserRole.USER
    check_ins: CheckInSettings = field(default_factory=CheckInSettings)
    settings_changed_in_chat: dict[ChatSetting, datetime] = field(default_factory=dict)
    settings_changed_by_admin: dict[ChatSetting, datetime] = field(default_factory=dict)
    data_deletion_requested_at: datetime | None = None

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
        observation_count: How many Observations the Companion keeps for
            them.
        pattern_count: How many Patterns the Companion keeps for them.
        formulation_counts: How many Formulations they have in each status;
            a status with none is left out.
        journey_counts: How many Journeys they have in each status; a
            status with none is left out.
        journey_steps_reached: How many Journey Steps they have reached.
        reflection_count: How many Reflections they have; never their words.
        change_plan_count: How many Change Plans they have; never their words.
    """

    user: User
    telegram_connected: bool
    conversation_count: int
    messages_sent: int
    life_thread_count: int
    has_portrait: bool
    move_outcome_count: int
    observation_count: int = 0
    pattern_count: int = 0
    formulation_counts: Mapping["FormulationStatus", int] = field(default_factory=dict)
    journey_counts: Mapping["JourneyStatus", int] = field(default_factory=dict)
    journey_steps_reached: int = 0
    reflection_count: int = 0
    change_plan_count: int = 0


@dataclass(frozen=True)
class OnboardingAnswers:
    """What a new User told the Dashboard during onboarding.

    Attributes:
        name: What the Companion should call them.
        ai_notice_acknowledged: Whether they ticked "I understand".
        onboarding_reasons: The "What brings you here?" choices they picked.
        onboarding_note: What brings them here, in their own words.
        country: Two-letter country code.
        time_zone: IANA time zone name.
        check_ins: Their Check-in choices; left as they are by default.
    """

    name: str
    ai_notice_acknowledged: bool
    onboarding_reasons: tuple[str, ...]
    onboarding_note: str | None
    country: str
    time_zone: str
    check_ins: CheckInChanges = field(default_factory=CheckInChanges)


@dataclass(frozen=True)
class PreferenceChanges:
    """Preferences a User wants to change; None means leave it as it is.

    Attributes:
        name: What the Companion should call them.
        photo_viewing_enabled: Whether the Companion may look at their photos.
        directness: How direct they want the Companion to be, with its Read
            and with how it asks.
        country: Two-letter country code.
        time_zone: IANA time zone name.
    """

    name: str | None = None
    photo_viewing_enabled: bool | None = None
    directness: Directness | None = None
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
class SavedText:
    """One saved text of a Message, as the Safeguard reads it.

    Attributes:
        message_id: The saved message's ID.
        safeguard_text: The text as the Safeguard reads it when that differs
            from the saved one; None when it is the same.
        safeguard_replied_to: What it replies to as the Safeguard reads it
            when that differs from the saved one; None when it is the same.
    """

    message_id: UUID
    safeguard_text: str | None = None
    safeguard_replied_to: RepliedToText | None = None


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
        explains: Whether making it explains something to the User, so an
            Understand Stage Plan making it must be built on a knowledge
            item.
        journeys_only: Whether it is made only on Journeys, so the Casual
            Planner never offers it.
    """

    name: str
    when_it_fits: str
    how_to_do_it: str
    needed_feature: "Feature | None"
    asks_a_question: bool = False
    explains: bool = False
    journeys_only: bool = False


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
        explains: Whether making it explains something to the User, so an
            Understand Stage Plan making it must be built on a knowledge
            item.
        journeys_only: Whether it is made only on Journeys, so the Casual
            Planner never offers it.
    """

    id: UUID
    name: str
    when_it_fits: str
    how_to_do_it: str
    sort_order: int
    needed_feature: "Feature | None"
    asks_a_question: bool = False
    explains: bool = False
    journeys_only: bool = False


class MoodIntensity(StrEnum):
    """How strongly a User seems to feel their mood."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Distress(StrEnum):
    """How much pain a User is in right now, as the Understanding reads it.

    Hurting: talking about something painful but able to think about it;
    Zeph acknowledges it and carries on. Overwhelmed: flooded right now
    (too much, panic, can't think, or a fresh shock even if they sound
    calm); Zeph only stays with them.
    """

    NONE = "none"
    HURTING = "hurting"
    OVERWHELMED = "overwhelmed"


class ThreadReaction(StrEnum):
    """How the User took it when the Companion brought up a Life Thread or Curiosity."""

    ENGAGED = "engaged"
    CHANGED_SUBJECT = "changed_subject"
    BRUSHED_OFF = "brushed_off"
    ASKED_TO_DROP = "asked_to_drop"


class LifeArea(StrEnum):
    """A part of a User's life the Life Map follows. Fixed in code."""

    WORK = "work"
    FAMILY = "family"
    PARTNER = "partner"
    FRIENDS = "friends"
    HEALTH = "health"
    MONEY = "money"
    HOME = "home"
    INTERESTS = "interests"
    GOALS = "goals"
    VALUES = "values"


@dataclass(frozen=True)
class LifeAreaDetails:
    """A life area's wording, which Admins can edit.

    Attributes:
        area: The life area.
        name: Its name, shown to Users, e.g. "Work and career".
        description: What belongs in it, shown to the models that tag.
    """

    area: LifeArea
    name: str
    description: str


@dataclass(frozen=True)
class LifeMapArea:
    """What Zeph knows and is missing about one life area of a User.

    Attributes:
        user_id: The User it is about.
        area: The life area.
        known: A short summary of what Zeph knows about it.
        missing: The area's checklist points Zeph doesn't know yet.
        updated_at: When it was last written.
    """

    user_id: UUID
    area: LifeArea
    known: str
    missing: tuple[str, ...]
    updated_at: datetime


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
        life_areas: The life areas it is about; none for a Thread kept
            before the Life Map.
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
    life_areas: tuple[LifeArea, ...] = ()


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


class ObservationType(StrEnum):
    """What kind of thing an Observation notes about a User."""

    EXPERIENCE = "experience"
    BEHAVIOUR = "behaviour"
    EMOTION = "emotion"
    BELIEF = "belief"
    VALUE = "value"
    PREFERENCE = "preference"
    INTENTION = "intention"


@dataclass(frozen=True)
class Observation:
    """One meaningful thing a User said about themselves, in their exact words.

    Attributes:
        id: Our ID for the Observation.
        user_id: The User it is about.
        message_id: The message it came from; None once Message Retention
            deleted that message.
        type: What kind of thing it notes.
        description: What it notes, in one plain sentence.
        source_excerpt: The User's exact words it rests on, kept after the
            message is gone.
        occurred_at: When the User said it.
        created_at: When the Observation was written.
        situation: The situation they were in; None if they didn't say.
        behaviour: What they did; None if they didn't say.
        thought: What they thought; None if they didn't say.
        emotion: What they felt; None if they didn't say.
        outcome: What came of it; None if they didn't say.
        occasion: The one separate time it happened, e.g. "when she was
            sick in March"; None for a belief, a vague line, or one not
            judged.
        occasion_judged: Whether the Observation step said if it is an
            Occasion; False for those kept before Occasions, which count as
            one Occasion per Conversation.
        conversation_id: The Conversation it came from; None for an old one
            whose message was gone before this was kept.
        same_occasion_as: The Observation whose moment it tells again, as
            the Pattern step said; None if it is its own.
    """

    id: UUID
    user_id: UUID
    message_id: UUID | None
    type: ObservationType
    description: str
    source_excerpt: str
    occurred_at: datetime
    created_at: datetime
    situation: str | None = None
    behaviour: str | None = None
    thought: str | None = None
    emotion: str | None = None
    outcome: str | None = None
    occasion: str | None = None
    occasion_judged: bool = False
    conversation_id: UUID | None = None
    same_occasion_as: UUID | None = None


@dataclass(frozen=True)
class ObservationToSave:
    """A new Observation with its embedding, so it can be found by meaning.

    Attributes:
        observation: The Observation.
        embedding: Its description and parts, embedded.
    """

    observation: Observation
    embedding: list[float]


class PatternStatus(StrEnum):
    """How well supported a Pattern is; always set by code."""

    EMERGING = "emerging"
    ESTABLISHED = "established"
    FADED = "faded"


class EvidenceStance(StrEnum):
    """What an Observation says about a Pattern."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    UNCLEAR = "unclear"


@dataclass(frozen=True)
class Pattern:
    """A User's own recurring situation and how they respond to it.

    Attributes:
        id: Our ID for the Pattern.
        user_id: The User whose Pattern it is.
        name: A short name for it.
        description: What it is, in one or two plain sentences.
        situation: The kind of situation it shows up in.
        response: How the User responds in that situation.
        status: How well supported it is.
        first_observed_at: When its oldest supporting Observation was said.
        last_observed_at: When its newest supporting Observation was said.
        created_at: When the Pattern was first written.
        updated_at: When it last changed.
        reported_outcome: What the User says comes of it; None if not said.
        formulation_checked_at: When the Formulation step last looked for
            knowledge that fits it; None if it never has.
        from_lead: Whether code made it from a Lead that found 2 separate
            Occasions. Such a Pattern is checked first for a Formulation,
            its Journey starts before those with more evidence, and with
            no fitting knowledge the gap list marks it "from a Lead".
    """

    id: UUID
    user_id: UUID
    name: str
    description: str
    situation: str
    response: str
    status: PatternStatus
    first_observed_at: datetime
    last_observed_at: datetime
    created_at: datetime
    updated_at: datetime
    reported_outcome: str | None = None
    formulation_checked_at: datetime | None = None
    from_lead: bool = False


@dataclass(frozen=True)
class PatternEvidence:
    """A link from one Observation to one Pattern, with why.

    Attributes:
        id: Our ID for the link.
        pattern_id: The Pattern.
        observation_id: The Observation.
        stance: Whether the Observation supports the Pattern, goes against
            it, or is unclear.
        reasoning: Why, in the model's words.
        created_at: When the link was made.
    """

    id: UUID
    pattern_id: UUID
    observation_id: UUID
    stance: EvidenceStance
    reasoning: str
    created_at: datetime


@dataclass(frozen=True)
class PatternToSave:
    """A new Pattern with its embedding, so it can be found by meaning.

    Attributes:
        pattern: The Pattern.
        embedding: Its situation and response, embedded.
    """

    pattern: Pattern
    embedding: list[float]


@dataclass(frozen=True)
class OccasionFacts:
    """What counting Occasions needs to know about one Observation.

    Attributes:
        observation_id: The Observation.
        occurred_at: When the User said it.
        occasion: The one separate time it happened; None for none.
        occasion_judged: Whether the Observation step said if it is an
            Occasion.
        conversation_id: The Conversation it came from; None if unknown.
        same_occasion_as: The Observation whose moment it tells again; None
            if it is its own.
    """

    observation_id: UUID
    occurred_at: datetime
    occasion: str | None = None
    occasion_judged: bool = False
    conversation_id: UUID | None = None
    same_occasion_as: UUID | None = None


@dataclass(frozen=True)
class SupportingObservation:
    """What a Pattern's status needs to know about one supporting Observation.

    Attributes:
        pattern_id: The Pattern it supports.
        observation: What counting Occasions needs to know about it.
    """

    pattern_id: UUID
    observation: OccasionFacts


@dataclass(frozen=True)
class PatternObservation:
    """One Observation linked to a Pattern, as the Formulation step reads it.

    Attributes:
        pattern_id: The Pattern it is linked to.
        stance: What the Observation says about the Pattern.
        linked_at: When the link was made.
        observation: The Observation.
    """

    pattern_id: UUID
    stance: EvidenceStance
    linked_at: datetime
    observation: Observation


class FormulationStatus(StrEnum):
    """Where a Formulation is; always set by code."""

    HYPOTHESISED = "hypothesised"
    EXPLORING = "exploring"
    SUPPORTED_AND_RELEVANT = "supported_and_relevant"
    SET_ASIDE = "set_aside"


@dataclass(frozen=True)
class Formulation:
    """A hypothesis on why a User's Pattern happens, grounded in knowledge.

    Attributes:
        id: Our ID for the Formulation.
        user_id: The User it is about.
        pattern_id: The Pattern it explains; None if it explains one
            Observation.
        observation_id: The Observation it explains; None if it explains a
            Pattern.
        knowledge_version_id: The knowledge version it is grounded in.
        hypothesis: Why it might happen, as a possibility, never a
            diagnosis.
        reasoning: How the evidence and the knowledge lead to it.
        missing_evidence: What isn't known yet that would test it.
        exploration_questions: What Zeph could ask to learn it.
        status: Where it is.
        created_at: When it was first written.
        updated_at: When it last changed.
        shared_at: When it was shared with the User; None if not yet.
        recognised_at: When the User met all three Recognition points
            since it was last shared; None if they haven't. With 3 or more
            supporting Observations it is Supported and relevant.
        rejected_at: When the User said it doesn't fit; None if they
            haven't. A rejected Formulation is never reopened.
        reacted_at: When the User last recognised it, rejected it or said
            they were unsure; None if they haven't. A brush-off doesn't
            count.
        brush_offs: How many times the User brushed it off since the
            newest support it had then.
        brushed_off_at: When the User last brushed it off; None if they
            haven't.
        plain_name: A short name for it in the User's own terms, e.g.
            "saying yes to everyone"; names its Understand Journey.
        revised_at: When a Validate Step Check last revised it, made it
            from a revision, or None. A revised Formulation waives the gap
            between shares until it is shared again.
        set_aside_revised_at: When it was Set aside as revised, because a
            new Formulation replaced it; None otherwise. It reopens only on
            supporting evidence newer than that.
        recognition_summed_up_at: When Zeph summed it up in chat after it
            was recognised; None if not yet.
        revised_because: What didn't fit when it was last revised (or made
            from a revision), in the User's own words; "" if never.
        scope: Where in the User's life it applies, e.g. "this group of
            friends, not Kris"; "" when not written.
        merged_into_id: The Formulation it was merged into, with the same
            theme and scope, which Sets it aside for good; None otherwise.
    """

    id: UUID
    user_id: UUID
    pattern_id: UUID | None
    observation_id: UUID | None
    knowledge_version_id: UUID
    hypothesis: str
    reasoning: str
    missing_evidence: tuple[str, ...]
    exploration_questions: tuple[str, ...]
    status: FormulationStatus
    created_at: datetime
    updated_at: datetime
    shared_at: datetime | None = None
    recognised_at: datetime | None = None
    rejected_at: datetime | None = None
    reacted_at: datetime | None = None
    brush_offs: int = 0
    brushed_off_at: datetime | None = None
    plain_name: str = ""
    revised_at: datetime | None = None
    set_aside_revised_at: datetime | None = None
    recognition_summed_up_at: datetime | None = None
    revised_because: str = ""
    scope: str = ""
    merged_into_id: UUID | None = None


class FormulationReaction(StrEnum):
    """How the User took a Formulation Zeph brought up, judged at Conversation end."""

    RECOGNISED = "recognised"
    REJECTED = "rejected"
    UNSURE = "unsure"
    BRUSHED_OFF = "brushed_off"


@dataclass(frozen=True)
class FormulationEvidence:
    """A link from one Observation to one Formulation, with why.

    Attributes:
        id: Our ID for the link.
        formulation_id: The Formulation.
        observation_id: The Observation.
        stance: Whether the Observation supports the Formulation, goes
            against it, or is unclear.
        reasoning: Why, in the model's words.
        created_at: When the link was made.
    """

    id: UUID
    formulation_id: UUID
    observation_id: UUID
    stance: EvidenceStance
    reasoning: str
    created_at: datetime


@dataclass(frozen=True)
class AssessedObservation:
    """What a Formulation's status needs to know about one of its Observations.

    Attributes:
        formulation_id: The Formulation it was assessed for.
        observation_id: The Observation.
        stance: What the Observation says about the Formulation.
        occurred_at: When the User said it.
    """

    formulation_id: UUID
    observation_id: UUID
    stance: EvidenceStance
    occurred_at: datetime


@dataclass(frozen=True)
class FormulationChanges:
    """What one Formulation call changes, saved together or not at all.

    Attributes:
        added: The Formulations to start.
        updated: The stored Formulations to write again.
        evidence: The evidence links to add, to new or stored Formulations.
        removed_ids: The Formulations a stronger one replaces.
    """

    added: tuple[Formulation, ...] = ()
    updated: tuple[Formulation, ...] = ()
    evidence: tuple[FormulationEvidence, ...] = ()
    removed_ids: tuple[UUID, ...] = ()


class BringUpWay(StrEnum):
    """How the reply should bring up something from the past."""

    LEAD = "lead"
    WEAVE = "weave"


@dataclass(frozen=True)
class ThreadToBringUp:
    """A Life Thread the Casual Planner chose to bring up, and how.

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
    """A Life Thread the Casual Planner chose to leave alone, and why.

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

    Life Map is a life area with checklist points Zeph is missing: code
    writes it, and it is asked when the User's own message opens the topic
    or at a calm, natural pause, so it comes last and never in a Check-in.
    Fill a gap is what code wrote before the Life Map, about a Memory
    Category; none is written any more, and the ones already saved are
    still asked only when the User's own message opens the topic.
    Learning aim is what a Learning Aim still missed when its Conversation
    ended (ADR-0037): code writes it, and the keeping step judges it like
    the ones the model writes. A Journey invitation asked whether the User
    wanted to start a Reflect or Act stage; it is retired (the Director and
    the Stage Planners ask the stage invitation now), none is written, and
    the ones saved are closed. The aim stays so they still read.
    """

    COMMITMENT = "commitment"
    LOOK_BACK = "look_back"
    GUESS = "guess"
    NEXT_MOVE = "next_move"
    FILL_A_GAP = "fill_a_gap"
    LIFE_MAP = "life_map"
    LEARNING_AIM = "learning_aim"
    JOURNEY_INVITATION = "journey_invitation"


class CuriosityPurpose(StrEnum):
    """Why a Curiosity is asked: fill a Life Map gap, or invite to a Journey stage.

    Every Curiosity saved since Curiosity purposes has one, with a Goal and
    a target; one saved before has none and still works until it closes.
    The only Journey ones were the Reflect and Act invitations, now retired:
    none is written and the ones saved are closed. A Lead one carries a
    Lead not found by its chat's end over to later chats (moment-to-journey
    issue 05): its target is its moment, and code, never the due list,
    puts it in a reply.
    """

    LIFE_MAP = "life_map"
    JOURNEY = "journey"
    LEAD = "lead"


class GuessKind(StrEnum):
    """What a Curiosity's guess is about.

    A fact guess is about their life (who, where, what); an open guess is
    about how they act; none means it holds no guess.
    """

    FACT = "fact"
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
            something looks to them now, whether a guess is right, where
            they've got to on a next Move never made, a part of their life
            Zeph knows little about, or what a Learning Aim still missed.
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
        not_after: The last day, in the User's time zone, it may be asked;
            None for no last day.
        goal: What Zeph wants to learn by asking it; None for one saved
            before goals, or one code wrote.
        guess_kind: What its guess is about; None for one saved before
            kinds of guess, or one code wrote.
        outcome: What came of asking it, judged when the Conversation it was
            raised in ended; None until then.
        guess_result: Whether its guess held, judged with the outcome; None
            without a guess or until then.
        times_raised: How many times Zeph has asked it; one raised before
            this was counted counts as once.
        formulation_id: The Formulation it shares or explores; None for
            any other Curiosity.
        knowledge_version_id: The knowledge version it draws on; None for
            any other Curiosity.
        life_area: The life area it fills a gap in: its target when its
            purpose is Life Map; None for one with another purpose, or one
            saved before purposes that isn't a Life Map one.
        purpose: Why it is asked: Life Map or Journey; None for one saved
            before purposes.
        missing_point: The point missing from its life area that a guess
            fills; None for any other Curiosity.
        journey_step_id: The Journey Step it moves forward, a target when
            its purpose is Journey; None for any other, and for a Journey
            one saved before Journey Steps, which targets its Formulation.
        promised: Whether it is a Promised Topic: the User asked to come
            back to it, or Zeph agreed to. While it waits it is raised
            first, at the next calm Opening.
        raise_from: The date and time a Promised Topic is raised from, as
            the clock reads where the User is (no time zone, so it follows
            them when they travel); None for the next chat, and for any
            other Curiosity.
        promise_put_offs: How many chats in a row a Promised Topic was
            raised and put off ("not today", or no answer); a new promise
            starts again from 0.
        moment: A Lead's moment, as a situation → response guess (e.g.
            "when she needed support, her daughter and twin weren't there
            → she is giving up on them"); None for any other Curiosity.
        occasion_ids: The Observations found so far that tell an Occasion
            of a Lead's moment, as the Pattern step linked them; empty for
            any other Curiosity.
        named_time: Whether the User named a time of day for a Promised
            Topic ("tomorrow morning"): if no chat came by then, Zeph sends
            it at that time.
        lead_chat_day: The day, as the User's clock read, of the chat a
            Lead came from: it may open the Check-in the day after; None
            for any other Curiosity, and for a Lead saved before this.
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
    not_after: date | None = None
    goal: str | None = None
    guess_kind: GuessKind | None = None
    outcome: CuriosityOutcome | None = None
    guess_result: GuessResult | None = None
    times_raised: int = 0
    formulation_id: UUID | None = None
    knowledge_version_id: UUID | None = None
    life_area: LifeArea | None = None
    purpose: CuriosityPurpose | None = None
    missing_point: str | None = None
    journey_step_id: UUID | None = None
    promised: bool = False
    raise_from: datetime | None = None
    promise_put_offs: int = 0
    moment: str | None = None
    occasion_ids: tuple[UUID, ...] = ()
    named_time: bool = False
    lead_chat_day: date | None = None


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


class LearningAimPurpose(StrEnum):
    """Why Zeph holds a Learning Aim; Learning Aims are Casual only (ADR-0044).

    A Life Map one not learned by the Conversation's end becomes a
    Curiosity; a Natural chat one only keeps the chat flowing so the User
    opens up, and is never saved as a Curiosity. A Stage Planner holds its
    step's aim on the Journey instead. A Lead one goes after one more
    Occasion of a strong moment they shared; not found by the
    Conversation's end, it becomes a Lead Curiosity.
    """

    LIFE_MAP = "life_map"
    NATURAL_CHAT = "natural_chat"
    LEAD = "lead"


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
        purpose: Why Zeph holds it; None for one held before purposes.
        life_area: The life area a Life Map one fills a gap in; None
            otherwise.
        moment: A Lead's moment, as a situation → response guess; "" for
            any other aim.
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
    purpose: LearningAimPurpose | None = None
    life_area: LifeArea | None = None
    moment: str = ""


@dataclass(frozen=True)
class CuriosityToRaise:
    """A Curiosity the Casual Planner chose to bring up, and how.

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
        promised: Whether it is a Promised Topic, which code put in the
            plan.
        lead: Whether it is a Lead carried over from an earlier chat,
            which code put in the plan.
        moment: A Lead's moment; "" for any other.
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
    promised: bool = False
    lead: bool = False
    moment: str = ""


class LeadChoice(StrEnum):
    """What a Casual Plan does with the chat's open Lead.

    Asking for another Occasion, or reflecting one their story already
    gave, is the push. The others are the listed reasons to wait; "not
    asked" is a plan that gave none, which code allows only in the first
    replies. A Promised Topic first is set by code, never the model.
    """

    ASK = "ask"
    REFLECT = "reflect"
    MID_STORY = "mid_story"
    URGENT_NEW_TOPIC = "urgent_new_topic"
    ASKED_TO_STOP = "asked_to_stop"
    OVERWHELMED = "overwhelmed"
    PROMISED_TOPIC_FIRST = "promised_topic_first"
    NOT_ASKED = "not_asked"


class PromisedTopicChoice(StrEnum):
    """What a Casual Plan does with the waiting Promised Topic.

    Code raises it unless the plan gives one of the other three. A light
    mood, a short reply or the late hour are never reasons to wait.
    """

    RAISE = "raise"
    THEY_RAISED_IT = "they_raised_it"
    NOT_TODAY = "not_today"
    URGENT_NEW_TOPIC = "urgent_new_topic"


@dataclass(frozen=True)
class ChosenKnowledge:
    """A knowledge entry the Casual Planner chose for a reply.

    Attributes:
        version_id: The published knowledge version's ID.
        name: Its knowledge item's name, when it was chosen.
    """

    version_id: UUID
    name: str


@dataclass(frozen=True)
class ChosenClaim:
    """A claim of a chosen knowledge entry, to state when the User asked.

    Attributes:
        version_id: The published knowledge version the claim is in.
        number: Its place among that version's claims, from 1.
    """

    version_id: UUID
    number: int


@dataclass(frozen=True)
class KnowledgeLookup:
    """The knowledge entries a Planner chose for a reply, and its point.

    Attributes:
        entries: The chosen entries, each once.
        point: The point the Planner wants the reply to make from them, in
            its own words; "" if it wrote none.
        names_idea: Whether the Planner said its point names an idea.
        claims: The claims to state when the User asked where an idea
            comes from; empty when they didn't.
    """

    entries: tuple[ChosenKnowledge, ...]
    point: str = ""
    names_idea: bool = False
    claims: tuple[ChosenClaim, ...] = ()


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
        distress: How much pain they are in: none, Hurting or Overwhelmed.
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
    distress: Distress = Distress.NONE
    asked_for_photo: bool = False

    @property
    def overwhelmed(self) -> bool:
        """Say whether the User is Overwhelmed, which every holding-back rule reads.

        Returns:
            True only for Overwhelmed; Hurting carries on as usual.
        """
        return self.distress == Distress.OVERWHELMED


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
    """A due Check-in the Casual Planner chose to offer the reply.

    Attributes:
        kind: The Check-in Kind, by name, exactly as Admins wrote it.
        note: One line on what to bring up.
    """

    kind: str
    note: str


class ActAskCase(StrEnum):
    """Which case of an Act Tier User's direct ask applies.

    No Formulation: Zeph has no possible reason on the topic. Open
    Formulations: it has some, none Supported and relevant yet.
    """

    NO_FORMULATION = "no_formulation"
    OPEN_FORMULATIONS = "open_formulations"


class ActAskUnderstand(StrEnum):
    """When an Act Tier User asking for help wants to look at why."""

    NOW = "now"
    ANOTHER_TIME = "another_time"


@dataclass(frozen=True)
class ActAsk:
    """An Act Tier User asking for help directly, as the Casual Planner read it.

    Nothing chosen means the reply offers the choice.

    Attributes:
        case: Which case applies.
        about: What they want help with, in one plain sentence about them.
        quote: Their exact words describing it; "" for none.
        observation_type: What kind of thing their words note.
        understand: Whether they want to look at why now or another time;
            None for neither.
        practices_now: Whether they want practices now.
        theory_id: The open Formulation they asked to hear, by ID; None for
            none.
    """

    case: ActAskCase
    about: str
    quote: str = ""
    observation_type: ObservationType = ObservationType.BEHAVIOUR
    understand: ActAskUnderstand | None = None
    practices_now: bool = False
    theory_id: UUID | None = None

    @property
    def chose(self) -> bool:
        """Whether they chose anything yet."""
        return (
            self.understand is not None
            or self.practices_now
            or self.theory_id is not None
        )


class OpeningCall(StrEnum):
    """What a Casual Plan did about an Opening in the User's latest message.

    An Opening is a calm moment where Zeph can lead somewhere new. At one,
    the reply asks toward its Learning Aim (taken). Mid-story, busy and
    leaving are never Openings. Overwhelmed, asked to stop and an urgent new
    topic are the only reasons to hold back at one; Overwhelmed counts only
    while the Understanding reads them so. Anything else is held back
    without a valid reason, which only code sets.
    """

    TAKEN = "taken"
    MID_STORY = "mid_story"
    BUSY = "busy"
    LEAVING = "leaving"
    OVERWHELMED = "overwhelmed"
    ASKED_TO_STOP = "asked_to_stop"
    URGENT_NEW_TOPIC = "urgent_new_topic"
    HELD_BACK_WITHOUT_VALID_REASON = "held_back_without_valid_reason"


@dataclass(frozen=True)
class CasualPlanForm:
    """The form the Casual Planner model fills in: what the reply does.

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
        knowledge: The knowledge entries chosen; None when none fits.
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
        promised_topic: What the reply does with the waiting Promised
            Topic; None when none waits.
        opening: Whether the reply took an Opening to ask toward its
            Learning Aim, or why not; None when the plan didn't say (a
            fallback, or a prompt without the field).
        lead_choice: What the reply does with the chat's open Lead; None
            when no Lead is open.
        lead_held_back_without_reason: Whether the Lead was due to be
            asked and the plan, asked once more, still neither asked nor
            gave a listed reason.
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
    curiosity_not_asked_why: str = ""
    curiosity_taken: ThreadReaction | None = None
    follow_up_curiosity: bool = False
    learning_aim: LearningAim | None = None
    promised_topic: PromisedTopicChoice | None = None
    opening: OpeningCall | None = None
    lead_choice: LeadChoice | None = None
    lead_held_back_without_reason: bool = False


@dataclass(frozen=True)
class CasualPlan:
    """What the Companion decided one reply does, made after the Understanding.

    Attributes:
        id: Our ID for the Casual Planner.
        user_id: The User who sent the Message.
        conversation_id: The Conversation the Message is in.
        message_id: The Message's newest text, which it is removed with.
        form: What the Casual Planner model decided.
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
        is_fallback: Whether this is the fallback Casual Plan, made because
            the Casual Planner model failed or couldn't be read.
    """

    id: UUID
    user_id: UUID
    conversation_id: UUID
    message_id: UUID
    form: CasualPlanForm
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
        life_areas: The life areas it is about; none for an item kept
            before the Life Map.
    """

    id: UUID
    user_id: UUID
    category_id: UUID
    content: str
    source: MemorySource
    source_conversation_id: UUID | None
    created_at: datetime
    updated_at: datetime
    life_areas: tuple[LifeArea, ...] = ()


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
        forgotten_life_areas: The life areas a removed item was tagged
            with, or an updated item was moved out of, whose Life Map
            summary may still repeat it.
    """

    added: list[MemoryItem]
    updated: list[MemoryItem]
    removed_ids: list[UUID]
    new_shared_photos: list[SharedPhoto] = field(default_factory=list)
    forgotten_life_areas: tuple[LifeArea, ...] = ()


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


@dataclass(frozen=True)
class KnowledgeClaim:
    """One statement a knowledge version makes.

    Attributes:
        type: What kind of statement it is: "definition", "mechanism",
            "finding" or "limitation".
        statement: The statement.
        epistemic_status: How well it is backed, e.g. "well_established".
        fact_check_id: The fact-check ledger entry it rests on, e.g.
            "FC-004", which a field such as `origins` names; "" for none.
    """

    type: str
    statement: str
    epistemic_status: str
    fact_check_id: str = ""


class KnowledgeType(StrEnum):
    """What Zeph uses a knowledge item for.

    A construct says what a person is like and a mechanism why (Understand);
    a concept is a way of seeing (Reflect); a practice is something to try
    (Act).
    """

    CONSTRUCT = "construct"
    MECHANISM = "mechanism"
    CONCEPT = "concept"
    PRACTICE = "practice"


class KnowledgeLinkKind(StrEnum):
    """How one knowledge item is linked to a construct or mechanism.

    A concept pairs with it; a practice targets it.
    """

    PAIRS_WITH = "pairs_with"
    TARGETS = "targets"


@dataclass(frozen=True)
class KnowledgeOrigin:
    """One common way a construct or mechanism develops.

    Attributes:
        route: The route in a few words, e.g. "Praise tied to results".
        looked_like: What it looked like in the person's life back then.
        fact_check_id: The fact-check ledger entry of the claim behind it;
            "" for none.
    """

    route: str
    looked_like: str
    fact_check_id: str = ""


@dataclass(frozen=True)
class KnowledgeComponent:
    """One part of a knowledge item.

    Attributes:
        name: The part's name, e.g. "Magnifying".
        description: What it is, e.g. "Making the threat bigger than it is.".
    """

    name: str
    description: str


@dataclass(frozen=True)
class KnowledgeExample:
    """A worked example of using a knowledge item in a reply.

    Attributes:
        move: The Move the reply makes, e.g. "Reframe".
        user: What the User said.
        good: A reply that uses the item well.
        bad: A reply that uses it badly.
        why: Why the good one works and the bad one doesn't.
    """

    move: str
    user: str
    good: str
    bad: str
    why: str


@dataclass(frozen=True)
class LookAlikeQuestion:
    """A question that tells a knowledge item apart from one that looks like it.

    Attributes:
        question: What to find out, e.g. "Do they say yes to keep someone
            pleased?".
        tells_apart_from: The look-alike it separates the item from.
    """

    question: str
    tells_apart_from: str


@dataclass(frozen=True)
class ReflectionQuestion:
    """An open question a concept gives a person to reflect with.

    Attributes:
        question: The question, as Zeph could ask it.
        about: The part of the concept it opens up.
    """

    question: str
    about: str


@dataclass(frozen=True)
class KnowledgeMisreading:
    """A common wrong reading of a concept, and what it really says.

    Attributes:
        misreading: The wrong reading.
        correction: What the concept says instead.
    """

    misreading: str
    correction: str


@dataclass(frozen=True)
class PracticeStep:
    """One step of a practice, followable without looking anything up.

    Attributes:
        do: What to do.
        how_long: How long the step takes, e.g. "about 2 minutes".
        notice: What to notice while doing it.
    """

    do: str
    how_long: str
    notice: str


@dataclass(frozen=True)
class PracticeDose:
    """How much of a practice to do.

    Attributes:
        how_long: How long one go takes, e.g. "10 minutes".
        how_often: How often to do it, e.g. "once a day".
        try_for: How long to keep it up before judging it, e.g. "2 weeks".
    """

    how_long: str
    how_often: str
    try_for: str


@dataclass(frozen=True)
class PracticeObstacle:
    """Something that commonly gets in the way of a practice.

    Attributes:
        obstacle: The obstacle in a few words.
        feels_like: What it feels like from the inside.
        way_through: One way through it.
    """

    obstacle: str
    feels_like: str
    way_through: str


@dataclass(frozen=True)
class KnowledgeNotWhen:
    """When a concept or practice isn't right for someone (a safety note).

    Attributes:
        situation: When not to use it.
        why: Why not, or what to do instead.
    """

    situation: str
    why: str


KNOWLEDGE_FIT_FIELDS = ("definition", "indicators", "applicability", "mechanism")
"""The fields of a knowledge version that say whom it fits; a new version
that changes none of them gives Patterns nothing new to be checked against."""


@dataclass(frozen=True)
class KnowledgeEntry:
    """A published knowledge version, as replies draw on it.

    The fields from `origins` on are filled only for the types that have
    them, and only on versions written since those fields exist.

    Attributes:
        version_id: The knowledge version's ID.
        slug: Its knowledge item's slug, e.g. "perfectionism".
        name: Its knowledge item's name, e.g. "Perfectionism".
        type: What Zeph uses its knowledge item for.
        version: Its version number, from 1.
        framework: The name of the school of thought it is from, if any.
        definition: What it is, in plain English.
        explanation: More about it, in plain English.
        mechanism: How it works, if given.
        limitations: When it doesn't fit, or what it is confused with.
        applicability: When it fits a person: the moments Zeph would bring
            it in.
        indicators: Its everyday signs: what a person says or does when it
            fits them.
        components: Its parts.
        claims: Its statements: definitions, then mechanisms, findings and
            limitations.
        sources: The sources its claims rest on, e.g. "Self-Compassion
            (Neff, 2003)".
        framework_description: What its framework proposes about behaviour
            and its mechanisms; "" if not written or it has no framework.
        framework_purpose: What Zeph can understand or investigate through
            its framework; "" if not written.
        framework_limitations: What its framework can't explain, and what
            Zeph should avoid assuming; "" if not written.
        origins: How a construct or mechanism tends to develop.
        reflection_questions: A concept's open questions.
        misreadings: A concept's common wrong readings.
        steps: A practice's steps, in order.
        dose: How much of a practice to do; None if not given.
        signs_its_working: Signs a practice is working.
        obstacles: What commonly gets in the way of a practice.
        not_when: When a concept or practice isn't right for someone.
        examples: Worked examples of using it in a reply; any type.
        look_alike_questions: Questions that tell it apart from items that
            look like it; any type.
        published_at: When it went live; None if not known.
        fit_changed_at: When its fit (`KNOWLEDGE_FIT_FIELDS`) last changed:
            when it went live, or, while each version back has the same fit
            as the one before it, when the earliest of those went live. So
            a version that only added examples keeps the time of the one
            before it. None if not known.
    """

    version_id: UUID
    slug: str
    name: str
    type: KnowledgeType
    version: int
    framework: str | None
    definition: str
    explanation: str
    mechanism: str | None
    limitations: tuple[str, ...] = ()
    applicability: tuple[str, ...] = ()
    indicators: tuple[str, ...] = ()
    components: tuple[KnowledgeComponent, ...] = ()
    claims: tuple[KnowledgeClaim, ...] = ()
    sources: tuple[str, ...] = ()
    framework_description: str = ""
    framework_purpose: str = ""
    framework_limitations: str = ""
    origins: tuple[KnowledgeOrigin, ...] = ()
    reflection_questions: tuple[ReflectionQuestion, ...] = ()
    misreadings: tuple[KnowledgeMisreading, ...] = ()
    steps: tuple[PracticeStep, ...] = ()
    dose: PracticeDose | None = None
    signs_its_working: tuple[str, ...] = ()
    obstacles: tuple[PracticeObstacle, ...] = ()
    not_when: tuple[KnowledgeNotWhen, ...] = ()
    examples: tuple[KnowledgeExample, ...] = ()
    look_alike_questions: tuple[LookAlikeQuestion, ...] = ()
    published_at: datetime | None = None
    fit_changed_at: datetime | None = None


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
        starts_due_journey: Whether its message starts or carries on the
            User's Due Journey. Fixed when the Kind is made; Admins can't
            change it.
    """

    id: UUID
    name: str
    description: str
    sort_order: int
    sends_shared_photo: bool = False
    raises_curiosity: bool = False
    starts_due_journey: bool = False

    @property
    def has_fixed_behaviour(self) -> bool:
        """Say whether code decides when this Kind may be sent.

        Returns:
            True when it sends a Shared Photo, asks a Curiosity or starts the
            Due Journey.
        """
        return (
            self.sends_shared_photo
            or self.raises_curiosity
            or (self.starts_due_journey)
        )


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


class OpenerKind(StrEnum):
    """What a Check-in opens with: a Promised Topic or a Lead (issue 07)."""

    PROMISED_TOPIC = "promised_topic"
    LEAD = "lead"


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
        learning_aim_casual_plan_id: The Casual Plan whose unfinished
            Learning Aim its message opened with; None if it carried none or
            that Casual Plan was deleted since.
        journey_id: The Due Journey its message starts or carries on; None
            if it is about none or that Journey was deleted since.
        starts_journey: Whether its message starts that Journey, not started
            yet when it was sent, so it counts toward the weekly cap until
            a reply's Journey ask counts it instead.
        opener: What its message opened with, a Promised Topic or a Lead;
            None for neither.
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
    learning_aim_casual_plan_id: UUID | None = None
    journey_id: UUID | None = None
    starts_journey: bool = False
    opener: OpenerKind | None = None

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
    SETTINGS_IN_CHAT = "settings_in_chat"
    PHOTO_VIEWING = "photo_viewing"
    PERSONAL_STICKERS = "personal_stickers"
    CURIOSITIES = "curiosities"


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


class Tier(StrEnum):
    """How far Zeph goes with a User: Understand, Reflect or Act.

    Each Tier is named after a stage and includes the stages below it. The
    members are listed lowest first.
    """

    UNDERSTAND = "understand"
    REFLECT = "reflect"
    ACT = "act"

    def includes(self, stage: "Tier") -> bool:
        """Say whether this Tier includes a stage.

        Every Reflect and Act behaviour asks this one question.

        Args:
            stage: The stage, e.g. `Tier.REFLECT`.

        Returns:
            True if the stage is this Tier or one below it.
        """
        order = list(Tier)
        return order.index(stage) <= order.index(self)


@dataclass(frozen=True)
class EveryoneTier:
    """The Tier for everyone and its last change.

    Attributes:
        tier: The Tier every User without their own has.
        changed_by_email: The email of the Admin who last changed it; None if
            it still has its starting value.
        changed_at: When it was last changed; None if it never was.
    """

    tier: Tier
    changed_by_email: str | None
    changed_at: datetime | None


@dataclass(frozen=True)
class OwnTier:
    """A Tier an Admin set for one User, overriding everyone's.

    Attributes:
        tier: The User's own Tier.
        changed_by_email: The email of the Admin who set it; None if that
            Admin's account is gone.
        changed_at: When it was set.
    """

    tier: Tier
    changed_by_email: str | None
    changed_at: datetime


@dataclass(frozen=True)
class UserTierStatus:
    """Which Tier a User has, and whether it is their own or everyone's.

    Attributes:
        tier: The Tier they have.
        own: The Tier an Admin set for them; None when they follow everyone's.
        everyone: The Tier for everyone.
    """

    tier: Tier
    own: OwnTier | None
    everyone: Tier


class JourneyStage(StrEnum):
    """A stage of a Journey: Understand, then Reflect, then Act.

    An Understand Journey is made with each Formulation (ADR-0045), or with
    no Formulation when an Act Tier User asks for help and chooses to look
    at why at a time they pick.
    """

    UNDERSTAND = "understand"
    REFLECT = "reflect"
    ACT = "act"


class JourneyStatus(StrEnum):
    """Where a Journey is.

    Active: Zeph moves it forward at openings. Paused: resting after two
    brush-offs or a first "no", until a set time; then the scheduler makes
    it active again and Zeph brings it up itself. Ended: every step reached
    or skipped.
    """

    ACTIVE = "active"
    PAUSED = "paused"
    ENDED = "ended"


class JourneyStepName(StrEnum):
    """A step of a Journey, fixed in code; each belongs to one stage."""

    GET_CONTEXT = "get_context"
    SHARE = "share"
    EXPLORE_TOGETHER = "explore_together"
    AWARE = "aware"
    MEANING = "meaning"
    ORIGINS = "origins"
    COSTS_AND_GAINS = "costs_and_gains"
    LINKS = "links"
    WHAT_I_SEE_NOW = "what_i_see_now"
    CHOOSE_A_CHANGE = "choose_a_change"
    PICK_A_PRACTICE = "pick_a_practice"
    PLAN = "plan"
    TRY_AND_FOLLOW_UP = "try_and_follow_up"
    REVIEW = "review"


class JourneyStepStatus(StrEnum):
    """How far a Journey Step has got."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    REACHED = "reached"
    SKIPPED = "skipped"


class JourneyAskRaiser(StrEnum):
    """Who raised a Journey Step in a Conversation.

    Only Zeph raising it on its own on a Journey not started yet counts
    toward the weekly cap; carrying one on, a step the User raised, or one
    whose agreed Follow-up time had come, doesn't.
    """

    ZEPH = "zeph"
    USER = "user"
    FOLLOW_UP = "follow_up"


@dataclass(frozen=True)
class ExchangeMessage:
    """One message of the exchange kept around a piece of Journey evidence.

    Attributes:
        direction: Whether the User sent it or Zeph did.
        text: What it said, word for word.
        sent_at: When it was sent.
    """

    direction: MessageDirection
    text: str
    sent_at: datetime


@dataclass(frozen=True)
class EvidenceContext:
    """The Conversation kept with a piece of Journey evidence, as a copy.

    It outlives Message Retention, like a quote kept as evidence (ADR-0027),
    and goes with Delete My Data and Account Deletion.

    Attributes:
        exchange: The messages around the quote, oldest first: the Zeph
            message it answered and the ones just before and after, both
            sides, up to an Admin-set number.
        note: One line on what the quote shows; "" for none given.
    """

    exchange: tuple[ExchangeMessage, ...]
    note: str


class GapKind(StrEnum):
    """What a Journey gap is (ADR-0044).

    An Understand Journey's gaps are its Formulation's missing evidence and
    exploration questions; a Reflect or Act Journey's gap is its current
    step's goal. Missing knowledge is a different thing kept in the same
    shape: an Understand reply needed to explain something and no knowledge
    item fit (ADR-0051). It is for the knowledge pipeline and is never shown
    to a model as the User's words filling a gap.
    """

    MISSING_EVIDENCE = "missing_evidence"
    EXPLORATION_QUESTION = "exploration_question"
    STEP_GOAL = "step_goal"
    MISSING_KNOWLEDGE = "missing_knowledge"


@dataclass(frozen=True)
class JourneyGap:
    """Something a Journey still needs to hear from the User.

    Attributes:
        journey_id: The Journey it belongs to.
        journey_step_id: The Journey's current step.
        stage: The Journey's stage.
        journey_name: The Journey's plain name, in the User's terms.
        kind: What the gap is.
        text: The gap, in words.
    """

    journey_id: UUID
    journey_step_id: UUID
    stage: JourneyStage
    journey_name: str
    kind: GapKind
    text: str


@dataclass(frozen=True)
class GapNote:
    """The User's words that filled a Journey gap, kept by the Gap Match.

    It never moves a step or a status. It is shown to the next Understanding
    and Director, and to the Conversation-end steps as evidence. The
    context is a copy, so it outlives Message Retention; it goes with
    Delete My Data and Account Deletion.

    Attributes:
        id: The note's ID.
        user_id: The User it is about.
        journey_id: The Journey whose gap it filled.
        journey_step_id: The Journey's step when it was kept.
        conversation_id: The Conversation the words were said in.
        direction_id: The Direction record of the reply it came after;
            None for none.
        kind: What the gap was.
        gap: The gap, in words, as it was then.
        quote: The User's words, word for word.
        context: The exchange around the quote and the note on what it
            shows.
        made_at: When it was kept.
    """

    id: UUID
    user_id: UUID
    journey_id: UUID
    journey_step_id: UUID | None
    conversation_id: UUID
    direction_id: UUID | None
    kind: GapKind
    gap: str
    quote: str
    context: EvidenceContext
    made_at: datetime


@dataclass(frozen=True)
class JourneyStep:
    """One step of a Journey: what Zeph wants to reach with the User.

    Attributes:
        id: Our ID for the step.
        journey_id: The Journey it belongs to.
        stage: The stage it belongs to.
        step: Which step it is.
        status: How far it has got.
        goal: What Zeph wants to reach in it.
        updated_at: When it last changed; among equals, the step waiting
            longest goes first.
        scheduled_at: The time the User agreed for it, for a Follow-up;
            None for none.
        reached_at: When it was reached; None until then.
        outcome: What the User said at this step, in their own words; None
            until it is reached. User Memory: Admins never see it.
        outcome_context: The exchange around the outcome and a note on
            what it shows; None when there is no outcome, or it was kept
            before context was saved ("no context").
        follow_up_held: Whether its agreed time came during a Check-in
            Pause: the Follow-up is held and Zeph asks for a new time.
        follow_up_retry_at: When to try its Follow-up again after the chat
            channel refused it; None for no wait.
    """

    id: UUID
    journey_id: UUID
    stage: JourneyStage
    step: JourneyStepName
    status: JourneyStepStatus
    goal: str
    updated_at: datetime
    scheduled_at: datetime | None = None
    reached_at: datetime | None = None
    outcome: str | None = None
    outcome_context: EvidenceContext | None = None
    follow_up_held: bool = False
    follow_up_retry_at: datetime | None = None


@dataclass(frozen=True)
class Journey:
    """Zeph's path with one Formulation through a stage, step by step.

    Attributes:
        id: Our ID for the Journey.
        user_id: The User it is with.
        formulation_id: The Formulation it is about; None for an Act goal
            with no Formulation.
        stage: The stage it is in.
        status: Active, paused or ended.
        created_at: When it was made, with its invitation.
        updated_at: When it last changed.
        steps: Its steps, in their fixed order.
        pause_until: When a rest after a first "no" or two brush-offs ends;
            None otherwise.
        no_count: How many times the User said they don't want to go on.
        brush_offs: Brush-offs since the User last raised it themselves.
        observation_id: The Observation an Understand Journey starts from:
            what the User asked help with, kept when they chose another
            time; None for other Journeys.
        paused_at: When it was last paused; None while it isn't paused.
        due_conversations: How many ended Conversations it was the Due
            Journey in without being started or carried on, since it was
            last worked on or rested; at 2 it is overdue.
        inconclusive_at: When an Understand Journey was left Inconclusive
            (explored, still unsure, the talk stopped moving); None
            otherwise. It rests, and is active again only once new words
            supporting its Formulation are kept after that.
    """

    id: UUID
    user_id: UUID
    formulation_id: UUID | None
    stage: JourneyStage
    status: JourneyStatus
    created_at: datetime
    updated_at: datetime
    steps: tuple[JourneyStep, ...] = ()
    pause_until: datetime | None = None
    no_count: int = 0
    brush_offs: int = 0
    observation_id: UUID | None = None
    paused_at: datetime | None = None
    due_conversations: int = 0
    inconclusive_at: datetime | None = None


class QuestionStatus(StrEnum):
    """Where a Journey question is.

    Queued: planned, not sent yet (to ask later, or its reply never went
    out). Asked: the reply asking it was sent. Answered: the User answered
    it, in their own words. Held: code kept it out of a reply.
    """

    QUEUED = "queued"
    ASKED = "asked"
    ANSWERED = "answered"
    HELD = "held"


@dataclass(frozen=True)
class JourneyQuestion:
    """A question Zeph has for the User on one Journey (Journey memory).

    User Memory: it moves only with its Journey, never as a Curiosity, and
    goes with Delete My Data and Account Deletion.

    Attributes:
        id: Our ID for it.
        user_id: The User it is for.
        journey_id: The Journey it belongs to.
        question: The question, as planned.
        why: Why Zeph wants to know.
        state: The Journey's state when it was planned.
        status: Queued, asked, answered or held.
        created_at: When it was planned.
        updated_at: When it last changed.
        held_reason: Why it waits (queued for later; "held" only on questions
            kept before journey-manager issue 05); ""
            for none.
        asked_at: When the reply asking it was sent; None until then.
        answer: The User's answer, word for word; None until answered.
        answer_context: The exchange around the answer and a note on what
            it shows; None until answered.
    """

    id: UUID
    user_id: UUID
    journey_id: UUID
    question: str
    why: str
    state: JourneyStepName
    status: QuestionStatus
    created_at: datetime
    updated_at: datetime
    held_reason: str = ""
    asked_at: datetime | None = None
    answer: str | None = None
    answer_context: EvidenceContext | None = None


class WordsFit(StrEnum):
    """What the User's kept words say about a Formulation."""

    FITS = "fits"
    DOES_NOT_FIT = "does_not_fit"
    UNCLEAR = "unclear"


@dataclass(frozen=True)
class MatchingWords:
    """The User's words about a Journey's Formulation (Journey memory).

    Attributes:
        id: Our ID for it.
        user_id: The User who said them.
        journey_id: The Journey they were kept on.
        quote: Their words, word for word.
        context: The exchange around the quote and a note on what it shows.
        fit: Whether they fit the Formulation, don't, or it is unclear.
        part: The part of the Formulation they speak to; "" for none given.
        kept_at: When they were kept.
    """

    id: UUID
    user_id: UUID
    journey_id: UUID
    quote: str
    context: EvidenceContext
    fit: WordsFit
    part: str
    kept_at: datetime


class HowItLanded(StrEnum):
    """How knowledge Zeph offered on a Journey landed with the User."""

    LANDED = "landed"
    DID_NOT_LAND = "did_not_land"
    NO_REACTION = "no_reaction"


@dataclass(frozen=True)
class KnowledgeOffered:
    """Knowledge Zeph offered in a sent reply on a Journey (Journey memory).

    Attributes:
        id: Our ID for it.
        user_id: The User it was offered to.
        journey_id: The Journey it was offered on.
        knowledge_version_id: The knowledge version the point was built on.
        name: The item's name, as it was then.
        said: The point the reply was told to make with it.
        landed: How it landed; no reaction until the Journey check says.
        offered_at: When the reply was sent.
    """

    id: UUID
    user_id: UUID
    journey_id: UUID
    knowledge_version_id: UUID
    name: str
    said: str
    landed: HowItLanded
    offered_at: datetime


@dataclass(frozen=True)
class JourneyMemory:
    """What Zeph remembers of one Journey, beyond its state.

    Attributes:
        questions: Its Journey questions, oldest first.
        words: The User's words about its Formulation, oldest first.
        offered: The knowledge offered on it, oldest first.
    """

    questions: tuple[JourneyQuestion, ...] = ()
    words: tuple[MatchingWords, ...] = ()
    offered: tuple[KnowledgeOffered, ...] = ()


class Direction(StrEnum):
    """What a reply is for (ADR-0044).

    Casual is getting to know the User, filling their Life Map and keeping
    them company; Understand, Reflect and Act each work on one Journey of
    that stage.
    """

    CASUAL = "casual"
    UNDERSTAND = "understand"
    REFLECT = "reflect"
    ACT = "act"


@dataclass(frozen=True)
class DirectionRecord:
    """The Direction the Conversation Director set for one reply.

    Saved for every answered Message, whether the Director's call ran or
    code chose without it, and for a Journey Follow-up sent on its own once
    the User's reply opens a Conversation with it. The next Director call
    sees the Conversation's earlier ones.

    Attributes:
        id: Our ID for the record.
        user_id: The User who sent the Message.
        conversation_id: The Conversation the Message is in.
        message_id: The Message's newest text, or the Follow-up's text, which
            it is removed with.
        direction: What the reply is for.
        journey_id: The Journey a stage Direction works on; None for Casual
            or once the Journey is deleted.
        reason: One line on why, from the Director or from code.
        turns_held: How many replies in a row this Direction has been held,
            this one included; 0 for one a sent Follow-up set, before any
            reply.
        drift_count: How many times the User drifted from this record's
            Journey in this Conversation; on a drift-out, the count that went
            over the limit; 0 for other Casual records.
        asked_director: Whether the Director's call ran; False when code
            chose without it.
        made_at: When it was made.
        drifted: Whether the Director said the Message drifted from the
            current Journey's stage and code counted it.
        direct_ask: Whether the reply answers an Act Tier User's Direct ask
            (an Act Direction); its Journey is then the Understand Journey
            of "another time" taken up, or None.
        due_journey_id: The Due Journey code marked for this reply; None
            for none, or once that Journey is deleted.
        held_journey_id: The Journey this Casual reply holds: one that was
            under way when code went Casual because they were upset
            (Overwhelmed, or the Safeguard set off), kept until the Director
            goes back to it or it can't be picked; None for none.
        held_back: Whether this Casual reply was on a Journey's stage until
            its Stage Planner held the Journey back; that planner (for an
            Understand Journey, after the Journey check) already read the
            Message, so Conversation-end judging doesn't judge it again.
    """

    id: UUID
    user_id: UUID
    conversation_id: UUID
    message_id: UUID
    direction: Direction
    journey_id: UUID | None
    reason: str
    turns_held: int
    drift_count: int
    asked_director: bool
    made_at: datetime
    drifted: bool = False
    direct_ask: bool = False
    due_journey_id: UUID | None = None
    held_journey_id: UUID | None = None
    held_back: bool = False


@dataclass(frozen=True)
class DirectAskRecord:
    """The Act Stage Planner's form for one Direct ask reply, kept once it is sent.

    The next Act Stage Planner call in the Conversation sees the earlier
    ones, and the next Director turn takes the Direction code worked out
    from their choice.

    Attributes:
        id: Our ID for it.
        user_id: The User answered.
        conversation_id: The Conversation the Message is in.
        message_id: The Message's newest text.
        act_ask: The ask as the planner read it: the offer, or their
            choice; None when it read none.
        step_aim: What the reply was for.
        next_direction: The Direction their choice leads to; None when
            nothing was chosen.
        next_journey_id: The Journey that Direction works on; None for
            Casual or none.
        made_at: When it was kept.
    """

    id: UUID
    user_id: UUID
    conversation_id: UUID
    message_id: UUID
    act_ask: ActAsk | None
    step_aim: str
    next_direction: Direction | None
    next_journey_id: UUID | None
    made_at: datetime


class NotNowReason(StrEnum):
    """The only reasons a Stage Planner may hold a Journey back at an Opening.

    Holding back means the reply goes Casual with the Journey held. A light
    mood, a short reply, the late hour or earlier plans that held back are
    never reasons. Overwhelmed counts only while the Understanding reads them
    as Overwhelmed, and a Promised Topic or a Lead comes first only while
    one waits.
    """

    ASKED_TO_STOP = "asked_to_stop"
    URGENT_NEW_TOPIC = "urgent_new_topic"
    OVERWHELMED = "overwhelmed"
    PROMISED_TOPIC_FIRST = "promised_topic_first"
    LEAD_FIRST = "lead_first"


class LeaveReason(StrEnum):
    """The only reasons the Director may go Casual while on a Journey (grill Q16).

    A reply to Zeph's Journey talk (asking what Zeph meant, answering,
    adding to the same story) is none of these, so it stays on the Journey.
    """

    ASKED_TO_STOP = "asked_to_stop"
    NOT_NOW = "not_now"
    SAID_NO = "said_no"
    LEAVING = "leaving"
    URGENT_NEW_TOPIC = "urgent_new_topic"
    STRONG_NEW_MOMENT = "strong_new_moment"
    LEAD_WAITING = "lead_waiting"


class KnowledgeRuleOutcome(StrEnum):
    """How an Understand Stage Plan met the knowledge rule (ADR-0051).

    A plan whose Move explains must be built on a knowledge item. `OK`: the
    first plan held to it. `RETRIED`: the planner was asked once more and
    that plan held to it. `WEB`: still no item, so the plan was built on one
    web source. `FALLBACK`: nothing usable, so the reply explains nothing.
    """

    OK = "ok"
    RETRIED = "retried"
    WEB = "web"
    FALLBACK = "fallback"


@dataclass(frozen=True)
class StagePlanForm:
    """What a Stage Planner decided for one reply on a Journey's step.

    Attributes:
        step_aim: What this reply says or asks toward the step's goal.
        read: The Read about the Formulation to give in the reply as Zeph's
            view; "" for none.
        knowledge: The knowledge version IDs picked, in order.
        lead_move: The name of the Move the reply leads with; None for none.
        support_move: The name of the Move that supports it; None for none.
        check_step_exit: Whether the Step Check should judge the step once
            the reply is sent.
        starts_now: Whether, on a Reflect or Act Journey not started yet,
            their latest message said yes to starting now, so the reply goes
            straight into the first step instead of inviting them.
        knowledge_point: The point it wants the reply to make with the
            knowledge picked, in its own words; "" for none.
        point_names_idea: Whether it said its point names an idea.
        knowledge_claims: The claims of the picked knowledge to state, when
            the User asked where an idea comes from; empty otherwise.
        not_now_reason: Why the reply holds the Journey back and goes
            Casual; None when it works on the step. Never saved: a held-back
            plan is not kept.
        asks_question: Whether the reply asks the User a question; False
            on a plan saved before this was kept.
        shares_reason: Whether, at Understand's Share, the reply says the
            possible reason after their yes (set by code from the Journey
            check, never by the planner).
        topic: What knowledge the reply would need, in a few words, when it
            explains and no item fits; "" for none.
        interprets: Whether the reply gives a reading of why they do or
            feel something, or what it means ("sounds like", "might be"),
            whatever its Move; such a reading explains, so it needs a
            knowledge item (ADR-0051).
        knowledge_rule: How the plan met the knowledge rule on an Understand
            Journey; None when the rule wasn't applied.
        web_source_url: The address of the web source the plan was built
            on, when no knowledge item fit; None for none.
        question: The Journey question it plans, in words; "" for none.
        question_now: Whether this reply asks the question; False when it
            is queued for a later reply.
        question_why: Why Zeph wants to know, and for a queued one why it
            waits; "" for none.
        queued_question: The number of the queued Journey question, as
            listed, that this reply asks; None for a new one. Never saved.
        question_id: The Journey question kept for it (set by code); None
            for none.
    """

    step_aim: str
    read: str = ""
    knowledge: tuple[UUID, ...] = ()
    lead_move: str | None = None
    support_move: str | None = None
    check_step_exit: bool = False
    starts_now: bool = False
    knowledge_point: str = ""
    point_names_idea: bool = False
    knowledge_claims: tuple[ChosenClaim, ...] = ()
    not_now_reason: NotNowReason | None = None
    asks_question: bool = False
    shares_reason: bool = False
    topic: str = ""
    interprets: bool = False
    knowledge_rule: "KnowledgeRuleOutcome | None" = None
    web_source_url: str | None = None
    question: str = ""
    question_now: bool = False
    question_why: str = ""
    queued_question: int | None = None
    question_id: UUID | None = None


@dataclass(frozen=True)
class TheirYes:
    """The User's yes to hearing the possible reason, found in their messages.

    Attributes:
        quote: Their yes, word for word.
        context: The exchange around it and the note.
    """

    quote: str
    context: EvidenceContext


@dataclass(frozen=True)
class StagePlan:
    """A Stage Planner's form for one reply, kept with its Journey.

    The next Stage Planner call on the same Journey sees the earlier ones,
    across Conversations.

    Attributes:
        id: Our ID for it.
        user_id: The User answered.
        journey_id: The Journey it works on.
        conversation_id: The Conversation the Message is in; None once
            Message Retention deleted it.
        message_id: The Message's newest text; None once Message Retention
            deleted it. The form outlives it, as Journey state.
        step: The step it planned for.
        form: What it decided.
        made_at: When it was made.
    """

    id: UUID
    user_id: UUID
    journey_id: UUID
    conversation_id: UUID | None
    message_id: UUID | None
    step: JourneyStepName
    form: StagePlanForm
    made_at: datetime


class StepCheckResult(StrEnum):
    """What a Step Check judged about a step, by its Exit criteria."""

    REACHED = "reached"
    NOT_REACHED = "not_reached"
    RECOGNISED = "recognised"
    REVISED = "revised"
    REJECTED = "rejected"
    SKIPPED = "skipped"
    PART_OF_LIFE = "part_of_life"
    NEEDS_ADJUSTING = "needs_adjusting"
    NOT_WORKING = "not_working"
    UNSURE = "unsure"


class RecognitionPoint(StrEnum):
    """One of the three things a User shows before a Formulation is recognised."""

    UNDERSTANDS = "understands"
    RECOGNISES = "recognises"
    CONNECTS = "connects"


@dataclass(frozen=True)
class RecognitionPointMet:
    """A Recognition point the User met, in their own words.

    The context is a copy, so it outlives Message Retention; it goes with
    its Formulation, Delete My Data and Account Deletion.

    Attributes:
        id: Its ID.
        user_id: The User who met it.
        formulation_id: The Formulation it is about.
        conversation_id: The Conversation it was said in; None once that
            is gone.
        point: Which point it is.
        quote: The User's words, word for word.
        context: The exchange around the quote and the note on what it
            shows.
        met_at: When it was kept.
    """

    id: UUID
    user_id: UUID
    formulation_id: UUID
    conversation_id: UUID | None
    point: RecognitionPoint
    quote: str
    context: EvidenceContext
    met_at: datetime


@dataclass(frozen=True)
class Reflection:
    """What a User said they now see about a Pattern, in their own words.

    Kept when a Reflect Journey's "What I see now" step is reached, one per
    Journey. User Memory: the User sees and deletes it; Admins see only a
    count. It stays when its Journey is deleted.

    Attributes:
        id: Our ID for the Reflection.
        user_id: The User whose words they are.
        journey_id: The Journey it came from; None once that is deleted.
        text: What they said, word for word.
        created_at: When it was kept.
    """

    id: UUID
    user_id: UUID
    journey_id: UUID | None
    text: str
    created_at: datetime


class ChangePlanStatus(StrEnum):
    """Where a Change Plan stands."""

    ACTIVE = "active"
    COMPLETED = "completed"


class ReviewResult(StrEnum):
    """How an Act Review was judged, by meaning (GRILL D17)."""

    PART_OF_LIFE = "part_of_life"
    NEEDS_ADJUSTING = "needs_adjusting"
    NOT_WORKING = "not_working"
    UNSURE = "unsure"


@dataclass(frozen=True)
class ChangePlanTry:
    """One try of a Change Plan's practice, and how it went.

    Attributes:
        at: When the User said how it went.
        how_it_went: What they said, in their own words; "" for nothing.
        context: The exchange around what they said and a note on what it
            shows, a copy; None for a try kept before context was, or with
            nothing said.
    """

    at: datetime
    how_it_went: str
    context: EvidenceContext | None = None


@dataclass(frozen=True)
class ChangePlan:
    """What a User wants to change and how they are going about it (Act).

    Made when an Act Journey's "Choose a change" step is reached, one per
    Journey; the later Act steps fill it in. User Memory: the User sees and
    deletes it; Admins see only a count. It stays when its Journey is
    deleted.

    Attributes:
        id: Our ID for the Change Plan.
        user_id: The User whose plan it is.
        journey_id: The Act Journey it belongs to; None once that is deleted.
        goal: What they want to be different, in their own words.
        created_at: When it was made.
        updated_at: When it last changed.
        practice_version_id: The knowledge version of the practice they
            chose; None until they choose one.
        practice_name: That practice's name; "" for none.
        plan_when: When they will do it, as agreed; "" until planned.
        plan_where: Where they will do it; "" until planned.
        plan_how_often: How often they will do it; "" until planned.
        follow_up_times: The times Zeph follows up on each try, in UTC.
        review_at: When the Review is due; None until planned.
        tries: Each try they told Zeph about, oldest first.
        review_result: How the latest Review was judged; None before one.
        status: Active, or completed once it became part of their life.
        goal_context: The exchange around the goal and a note on what it
            shows, a copy; None for a goal kept before context was.
    """

    id: UUID
    user_id: UUID
    journey_id: UUID | None
    goal: str
    created_at: datetime
    updated_at: datetime
    practice_version_id: UUID | None = None
    practice_name: str = ""
    plan_when: str = ""
    plan_where: str = ""
    plan_how_often: str = ""
    follow_up_times: tuple[datetime, ...] = ()
    review_at: datetime | None = None
    tries: tuple[ChangePlanTry, ...] = ()
    review_result: ReviewResult | None = None
    status: ChangePlanStatus = ChangePlanStatus.ACTIVE
    goal_context: EvidenceContext | None = None


@dataclass(frozen=True)
class JourneyAsk:
    """A Journey Step raised in a Conversation, kept for the weekly cap.

    Attributes:
        journey_step_id: The step raised.
        conversation_id: The Conversation it was raised in.
        asked_at: When it was first raised there.
        raised_by: Who raised it.
        starts_journey: Whether Zeph raised it on its own on a Journey not
            started yet; only these count toward the weekly cap.
    """

    journey_step_id: UUID
    conversation_id: UUID
    asked_at: datetime
    raised_by: JourneyAskRaiser
    starts_journey: bool = False


@dataclass(frozen=True)
class JourneyFollowUp:
    """A Journey Follow-up: Zeph coming back to a step at the time the User agreed.

    Not a Check-in: it counts toward no Check-in limit. User Memory: Admins
    never see what it covered or said.

    Attributes:
        id: Our ID for it.
        user_id: The User it went to.
        journey_step_id: The step it was for; None once that step is gone.
        covered: What it was about, e.g. "Reflect, step Meaning, on the
            possible reason: ...", so later Check-ins don't ask it again.
        decided_at: When it was sent, or woven into a reply.
        message: What was sent on its own; None when it was woven in.
        woven_in: Whether a reply mid-Conversation brought it up instead of a
            message of its own.
        conversation_id: The Conversation it was woven into, or that answers
            it; None until then.
        replied_at: When the User replied to one sent on its own; None until
            then.
        curiosity_id: The Promised Topic it was for, sent at the time the
            User named; None for a Journey step's, and once that Curiosity
            is gone.
    """

    id: UUID
    user_id: UUID
    journey_step_id: UUID | None
    covered: str
    decided_at: datetime
    message: str | None = None
    woven_in: bool = False
    conversation_id: UUID | None = None
    replied_at: datetime | None = None
    curiosity_id: UUID | None = None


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
    JOURNEY_FOLLOW_UP = "journey_follow_up"


class ModelStep(StrEnum):
    """Which step of the Companion's work a model call was for."""

    SAFEGUARD = "safeguard"
    UNDERSTANDING = "understanding"
    CONVERSATION_DIRECTOR = "conversation_director"
    CASUAL_PLANNER = "casual_planner"
    GAP_MATCH = "gap_match"
    UNDERSTAND_STAGE_PLANNER = "understand_stage_planner"
    REFLECT_STAGE_PLANNER = "reflect_stage_planner"
    ACT_STAGE_PLANNER = "act_stage_planner"
    STEP_CHECK = "step_check"
    JOURNEY_CHECK = "journey_check"
    KNOWLEDGE_FIT_CHECK = "knowledge_fit_check"
    REPLY = "reply"
    PHOTO = "photo"
    CHECK_IN = "check_in"
    CONVERSATION_END = "conversation_end"
    LIFE_THREADS = "life_threads"
    LIFE_MAP = "life_map"
    OBSERVATIONS = "observations"
    PATTERNS = "patterns"
    FORMULATIONS = "formulations"
    FORMULATION_AT_ONCE = "formulation_at_once"
    CURIOSITIES = "curiosities"
    JOURNEY_JUDGING = "journey_judging"
    JOURNEY_FOLLOW_UP = "journey_follow_up"
    MOVE_OUTCOMES = "move_outcomes"
    CURIOSITY_ASKED_CHECK = "curiosity_asked_check"
    SETTINGS_CLAIM_CHECK = "settings_claim_check"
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
    fallback the reply followed: low, cause known, no distress.

    Attributes:
        intensity: How strongly the User seemed to feel their mood.
        cause_known: Whether the Companion knew why they felt that way.
        distress: How much pain they seemed to be in.
        past_look_ups: How many phrases older Summaries were searched with.
    """

    intensity: MoodIntensity
    cause_known: bool
    distress: Distress
    past_look_ups: int


@dataclass(frozen=True)
class LearningAimShape:
    """The shape of a Casual Plan's Learning Aim. Never any words.

    Attributes:
        source: Where the aim came from.
        status: How far it has got.
        changed: Whether it changed in this reply.
        brushed_off: Whether it changed because the User brushed it off.
        learned: How many things Zeph has learned toward it.
        missing: How many things Zeph still wants to learn.
        purpose: Why Zeph holds it; None for none, or on a shape saved
            before this was recorded.
    """

    source: LearningAimSource
    status: LearningAimStatus
    changed: bool
    brushed_off: bool
    learned: int
    missing: int
    purpose: LearningAimPurpose | None = None


@dataclass(frozen=True)
class CasualPlanShape:
    """The shape of a Casual Plan, kept for every User. Never any words.

    When the Casual Planner call failed or couldn't be read, it is the fallback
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
        curiosities_offered: How many Curiosities it could ask; 0 when the
            Need it picked never asks one. None on a shape saved before
            this was recorded.
        curiosity_asked: Whether the reply was to ask a Curiosity and, once
            it is sent, whether the asked check found it did; None on
            a shape saved before this was recorded.
        learning_aim: The shape of the Learning Aim it held; None when it
            held none, or on a shape saved before this was recorded.
        opening: Whether the reply took an Opening, or why not (the reason,
            or held back without a valid reason); None when the plan didn't
            say, or on a shape saved before this was recorded.
        lead: What the reply does with the chat's open Lead ("ask",
            "reflect" or the reason it waits); None when no Lead is open.
        lead_held_back_without_reason: Whether the Lead was held back
            without a valid reason, even after the planner was asked once
            more.
        promised_topic: What the reply does with the waiting Promised
            Topic; None when none waits.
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
    curiosities_offered: int | None = None
    curiosity_asked: bool | None = None
    learning_aim: LearningAimShape | None = None
    opening: OpeningCall | None = None
    lead: str | None = None
    lead_held_back_without_reason: bool = False
    promised_topic: str | None = None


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
class StagePlanShape:
    """The shape of a Stage Plan's question, kept for every User. Never any words.

    Attributes:
        asked_a_question: Whether the planner's plan asked the User a
            question.
        asked_again: Whether the planner was asked once more because its
            plan made two question-led replies in a row on the Journey; that
            rule was removed in journey-manager issue 05, so newer calls are
            always False.
        told_to_ask_nothing: Whether it still asked, so the Reply Brief told
            the reply to ask nothing; always False since that issue.
        knowledge_rule: How the plan met the knowledge rule; None on a call
            logged before the rule.
    """

    asked_a_question: bool
    asked_again: bool
    told_to_ask_nothing: bool
    knowledge_rule: "KnowledgeRuleOutcome | None" = None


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
        casual_plan_shape: The shape of the Casual Plan it made, kept for
            every User; None for other steps.
        curiosity_keeping_shape: How many Curiosities a Curiosity keeping
            call's Conversation end wrote from Learning Aims and how many
            aims it skipped as brushed off, kept for every User; None for
            other steps.
        stage_plan_shape: Whether an Understand Stage Plan asked a question
            and whether its planner was asked again, kept for every User;
            None for other steps.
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
    casual_plan_shape: CasualPlanShape | None = None
    curiosity_keeping_shape: CuriosityKeepingShape | None = None
    stage_plan_shape: StagePlanShape | None = None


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
        tier: The User's Tier: their own if an Admin set one, otherwise
            everyone's.
    """

    user: User
    local_now: datetime
    today: date
    features: tuple[FeatureStatus, ...]
    settings: PlatformSettings
    trace: ModelCallTrace
    tier: Tier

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
