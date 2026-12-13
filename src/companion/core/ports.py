from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from companion.core.models import (
    AccountIdentity,
    AssessedObservation,
    CasualPlan,
    CasualPlanShape,
    ChangePlan,
    ChannelSticker,
    ChatLine,
    CheckIn,
    CheckInKind,
    CheckInKindDetails,
    CheckInKindOverview,
    CheckInLogEntry,
    CheckInNowRequest,
    CheckInShape,
    ConnectionToken,
    Conversation,
    ConversationMessage,
    CopySeedSlot,
    CopySlot,
    Curiosity,
    CuriosityChanges,
    CuriosityKeepingShape,
    DailyUsage,
    DaySummary,
    DirectAskRecord,
    DirectionRecord,
    EveryoneTier,
    Feature,
    FeatureSwitch,
    Formulation,
    FormulationChanges,
    FormulationEvidence,
    GapNote,
    Helpline,
    HelplineDetails,
    HowItLanded,
    Journey,
    JourneyAsk,
    JourneyFollowUp,
    JourneyMemory,
    JourneyQuestion,
    JourneyStage,
    KnowledgeEntry,
    KnowledgeLinkKind,
    KnowledgeOffered,
    KnowledgeType,
    LibrarySticker,
    LifeArea,
    LifeAreaDetails,
    LifeMapArea,
    LifeThread,
    LifeThreadToSave,
    MatchingWords,
    MemoryCategory,
    MemoryCategoryDetails,
    MemoryCategoryOverview,
    MemoryChanges,
    MemoryItem,
    ModelAnswer,
    ModelCall,
    ModelCallTraceDetails,
    ModelCallTraceOverview,
    ModelStep,
    Move,
    MoveDetails,
    MoveOutcome,
    MoveOutcomeToSave,
    Need,
    NeedDetails,
    NextDueTimeChange,
    Observation,
    ObservationToSave,
    OwnTier,
    Pattern,
    PatternEvidence,
    PatternObservation,
    PatternToSave,
    PersonalSticker,
    PhotoImage,
    PlatformSettings,
    RecognitionPointMet,
    Reflection,
    RiskType,
    SafeguardEvent,
    SafeguardEventOverview,
    SharedPhoto,
    StagePlan,
    StagePlanShape,
    StickerImage,
    StoredSetting,
    SupportingObservation,
    TelegramConnection,
    Tier,
    Understanding,
    UnderstandingShape,
    User,
    UserOverview,
    UserPage,
    UserPortrait,
    WebSearchResult,
)


class Clock(Protocol):
    """Tells the current time."""

    def now(self) -> datetime:
        """Return the current time.

        Returns:
            The current time, timezone-aware in UTC.
        """
        ...

    def sleep(self, seconds: float) -> None:
        """Wait before carrying on.

        Args:
            seconds: How long to wait.
        """
        ...


class Scheduler(Protocol):
    """Runs due work over and over, a tick at a time, while the backend is up."""

    def start(self, tick: Callable[[], None]) -> None:
        """Start running the tick every so often.

        Args:
            tick: The work to run on each tick.
        """
        ...

    def stop(self) -> None:
        """Stop running ticks."""
        ...


class Timer(Protocol):
    """Runs work once after a wait, in the background."""

    def start(self, key: str, seconds: float, work: Callable[[], None]) -> None:
        """Run work after a wait; starting the same key again restarts its wait.

        Args:
            key: Names the wait, so a later start can restart it.
            seconds: How long to wait.
            work: What to run when the wait ends.
        """
        ...


class UserWorkQueue(Protocol):
    """Runs Users' chat work in the background, each User's in order.

    Work added under the same key runs one piece at a time, in the order it
    was added. Work under different keys runs side by side, up to the
    queue's limit of pieces running at once. A piece that fails is logged,
    and later work under its key still runs.
    """

    def add(self, key: str, work: Callable[[], None]) -> None:
        """Add a piece of work to the end of a key's line, and return at once.

        Args:
            key: Names one line of a User's work, e.g. their texts to check.
            work: What to run when its turn comes.
        """
        ...


class MessageRefusedError(Exception):
    """Raised when the chat channel clearly refused a message, so it never arrived."""


class ChatBlockedError(Exception):
    """Raised when the chat channel can't reach the person, e.g. they blocked us."""


class ChatChannel(Protocol):
    """Sends messages to people on the chat channel (Telegram for the MVP)."""

    def send_text(
        self, chat_id: int, text: str, reply_to_message_id: int | None = None
    ) -> int | None:
        """Send one text message, optionally as a reply to an earlier one.

        A reply whose earlier message can't be found is sent on its own.

        Args:
            chat_id: The chat to send to.
            text: The message text.
            reply_to_message_id: The chat channel's ID of the message it replies
                to; None to send it on its own.

        Returns:
            The chat channel's ID for the sent message, so a reaction on it
            can be matched; None if not known.

        Raises:
            ChatBlockedError: If it can't reach the person, e.g. they blocked us.
            MessageRefusedError: If the chat channel clearly refused it.
            Exception: Any other failure, such as a timeout; the message may
                or may not have arrived.
        """
        ...

    def show_typing(self, chat_id: int) -> None:
        """Show that the Companion is typing.

        Args:
            chat_id: The chat to show it in.
        """
        ...

    def send_sticker(self, chat_id: int, file_id: str) -> None:
        """Send one sticker.

        Args:
            chat_id: The chat to send to.
            file_id: The sticker's file ID.
        """
        ...

    def react(self, chat_id: int, message_id: int, emoji: str) -> None:
        """Put an emoji reaction on a message someone sent.

        Args:
            chat_id: The chat the message is in.
            message_id: The message's ID.
            emoji: The reaction.
        """
        ...

    def send_photo(self, chat_id: int, file_id: str) -> None:
        """Send one photo the chat channel already has, by its file ID.

        Args:
            chat_id: The chat to send to.
            file_id: The photo's file ID.

        Raises:
            Exception: If the chat channel refuses the photo.
        """
        ...

    def get_sticker_set(self, name: str) -> list[ChannelSticker] | None:
        """Look up every sticker in a sticker set.

        Args:
            name: The set's name.

        Returns:
            Its stickers in order, or None if there is no such set.
        """
        ...

    def get_sticker_image(self, file_id: str) -> StickerImage | None:
        """Download an image of a sticker.

        Args:
            file_id: The image's file ID.

        Returns:
            The image, or None if it isn't one a browser can show.
        """
        ...

    def download_photo(self, file_id: str) -> PhotoImage:
        """Download a photo someone sent.

        Args:
            file_id: The photo's file ID.

        Returns:
            The photo's image.

        Raises:
            Exception: If it can't be downloaded or isn't a JPEG, PNG or WebP
                image.
        """
        ...


@dataclass(frozen=True)
class ChatTool:
    """A tool the chat model may call while writing a reply.

    Attributes:
        name: The tool's name, e.g. "web_search".
        description: When and how to use it, as the model is told.
        parameters: JSON Schema of the arguments it takes.
        run: Runs the tool with the model's arguments and returns what the
            model is told back; it never raises.
    """

    name: str
    description: str
    parameters: dict[str, Any]
    run: Callable[[dict[str, Any]], str]


class ChatModel(Protocol):
    """Generates the Companion's words with a large language model."""

    def generate(
        self,
        model: str,
        thinking: bool,
        instructions: str,
        history: list[ChatLine],
        tools: Sequence[ChatTool] = (),
        message_instructions: str = "",
        retry_count: int = 0,
    ) -> ModelAnswer:
        """Generate the next reply, calling tools first if the model wants to.

        A model that can't do the thinking asked for does the closest it can
        and logs a warning; it never fails for it.

        A request that fails with a timeout, a connection error, a 429 or a
        5xx is tried again up to `retry_count` times, with a short pause;
        any other failure is raised at once.

        The model reads `instructions` and then `message_instructions` as one
        text (see `join_instructions`). They are given apart so a provider's
        prompt cache can keep `instructions`, which stay the same from call
        to call, and read them back on the next call.

        Args:
            model: The model to use, e.g. "deepseek/deepseek-v4.1-flash-1017".
            thinking: Whether the model should think before it answers.
            instructions: What the model should be and do (Persona and
                prompt): the part that stays the same from call to call.
            history: The Conversation so far, oldest first.
            tools: The tools the model may call; none by default.
            message_instructions: The instructions made for this one call,
                read after `instructions`; "" by default.
            retry_count: How many more times a failed request is tried; none
                by default.

        Returns:
            The reply text and the tokens it took.
        """
        ...


class PhotoViewer(Protocol):
    """Looks at a photo with a model that can see images."""

    def look(
        self, model: str, thinking: bool, instructions: str, photo: PhotoImage
    ) -> ModelAnswer:
        """Look at a photo and write what the instructions ask for.

        A model that can't do the thinking asked for does the closest it can
        and logs a warning; it never fails for it.

        Args:
            model: The model to use, e.g. "deepseek/deepseek-v4.1-flash-1017".
            thinking: Whether the model should think before it answers.
            instructions: What to write about the photo.
            photo: The photo's image.

        Returns:
            The text and the tokens it took.

        Raises:
            Exception: If the model can't be reached or fails.
        """
        ...


class WebSearch(Protocol):
    """Searches the web and reads web pages."""

    def search(self, query: str) -> list[WebSearchResult]:
        """Search the web.

        Args:
            query: What to search for.

        Returns:
            The best results, best first.
        """
        ...

    def fetch_page(self, url: str) -> str:
        """Read the text of a web page.

        Args:
            url: The page's address.

        Returns:
            The page's text, or "" if it could not be read.
        """
        ...


class Embedder(Protocol):
    """Turns text into embeddings, so similar texts can be found."""

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        """Embed pieces of knowledge to be searched later.

        Args:
            texts: The pieces' texts.

        Returns:
            One embedding per text, in the same order.
        """
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed a message to search knowledge with.

        Args:
            text: The message.

        Returns:
            Its embedding.
        """
        ...


class AuthVerifier(Protocol):
    """Turns a Dashboard request token into an account identity."""

    def verify(self, token: str) -> AccountIdentity | None:
        """Check a bearer token.

        Args:
            token: The bearer token from the request.

        Returns:
            The account identity, or None if the token is not valid.
        """
        ...


class AuthAccounts(Protocol):
    """Manages accounts at the auth provider."""

    def delete_account(self, auth_id: str) -> None:
        """Delete an account at the auth provider, so it can't sign in again.

        Args:
            auth_id: The auth provider's account ID.
        """
        ...


class UserRepository(Protocol):
    """Stores Users."""

    def get(self, user_id: UUID) -> User | None:
        """Find a User by our ID.

        Args:
            user_id: The User's ID.

        Returns:
            The User, or None if there is none.
        """
        ...

    def get_many(self, user_ids: Sequence[UUID]) -> list[User]:
        """Find many Users by our IDs, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            The Users found, in the order of the IDs given.
        """
        ...

    def get_by_auth_id(self, auth_id: str) -> User | None:
        """Find a User by the auth provider's account ID.

        Args:
            auth_id: The auth provider's account ID.

        Returns:
            The User, or None if there is none.
        """
        ...

    def add(self, user: User) -> User:
        """Save a new User, or return the existing one with the same auth ID.

        Args:
            user: The User to save.

        Returns:
            The saved User.
        """
        ...

    def update(self, user: User) -> User:
        """Save changes to an existing User's profile and preferences.

        Args:
            user: The User with their new values.

        Returns:
            The saved User.
        """
        ...

    def list_overviews(self) -> list[UserOverview]:
        """List every User with their activity counts, newest sign-up first.

        Returns:
            One overview per User.
        """
        ...

    def count_admins(self) -> int:
        """Count the Users who are Admins.

        Returns:
            How many Admins there are.
        """
        ...

    def promote_to_admin(self, user_id: UUID) -> User:
        """Make a User an Admin.

        Args:
            user_id: The User's ID.

        Returns:
            The saved User.
        """
        ...

    def demote_to_user(self, user_id: UUID) -> User:
        """Make an Admin a plain User.

        Args:
            user_id: The Admin's ID.

        Returns:
            The saved User.
        """
        ...

    def delete(self, user_id: UUID) -> bool:
        """Delete a User: their profile and settings.

        Args:
            user_id: The User's ID.

        Returns:
            True if they were deleted; False if there was no such User.
        """
        ...


class PendingAuthAccountDeletionRepository(Protocol):
    """Stores the auth provider accounts still to delete, by auth ID only."""

    def add(self, auth_id: str, added_at: datetime) -> None:
        """Note an auth provider account as still to delete.

        Adding one already on the list changes nothing.

        Args:
            auth_id: The auth provider's account ID.
            added_at: When it was added.
        """
        ...

    def list_auth_ids(self) -> list[str]:
        """List the auth IDs of the accounts still to delete, oldest first.

        Returns:
            The auth IDs.
        """
        ...

    def complete(self, auth_id: str) -> None:
        """Take an account off the list, once it is deleted at the auth provider.

        Args:
            auth_id: The auth provider's account ID.
        """
        ...


class TelegramConnectionRepository(Protocol):
    """Stores Telegram Connections."""

    def get_by_user(self, user_id: UUID) -> TelegramConnection | None:
        """Find a User's Telegram Connection.

        Args:
            user_id: The User's ID.

        Returns:
            The connection, or None if the User has none.
        """
        ...

    def list_for_users(
        self, user_ids: Sequence[UUID]
    ) -> dict[UUID, TelegramConnection]:
        """Find many Users' Telegram Connections, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            Each User's connection; a User with none is left out.
        """
        ...

    def get_by_telegram_user(self, telegram_user_id: int) -> TelegramConnection | None:
        """Find the Telegram Connection for a Telegram account.

        Args:
            telegram_user_id: The Telegram account's ID.

        Returns:
            The connection, or None if the account is not connected.
        """
        ...

    def save(self, connection: TelegramConnection) -> None:
        """Save a User's Telegram Connection, replacing any they had.

        Args:
            connection: The connection to save.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Telegram Connection.

        Args:
            user_id: The User's ID.
        """
        ...


class ConnectionTokenRepository(Protocol):
    """Stores connection tokens."""

    def add(self, token: ConnectionToken) -> None:
        """Save a new connection token.

        Args:
            token: The token to save.
        """
        ...

    def get(self, token: str) -> ConnectionToken | None:
        """Find a connection token by its code.

        Args:
            token: The code.

        Returns:
            The token, or None if there is none.
        """
        ...

    def get_latest_for_user(self, user_id: UUID) -> ConnectionToken | None:
        """Find the newest connection token a User asked for.

        Args:
            user_id: The User's ID.

        Returns:
            The newest token, or None if the User has never asked for one.
        """
        ...

    def claim(self, token: str, used_at: datetime) -> bool:
        """Mark a token used, in one step, only if it is still active.

        Args:
            token: The code.
            used_at: When it is being used.

        Returns:
            True if this call claimed the token; False if it was already used,
            refused or expired, so two requests can never both use one token.
        """
        ...

    def mark_rejected(self, token: str, rejected_at: datetime) -> None:
        """Record that a token was refused because the Telegram account is taken.

        Args:
            token: The code.
            rejected_at: When it was refused.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every connection token of a User's.

        Args:
            user_id: The User's ID.
        """
        ...


class ConversationRepository(Protocol):
    """Stores Conversations and their messages."""

    def get_latest_for_user(self, user_id: UUID) -> Conversation | None:
        """Find a User's newest Conversation.

        Args:
            user_id: The User's ID.

        Returns:
            The newest Conversation, or None if the User has never had one.
        """
        ...

    def list_latest_for_users(
        self, user_ids: Sequence[UUID]
    ) -> dict[UUID, Conversation]:
        """Find many Users' newest Conversations, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            Each User's newest Conversation; a User who never had one is
            left out.
        """
        ...

    def count_started_since(
        self, user_id: UUID, since: datetime, except_conversation_id: UUID
    ) -> int:
        """Count a User's Conversations started after a time, but for one.

        Args:
            user_id: The User's ID.
            since: The time; Conversations started at it or before are left
                out.
            except_conversation_id: A Conversation never counted: the one
                being answered.

        Returns:
            How many there are.
        """
        ...

    def add(self, conversation: Conversation) -> None:
        """Save a new Conversation.

        Args:
            conversation: The Conversation to save.
        """
        ...

    def add_message(self, message: ConversationMessage) -> None:
        """Save a message and make it the Conversation's newest message.

        Args:
            message: The message to save.
        """
        ...

    def add_message_if_open(self, message: ConversationMessage) -> bool:
        """Save a message, but only if its Conversation has not been ended.

        The check and the save must happen as one step, so a Conversation
        being ended at the same time either takes the message in first or
        refuses it.

        Args:
            message: The message to save.

        Returns:
            True if it was saved; False if the Conversation was ended.
        """
        ...

    def list_messages(self, conversation_id: UUID) -> list[ConversationMessage]:
        """List a Conversation's messages, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The messages.
        """
        ...

    def list_user_messages_between(
        self, user_id: UUID, start: datetime, end: datetime | None = None
    ) -> list[ConversationMessage]:
        """List every message a User and the Companion sent in a span of time.

        Messages from every one of the User's Conversations are listed
        together, in one query.

        Args:
            user_id: The User's ID.
            start: The earliest time sent, included.
            end: The latest time sent, left out; None for no end.

        Returns:
            The messages, in the order they were saved.
        """
        ...

    def list_started_between(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> list[Conversation]:
        """List a User's Conversations that started in a span of time.

        Args:
            user_id: The User's ID.
            start: The earliest start, included.
            end: The latest start, left out.

        Returns:
            The Conversations, oldest first.
        """
        ...

    def end_quiet(self, quiet_since: datetime, ended_at: datetime) -> None:
        """End every open Conversation with no message since a given time.

        Args:
            quiet_since: Conversations whose newest message is at or before
                this time are ended.
            ended_at: When they are being ended.
        """
        ...

    def list_ended_unprocessed(self) -> list[Conversation]:
        """List ended Conversations not yet processed, oldest first.

        Returns:
            The Conversations.
        """
        ...

    def list_to_backfill(self, user_id: UUID) -> list[Conversation]:
        """List a User's Conversations awaiting the Intelligence backfill.

        Args:
            user_id: The User's ID.

        Returns:
            The Conversations, oldest first.
        """
        ...

    def mark_backfilled(self, conversation_id: UUID) -> None:
        """Clear a Conversation's Intelligence backfill mark.

        Args:
            conversation_id: The Conversation the backfill has taken.
        """
        ...

    def users_awaiting_backfill(self) -> set[UUID]:
        """Find the Users with a Conversation still awaiting the Intelligence backfill.

        Returns:
            Their IDs.
        """
        ...

    def delete_messages_sent_before(self, cutoff: datetime) -> None:
        """Delete every message sent before a time; Conversations stay.

        Args:
            cutoff: Messages sent before this are deleted.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Conversations and their messages.

        Args:
            user_id: The User's ID.
        """
        ...


class MemoryCategoryRepository(Protocol):
    """Stores Memory Categories."""

    def list_all(self) -> list[MemoryCategory]:
        """List every Memory Category, archived ones included, in sort order.

        Returns:
            The categories.
        """
        ...

    def list_overviews(self) -> list[MemoryCategoryOverview]:
        """List every Memory Category with its Memory Item count, in sort order.

        Returns:
            The categories, archived ones included.
        """
        ...

    def get(self, category_id: UUID) -> MemoryCategory | None:
        """Find a Memory Category.

        Args:
            category_id: The category's ID.

        Returns:
            The category, or None if there is none.
        """
        ...

    def add(self, details: MemoryCategoryDetails) -> MemoryCategory:
        """Save a new, active Memory Category last in the list.

        Args:
            details: Its name, description and "always include".

        Returns:
            The saved category.
        """
        ...

    def update(self, category: MemoryCategory) -> MemoryCategory:
        """Save a Memory Category's name, description and flags.

        Args:
            category: The category with its new values.

        Returns:
            The saved category.
        """
        ...


class NameTakenError(Exception):
    """Raised when a save would give a second Move or Need the same name."""


class NeedRepository(Protocol):
    """Stores Needs, each with the Moves it rules out."""

    def list_all(self) -> list[Need]:
        """List every Need in sort order.

        Returns:
            The Needs.
        """
        ...

    def get(self, need_id: UUID) -> Need | None:
        """Find one Need.

        Args:
            need_id: The Need's ID.

        Returns:
            The Need, or None if there is no such Need.
        """
        ...

    def add(self, details: NeedDetails) -> Need:
        """Add a Need last in the list; it is never the fallback.

        Args:
            details: Its name, when it fits, how to reply and the Moves it
                rules out.

        Returns:
            The saved Need.

        Raises:
            NameTakenError: If another Need already has the name.
        """
        ...

    def update(self, need_id: UUID, details: NeedDetails) -> Need:
        """Save a Need's name, when it fits, how to reply and ruled-out Moves.

        Args:
            need_id: The Need's ID.
            details: Its new values.

        Returns:
            The saved Need.

        Raises:
            NameTakenError: If another Need already has the name.
        """
        ...

    def delete(self, need_id: UUID) -> None:
        """Remove a Need.

        Args:
            need_id: The Need's ID.
        """
        ...

    def set_sort_orders(self, sort_orders: Mapping[UUID, int]) -> None:
        """Save new sort orders for several Needs in one step.

        Args:
            sort_orders: The new sort order for each Need ID.
        """
        ...


class MoveRepository(Protocol):
    """Stores Moves."""

    def list_all(self) -> list[Move]:
        """List every Move in sort order.

        Returns:
            The Moves.
        """
        ...

    def get(self, move_id: UUID) -> Move | None:
        """Find one Move.

        Args:
            move_id: The Move's ID.

        Returns:
            The Move, or None if there is no such Move.
        """
        ...

    def add(self, details: MoveDetails) -> Move:
        """Add a Move last in the list.

        Args:
            details: Its name, when it fits, how to do it and needed Feature.

        Returns:
            The saved Move.

        Raises:
            NameTakenError: If another Move already has the name, ignoring case.
        """
        ...

    def update(self, move_id: UUID, details: MoveDetails) -> Move:
        """Save a Move's name, when it fits, how to do it and needed Feature.

        Args:
            move_id: The Move's ID.
            details: Its new values.

        Returns:
            The saved Move.

        Raises:
            NameTakenError: If another Move already has the name, ignoring case.
        """
        ...

    def delete(self, move_id: UUID) -> None:
        """Remove a Move, and with it every Need's rule-out of it.

        Args:
            move_id: The Move's ID.
        """
        ...

    def set_sort_orders(self, sort_orders: Mapping[UUID, int]) -> None:
        """Save new sort orders for several Moves in one step.

        Args:
            sort_orders: The new sort order for each Move ID.
        """
        ...


class UnderstandingRepository(Protocol):
    """Stores the Understanding made for each answered Message."""

    def add(self, understanding: Understanding) -> None:
        """Save an Understanding.

        Args:
            understanding: The Understanding to save.
        """
        ...

    def delete(self, understanding_id: UUID) -> None:
        """Delete one Understanding, which a dropped reply saved.

        Args:
            understanding_id: Its ID.
        """
        ...

    def list_for_conversation(self, conversation_id: UUID) -> list[Understanding]:
        """List a Conversation's Understandings, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Understandings.
        """
        ...


class DirectionRepository(Protocol):
    """Stores the Direction record made for each answered Message."""

    def add(self, record: DirectionRecord) -> None:
        """Save a Direction record.

        Args:
            record: The record to save.
        """
        ...

    def list_for_conversation(self, conversation_id: UUID) -> list[DirectionRecord]:
        """List a Conversation's Direction records, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The records.
        """
        ...

    def replace(self, record: DirectionRecord) -> None:
        """Save a changed Direction record over the one with its ID.

        Args:
            record: The record as it now stands.
        """
        ...

    def delete(self, record_id: UUID) -> None:
        """Delete one Direction record, which a dropped reply saved.

        Args:
            record_id: Its ID.
        """
        ...


class DirectAskRepository(Protocol):
    """Stores the Act Stage Planner's form for each Direct ask reply."""

    def add(self, record: DirectAskRecord) -> None:
        """Save a Direct ask record.

        Args:
            record: The record to save.
        """
        ...

    def list_for_conversation(self, conversation_id: UUID) -> list[DirectAskRecord]:
        """List a Conversation's Direct ask records, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The records.
        """
        ...


class GapNoteRepository(Protocol):
    """Stores the Gap notes the Gap Match keeps."""

    def add(self, note: GapNote) -> None:
        """Save a Gap note.

        Args:
            note: The note to save.
        """
        ...

    def list_for_conversation(self, conversation_id: UUID) -> list[GapNote]:
        """List the Gap notes kept in a Conversation, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The notes.
        """
        ...

    def list_for_journeys(self, journey_ids: Sequence[UUID]) -> list[GapNote]:
        """List the Gap notes kept on some Journeys, oldest first.

        Args:
            journey_ids: The Journeys' IDs.

        Returns:
            The notes.
        """
        ...


class JourneyMemoryRepository(Protocol):
    """Stores each Journey's memory: questions, matching words, knowledge offered."""

    def read(self, journey_id: UUID) -> JourneyMemory:
        """Read a Journey's memory.

        Args:
            journey_id: The Journey's ID.

        Returns:
            Its questions, matching words and knowledge offered, each
            oldest first.
        """
        ...

    def save_question(self, question: JourneyQuestion) -> None:
        """Save a Journey question, new or changed.

        Args:
            question: The question as it should be stored.
        """
        ...

    def add_words(self, words: Sequence[MatchingWords]) -> None:
        """Save matching words.

        Args:
            words: The words to save.
        """
        ...

    def delete_question(self, question_id: UUID) -> None:
        """Delete one Journey question, which a dropped reply saved.

        Args:
            question_id: Its ID.
        """
        ...

    def delete_words(self, word_ids: Sequence[UUID]) -> None:
        """Delete matching words, which a dropped reply saved.

        Args:
            word_ids: Their IDs.
        """
        ...

    def add_offered(self, offered: Sequence[KnowledgeOffered]) -> None:
        """Save knowledge offered in a sent reply.

        Args:
            offered: The knowledge offered.
        """
        ...

    def set_landed(self, offered_id: UUID, landed: HowItLanded) -> None:
        """Keep how a piece of knowledge offered landed.

        Args:
            offered_id: The knowledge offered.
            landed: How it landed.
        """
        ...

    def move(self, from_journey_id: UUID, to_journey_id: UUID) -> None:
        """Move one Journey's memory to another Journey.

        Args:
            from_journey_id: The Journey it was kept on.
            to_journey_id: The Journey that carries it on.
        """
        ...


class RecognitionPointRepository(Protocol):
    """Stores the Recognition points Users met, each with its context."""

    def add(self, points: Sequence[RecognitionPointMet]) -> None:
        """Save Recognition points met.

        Args:
            points: The points to save.
        """
        ...

    def list_for_formulation(self, formulation_id: UUID) -> list[RecognitionPointMet]:
        """List the Recognition points kept for a Formulation, oldest first.

        Args:
            formulation_id: The Formulation's ID.

        Returns:
            The points.
        """
        ...


class StagePlanRepository(Protocol):
    """Stores each Stage Planner's form, with its Journey."""

    def add(self, stage_plan: StagePlan) -> None:
        """Save a Stage Planner's form.

        Args:
            stage_plan: The form to save.
        """
        ...

    def delete(self, stage_plan_id: UUID) -> None:
        """Delete one Stage Planner's form, which a dropped reply saved.

        Args:
            stage_plan_id: Its ID.
        """
        ...

    def list_for_journey(self, journey_id: UUID, limit: int) -> list[StagePlan]:
        """List a Journey's latest Stage Planner forms, oldest first.

        Args:
            journey_id: The Journey's ID.
            limit: The most to list, the latest kept.

        Returns:
            The forms.
        """
        ...

    def list_for_conversation(self, conversation_id: UUID) -> list[StagePlan]:
        """List the Stage Planner forms made in a Conversation, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The forms.
        """
        ...


class CasualPlanRepository(Protocol):
    """Stores the Casual Plan made for each answered Message."""

    def add(self, casual_plan: CasualPlan) -> None:
        """Save a Casual Plan.

        Args:
            casual_plan: The Casual Plan to save.
        """
        ...

    def delete(self, casual_plan_id: UUID) -> None:
        """Delete one Casual Plan, which a dropped reply saved.

        Args:
            casual_plan_id: Its ID.
        """
        ...

    def list_for_conversation(self, conversation_id: UUID) -> list[CasualPlan]:
        """List a Conversation's Casual Plans, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Casual Plans.
        """
        ...

    def get(self, casual_plan_id: UUID) -> CasualPlan | None:
        """Read one Casual Plan.

        Args:
            casual_plan_id: The Casual Plan's ID.

        Returns:
            The Casual Plan; None if there is none with that ID.
        """
        ...


class LifeThreadRepository(Protocol):
    """Stores each User's Life Threads, found by name or by meaning."""

    def find_reminded(
        self,
        user_id: UUID,
        named: Sequence[str],
        embedding: list[float] | None,
        min_closeness: float,
        limit: int,
    ) -> list[LifeThread]:
        """Find the User's Threads a message reminds the Companion of.

        A Thread counts if one of its name keys is among the names given,
        however close its story is, or if its story is at least as close in
        meaning as asked. Open Threads come first, then those named, then
        the closest. Age doesn't matter.

        Args:
            user_id: The User's ID; only their Threads are searched.
            named: The words and short phrases in the message, in lower case
                and one word apart, e.g. "mei", "my sister".
            embedding: The message embedded; None to find by name only.
            min_closeness: How close in meaning a story must be, from 0 to 1.
            limit: The most to return.

        Returns:
            The Threads, in that order.
        """
        ...

    def list_raised_in(self, conversation_id: UUID) -> list[LifeThread]:
        """List the Threads last brought up in a Conversation.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Threads, oldest started first.
        """
        ...

    def keep_in_mind(
        self, conversation_id: UUID, thread_ids: Sequence[UUID], at: datetime
    ) -> None:
        """Note that Threads came to mind in a Conversation, so they stay in mind.

        A Thread already in mind keeps when it first came to mind.

        Args:
            conversation_id: The Conversation's ID.
            thread_ids: The Threads' IDs.
            at: When they came to mind.
        """
        ...

    def list_in_mind(self, conversation_id: UUID) -> list[LifeThread]:
        """List the Threads that came to mind in a Conversation.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Threads, the first to come to mind first.
        """
        ...

    def save_many(
        self,
        added: Sequence[LifeThreadToSave],
        changed: Sequence[LifeThreadToSave],
    ) -> None:
        """Add new Threads and save changed ones, in one step.

        A changed Thread saved with no embedding keeps the one it had. A
        changed Thread that was deleted meanwhile stays deleted.

        Args:
            added: The new Threads.
            changed: The changed Threads.
        """
        ...

    def mark_raised(
        self, thread_ids: Sequence[UUID], conversation_id: UUID, raised_at: datetime
    ) -> None:
        """Note that Threads were just brought up in a Conversation.

        The last reaction stays until the Conversation's end records a new
        one.

        Args:
            thread_ids: The Threads' IDs.
            conversation_id: The Conversation they were brought up in.
            raised_at: When the reply that brought them up was sent.
        """
        ...

    def list_for_user(self, user_id: UUID) -> list[LifeThread]:
        """List a User's Threads, open first, then the latest updated.

        Args:
            user_id: The User's ID.

        Returns:
            The Threads.
        """
        ...

    def delete(self, user_id: UUID, thread_id: UUID) -> bool:
        """Delete one of a User's Threads.

        Args:
            user_id: The User's ID.
            thread_id: The Thread's ID.

        Returns:
            True if it was deleted; False if the User has no such Thread.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Life Threads.

        Args:
            user_id: The User's ID.
        """
        ...

    def find_closest(
        self,
        user_id: UUID,
        embedding: list[float],
        leave_out: Sequence[UUID],
        limit: int,
    ) -> list[LifeThread]:
        """Find a User's Threads closest in meaning, however old, open or settled.

        Threads with no embedding are never found.

        Args:
            user_id: The User's ID; only their Threads are searched.
            embedding: What the Threads are compared with.
            leave_out: Threads not to return, e.g. ones already given.
            limit: The most to return.

        Returns:
            The closest Threads, closest first.
        """
        ...

    def closest_with_closeness(
        self, user_id: UUID, embedding: list[float]
    ) -> tuple[LifeThread, float] | None:
        """Find a User's one Thread closest in meaning, and how close it is.

        Threads with no embedding are never found.

        Args:
            user_id: The User's ID; only their Threads are searched.
            embedding: What the Threads are compared with.

        Returns:
            The closest Thread and its closeness, from 0 to 1 (cosine
            similarity); None when they have no Thread with an embedding.
        """
        ...


class LifeMapRepository(Protocol):
    """Stores each User's Life Map and the life areas' Admin-edited wording."""

    def list_edited_areas(self) -> list[LifeAreaDetails]:
        """List the life areas whose wording an Admin saved.

        Returns:
            Their wording; areas never edited are left out.
        """
        ...

    def save_area_details(self, details: LifeAreaDetails) -> None:
        """Save an Admin's name and description for a life area.

        Args:
            details: The area and its new wording.
        """
        ...

    def list_for_user(self, user_id: UUID) -> list[LifeMapArea]:
        """List a User's Life Map entries.

        Args:
            user_id: The User's ID.

        Returns:
            One entry per life area written so far.
        """
        ...

    def save_many(self, entries: Sequence[LifeMapArea]) -> None:
        """Save Life Map entries, each replacing the one its User has for the area.

        Args:
            entries: The entries.
        """
        ...

    def delete_areas(self, user_id: UUID, areas: Sequence[LifeArea]) -> bool:
        """Delete a User's Life Map entries for some life areas.

        Args:
            user_id: The User's ID.
            areas: The life areas.

        Returns:
            True if any entry was deleted.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's whole Life Map.

        Args:
            user_id: The User's ID.
        """
        ...


class JourneyRepository(Protocol):
    """Stores each User's Journeys, their steps, and the asks for the weekly cap."""

    def list_for_user(self, user_id: UUID) -> list[Journey]:
        """List a User's Journeys with their steps.

        Args:
            user_id: The User's ID.

        Returns:
            Their Journeys, the first made first, each with its steps in
            order.
        """
        ...

    def save(self, journey: Journey) -> None:
        """Save a Journey and its steps, new or changed.

        Args:
            journey: The Journey as it should be stored.
        """
        ...

    def delete(self, journey_id: UUID) -> None:
        """Delete one Journey, with its steps and memory, which a dropped reply made.

        Args:
            journey_id: Its ID.
        """
        ...

    def set_due_conversations(self, counts: Mapping[UUID, int]) -> None:
        """Save how many Conversations each Journey was due in, and nothing else.

        Args:
            counts: Each Journey's new count, by its ID; a Journey gone is
                skipped.
        """
        ...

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
        ...

    def list_declined(self, user_id: UUID) -> set[tuple[UUID, JourneyStage]]:
        """List the Formulations and stages a User declined for good.

        Args:
            user_id: The User's ID.

        Returns:
            Each declined Formulation's ID with its stage.
        """
        ...

    def record_ask(self, user_id: UUID, ask: JourneyAsk) -> None:
        """Keep that a step was raised in a Conversation; once per Conversation.

        Args:
            user_id: The User.
            ask: The step raised, where, when and by whom; a step already
                raised in that Conversation keeps its first ask.
        """
        ...

    def list_asks_since(self, user_id: UUID, since: datetime) -> list[JourneyAsk]:
        """List a User's Journey asks since a time.

        Args:
            user_id: The User.
            since: The earliest time to include.

        Returns:
            The asks, oldest first.
        """
        ...

    def list_asked_in(self, conversation_id: UUID) -> list[JourneyAsk]:
        """List the Journey steps raised in a Conversation.

        Args:
            conversation_id: The Conversation.

        Returns:
            Its asks, oldest first.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete all of a User's Journeys and their Follow-ups.

        Args:
            user_id: The User's ID.
        """
        ...

    def end_rests_over(self, now: datetime) -> int:
        """Make every Journey whose rest is over active again.

        A rest follows a first "no" or two brush-offs. The Journey loses
        its rest times and brush-offs and keeps its "no" count, so a
        second "no" still ends it.

        Args:
            now: The current time.

        Returns:
            How many Journeys it made active.
        """
        ...

    def list_with_due_follow_ups(self, now: datetime) -> list[Journey]:
        """List the active Journeys with a step whose agreed time has come.

        Held steps and steps waiting to retry are left out.

        Args:
            now: The current time.

        Returns:
            Those Journeys with all their steps, the first made first.
        """
        ...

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
        ...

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
        ...

    def undo_follow_up(self, follow_up_id: UUID, journey: Journey) -> None:
        """Take back a Follow-up the chat channel refused, its step as it should be.

        Args:
            follow_up_id: The Follow-up.
            journey: Its Journey, with the step's agreed time back and a
                time to retry.
        """
        ...

    def remove_follow_up(self, follow_up_id: UUID) -> None:
        """Delete a Follow-up that never arrived, e.g. the User blocked the bot.

        Args:
            follow_up_id: The Follow-up.
        """
        ...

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
        ...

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
        ...


class ReflectionRepository(Protocol):
    """Stores each User's Reflections: what they now see, in their own words."""

    def add(self, reflection: Reflection) -> bool:
        """Keep a Reflection, unless its Journey already has one.

        Args:
            reflection: The Reflection.

        Returns:
            True if it was kept; False if its Journey already had one.
        """
        ...

    def list_for_user(self, user_id: UUID) -> list[Reflection]:
        """List a User's Reflections.

        Args:
            user_id: The User's ID.

        Returns:
            Their Reflections, newest first.
        """
        ...

    def delete(self, user_id: UUID, reflection_id: UUID) -> bool:
        """Delete one of a User's Reflections.

        Args:
            user_id: The User's ID.
            reflection_id: The Reflection's ID.

        Returns:
            True if it was deleted; False if they have no such Reflection.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete all of a User's Reflections.

        Args:
            user_id: The User's ID.
        """
        ...


class ChangePlanRepository(Protocol):
    """Stores each User's Change Plans: the change they want and how it goes."""

    def save(self, change_plan: ChangePlan) -> None:
        """Keep a Change Plan, new or changed.

        Args:
            change_plan: The Change Plan as it should be stored.
        """
        ...

    def get_for_journey(self, journey_id: UUID) -> ChangePlan | None:
        """Read the Change Plan of an Act Journey.

        Args:
            journey_id: The Journey's ID.

        Returns:
            Its Change Plan; None when it has none yet.
        """
        ...

    def list_for_user(self, user_id: UUID) -> list[ChangePlan]:
        """List a User's Change Plans.

        Args:
            user_id: The User's ID.

        Returns:
            Their Change Plans, newest first.
        """
        ...

    def delete(self, user_id: UUID, change_plan_id: UUID) -> bool:
        """Delete one of a User's Change Plans.

        Args:
            user_id: The User's ID.
            change_plan_id: The Change Plan's ID.

        Returns:
            True if it was deleted; False if they have no such Change Plan.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete all of a User's Change Plans.

        Args:
            user_id: The User's ID.
        """
        ...


class ObservationRepository(Protocol):
    """Stores the Observations drawn from what each User said."""

    def add_many(self, observations_to_save: Sequence[ObservationToSave]) -> None:
        """Save new Observations, each with its embedding.

        Args:
            observations_to_save: The Observations to save.
        """
        ...

    def exist_for_conversation(self, conversation_id: UUID) -> bool:
        """Tell whether any Observation came from a Conversation's messages.

        Args:
            conversation_id: The Conversation.

        Returns:
            True when at least one did.
        """
        ...

    def get(self, observation_id: UUID) -> Observation | None:
        """Read one Observation.

        Args:
            observation_id: The Observation's ID.

        Returns:
            The Observation; None if it is gone.
        """
        ...

    def list_for_messages(self, message_ids: Sequence[UUID]) -> list[Observation]:
        """List the Observations already kept from some messages.

        Args:
            message_ids: The messages.

        Returns:
            The Observations that came from them, oldest first.
        """
        ...

    def list_closest_earlier(
        self,
        user_id: UUID,
        observation_ids: Sequence[UUID],
        limit_each: int,
        limit: int,
    ) -> list[Observation]:
        """Find a User's other Observations closest in meaning to some of theirs.

        Args:
            user_id: The User's ID; only their Observations are searched.
            observation_ids: The Observations to search with; they are
                never returned themselves.
            limit_each: The most to find for each one searched with.
            limit: The most to return in all.

        Returns:
            The Observations found, each once, the closest to the first one
            searched with first.
        """
        ...

    def mark_same_occasions(self, same_as_by_id: Mapping[UUID, UUID]) -> None:
        """Note which Observations tell a moment another one told.

        Args:
            same_as_by_id: Each Observation's ID, with the ID of the one
                whose moment it tells again.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Observations, with their Pattern evidence.

        Args:
            user_id: The User's ID.
        """
        ...


class PatternRepository(Protocol):
    """Stores each User's Patterns: their own situation and response."""

    def list_for_user(self, user_id: UUID) -> list[Pattern]:
        """List a User's Patterns.

        Args:
            user_id: The User's ID.

        Returns:
            Their Patterns: Established first, then Emerging, then Faded,
            the latest observed first in each.
        """
        ...

    def list_evidence_for(
        self, observation_ids: Sequence[UUID]
    ) -> list[PatternEvidence]:
        """List the Pattern evidence some Observations already have.

        Args:
            observation_ids: The Observations' IDs.

        Returns:
            Their links to Patterns.
        """
        ...

    def list_supporting(self, user_id: UUID) -> list[SupportingObservation]:
        """List what supports each of a User's Patterns.

        Args:
            user_id: The User's ID.

        Returns:
            One entry per supporting Observation of each of their Patterns.
        """
        ...

    def save_changes(
        self, added: Sequence[PatternToSave], evidence: Sequence[PatternEvidence]
    ) -> None:
        """Save new Patterns and new evidence links together, or neither.

        Args:
            added: The Patterns to start, each with its embedding.
            evidence: The links to add, to new or stored Patterns.
        """
        ...

    def update_statuses(self, changed: Sequence[Pattern]) -> None:
        """Store some Patterns' status and first and last observed times.

        Args:
            changed: The Patterns, with their new status and times.
        """
        ...

    def delete(self, user_id: UUID, pattern_id: UUID) -> bool:
        """Delete one of a User's Patterns, with its evidence.

        The Observations linked to it and to no other Pattern are deleted
        too.

        Args:
            user_id: The User's ID.
            pattern_id: The Pattern's ID.

        Returns:
            True if it was deleted; False if the User has no such Pattern.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Patterns, with their evidence.

        Args:
            user_id: The User's ID.
        """
        ...

    def list_observations(self, user_id: UUID) -> list[PatternObservation]:
        """List the Observations linked to each of a User's Patterns.

        Args:
            user_id: The User's ID.

        Returns:
            One entry per link, whatever its stance, the Observation said
            first first.
        """
        ...

    def mark_formulation_checked(
        self, pattern_ids: Sequence[UUID], checked_at: datetime
    ) -> None:
        """Note that the Formulation step looked for knowledge that fits some Patterns.

        Args:
            pattern_ids: The Patterns' IDs.
            checked_at: When it looked.
        """
        ...


class FormulationRepository(Protocol):
    """Stores each User's Formulations and the evidence for and against them."""

    def list_for_user(self, user_id: UUID) -> list[Formulation]:
        """List a User's Formulations, whatever their status.

        Args:
            user_id: The User's ID.

        Returns:
            Their Formulations, the first written first.
        """
        ...

    def list_assessed(self, user_id: UUID) -> list[AssessedObservation]:
        """List the Observations assessed for each of a User's Formulations.

        Args:
            user_id: The User's ID.

        Returns:
            One entry per evidence link of each of their Formulations.
        """
        ...

    def list_evidence(self, user_id: UUID) -> list[FormulationEvidence]:
        """List every evidence link of a User's Formulations, with its reasoning.

        Args:
            user_id: The User's ID.

        Returns:
            Their links, oldest first.
        """
        ...

    def save_changes(self, changes: FormulationChanges) -> None:
        """Save what one Formulation call changed, all of it or none.

        Args:
            changes: The Formulations to start, write again and remove, and
                the evidence links to add.
        """
        ...

    def reassess_evidence(self, links: Sequence[FormulationEvidence]) -> None:
        """Store each link's stance and reasoning, replacing one already kept.

        Args:
            links: The evidence links, each for one Formulation and one
                Observation; one already kept for that pair is rewritten.
        """
        ...

    def update_statuses(self, changed: Sequence[Formulation]) -> None:
        """Store some Formulations' status, sharing and the User's reactions.

        Args:
            changed: The Formulations, with their new status and reactions.
        """
        ...

    def set_scope(self, formulation_id: UUID, scope: str, now: datetime) -> None:
        """Store a Formulation's sharper Scope.

        Args:
            formulation_id: The Formulation's ID.
            scope: Where in the User's life it applies.
            now: The current time.
        """
        ...

    def delete(self, formulation_id: UUID) -> None:
        """Delete one Formulation, with its evidence, which a dropped reply made.

        Args:
            formulation_id: Its ID.
        """
        ...

    def replace_evidence(
        self, formulation_id: UUID, links: Sequence[FormulationEvidence]
    ) -> None:
        """Put a Formulation's evidence back as it was before a dropped reply.

        Args:
            formulation_id: The Formulation's ID.
            links: All its evidence links as they were; any others are removed.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Formulations, with their evidence.

        Args:
            user_id: The User's ID.
        """
        ...


class MoveOutcomeRepository(Protocol):
    """Stores each User's Move Outcomes, found by meaning."""

    def add_many(self, outcomes: Sequence[MoveOutcomeToSave]) -> None:
        """Save new Move Outcomes, in one step.

        Args:
            outcomes: The Move Outcomes, each with its embedding.
        """
        ...

    def list_for_user(self, user_id: UUID) -> list[MoveOutcome]:
        """List a User's Move Outcomes, newest made first.

        Args:
            user_id: The User's ID.

        Returns:
            The Move Outcomes.
        """
        ...

    def delete(self, user_id: UUID, outcome_id: UUID) -> bool:
        """Delete one of a User's Move Outcomes.

        Args:
            user_id: The User's ID.
            outcome_id: The Move Outcome's ID.

        Returns:
            True if it was deleted; False if the User has no such Move Outcome.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Move Outcomes.

        Args:
            user_id: The User's ID.
        """
        ...

    def find_by_meaning(
        self,
        user_id: UUID,
        embedding: list[float],
        min_closeness: float,
        limit: int,
    ) -> list[MoveOutcome]:
        """Find a User's Move Outcomes closest in meaning to a search.

        Args:
            user_id: The User's ID; only their Move Outcomes are searched.
            embedding: The search's embedding.
            min_closeness: How close a Move Outcome's situation and feeling
                must be, from 0 to 1.
            limit: The most to return.

        Returns:
            The closest Move Outcomes, closest first.
        """
        ...


class UserPortraitRepository(Protocol):
    """Stores each User's User Portrait, and whether it must be written again.

    A save only lands when what it was written from was read after the last
    save or clear, so a deleted Portrait, or one written before a deletion,
    never comes back.
    """

    def find(self, user_id: UUID) -> UserPortrait | None:
        """Find a User's Portrait.

        Args:
            user_id: The User's ID.

        Returns:
            The Portrait; None if they have none, or it was cleared.
        """
        ...

    def save(self, portrait: UserPortrait) -> None:
        """Save a User's Portrait, unless a newer one or a clear came first.

        A rewrite asked for before its `written_at` is done by this save.

        Args:
            portrait: The Portrait; `written_at` is when what it was written
                from was read.
        """
        ...

    def clear(self, user_id: UUID, cleared_at: datetime) -> bool:
        """Clear a User's Portrait, so no Portrait written before now lands.

        Args:
            user_id: The User's ID.
            cleared_at: When it is being cleared.

        Returns:
            True if they had a Portrait.
        """
        ...

    def request_rewrite(self, user_id: UUID, requested_at: datetime) -> None:
        """Ask for a User's Portrait to be written again, after a deletion.

        Args:
            user_id: The User's ID.
            requested_at: When the deletion happened.
        """
        ...

    def list_rewrite_requests(self) -> list[UUID]:
        """List the Users whose Portrait must be written again.

        Returns:
            Their IDs, the longest waiting first.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Portrait and any rewrite asked for.

        Args:
            user_id: The User's ID.
        """
        ...


class CuriosityRepository(Protocol):
    """Stores each User's Curiosities, which are internal and never shown.

    Deleting the Memory Item or Life Thread a Curiosity came from deletes
    the Curiosity too, however the item or Thread is deleted.
    """

    def list_waiting(self, user_id: UUID) -> list[Curiosity]:
        """List a User's waiting Curiosities, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Curiosities.
        """
        ...

    def list_raised_in(self, conversation_id: UUID) -> list[Curiosity]:
        """List the Curiosities raised in a Conversation, first raised first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Curiosities.
        """
        ...

    def list_recently_raised(self, user_id: UUID, limit: int) -> list[Curiosity]:
        """List the Curiosities most recently raised with a User, newest first.

        Args:
            user_id: The User's ID.
            limit: The most to return.

        Returns:
            The Curiosities.
        """
        ...

    def list_asked_to_drop(self, user_id: UUID) -> list[Curiosity]:
        """List the Curiosities a User asked Zeph to drop, newest raised first.

        Args:
            user_id: The User's ID.

        Returns:
            The Curiosities.
        """
        ...

    def save_changes(self, changes: CuriosityChanges) -> None:
        """Add, update and record reactions to Curiosities, in one step.

        A new one whose Memory Item or Life Thread was deleted meanwhile is
        not added. An updated one is saved only while it is still waiting,
        and a reaction only on one that was raised.

        Args:
            changes: The changes.
        """
        ...

    def list_waiting_for_users(
        self, user_ids: Sequence[UUID]
    ) -> dict[UUID, list[Curiosity]]:
        """List many Users' waiting Curiosities, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            Each User's waiting Curiosities, oldest first; a User with none
            is left out.
        """
        ...

    def mark_raised(
        self,
        curiosity_ids: Sequence[UUID],
        conversation_id: UUID | None,
        raised_at: datetime,
    ) -> None:
        """Note that waiting Curiosities were just raised, counting the try.

        Args:
            curiosity_ids: The Curiosities' IDs; any no longer waiting is
                left as it is.
            conversation_id: The Conversation they were raised in; None when
                a Check-in raised them and no Conversation has started yet.
            raised_at: When the reply or Check-in that raised them was sent.
        """
        ...

    def link_to_conversation(self, curiosity_id: UUID, conversation_id: UUID) -> None:
        """Note the Conversation a Check-in's Curiosity was raised in.

        Args:
            curiosity_id: The Curiosity's ID; left as it is unless it was
                raised with no Conversation.
            conversation_id: The Conversation the User's reply started.
        """
        ...

    def list_unanswered_openers(self, raised_before: datetime) -> list[Curiosity]:
        """List the Promised Topics and Leads raised with no reply, for every User.

        Args:
            raised_before: Those raised at or after this may still get a
                reply.

        Returns:
            The raised Promised Topics and Lead Curiosities that a Check-in
            or named-time send raised before then and no Conversation was
            linked to, oldest raised first.
        """
        ...

    def list_named_times_due(self, now: datetime) -> list[Curiosity]:
        """List every User's Promised Topics whose named time has come today.

        Args:
            now: The current time.

        Returns:
            The waiting Promised Topics with a named time that has come
            on their User's clock today, read in the User's time zone now
            (UTC without one), the one due longest first.
        """
        ...

    def raise_with_follow_up(
        self, follow_up: JourneyFollowUp, raised_at: datetime
    ) -> bool:
        """Mark a Promised Topic raised and save the Follow-up it was sent as.

        Args:
            follow_up: The Follow-up, with its Curiosity.
            raised_at: When it was sent.

        Returns:
            True if saved; False when the Curiosity is no longer a waiting
            Promised Topic with a named time, e.g. a reply raised it.
        """
        ...

    def undo_follow_up_raise(self, follow_up_id: UUID, curiosity_id: UUID) -> None:
        """Take back a named-time send that never arrived.

        Args:
            follow_up_id: The Follow-up it was saved as; deleted.
            curiosity_id: Its Promised Topic, which waits again, no longer
                counted as tried and with no named time.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Curiosities.

        Args:
            user_id: The User's ID.
        """
        ...


class UserMemoryRepository(Protocol):
    """Stores each User's Memory Items, Day Summaries and Shared Photos."""

    def list_items(self, user_id: UUID) -> list[MemoryItem]:
        """List a User's Memory Items in the order they were saved.

        Args:
            user_id: The User's ID.

        Returns:
            The Memory Items.
        """
        ...

    def delete_item(self, user_id: UUID, item_id: UUID) -> bool:
        """Delete one of a User's Memory Items.

        Args:
            user_id: The User's ID.
            item_id: The Memory Item's ID.

        Returns:
            True if it was deleted; False if the User has no such item.
        """
        ...

    def delete_all_items(self, user_id: UUID) -> None:
        """Delete every one of a User's Memory Items.

        Args:
            user_id: The User's ID.
        """
        ...

    def replace_onboarding_items(self, user_id: UUID, items: list[MemoryItem]) -> None:
        """Swap the User's Memory Items from onboarding for new ones, in one step.

        Args:
            user_id: The User's ID.
            items: The new Memory Items from onboarding.
        """
        ...

    def list_summaries(
        self, user_id: UUID, limit: int | None = None
    ) -> list[DaySummary]:
        """List a User's Day Summaries, newest day first.

        Args:
            user_id: The User's ID.
            limit: The most to return; None for all of them.

        Returns:
            The Day Summaries.
        """
        ...

    def list_summaries_for_days(
        self, user_id: UUID, days: Sequence[date]
    ) -> list[DaySummary]:
        """List a User's Day Summaries of some days.

        Args:
            user_id: The User's ID.
            days: The days, in the User's time zone.

        Returns:
            The Summaries those days have, newest day first.
        """
        ...

    def find_summaries_by_meaning(
        self,
        user_id: UUID,
        embeddings: Sequence[list[float]],
        min_closeness: float,
        limit: int,
        leave_out: Sequence[UUID],
    ) -> list[DaySummary]:
        """Find a User's Day Summaries closest in meaning to any search.

        Closeness is cosine similarity. Summaries with no embedding are never
        found.

        Args:
            user_id: The User's ID; only their Summaries are searched.
            embeddings: The searches, one embedding each.
            min_closeness: How close a Summary must be to one search, from 0
                to 1.
            limit: The most to return.
            leave_out: Summaries not to return, e.g. ones already given.

        Returns:
            The closest Summaries, closest first.
        """
        ...

    def delete_summary(self, user_id: UUID, summary_id: UUID) -> bool:
        """Delete one of a User's Day Summaries.

        Args:
            user_id: The User's ID.
            summary_id: The Day Summary's ID.

        Returns:
            True if it was deleted; False if the User has no such summary.
        """
        ...

    def save_processed_conversation(
        self,
        conversation_id: UUID,
        processed_at: datetime,
        summary: DaySummary | None,
        changes: MemoryChanges,
        summary_embedding: list[float] | None = None,
    ) -> None:
        """Save what processing an ended Conversation produced, in one step.

        The Conversation is marked processed at the same time, so it is
        never processed twice. The Day Summary replaces the one already
        kept for the User's day, keeping its ID.

        Args:
            conversation_id: The Conversation that was processed.
            processed_at: When processing finished.
            summary: The rewritten Day Summary of the day the Conversation
                started; None when nothing is saved.
            changes: The changes to the User's Memory Items and the new
                Shared Photos.
            summary_embedding: The Summary's embedding, so it can be found
                by meaning; None if it has none.
        """
        ...

    def list_shared_photos(self, user_id: UUID) -> list[SharedPhoto]:
        """List a User's Shared Photos, newest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Shared Photos.
        """
        ...

    def list_users_with_shared_photos(self, user_ids: Sequence[UUID]) -> set[UUID]:
        """Find which of many Users have any Shared Photos, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            The IDs of those with at least one Shared Photo.
        """
        ...

    def get_shared_photo(self, user_id: UUID, photo_id: UUID) -> SharedPhoto | None:
        """Find one of a User's Shared Photos.

        Args:
            user_id: The User's ID.
            photo_id: The Shared Photo's ID.

        Returns:
            The Shared Photo, or None if the User has no such photo.
        """
        ...

    def delete_shared_photo(self, user_id: UUID, photo_id: UUID) -> bool:
        """Delete one of a User's Shared Photos.

        Args:
            user_id: The User's ID.
            photo_id: The Shared Photo's ID.

        Returns:
            True if it was deleted; False if the User has no such photo.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Memory Items, Day Summaries and Shared Photos.

        Args:
            user_id: The User's ID.
        """
        ...


class PlatformSettingsRepository(Protocol):
    """Stores admin-managed platform settings and content."""

    def load(self) -> PlatformSettings:
        """Read every setting in one query.

        Returns:
            The settings as they are now.
        """
        ...

    def get_many(self, keys: Sequence[str]) -> list[StoredSetting]:
        """Read several settings with when and by whom they were last saved.

        Args:
            keys: The settings' keys.

        Returns:
            The settings that exist, in the order of `keys`.
        """
        ...

    def save_many(
        self, values: Mapping[str, Any], updated_at: datetime, updated_by: UUID
    ) -> None:
        """Save new values for several settings in one step.

        Args:
            values: The new value for each setting key.
            updated_at: When they are being saved.
            updated_by: The Admin saving them.
        """
        ...


class CopyRepository(Protocol):
    """Stores website Copy, kept apart from platform settings (ADR-0019)."""

    def list_slots(self) -> list[CopySlot]:
        """List every slot, by tab order and then page order.

        Returns:
            The slots, with when and by whom each was last saved.
        """
        ...

    def texts(self) -> dict[str, str]:
        """Read every slot's current text.

        Returns:
            Each slot's text by key.
        """
        ...

    def save_texts(
        self, texts: Mapping[str, str], updated_at: datetime, updated_by: UUID
    ) -> None:
        """Save new texts for several slots in one step.

        Args:
            texts: The new text for each slot key.
            updated_at: When they are being saved.
            updated_by: The Admin saving them.
        """
        ...

    def sync_with_seed(self, seed: Sequence[CopySeedSlot], now: datetime) -> None:
        """Make the stored slots follow the seed, in one step.

        Slots not stored yet are added with the seed text. Stored slots keep
        their text; their name, tab, order, max length and placeholders take
        the seed's. Stored slots missing from the seed are removed.

        Args:
            seed: Every slot the seed file defines.
            now: When new slots are added.
        """
        ...


class HelplineRepository(Protocol):
    """Stores Helplines per country and the one international fallback."""

    def list_countries(self) -> list[Helpline]:
        """List every country's Helplines, by country and then sort order.

        Returns:
            The Helplines, without the international fallback.
        """
        ...

    def list_for_country(self, country: str) -> list[Helpline]:
        """List one country's Helplines in sort order.

        Args:
            country: Two-letter country code.

        Returns:
            The Helplines; empty if the country has none.
        """
        ...

    def get(self, helpline_id: UUID) -> Helpline | None:
        """Find a Helpline, the international fallback included.

        Args:
            helpline_id: The Helpline's ID.

        Returns:
            The Helpline, or None if there is none.
        """
        ...

    def get_international_fallback(self) -> Helpline:
        """Read the international fallback.

        Returns:
            The international fallback.
        """
        ...

    def add(self, country: str, details: HelplineDetails) -> Helpline:
        """Save a new Helpline last in its country's list.

        Args:
            country: Two-letter country code.
            details: Its name, number and hours.

        Returns:
            The saved Helpline.
        """
        ...

    def update(
        self, helpline_id: UUID, country: str | None, details: HelplineDetails
    ) -> Helpline:
        """Change a Helpline; one moved to another country goes last there.

        Args:
            helpline_id: The Helpline's ID.
            country: Its country; None only for the international fallback.
            details: Its new name, number and hours.

        Returns:
            The saved Helpline.
        """
        ...

    def delete(self, helpline_id: UUID) -> None:
        """Remove a Helpline.

        Args:
            helpline_id: The Helpline's ID.
        """
        ...

    def set_sort_orders(self, sort_orders: Mapping[UUID, int]) -> None:
        """Save new sort orders for several Helplines in one step.

        Args:
            sort_orders: The new sort order for each Helpline ID.
        """
        ...


class SafeguardEventRepository(Protocol):
    """Stores Safeguard Events."""

    def add(self, event: SafeguardEvent) -> None:
        """Save a Safeguard Event.

        Args:
            event: The event to save.
        """
        ...

    def happened_since(self, user_id: UUID, since: datetime) -> bool:
        """Say whether a User had a Safeguard Event after a time.

        Args:
            user_id: The User's ID.
            since: The time; events at it or before are left out.

        Returns:
            True when there is one.
        """
        ...

    def happened_from(self, user_id: UUID, start: datetime) -> bool:
        """Say whether a User had a Safeguard Event at a time or after it.

        Args:
            user_id: The User's ID.
            start: The time; events before it are left out.

        Returns:
            True when there is one.
        """
        ...

    def list_overviews(
        self, since: datetime | None, risk_type: RiskType | None
    ) -> list[SafeguardEventOverview]:
        """List Safeguard Events with who the User is, newest first.

        Args:
            since: Only events at or after this time; None for all time.
            risk_type: Only events of this risk type; None for every type.

        Returns:
            The events.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Safeguard Events.

        Args:
            user_id: The User's ID.
        """
        ...


class ModelCallRepository(Protocol):
    """Stores the Model Call Log."""

    def add(self, call: ModelCall) -> None:
        """Save one model call.

        Args:
            call: The call to save.
        """
        ...

    def set_understanding_shape(
        self, trace_id: UUID, shape: UnderstandingShape
    ) -> None:
        """Save the Understanding's shape on a trace's newest Understanding call.

        Args:
            trace_id: The trace's ID.
            shape: The Understanding's shape.
        """
        ...

    def set_casual_plan_shape(self, trace_id: UUID, shape: CasualPlanShape) -> None:
        """Save the Casual Plan's shape on a trace's newest Casual Planner call.

        Args:
            trace_id: The trace's ID.
            shape: The Casual Plan's shape.
        """
        ...

    def set_check_in_shape(self, trace_id: UUID, shape: CheckInShape) -> None:
        """Save a woven-in Check-in decision's shape on a trace's newest Check-in call.

        Args:
            trace_id: The trace's ID.
            shape: The decision's shape.
        """
        ...

    def set_curiosity_keeping_shape(
        self, trace_id: UUID, shape: CuriosityKeepingShape
    ) -> None:
        """Save a Curiosity keeping call's shape on a trace's newest such call.

        Args:
            trace_id: The trace's ID.
            shape: How many Curiosities were written from Learning Aims and
                how many aims were skipped as brushed off.
        """
        ...

    def set_stage_plan_shape(self, trace_id: UUID, shape: StagePlanShape) -> None:
        """Save a Stage Plan's shape on a trace's newest Understand Stage Planner call.

        Args:
            trace_id: The trace's ID.
            shape: Whether the plan asked a question and whether the planner
                was asked again.
        """
        ...

    def list_traces(
        self,
        user_id: UUID | None,
        since: datetime | None,
        step: ModelStep | None,
        errors_only: bool,
        limit: int,
    ) -> list[ModelCallTraceOverview]:
        """List traces with who they were for, newest first.

        Args:
            user_id: Only this User's traces; None for every User.
            since: Only traces started at or after this time; None for all time.
            step: Only traces with a call for this step; None for every step.
            errors_only: Only traces with a failed call.
            limit: The most traces to list.

        Returns:
            The traces.
        """
        ...

    def get_trace(self, trace_id: UUID) -> ModelCallTraceDetails | None:
        """Read one trace with every call in it.

        Args:
            trace_id: The trace's ID.

        Returns:
            The trace, or None if there is no such trace.
        """
        ...

    def delete_started_before(self, cutoff: datetime) -> None:
        """Delete every call that started before a time.

        Args:
            cutoff: Calls that started before this are deleted.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's calls.

        Args:
            user_id: The User's ID.
        """
        ...


class KnowledgeBaseRepository(Protocol):
    """Reads the published knowledge base: knowledge versions and their claims.

    Only published versions are ever returned; drafts and retired versions
    never reach Users.
    """

    def closest_in_meaning(
        self,
        embedding: list[float],
        min_closeness: float,
        limit: int,
        types: Collection[KnowledgeType] | None = None,
    ) -> list[KnowledgeEntry]:
        """Find the published versions closest in meaning to an embedding.

        Closeness is cosine similarity with each version's embedding.

        Args:
            embedding: What to search with.
            min_closeness: How close a version must be, from 0 to 1.
            limit: The most versions to return.
            types: The only knowledge types to return; None for every type.

        Returns:
            The closest versions, best match first.
        """
        ...

    def matching_words(
        self,
        text: str,
        limit: int,
        types: Collection[KnowledgeType] | None = None,
    ) -> list[KnowledgeEntry]:
        """Find the published versions whose search text shares words with a text.

        Args:
            text: What to search with; any of its words may match.
            limit: The most versions to return.
            types: The only knowledge types to return; None for every type.

        Returns:
            The matching versions, best match first.
        """
        ...

    def linked_to(self, slug: str, kind: KnowledgeLinkKind) -> list[KnowledgeEntry]:
        """Read the published items linked to a construct or mechanism.

        Args:
            slug: The slug of the construct or mechanism linked to.
            kind: `pairs_with` for its concepts, `targets` for its practices.

        Returns:
            The published versions of the active items linked to it with
            that kind, by item name.
        """
        ...

    def published(self, version_ids: Sequence[UUID]) -> list[KnowledgeEntry]:
        """Read the given versions that are still published, with their claims.

        Args:
            version_ids: The knowledge versions' IDs.

        Returns:
            Those still published, in the order asked for.
        """
        ...

    def current_versions_of(self, version_ids: Sequence[UUID]) -> list[KnowledgeEntry]:
        """Read the published version of each given version's item.

        A version that is still published is its own current version; one
        that was retired gives the version that replaced it.

        Args:
            version_ids: Knowledge versions' IDs, published or not.

        Returns:
            Each item's published version once, in the order asked for;
            none for an item with no published version or that isn't active.
        """
        ...

    def published_version_ids(self) -> list[UUID]:
        """List the published versions of active items, without their fields.

        Returns:
            Their IDs, by item name.
        """
        ...

    def last_published_at(self) -> datetime | None:
        """Tell when a knowledge version was last published.

        Returns:
            When the newest published version was reviewed, or written if
            it has no review time; None if nothing is published.
        """
        ...


class UsageRepository(Protocol):
    """Stores what each User used on each day."""

    def claim_web_search(self, user_id: UUID, day: date, daily_limit: int) -> bool:
        """Count one web search for a User's day, in one step, if under the limit.

        Args:
            user_id: The User's ID.
            day: The User's day.
            daily_limit: The most web searches allowed in a day.

        Returns:
            True if the search was counted; False if the limit was reached,
            so two searches at once can never go over it.
        """
        ...

    def count_web_searches(self, user_id: UUID, day: date) -> int:
        """Count a User's web searches on a day.

        Args:
            user_id: The User's ID.
            day: The User's day.

        Returns:
            How many web searches they made.
        """
        ...

    def count_messages(self, user_id: UUID, day: date) -> int:
        """Count a User's messages on a day.

        Args:
            user_id: The User's ID.
            day: The User's day.

        Returns:
            How many of their messages counted toward the daily message limit.
        """
        ...

    def count_messages_on_days(self, days: Mapping[UUID, date]) -> dict[UUID, int]:
        """Count many Users' messages, each on their own day, in one query.

        Args:
            days: Each User's ID and their day.

        Returns:
            Each User's count; 0 if nothing was recorded that day.
        """
        ...

    def claim_message(self, user_id: UUID, day: date, daily_limit: int) -> bool:
        """Count one message for a User's day, in one step, if under the limit.

        Args:
            user_id: The User's ID.
            day: The User's day.
            daily_limit: The most messages allowed in a day.

        Returns:
            True if the message was counted; False if the limit was reached.
        """
        ...

    def add_tokens(
        self, user_id: UUID, day: date, tokens_in: int, tokens_out: int
    ) -> None:
        """Add chat model tokens to a User's day.

        Args:
            user_id: The User's ID.
            day: The User's day.
            tokens_in: Tokens the model read.
            tokens_out: Tokens the model wrote.
        """
        ...

    def list_since(self, first_day: date) -> list[DailyUsage]:
        """List every User's usage from a day on.

        Args:
            first_day: The earliest day to list.

        Returns:
            One entry per User per day, newest day first, then by User.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Usage.

        Args:
            user_id: The User's ID.
        """
        ...


class StickerRepository(Protocol):
    """Stores the Sticker Library."""

    def list_all(self) -> list[LibrarySticker]:
        """List every sticker in the order they were added.

        Returns:
            The stickers.
        """
        ...

    def get(self, sticker_id: UUID) -> LibrarySticker | None:
        """Find a sticker.

        Args:
            sticker_id: The sticker's ID.

        Returns:
            The sticker, or None if there is none.
        """
        ...

    def add_new(self, new_stickers: list[ChannelSticker], added_at: datetime) -> int:
        """Add stickers without a note, skipping any already in the library.

        Args:
            new_stickers: The stickers, in order.
            added_at: When they are being added.

        Returns:
            How many were added.
        """
        ...

    def save_note(self, sticker_id: UUID, note: str) -> LibrarySticker | None:
        """Save a sticker's "when to use" note.

        Args:
            sticker_id: The sticker's ID.
            note: The note.

        Returns:
            The saved sticker, or None if there is none.
        """
        ...

    def delete(self, sticker_id: UUID) -> bool:
        """Remove a sticker.

        Args:
            sticker_id: The sticker's ID.

        Returns:
            True if it was removed; False if there was none.
        """
        ...


class PersonalStickerRepository(Protocol):
    """Stores the stickers kept from each User."""

    def list_for_user(self, user_id: UUID) -> list[PersonalSticker]:
        """List a User's Personal Stickers, most recently used first.

        Args:
            user_id: The User.

        Returns:
            The stickers.
        """
        ...

    def get(self, user_id: UUID, sticker_id: UUID) -> PersonalSticker | None:
        """Find one of a User's Personal Stickers.

        Args:
            user_id: The User it must belong to.
            sticker_id: The sticker's ID.

        Returns:
            The sticker, or None if the User has none with that ID.
        """
        ...

    def save_many(self, stickers: list[PersonalSticker]) -> None:
        """Keep stickers, replacing the User's own copy of the same sticker.

        A sticker the User already has, by its unchanging ID, keeps its ID,
        when it was first kept and its later last use; the rest is replaced.

        Args:
            stickers: The stickers to keep.
        """
        ...

    def mark_used(self, user_id: UUID, sticker_id: UUID, used_at: datetime) -> None:
        """Note that one of a User's Personal Stickers was just sent.

        Args:
            user_id: The User it belongs to.
            sticker_id: The sticker's ID.
            used_at: When it was sent.
        """
        ...

    def keep_most_recently_used(self, user_id: UUID, limit: int) -> None:
        """Drop a User's Personal Stickers used longest ago, beyond a limit.

        Args:
            user_id: The User.
            limit: How many to keep.
        """
        ...

    def delete(self, user_id: UUID, sticker_id: UUID) -> bool:
        """Remove one of a User's Personal Stickers.

        Args:
            user_id: The User it must belong to.
            sticker_id: The sticker's ID.

        Returns:
            True if it was removed; False if the User had none with that ID.
        """
        ...

    def count_for_user(self, user_id: UUID) -> int:
        """Count a User's Personal Stickers.

        Args:
            user_id: The User.

        Returns:
            How many they have.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Personal Stickers.

        Args:
            user_id: The User's ID.
        """
        ...


class CheckInRepository(Protocol):
    """Stores Check-in Kinds and the Check-in decisions made for Users."""

    def list_kinds(self) -> list[CheckInKind]:
        """List every Check-in Kind in order.

        Returns:
            The Check-in Kinds.
        """
        ...

    def list_kind_overviews(self, sent_since: datetime) -> list[CheckInKindOverview]:
        """List every Check-in Kind in order with how often it was sent lately.

        Args:
            sent_since: Only Check-ins sent after this are counted.

        Returns:
            The Check-in Kinds with their send counts.
        """
        ...

    def get_kind(self, kind_id: UUID) -> CheckInKind | None:
        """Find one Check-in Kind.

        Args:
            kind_id: The Check-in Kind's ID.

        Returns:
            The Check-in Kind, or None if there is no such Kind.
        """
        ...

    def add_kind(self, details: CheckInKindDetails) -> CheckInKind:
        """Add a Check-in Kind last in the list.

        Args:
            details: Its name and description.

        Returns:
            The saved Check-in Kind.
        """
        ...

    def update_kind(self, kind: CheckInKind) -> CheckInKind:
        """Save a Check-in Kind's name, description and User Memory flag.

        Args:
            kind: The Check-in Kind with its new values.

        Returns:
            The saved Check-in Kind.
        """
        ...

    def delete_kind(self, kind_id: UUID) -> bool:
        """Remove a Check-in Kind; past Check-ins of it keep no Kind.

        Args:
            kind_id: The Check-in Kind's ID.

        Returns:
            True if it was removed; False if there was no such Kind.
        """
        ...

    def list_due_users(self, now: datetime) -> list[User]:
        """List onboarded Users with Check-ins on whose next one is due.

        Users whose Check-ins are off on the Admin side, for everyone or for
        them, are left out but stay due, unless a Check in Now is waiting.
        Pause and quiet hours are not checked here.

        Args:
            now: The time to check at.

        Returns:
            The Users whose next due time is at or before now; a User with no
            due time is never due.
        """
        ...

    def list_opted_in_users(self, search: str, limit: int, offset: int) -> UserPage:
        """List one page of the Users who opted in to Check-ins.

        Args:
            search: Only Users whose name or email holds this, in any case;
                "" for every one.
            limit: The most Users on the page.
            offset: How many matching Users come before the page.

        Returns:
            The page, soonest Due Time first and Users with none last, and
            how many Users match.
        """
        ...

    def save_next_due_times(self, changes: Sequence[NextDueTimeChange]) -> None:
        """Save many Users' next due times, and why each is held back, in one statement.

        A User whose due time changed since it was read is left as it is, so
        a settings change made meanwhile is kept. The Due Time a User was
        first held back at is kept, so their rhythm counts from it.

        Args:
            changes: Each User's due time as read, the one to save, and why
                they are held back.
        """
        ...

    def request_check_ins_now(
        self, user_ids: Sequence[UUID], requested_by: UUID, now: datetime
    ) -> None:
        """Save a Check in Now on many Users and make them due now, in one statement.

        Making them due now ends any hold back, so why it was held back is
        cleared.

        Args:
            user_ids: The Users' IDs.
            requested_by: The Admin who asked.
            now: When they asked.
        """
        ...

    def set_due_now_unless_due_later(self, user_id: UUID, now: datetime) -> None:
        """Make a User with Check-ins on due now, unless they are due later.

        A due time of now also wins over a tick that read the old one and is
        holding the User back meanwhile.

        Args:
            user_id: The User's ID.
            now: The current time.
        """
        ...

    def add(
        self,
        check_in: CheckIn,
        due_at_read: datetime | None,
        next_due_at: datetime,
        pause_until_resumed: bool,
        check_in_now: CheckInNowRequest | None = None,
    ) -> bool:
        """Save a Check-in decision and the User's next due time, if still due.

        Nothing is saved if their due time changed since it was read, e.g.
        because a reply wove this Check-in in already. A decision ends any
        hold back, so why it was held back and the Due Time they were first
        held back at are cleared. The Check in Now it was decided for is
        cleared too; one asked for since is kept.

        Only the next due time and, when asked, the pause are changed, so
        settings the User changed meanwhile are kept.

        Args:
            check_in: The Check-in decision.
            due_at_read: The User's due time as read for the decision.
            next_due_at: When the User's next Check-in may be sent.
            pause_until_resumed: Whether to also pause the User's Check-ins
                until they resume.
            check_in_now: The Check in Now it was decided for; None for a
                scheduled one.

        Returns:
            True if it was saved.
        """
        ...

    def add_woven_in(
        self,
        check_in: CheckIn,
        due_at_read: datetime,
        next_due_at: datetime,
        check_in_now: CheckInNowRequest | None = None,
    ) -> bool:
        """Save a Woven-in Check-in and the User's next due time, if still due.

        Nothing is saved if their due time changed since it was read, e.g.
        because a tick or another reply decided on this Check-in already. A
        decision ends any hold back, so why it was held back and the Due
        Time they were first held back at are cleared. The Check in Now it
        was woven in for is cleared too; one asked for since is kept.

        Args:
            check_in: The Woven-in Check-in.
            due_at_read: The User's due time as read for the reply.
            next_due_at: When the User's next Check-in may be sent.
            check_in_now: The Check in Now it was woven in for; None for a
                scheduled one.

        Returns:
            True if it was saved.
        """
        ...

    def undo_add(
        self,
        check_in: CheckIn,
        next_due_at: datetime,
        end_pause: bool,
        skipped: CheckIn | None,
        held_back_due_at: datetime | None,
        check_in_now: CheckInNowRequest | None,
    ) -> None:
        """Take back a saved Check-in that was never sent, together.

        Only the next due time, the Due Time they were first held back at,
        any Check in Now and, when asked, the pause are changed, so settings
        the User changed meanwhile are kept.

        Args:
            check_in: The saved Check-in to remove.
            next_due_at: When the User's next Check-in may be sent.
            end_pause: Whether to end the pause that saving it started.
            skipped: A Skipped Check-in to save in its place; None for none.
            held_back_due_at: The Due Time it was first due at, so the next
                one keeps the rhythm; None for none.
            check_in_now: The Check in Now it was sent for, put back to wait
                again; None for none.
        """
        ...

    def remove_shared_photo(self, check_in_id: UUID) -> None:
        """Mark a sent Check-in as having sent no Shared Photo.

        Args:
            check_in_id: The Check-in's ID.
        """
        ...

    def count_curiosity_check_ins_since(
        self, user_ids: Sequence[UUID], since: datetime
    ) -> dict[UUID, int]:
        """Count many Users' sent Check-ins that asked a Curiosity, in one query.

        Args:
            user_ids: The Users' IDs.
            since: Only Check-ins sent after this are counted.

        Returns:
            Each User's count; a User with none is left out.
        """
        ...

    def count_unanswered_journey_starts_since(
        self, user_id: UUID, since: datetime
    ) -> int:
        """Count a User's sent Check-ins that start a Journey and got no reply.

        A reply's Journey ask counts an answered one instead.

        Args:
            user_id: The User's ID.
            since: Only Check-ins sent after this are counted.

        Returns:
            How many were sent with no Conversation opened by a reply.
        """
        ...

    def list_recent(self, user_id: UUID, limit: int) -> list[CheckIn]:
        """List a User's newest Check-in decisions, newest first.

        Args:
            user_id: The User's ID.
            limit: The most to list.

        Returns:
            The Check-ins.
        """
        ...

    def list_recent_for_users(
        self, user_ids: Sequence[UUID], limit: int, sent_only: bool
    ) -> dict[UUID, list[CheckIn]]:
        """List many Users' newest Check-in decisions, in one query.

        Args:
            user_ids: The Users' IDs.
            limit: The most to list per User.
            sent_only: Whether to leave out Skipped Check-ins.

        Returns:
            Each User's Check-ins, newest first; a User with none is left out.
        """
        ...

    def list_log(self, since: datetime) -> list[CheckInLogEntry]:
        """List every User's Check-in decisions since a time, newest first.

        Args:
            since: Only decisions after this are listed.

        Returns:
            The decisions with who each User is and, for a Check in Now,
            which Admin asked.
        """
        ...

    def claim_reply(
        self,
        user_id: UUID,
        conversation_id: UUID,
        replied_at: datetime,
        sent_since: datetime,
        woven_in_only: bool = False,
    ) -> CheckIn | None:
        """Mark the User's newest sent Check-in replied, if it can still be.

        Skipped Check-ins are passed over, since nothing was sent.

        Args:
            user_id: The User's ID.
            conversation_id: The Conversation they replied in.
            replied_at: When they replied.
            sent_since: A Check-in sent at or before this can't get a reply.
            woven_in_only: Whether only a Woven-in Check-in may be claimed.

        Returns:
            The Check-in they replied to, or None if their newest sent
            Check-in was already replied to, was sent before `sent_since`, or
            they have none.
        """
        ...

    def find_replied_in(self, conversation_id: UUID) -> CheckIn | None:
        """Find the Check-in the User replied to in a Conversation.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The newest Check-in replied to in it; None for none.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Check-in history.

        Args:
            user_id: The User's ID.
        """
        ...


class FeatureSwitchRepository(Protocol):
    """Stores each Feature's switches, for everyone and per User."""

    def list_for_everyone(self) -> list[FeatureSwitch]:
        """List the stored switches for everyone.

        Returns:
            The switches that are stored, in no set order.
        """
        ...

    def save_for_everyone(
        self, feature: Feature, on: bool, changed_at: datetime, changed_by: UUID
    ) -> None:
        """Save a Feature's switch for everyone.

        Args:
            feature: The Feature.
            on: Whether it is on for everyone.
            changed_at: When it is being changed.
            changed_by: The Admin changing it.
        """
        ...

    def list_for_user(self, user_id: UUID) -> list[FeatureSwitch]:
        """List the switches stored for one User.

        Only switches set to "on" or "off" are stored.

        Args:
            user_id: The User.

        Returns:
            The User's switches, in no set order.
        """
        ...

    def list_for_users(
        self, user_ids: Sequence[UUID]
    ) -> dict[UUID, list[FeatureSwitch]]:
        """List the switches stored for many Users, in one query.

        Args:
            user_ids: The Users.

        Returns:
            Each User's switches, in no set order; a User with none is left
            out.
        """
        ...

    def save_for_user(
        self,
        user_id: UUID,
        feature: Feature,
        on: bool,
        changed_at: datetime,
        changed_by: UUID,
    ) -> None:
        """Save a Feature's switch for one User as on or off.

        Args:
            user_id: The User.
            feature: The Feature.
            on: Whether it is on for the User.
            changed_at: When it is being changed.
            changed_by: The Admin changing it.
        """
        ...

    def remove_for_user(self, user_id: UUID, feature: Feature) -> None:
        """Remove a Feature's switch for one User, so it follows everyone's.

        Args:
            user_id: The User.
            feature: The Feature.
        """
        ...

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's own Feature Switches.

        Args:
            user_id: The User's ID.
        """
        ...


class TierRepository(Protocol):
    """Stores the Tier for everyone and each User's own Tier."""

    def get_for_everyone(self) -> EveryoneTier | None:
        """Read the stored Tier for everyone.

        Returns:
            It with its last change; None while it was never set.
        """
        ...

    def save_for_everyone(
        self, tier: Tier, changed_at: datetime, changed_by: UUID
    ) -> None:
        """Save the Tier for everyone.

        Args:
            tier: The Tier.
            changed_at: When it is being changed.
            changed_by: The Admin changing it.
        """
        ...

    def list_for_users(self, user_ids: Sequence[UUID]) -> dict[UUID, OwnTier]:
        """Read many Users' own Tiers, in one query.

        Args:
            user_ids: The Users.

        Returns:
            Each User's own Tier; a User following everyone's is left out.
        """
        ...

    def save_for_user(
        self, user_id: UUID, tier: Tier, changed_at: datetime, changed_by: UUID
    ) -> None:
        """Save a User's own Tier.

        Args:
            user_id: The User.
            tier: Their own Tier.
            changed_at: When it is being changed.
            changed_by: The Admin changing it.
        """
        ...

    def remove_for_user(self, user_id: UUID) -> None:
        """Remove a User's own Tier, so they follow everyone's.

        Args:
            user_id: The User.
        """
        ...


@dataclass(frozen=True)
class Repositories:
    """Every repository the core needs, so adapters can be swapped as one.

    `with repositories.transaction() as transaction:` runs changes across
    them in one transaction: all of it is saved, or none. Starting one inside
    another joins the outer one.
    """

    users: UserRepository
    telegram_connections: TelegramConnectionRepository
    connection_tokens: ConnectionTokenRepository
    conversations: ConversationRepository
    platform_settings: PlatformSettingsRepository
    copy: CopyRepository
    helplines: HelplineRepository
    safeguard_events: SafeguardEventRepository
    memory_categories: MemoryCategoryRepository
    needs: NeedRepository
    moves: MoveRepository
    understandings: UnderstandingRepository
    casual_plans: CasualPlanRepository
    directions: DirectionRepository
    direct_asks: DirectAskRepository
    gap_notes: GapNoteRepository
    journey_memory: JourneyMemoryRepository
    recognition_points: RecognitionPointRepository
    stage_plans: StagePlanRepository
    user_memory: UserMemoryRepository
    life_threads: LifeThreadRepository
    life_map: LifeMapRepository
    journeys: JourneyRepository
    reflections: ReflectionRepository
    change_plans: ChangePlanRepository
    observations: ObservationRepository
    patterns: PatternRepository
    formulations: FormulationRepository
    curiosities: CuriosityRepository
    move_outcomes: MoveOutcomeRepository
    user_portraits: UserPortraitRepository
    knowledge_base: KnowledgeBaseRepository
    usage: UsageRepository
    stickers: StickerRepository
    personal_stickers: PersonalStickerRepository
    check_ins: CheckInRepository
    feature_switches: FeatureSwitchRepository
    tiers: TierRepository
    pending_auth_account_deletions: PendingAuthAccountDeletionRepository
    model_calls: ModelCallRepository
    transaction: Callable[[], AbstractContextManager["Transaction"]]


class Transaction(Protocol):
    """One transaction across the repositories, with locks for rules that need them."""

    @property
    def repositories(self) -> Repositories:
        """The repositories, each working inside this transaction."""
        ...

    def lock_admins(self) -> list[UUID]:
        """Lock the Admins until the transaction ends, and list them.

        Another transaction locking them waits for this one, then sees its
        changes.

        Returns:
            The IDs of the Users who are Admins.
        """
        ...

    def lock_user(self, user_id: UUID) -> None:
        """Lock one User until the transaction ends.

        Another transaction locking them waits for this one, then sees its
        changes.

        Args:
            user_id: The User's ID.
        """
        ...
