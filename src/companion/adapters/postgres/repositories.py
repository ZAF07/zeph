from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager
from dataclasses import asdict
from datetime import date, datetime
from enum import StrEnum
from functools import partial
from typing import Any, Protocol
from uuid import UUID, uuid4

from psycopg.errors import UniqueViolation
from sqlalchemy import (
    ColumnElement,
    Connection,
    Engine,
    Row,
    Select,
    and_,
    bindparam,
    case,
    delete,
    func,
    or_,
    select,
    tuple_,
    update,
)
from sqlalchemy.dialects.postgresql import (
    JSONB,
    aggregate_order_by,
    distinct_on,
    insert,
)
from sqlalchemy.exc import IntegrityError

from companion.adapters.postgres.tables import (
    check_in_kinds,
    check_ins,
    connection_tokens,
    conversation_messages,
    conversations,
    copy_slots,
    curiosities,
    daily_usage,
    day_summaries,
    deleted_quotes,
    exploration_tries,
    explorations,
    feature_switches,
    helplines,
    knowledge_documents,
    life_threads,
    life_threads_in_mind,
    memory_categories,
    memory_items,
    model_calls,
    move_outcomes,
    moves,
    need_ruled_out_moves,
    needs,
    observations,
    pattern_evidence,
    pattern_exclusion_flags,
    pattern_moves,
    pattern_reactions,
    pattern_types,
    patterns,
    patterns_in_mind,
    patterns_never_again,
    pending_auth_account_deletions,
    personal_stickers,
    platform_settings,
    predictions,
    reply_plans,
    safeguard_events,
    shared_photos,
    stickers,
    telegram_connections,
    thought_experiments,
    understandings,
    unmatched_entries,
    user_feature_switches,
    user_portraits,
    users,
)
from companion.core.features import feature_details
from companion.core.models import (
    AGENDA_AIMS,
    AgendaChanges,
    AimKind,
    Audience,
    BringUpWay,
    CatalogPattern,
    ChannelPhoto,
    ChannelSticker,
    ChatLine,
    ChatRole,
    ChatSetting,
    CheckIn,
    CheckInFrequency,
    CheckInKind,
    CheckInKindDetails,
    CheckInKindOverview,
    CheckInLogEntry,
    CheckInNowRequest,
    CheckInOutcome,
    CheckInSettings,
    CheckInShape,
    ChosenCheckIn,
    ChosenKnowledgeDocument,
    Condition,
    ConnectionToken,
    Conversation,
    ConversationMessage,
    CopySeedSlot,
    CopySlot,
    CountedUnmatchedEntry,
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityKeepingShape,
    CuriosityOutcome,
    CuriositySensitivity,
    CuriosityState,
    CuriosityToRaise,
    CuriosityTreatment,
    DailyUsage,
    DaySummary,
    DeletedQuote,
    Directness,
    EvidenceKind,
    ExcludedEvidence,
    ExclusionFlag,
    Exploration,
    ExplorationApproach,
    ExplorationKind,
    ExplorationNeed,
    ExplorationState,
    ExplorationTry,
    Familiarity,
    FamiliarityCounts,
    Feature,
    FeatureSwitch,
    GuessKind,
    GuessResult,
    HeldBack,
    Helpline,
    HelplineDetails,
    HoldBackReason,
    HowSure,
    KnowledgeDetailsChange,
    KnowledgeDocument,
    KnowledgeFile,
    KnowledgeFileType,
    KnowledgeLookup,
    KnowledgeStatus,
    KnowledgeUpload,
    LearningAim,
    LearningAimShape,
    LearningAimSource,
    LearningAimStatus,
    LibrarySticker,
    LifeThread,
    LifeThreadToSave,
    MemoryCategory,
    MemoryCategoryDetails,
    MemoryCategoryOverview,
    MemoryChanges,
    MemoryItem,
    MemorySource,
    MessageDirection,
    MessageKind,
    ModelCall,
    ModelCallContent,
    ModelCallTrace,
    ModelCallTraceDetails,
    ModelCallTraceOverview,
    ModelStep,
    MoodIntensity,
    Move,
    MoveDetails,
    MoveOutcome,
    MoveOutcomeToSave,
    MoveResult,
    MoveRole,
    Need,
    NeedDetails,
    NextDueTimeChange,
    Observation,
    ObservationDirection,
    OfferedTool,
    Pattern,
    PatternArea,
    PatternEvidence,
    PatternMove,
    PatternMoveCause,
    PatternMoveReason,
    PatternNarrowing,
    PatternPicked,
    PatternReaction,
    PatternState,
    PatternToSave,
    PatternTypeVersion,
    PersonalSticker,
    PlatformSettings,
    Power,
    Prediction,
    PredictionOutcome,
    ReactionToPattern,
    ReadyCheck,
    Relationship,
    RepliedToSender,
    RepliedToText,
    ReplyPlan,
    ReplyPlanForm,
    ReplyPlanShape,
    RiskType,
    SafeguardEvent,
    SafeguardEventOverview,
    SaidReadUnclear,
    SharedPhoto,
    SituationSetting,
    SituationTags,
    Stakes,
    Stance,
    StateGoingIn,
    StoredSetting,
    TaggingShape,
    TelegramConnection,
    ThoughtExperiment,
    ThoughtExperimentDetails,
    ThreadLeftAlone,
    ThreadReaction,
    ThreadToBringUp,
    ToolCallRecord,
    TraceKind,
    TryOutcome,
    Understanding,
    UnderstandingForm,
    UnderstandingShape,
    UnmatchedEntry,
    UnmatchedMark,
    User,
    UserOverview,
    UserPage,
    UserPortrait,
    UserRole,
)
from companion.core.ports import NameTakenError, Repositories, Transaction

UNIQUE_NAME_INDEXES = {"needs_name_key", "moves_name_ignoring_case"}


@contextmanager
def _refusing_taken_names() -> Iterator[None]:
    """Turn a clash on a Need's or Move's unique name into NameTakenError.

    Two saves can both find a name free, then both save it; the unique index
    stops the second.

    Raises:
        NameTakenError: If a save inside clashed on a unique name.
    """
    try:
        yield
    except IntegrityError as error:
        if (
            isinstance(error.orig, UniqueViolation)
            and error.orig.diag.constraint_name in UNIQUE_NAME_INDEXES
        ):
            raise NameTakenError from error
        raise


class Database(Protocol):
    """Where a repository runs its queries: the engine, or one open transaction."""

    def connect(self) -> AbstractContextManager[Connection]:
        """Open a connection for reading.

        Returns:
            The connection, as a context manager.
        """
        ...

    def begin(self) -> AbstractContextManager[Connection]:
        """Open a connection whose changes are saved together.

        Returns:
            The connection, as a context manager.
        """
        ...


def _to_user(row: Row[Any]) -> User:
    """Turn a `users` row into a User.

    Args:
        row: The database row.

    Returns:
        The User.
    """
    return User(
        id=row.id,
        auth_id=row.auth_id,
        email=row.email,
        created_at=row.created_at,
        name=row.name,
        onboarding_reasons=tuple(row.onboarding_reasons),
        onboarding_note=row.onboarding_note,
        country=row.country,
        time_zone=row.time_zone,
        ai_notice_acknowledged_at=row.ai_notice_acknowledged_at,
        user_memory_enabled=row.user_memory_enabled,
        photo_viewing_enabled=row.photo_viewing_enabled,
        directness=Directness(row.directness),
        onboarding_completed_at=row.onboarding_completed_at,
        role=UserRole(row.role),
        check_ins=CheckInSettings(
            enabled=row.check_ins_enabled,
            frequency=CheckInFrequency(row.check_in_frequency),
            quiet_hours_start=row.quiet_hours_start,
            quiet_hours_end=row.quiet_hours_end,
            paused=row.check_ins_paused,
            paused_until=row.check_ins_paused_until,
            next_due_at=row.check_in_next_due_at,
            held_back=(
                HeldBack(
                    reason=HoldBackReason(row.check_in_held_back_reason),
                    until=row.check_in_held_back_until,
                )
                if row.check_in_held_back_reason is not None
                else None
            ),
            held_back_due_at=row.check_in_held_back_due_at,
            check_in_now=(
                CheckInNowRequest(
                    requested_by=row.check_in_now_requested_by,
                    requested_at=row.check_in_now_requested_at,
                )
                if row.check_in_now_requested_at is not None
                else None
            ),
        ),
        settings_changed_in_chat=_to_setting_stamps(row.settings_changed_in_chat),
        settings_changed_by_admin=_to_setting_stamps(row.settings_changed_by_admin),
        data_deletion_requested_at=row.data_deletion_requested_at,
        familiarity=Familiarity(row.familiarity),
        contested_gathering_enabled=row.contested_gathering_enabled,
    )


def _to_setting_stamps(saved: dict[str, str]) -> dict[ChatSetting, datetime]:
    """Turn saved "when each setting was changed" stamps into datetimes.

    Args:
        saved: The JSONB column's value, by setting name.

    Returns:
        When each setting was changed.
    """
    return {
        ChatSetting(setting): datetime.fromisoformat(changed_at)
        for setting, changed_at in saved.items()
    }


def _from_setting_stamps(stamps: dict[ChatSetting, datetime]) -> dict[str, str]:
    """Turn "when each setting was changed" stamps into a JSONB column's value.

    Args:
        stamps: When each setting was changed.

    Returns:
        The value to save, by setting name.
    """
    return {
        setting.value: changed_at.isoformat() for setting, changed_at in stamps.items()
    }


def _to_need(row: Row[Any], ruled_out_move_ids: frozenset[UUID]) -> Need:
    """Turn a `needs` row into a Need.

    Args:
        row: The row.
        ruled_out_move_ids: The Moves it rules out.

    Returns:
        The Need.
    """
    return Need(
        id=row.id,
        name=row.name,
        when_it_fits=row.when_it_fits,
        how_to_reply=row.how_to_reply,
        sort_order=row.sort_order,
        is_fallback=row.is_fallback,
        ruled_out_move_ids=ruled_out_move_ids,
        curiosities=CuriosityTreatment(row.curiosities),
    )


def _ruled_out_move_ids(
    connection: Connection, need_ids: Sequence[UUID]
) -> dict[UUID, frozenset[UUID]]:
    """Read the Moves each of some Needs rules out.

    Args:
        connection: Where to read them.
        need_ids: The Needs' IDs.

    Returns:
        Each Need's ruled-out Move IDs; none for a Need that rules none out.
    """
    rows = connection.execute(
        select(need_ruled_out_moves).where(need_ruled_out_moves.c.need_id.in_(need_ids))
    ).all()
    move_ids: dict[UUID, set[UUID]] = {need_id: set() for need_id in need_ids}
    for row in rows:
        move_ids[row.need_id].add(row.move_id)
    return {need_id: frozenset(ids) for need_id, ids in move_ids.items()}


def _to_move(row: Row[Any]) -> Move:
    """Turn a `moves` row into a Move.

    Args:
        row: The row.

    Returns:
        The Move.
    """
    return Move(
        id=row.id,
        name=row.name,
        when_it_fits=row.when_it_fits,
        how_to_do_it=row.how_to_do_it,
        sort_order=row.sort_order,
        needed_feature=(
            None if row.needed_feature is None else Feature(row.needed_feature)
        ),
        asks_a_question=row.asks_a_question,
    )


def _move_values(details: MoveDetails) -> dict[str, Any]:
    """Turn a Move's details into `moves` column values.

    Args:
        details: The Move's details.

    Returns:
        The values, by column.
    """
    return {
        "name": details.name,
        "when_it_fits": details.when_it_fits,
        "how_to_do_it": details.how_to_do_it,
        "needed_feature": (
            None if details.needed_feature is None else details.needed_feature.value
        ),
        "asks_a_question": details.asks_a_question,
    }


def _save_ruled_out_moves(
    connection: Connection, need_id: UUID, move_ids: frozenset[UUID]
) -> None:
    """Replace the Moves a Need rules out.

    Args:
        connection: Where to save them, inside the Need's save.
        need_id: The Need's ID.
        move_ids: The Moves it now rules out.
    """
    connection.execute(
        delete(need_ruled_out_moves).where(need_ruled_out_moves.c.need_id == need_id)
    )
    if move_ids:
        connection.execute(
            insert(need_ruled_out_moves).values(
                [{"need_id": need_id, "move_id": move_id} for move_id in move_ids]
            )
        )


def _to_check_in_kind(row: Row[Any]) -> CheckInKind:
    """Turn a `check_in_kinds` row into a CheckInKind.

    Args:
        row: The database row.

    Returns:
        The Check-in Kind.
    """
    return CheckInKind(
        id=row.id,
        name=row.name,
        description=row.description,
        sort_order=row.sort_order,
        sends_shared_photo=row.sends_shared_photo,
        raises_curiosity=row.raises_curiosity,
        shares_pattern=row.shares_pattern,
    )


def _to_connection(row: Row[Any]) -> TelegramConnection:
    """Turn a `telegram_connections` row into a TelegramConnection.

    Args:
        row: The database row.

    Returns:
        The Telegram Connection.
    """
    return TelegramConnection(
        user_id=row.user_id,
        telegram_user_id=row.telegram_user_id,
        telegram_chat_id=row.telegram_chat_id,
        telegram_username=row.telegram_username,
        connected_at=row.connected_at,
    )


def _to_token(row: Row[Any]) -> ConnectionToken:
    """Turn a `connection_tokens` row into a ConnectionToken.

    Args:
        row: The database row.

    Returns:
        The connection token.
    """
    return ConnectionToken(
        user_id=row.user_id,
        token=row.token,
        created_at=row.created_at,
        expires_at=row.expires_at,
        used_at=row.used_at,
        rejected_at=row.rejected_at,
    )


def _to_conversation(row: Row[Any]) -> Conversation:
    """Turn a `conversations` row into a Conversation.

    Args:
        row: The database row.

    Returns:
        The Conversation.
    """
    return Conversation(
        id=row.id,
        user_id=row.user_id,
        started_at=row.started_at,
        last_message_at=row.last_message_at,
        ended_at=row.ended_at,
    )


def _to_message(row: Row[Any]) -> ConversationMessage:
    """Turn a `conversation_messages` row into a ConversationMessage.

    Args:
        row: The database row.

    Returns:
        The message.
    """
    return ConversationMessage(
        id=row.id,
        conversation_id=row.conversation_id,
        direction=MessageDirection(row.direction),
        kind=MessageKind(row.kind),
        content=row.content,
        sent_at=row.sent_at,
        photos=tuple(ChannelPhoto(**photo) for photo in row.photos),
        sticker=ChannelSticker(**row.sticker) if row.sticker else None,
        replied_to=_to_replied_to(row.replied_to) if row.replied_to else None,
        chat_message_id=row.chat_message_id,
    )


def _replied_to_json(replied_to: RepliedToText | None) -> dict[str, str] | None:
    """Write a Replied-to Text as JSON for the `replied_to` column.

    Args:
        replied_to: The Replied-to Text, if any.

    Returns:
        Its fields, with when it was sent as an ISO time and without the
        photo it holds; None if there is none.
    """
    if replied_to is None:
        return None
    return {
        "sender": replied_to.sender.value,
        "sent_at": replied_to.sent_at.isoformat(),
        "kind": replied_to.kind.value,
        "text": replied_to.text,
        "photo_note": replied_to.photo_note,
    }


def _to_replied_to(stored: dict[str, str]) -> RepliedToText:
    """Read a Replied-to Text from the `replied_to` column.

    Args:
        stored: The column's JSON.

    Returns:
        The Replied-to Text.
    """
    return RepliedToText(
        sender=RepliedToSender(stored["sender"]),
        sent_at=datetime.fromisoformat(stored["sent_at"]),
        kind=MessageKind(stored["kind"]),
        text=stored["text"],
        photo_note=stored.get("photo_note", ""),
    )


def _to_memory_category(row: Row[Any]) -> MemoryCategory:
    """Turn a `memory_categories` row into a MemoryCategory.

    Args:
        row: The database row.

    Returns:
        The Memory Category.
    """
    return MemoryCategory(
        id=row.id,
        name=row.name,
        description=row.description,
        always_include=row.always_include,
        archived=row.archived,
        sort_order=row.sort_order,
    )


def _to_library_sticker(row: Row[Any]) -> LibrarySticker:
    """Turn a `stickers` row into a LibrarySticker.

    Args:
        row: The database row.

    Returns:
        The sticker.
    """
    return LibrarySticker(
        id=row.id,
        file_id=row.file_id,
        file_unique_id=row.file_unique_id,
        emoji=row.emoji,
        set_name=row.set_name,
        preview_file_id=row.preview_file_id,
        note=row.note,
        added_at=row.added_at,
    )


def _to_personal_sticker(row: Row[Any]) -> PersonalSticker:
    """Turn a `personal_stickers` row into a PersonalSticker.

    Args:
        row: The database row.

    Returns:
        The sticker.
    """
    return PersonalSticker(
        id=row.id,
        user_id=row.user_id,
        file_id=row.file_id,
        file_unique_id=row.file_unique_id,
        emoji=row.emoji,
        set_name=row.set_name,
        preview_file_id=row.preview_file_id,
        note=row.note,
        kept_at=row.kept_at,
        last_used_at=row.last_used_at,
    )


def _to_memory_item(row: Row[Any]) -> MemoryItem:
    """Turn a `memory_items` row into a MemoryItem.

    Args:
        row: The database row.

    Returns:
        The Memory Item.
    """
    return MemoryItem(
        id=row.id,
        user_id=row.user_id,
        category_id=row.category_id,
        content=row.content,
        source=MemorySource(row.source),
        source_conversation_id=row.source_conversation_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _memory_item_values(item: MemoryItem) -> dict[str, Any]:
    """Turn a MemoryItem into the values of a `memory_items` row.

    Args:
        item: The Memory Item.

    Returns:
        The column values.
    """
    return {
        "id": item.id,
        "user_id": item.user_id,
        "category_id": item.category_id,
        "content": item.content,
        "source": item.source.value,
        "source_conversation_id": item.source_conversation_id,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


SUMMARY_COLUMNS = [column for column in day_summaries.c if column.name != "embedding"]


def _to_summary(row: Row[Any]) -> DaySummary:
    """Turn a `day_summaries` row into a DaySummary.

    Args:
        row: The database row.

    Returns:
        The Day Summary.
    """
    return DaySummary(
        id=row.id,
        user_id=row.user_id,
        day=row.day,
        summary=row.summary,
        mood=row.mood,
        written_at=row.written_at,
        offered=row.offered,
    )


def _to_shared_photo(row: Row[Any]) -> SharedPhoto:
    """Turn a `shared_photos` row into a SharedPhoto.

    Args:
        row: The database row.

    Returns:
        The Shared Photo.
    """
    return SharedPhoto(
        id=row.id,
        user_id=row.user_id,
        file_id=row.file_id,
        file_unique_id=row.file_unique_id,
        description=row.description,
        note=row.note,
        caption=row.caption,
        sent_at=row.sent_at,
        conversation_id=row.conversation_id,
    )


def _to_knowledge_document(row: Row[Any]) -> KnowledgeDocument:
    """Turn a `knowledge_documents` row into a Knowledge document.

    Args:
        row: The database row.

    Returns:
        The document, without its file.
    """
    return KnowledgeDocument(
        id=row.id,
        title=row.title,
        source=row.source,
        tradition=row.tradition,
        file_name=row.file_name,
        file_type=KnowledgeFileType(row.file_type),
        status=KnowledgeStatus(row.status),
        failure_reason=row.failure_reason,
        text_edited=row.text_edited,
        created_at=row.created_at,
        when_it_helps=row.when_it_helps,
    )


def _to_helpline(row: Row[Any]) -> Helpline:
    """Turn a `helplines` row into a Helpline.

    Args:
        row: The database row.

    Returns:
        The Helpline.
    """
    return Helpline(
        id=row.id,
        country=row.country,
        details=HelplineDetails(name=row.name, number=row.number, hours=row.hours),
        sort_order=row.sort_order,
    )


class PostgresUserRepository:
    """Stores Users in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def get(self, user_id: UUID) -> User | None:
        """Find a User by our ID.

        Args:
            user_id: The User's ID.

        Returns:
            The User, or None if there is none.
        """
        with self._database.connect() as connection:
            row = connection.execute(select(users).where(users.c.id == user_id)).first()
        return _to_user(row) if row else None

    def get_many(self, user_ids: Sequence[UUID]) -> list[User]:
        """Find many Users by our IDs, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            The Users found, in the order of the IDs given.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(users).where(users.c.id.in_(user_ids))
            ).all()
        found = {row.id: _to_user(row) for row in rows}
        return [found[user_id] for user_id in user_ids if user_id in found]

    def get_by_auth_id(self, auth_id: str) -> User | None:
        """Find a User by the auth provider's account ID.

        Args:
            auth_id: The auth provider's account ID.

        Returns:
            The User, or None if there is none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(users).where(users.c.auth_id == auth_id)
            ).first()
        return _to_user(row) if row else None

    def add(self, user: User) -> User:
        """Save a new User, or return the existing one with the same auth ID.

        Args:
            user: The User to save.

        Returns:
            The saved User.
        """
        statement = (
            insert(users)
            .values(
                id=user.id,
                auth_id=user.auth_id,
                email=user.email,
                created_at=user.created_at,
                role=user.role.value,
            )
            .on_conflict_do_nothing(index_elements=[users.c.auth_id])
        )
        with self._database.begin() as connection:
            connection.execute(statement)
            row = connection.execute(
                select(users).where(users.c.auth_id == user.auth_id)
            ).one()
        return _to_user(row)

    def update(self, user: User) -> User:
        """Save changes to an existing User's profile and preferences.

        Args:
            user: The User with their new values.

        Returns:
            The saved User.
        """
        held_back = user.check_ins.held_back
        check_in_now = user.check_ins.check_in_now
        statement = (
            update(users)
            .where(users.c.id == user.id)
            .values(
                name=user.name,
                onboarding_reasons=list(user.onboarding_reasons),
                onboarding_note=user.onboarding_note,
                country=user.country,
                time_zone=user.time_zone,
                ai_notice_acknowledged_at=user.ai_notice_acknowledged_at,
                user_memory_enabled=user.user_memory_enabled,
                photo_viewing_enabled=user.photo_viewing_enabled,
                directness=user.directness.value,
                contested_gathering_enabled=user.contested_gathering_enabled,
                onboarding_completed_at=user.onboarding_completed_at,
                check_ins_enabled=user.check_ins.enabled,
                check_in_frequency=user.check_ins.frequency.value,
                quiet_hours_start=user.check_ins.quiet_hours_start,
                quiet_hours_end=user.check_ins.quiet_hours_end,
                check_ins_paused=user.check_ins.paused,
                check_ins_paused_until=user.check_ins.paused_until,
                check_in_next_due_at=user.check_ins.next_due_at,
                check_in_held_back_due_at=user.check_ins.held_back_due_at,
                check_in_held_back_reason=(
                    held_back.reason.value if held_back is not None else None
                ),
                check_in_held_back_until=(
                    held_back.until if held_back is not None else None
                ),
                check_in_now_requested_by=(
                    check_in_now.requested_by if check_in_now is not None else None
                ),
                check_in_now_requested_at=(
                    check_in_now.requested_at if check_in_now is not None else None
                ),
                settings_changed_in_chat=_from_setting_stamps(
                    user.settings_changed_in_chat
                ),
                settings_changed_by_admin=_from_setting_stamps(
                    user.settings_changed_by_admin
                ),
                data_deletion_requested_at=user.data_deletion_requested_at,
            )
            .returning(users)
        )
        with self._database.begin() as connection:
            row = connection.execute(statement).one()
        return _to_user(row)

    def list_overviews(self) -> list[UserOverview]:
        """List every User with their activity counts, newest sign-up first.

        Returns:
            One overview per User.
        """
        conversation_count = (
            select(func.count())
            .select_from(conversations)
            .where(conversations.c.user_id == users.c.id)
            .scalar_subquery()
        )
        messages_sent = (
            select(func.count())
            .select_from(conversation_messages.join(conversations))
            .where(
                conversations.c.user_id == users.c.id,
                conversation_messages.c.direction == MessageDirection.INCOMING.value,
            )
            .scalar_subquery()
        )
        life_thread_count = (
            select(func.count())
            .select_from(life_threads)
            .where(life_threads.c.user_id == users.c.id)
            .scalar_subquery()
        )
        move_outcome_count = (
            select(func.count())
            .select_from(move_outcomes)
            .where(move_outcomes.c.user_id == users.c.id)
            .scalar_subquery()
        )
        kept_quote_count = (
            select(func.count())
            .select_from(observations)
            .where(observations.c.user_id == users.c.id)
            .scalar_subquery()
        )
        has_portrait = (
            select(user_portraits.c.user_id)
            .where(
                user_portraits.c.user_id == users.c.id,
                user_portraits.c.text.is_not(None),
            )
            .exists()
        )
        telegram_connected = (
            select(telegram_connections.c.user_id)
            .where(telegram_connections.c.user_id == users.c.id)
            .exists()
        )
        statement = select(
            users,
            telegram_connected.label("telegram_connected"),
            conversation_count.label("conversation_count"),
            messages_sent.label("messages_sent"),
            life_thread_count.label("life_thread_count"),
            has_portrait.label("has_portrait"),
            move_outcome_count.label("move_outcome_count"),
            kept_quote_count.label("kept_quote_count"),
        ).order_by(users.c.created_at.desc())
        pattern_count_statement = select(
            patterns.c.user_id, patterns.c.state, func.count()
        ).group_by(patterns.c.user_id, patterns.c.state)
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
            pattern_count_rows = connection.execute(pattern_count_statement).all()
        pattern_counts: dict[UUID, dict[PatternState, int]] = {}
        for user_id, state, count in pattern_count_rows:
            pattern_counts.setdefault(user_id, {})[PatternState(state)] = count
        return [
            UserOverview(
                user=_to_user(row),
                telegram_connected=row.telegram_connected,
                conversation_count=row.conversation_count,
                messages_sent=row.messages_sent,
                life_thread_count=row.life_thread_count,
                has_portrait=row.has_portrait,
                move_outcome_count=row.move_outcome_count,
                kept_quote_count=row.kept_quote_count,
                pattern_counts={
                    state: pattern_counts.get(row.id, {}).get(state, 0)
                    for state in PatternState
                },
            )
            for row in rows
        ]

    def count_admins(self) -> int:
        """Count the Users who are Admins.

        Returns:
            How many Admins there are.
        """
        with self._database.connect() as connection:
            admin_count = connection.execute(
                select(func.count())
                .select_from(users)
                .where(users.c.role == UserRole.ADMIN.value)
            ).scalar_one()
        return int(admin_count)

    def promote_to_admin(self, user_id: UUID) -> User:
        """Make a User an Admin.

        Args:
            user_id: The User's ID.

        Returns:
            The saved User.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(users)
                .where(users.c.id == user_id)
                .values(role=UserRole.ADMIN.value)
                .returning(users)
            ).one()
        return _to_user(row)

    def demote_to_user(self, user_id: UUID) -> User:
        """Make an Admin a plain User.

        Args:
            user_id: The Admin's ID.

        Returns:
            The saved User.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(users)
                .where(users.c.id == user_id)
                .values(role=UserRole.USER.value)
                .returning(users)
            ).one()
        return _to_user(row)

    def delete(self, user_id: UUID) -> bool:
        """Delete a User: their profile and settings.

        Any rows of theirs still left go through the tables' cascading
        foreign keys.

        Args:
            user_id: The User's ID.

        Returns:
            True if they were deleted; False if there was no such User.
        """
        with self._database.begin() as connection:
            deleted_id = connection.execute(
                delete(users).where(users.c.id == user_id).returning(users.c.id)
            ).scalar_one_or_none()
        return deleted_id is not None

    def familiarity_counts(self, user_id: UUID) -> FamiliarityCounts:
        """Count what the Companion has of a User, for their Familiarity.

        Args:
            user_id: The User's ID.

        Returns:
            Their Conversations, Life Threads, Observations from real
            stories and Patterns in each state.
        """
        conversation_count = (
            select(func.count())
            .select_from(conversations)
            .where(conversations.c.user_id == user_id)
            .scalar_subquery()
        )
        life_thread_count = (
            select(func.count())
            .select_from(life_threads)
            .where(life_threads.c.user_id == user_id)
            .scalar_subquery()
        )
        real_story_count = (
            select(func.count())
            .select_from(observations)
            .where(
                observations.c.user_id == user_id,
                observations.c.evidence_kind == EvidenceKind.REAL_STORY,
            )
            .scalar_subquery()
        )
        with self._database.connect() as connection:
            counts = connection.execute(
                select(
                    conversation_count.label("conversations"),
                    life_thread_count.label("life_threads"),
                    real_story_count.label("real_stories"),
                )
            ).one()
            pattern_rows = connection.execute(
                select(patterns.c.state, func.count())
                .where(patterns.c.user_id == user_id)
                .group_by(patterns.c.state)
            ).all()
        return FamiliarityCounts(
            conversations=counts.conversations,
            life_threads=counts.life_threads,
            real_story_observations=counts.real_stories,
            pattern_states={
                PatternState(state): count for state, count in pattern_rows
            },
        )

    def save_familiarity(self, user_id: UUID, familiarity: Familiarity) -> None:
        """Save how well the Companion knows a User.

        Args:
            user_id: The User's ID.
            familiarity: Their Familiarity now.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(users)
                .where(users.c.id == user_id)
                .values(familiarity=familiarity.value)
            )


class PostgresPendingAuthAccountDeletionRepository:
    """Stores the auth provider accounts still to delete in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_auth_ids(self) -> list[str]:
        """List the auth IDs of the accounts still to delete, oldest first.

        Returns:
            The auth IDs.
        """
        with self._database.connect() as connection:
            return list(
                connection.execute(
                    select(pending_auth_account_deletions.c.auth_id).order_by(
                        pending_auth_account_deletions.c.added_at
                    )
                ).scalars()
            )

    def add(self, auth_id: str, added_at: datetime) -> None:
        """Note an auth provider account as still to delete.

        Adding one already on the list changes nothing.

        Args:
            auth_id: The auth provider's account ID.
            added_at: When it was added.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(pending_auth_account_deletions)
                .values(auth_id=auth_id, added_at=added_at)
                .on_conflict_do_nothing()
            )

    def complete(self, auth_id: str) -> None:
        """Take an account off the list, once it is deleted at the auth provider.

        Args:
            auth_id: The auth provider's account ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(pending_auth_account_deletions).where(
                    pending_auth_account_deletions.c.auth_id == auth_id
                )
            )


class PostgresTelegramConnectionRepository:
    """Stores Telegram Connections in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def get_by_user(self, user_id: UUID) -> TelegramConnection | None:
        """Find a User's Telegram Connection.

        Args:
            user_id: The User's ID.

        Returns:
            The connection, or None if the User has none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(telegram_connections).where(
                    telegram_connections.c.user_id == user_id
                )
            ).first()
        return _to_connection(row) if row else None

    def list_for_users(
        self, user_ids: Sequence[UUID]
    ) -> dict[UUID, TelegramConnection]:
        """Find many Users' Telegram Connections, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            Each User's connection; a User with none is left out.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(telegram_connections).where(
                    telegram_connections.c.user_id.in_(user_ids)
                )
            ).all()
        return {row.user_id: _to_connection(row) for row in rows}

    def get_by_telegram_user(self, telegram_user_id: int) -> TelegramConnection | None:
        """Find the Telegram Connection for a Telegram account.

        Args:
            telegram_user_id: The Telegram account's ID.

        Returns:
            The connection, or None if the account is not connected.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(telegram_connections).where(
                    telegram_connections.c.telegram_user_id == telegram_user_id
                )
            ).first()
        return _to_connection(row) if row else None

    def save(self, connection: TelegramConnection) -> None:
        """Save a User's Telegram Connection, replacing any they had.

        Args:
            connection: The connection to save.
        """
        values = {
            "user_id": connection.user_id,
            "telegram_user_id": connection.telegram_user_id,
            "telegram_chat_id": connection.telegram_chat_id,
            "telegram_username": connection.telegram_username,
            "connected_at": connection.connected_at,
        }
        statement = (
            insert(telegram_connections)
            .values(**values)
            .on_conflict_do_update(
                index_elements=[telegram_connections.c.user_id], set_=values
            )
        )
        with self._database.begin() as db:
            db.execute(statement)

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Telegram Connection.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(telegram_connections).where(
                    telegram_connections.c.user_id == user_id
                )
            )


class PostgresConnectionTokenRepository:
    """Stores connection tokens in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, token: ConnectionToken) -> None:
        """Save a new connection token.

        Args:
            token: The token to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(connection_tokens).values(
                    token=token.token,
                    user_id=token.user_id,
                    created_at=token.created_at,
                    expires_at=token.expires_at,
                    used_at=token.used_at,
                    rejected_at=token.rejected_at,
                )
            )

    def get(self, token: str) -> ConnectionToken | None:
        """Find a connection token by its code.

        Args:
            token: The code.

        Returns:
            The token, or None if there is none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(connection_tokens).where(connection_tokens.c.token == token)
            ).first()
        return _to_token(row) if row else None

    def get_latest_for_user(self, user_id: UUID) -> ConnectionToken | None:
        """Find the newest connection token a User asked for.

        Args:
            user_id: The User's ID.

        Returns:
            The newest token, or None if the User has never asked for one.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(connection_tokens)
                .where(connection_tokens.c.user_id == user_id)
                .order_by(connection_tokens.c.created_at.desc())
                .limit(1)
            ).first()
        return _to_token(row) if row else None

    def claim(self, token: str, used_at: datetime) -> bool:
        """Mark a token used, in one step, only if it is still active.

        Args:
            token: The code.
            used_at: When it is being used.

        Returns:
            True if this call claimed the token; False if it was already used,
            refused or expired, so two requests can never both use one token.
        """
        with self._database.begin() as connection:
            claimed = connection.execute(
                update(connection_tokens)
                .where(
                    connection_tokens.c.token == token,
                    connection_tokens.c.used_at.is_(None),
                    connection_tokens.c.rejected_at.is_(None),
                    connection_tokens.c.expires_at > used_at,
                )
                .values(used_at=used_at)
                .returning(connection_tokens.c.token)
            ).first()
        return claimed is not None

    def mark_rejected(self, token: str, rejected_at: datetime) -> None:
        """Record that a token was refused because the Telegram account is taken.

        Args:
            token: The code.
            rejected_at: When it was refused.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(connection_tokens)
                .where(connection_tokens.c.token == token)
                .values(rejected_at=rejected_at)
            )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every connection token of a User's.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(connection_tokens).where(connection_tokens.c.user_id == user_id)
            )


class PostgresConversationRepository:
    """Stores Conversations and their messages in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def get_latest_for_user(self, user_id: UUID) -> Conversation | None:
        """Find a User's newest Conversation.

        Args:
            user_id: The User's ID.

        Returns:
            The newest Conversation, or None if the User has never had one.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(conversations)
                .where(conversations.c.user_id == user_id)
                .order_by(conversations.c.last_message_at.desc())
                .limit(1)
            ).first()
        return _to_conversation(row) if row else None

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
        with self._database.connect() as connection:
            rows = connection.execute(
                select(conversations)
                .where(conversations.c.user_id.in_(user_ids))
                .order_by(
                    conversations.c.user_id, conversations.c.last_message_at.desc()
                )
                .ext(distinct_on(conversations.c.user_id))
            ).all()
        return {row.user_id: _to_conversation(row) for row in rows}

    def add(self, conversation: Conversation) -> None:
        """Save a new Conversation.

        Args:
            conversation: The Conversation to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(conversations).values(
                    id=conversation.id,
                    user_id=conversation.user_id,
                    started_at=conversation.started_at,
                    last_message_at=conversation.last_message_at,
                )
            )

    def add_message(self, message: ConversationMessage) -> None:
        """Save a message and make it the Conversation's newest message.

        Args:
            message: The message to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(conversation_messages).values(
                    id=message.id,
                    conversation_id=message.conversation_id,
                    direction=message.direction.value,
                    kind=message.kind.value,
                    content=message.content,
                    sent_at=message.sent_at,
                    photos=[asdict(photo) for photo in message.photos],
                    sticker=asdict(message.sticker) if message.sticker else None,
                    replied_to=_replied_to_json(message.replied_to),
                    chat_message_id=message.chat_message_id,
                )
            )
            connection.execute(
                update(conversations)
                .where(conversations.c.id == message.conversation_id)
                .values(last_message_at=message.sent_at)
            )

    def add_message_if_open(self, message: ConversationMessage) -> bool:
        """Save a message, but only if its Conversation has not been ended.

        The Conversation row is updated first, which locks it, so `end_quiet`
        running at the same time either waits and then sees the new message,
        or ends the Conversation first and the message is refused.

        Args:
            message: The message to save.

        Returns:
            True if it was saved; False if the Conversation was ended.
        """
        with self._database.begin() as connection:
            open_conversation = connection.execute(
                update(conversations)
                .where(
                    conversations.c.id == message.conversation_id,
                    conversations.c.ended_at.is_(None),
                )
                .values(last_message_at=message.sent_at)
                .returning(conversations.c.id)
            ).first()
            if open_conversation is None:
                return False
            connection.execute(
                insert(conversation_messages).values(
                    id=message.id,
                    conversation_id=message.conversation_id,
                    direction=message.direction.value,
                    kind=message.kind.value,
                    content=message.content,
                    sent_at=message.sent_at,
                    photos=[asdict(photo) for photo in message.photos],
                    sticker=asdict(message.sticker) if message.sticker else None,
                    replied_to=_replied_to_json(message.replied_to),
                    chat_message_id=message.chat_message_id,
                )
            )
        return True

    def list_messages(self, conversation_id: UUID) -> list[ConversationMessage]:
        """List a Conversation's messages in the order they were saved.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The messages.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(conversation_messages)
                .where(conversation_messages.c.conversation_id == conversation_id)
                .order_by(conversation_messages.c.position)
            ).all()
        return [_to_message(row) for row in rows]

    def list_user_messages_between(
        self, user_id: UUID, start: datetime, end: datetime | None = None
    ) -> list[ConversationMessage]:
        """List every message a User and the Companion sent in a span of time.

        Only Conversations with a message since the start are searched.

        Args:
            user_id: The User's ID.
            start: The earliest time sent, included.
            end: The latest time sent, left out; None for no end.

        Returns:
            The messages, in the order they were saved.
        """
        query = (
            select(conversation_messages)
            .join(
                conversations,
                conversations.c.id == conversation_messages.c.conversation_id,
            )
            .where(
                conversations.c.user_id == user_id,
                conversations.c.last_message_at >= start,
                conversation_messages.c.sent_at >= start,
            )
            .order_by(conversation_messages.c.position)
        )
        if end is not None:
            query = query.where(conversation_messages.c.sent_at < end)
        with self._database.connect() as connection:
            rows = connection.execute(query).all()
        return [_to_message(row) for row in rows]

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
        with self._database.connect() as connection:
            rows = connection.execute(
                select(conversations)
                .where(
                    conversations.c.user_id == user_id,
                    conversations.c.started_at >= start,
                    conversations.c.started_at < end,
                )
                .order_by(conversations.c.started_at)
            ).all()
        return [_to_conversation(row) for row in rows]

    def end_quiet(self, quiet_since: datetime, ended_at: datetime) -> None:
        """End every open Conversation with no message since a given time.

        Args:
            quiet_since: Conversations whose newest message is at or before
                this time are ended.
            ended_at: When they are being ended.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(conversations)
                .where(
                    conversations.c.ended_at.is_(None),
                    conversations.c.last_message_at <= quiet_since,
                )
                .values(ended_at=ended_at)
            )

    def list_ended_unprocessed(self) -> list[Conversation]:
        """List ended Conversations not yet processed, oldest first.

        Returns:
            The Conversations.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(conversations)
                .where(
                    conversations.c.ended_at.is_not(None),
                    conversations.c.processed_at.is_(None),
                )
                .order_by(conversations.c.ended_at)
            ).all()
        return [_to_conversation(row) for row in rows]

    def delete_messages_sent_before(self, cutoff: datetime) -> None:
        """Delete every message sent before a time; Conversations stay.

        Args:
            cutoff: Messages sent before this are deleted.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(conversation_messages).where(
                    conversation_messages.c.sent_at < cutoff
                )
            )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Conversations and their messages.

        The messages go through the table's cascading foreign key.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(conversations).where(conversations.c.user_id == user_id)
            )


class PostgresPlatformSettingsRepository:
    """Reads platform settings from Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def load(self) -> PlatformSettings:
        """Read every setting in one query.

        Returns:
            The settings as they are now.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(platform_settings.c.key, platform_settings.c.value)
            ).all()
        return PlatformSettings({row.key: row.value for row in rows})

    def get_many(self, keys: Sequence[str]) -> list[StoredSetting]:
        """Read several settings with when and by whom they were last saved.

        Args:
            keys: The settings' keys.

        Returns:
            The settings that exist, in the order of `keys`.
        """
        statement = (
            select(
                platform_settings.c.key,
                platform_settings.c.value,
                platform_settings.c.updated_at,
                func.coalesce(users.c.name, users.c.email).label("updated_by_name"),
            )
            .select_from(platform_settings.outerjoin(users))
            .where(platform_settings.c.key.in_(keys))
        )
        with self._database.connect() as connection:
            rows = {row.key: row for row in connection.execute(statement).all()}
        return [
            StoredSetting(
                key=key,
                value=rows[key].value,
                updated_at=rows[key].updated_at,
                updated_by_name=rows[key].updated_by_name,
            )
            for key in keys
            if key in rows
        ]

    def save_many(
        self, values: Mapping[str, Any], updated_at: datetime, updated_by: UUID
    ) -> None:
        """Save new values for several settings in one step.

        Args:
            values: The new value for each setting key.
            updated_at: When they are being saved.
            updated_by: The Admin saving them.
        """
        with self._database.begin() as connection:
            for key, value in values.items():
                connection.execute(
                    update(platform_settings)
                    .where(platform_settings.c.key == key)
                    .values(value=value, updated_at=updated_at, updated_by=updated_by)
                )


class PostgresPatternCatalogRepository:
    """Stores Pattern Type versions in Postgres, one row per version."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_versions(self) -> list[PatternTypeVersion]:
        """List every stored version of every Pattern Type.

        Returns:
            The versions, by Pattern Type ID and then newest loaded first.
        """
        statement = select(pattern_types).order_by(
            pattern_types.c.pattern_type_id, pattern_types.c.loaded_at.desc()
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [
            PatternTypeVersion(
                pattern_type_id=row.pattern_type_id,
                version=row.version,
                content=row.content,
                is_current=row.is_current,
                loaded_at=row.loaded_at,
            )
            for row in rows
        ]

    def save_loaded(self, versions: Sequence[PatternTypeVersion]) -> None:
        """Keep the versions just loaded as the catalog, in one step.

        A version not stored yet is added. Versions stored earlier stay as
        they were. Exactly the given versions are then the current ones.

        Args:
            versions: The version of each Pattern Type its file now holds.
        """
        loaded_keys = [
            (version.pattern_type_id, version.version) for version in versions
        ]
        with self._database.begin() as connection:
            if versions:
                connection.execute(
                    insert(pattern_types)
                    .values(
                        [
                            {
                                "pattern_type_id": version.pattern_type_id,
                                "version": version.version,
                                "content": version.content,
                                "is_current": True,
                                "loaded_at": version.loaded_at,
                            }
                            for version in versions
                        ]
                    )
                    .on_conflict_do_nothing()
                )
            connection.execute(
                update(pattern_types).values(
                    is_current=tuple_(
                        pattern_types.c.pattern_type_id, pattern_types.c.version
                    ).in_(loaded_keys)
                )
            )


class PostgresCopyRepository:
    """Stores website Copy in Postgres, one row per slot."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_slots(self) -> list[CopySlot]:
        """List every slot, by tab order and then page order.

        Returns:
            The slots, with when and by whom each was last saved.
        """
        statement = (
            select(
                copy_slots,
                func.coalesce(users.c.name, users.c.email).label("updated_by_name"),
            )
            .select_from(copy_slots.outerjoin(users))
            .order_by(copy_slots.c.tab_order, copy_slots.c.slot_order)
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [
            CopySlot(
                key=row.key,
                tab=row.tab,
                tab_name=row.tab_name,
                name=row.name,
                text=row.text,
                max_length=row.max_length,
                placeholders=tuple(row.placeholders),
                updated_at=row.updated_at,
                updated_by_name=row.updated_by_name,
            )
            for row in rows
        ]

    def texts(self) -> dict[str, str]:
        """Read every slot's current text.

        Returns:
            Each slot's text by key.
        """
        with self._database.connect() as connection:
            rows = connection.execute(select(copy_slots.c.key, copy_slots.c.text))
            return {row.key: row.text for row in rows}

    def save_texts(
        self, texts: Mapping[str, str], updated_at: datetime, updated_by: UUID
    ) -> None:
        """Save new texts for several slots in one step.

        Args:
            texts: The new text for each slot key.
            updated_at: When they are being saved.
            updated_by: The Admin saving them.
        """
        with self._database.begin() as connection:
            for key, text in texts.items():
                connection.execute(
                    update(copy_slots)
                    .where(copy_slots.c.key == key)
                    .values(text=text, updated_at=updated_at, updated_by=updated_by)
                )

    def sync_with_seed(self, seed: Sequence[CopySeedSlot], now: datetime) -> None:
        """Make the stored slots follow the seed, in one step.

        Slots not stored yet are added with the seed text. Stored slots keep
        their text; their name, tab, order, max length and placeholders take
        the seed's. Stored slots missing from the seed are removed.

        Args:
            seed: Every slot the seed file defines.
            now: When new slots are added.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(copy_slots).where(
                    copy_slots.c.key.not_in([slot.key for slot in seed])
                )
            )
            if not seed:
                return
            statement = insert(copy_slots).values(
                [
                    {
                        "key": slot.key,
                        "tab": slot.tab,
                        "tab_name": slot.tab_name,
                        "tab_order": slot.tab_order,
                        "slot_order": slot.slot_order,
                        "name": slot.name,
                        "text": slot.text,
                        "max_length": slot.max_length,
                        "placeholders": list(slot.placeholders),
                        "updated_at": now,
                    }
                    for slot in seed
                ]
            )
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[copy_slots.c.key],
                    set_={
                        column: statement.excluded[column]
                        for column in (
                            "tab",
                            "tab_name",
                            "tab_order",
                            "slot_order",
                            "name",
                            "max_length",
                            "placeholders",
                        )
                    },
                )
            )


class PostgresHelplineRepository:
    """Stores Helplines in Postgres; the international fallback has no country."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_countries(self) -> list[Helpline]:
        """List every country's Helplines, by country and then sort order.

        Returns:
            The Helplines, without the international fallback.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(helplines)
                .where(helplines.c.country.is_not(None))
                .order_by(helplines.c.country, helplines.c.sort_order)
            ).all()
        return [_to_helpline(row) for row in rows]

    def list_for_country(self, country: str) -> list[Helpline]:
        """List one country's Helplines in sort order.

        Args:
            country: Two-letter country code.

        Returns:
            The Helplines; empty if the country has none.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(helplines)
                .where(helplines.c.country == country)
                .order_by(helplines.c.sort_order)
            ).all()
        return [_to_helpline(row) for row in rows]

    def get(self, helpline_id: UUID) -> Helpline | None:
        """Find a Helpline, the international fallback included.

        Args:
            helpline_id: The Helpline's ID.

        Returns:
            The Helpline, or None if there is none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(helplines).where(helplines.c.id == helpline_id)
            ).first()
        return _to_helpline(row) if row else None

    def get_international_fallback(self) -> Helpline:
        """Read the international fallback.

        Returns:
            The international fallback.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(helplines).where(helplines.c.country.is_(None))
            ).one()
        return _to_helpline(row)

    def add(self, country: str, details: HelplineDetails) -> Helpline:
        """Save a new Helpline last in its country's list.

        Args:
            country: Two-letter country code.
            details: Its name, number and hours.

        Returns:
            The saved Helpline.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                insert(helplines)
                .values(
                    id=uuid4(),
                    country=country,
                    name=details.name,
                    number=details.number,
                    hours=details.hours,
                    sort_order=self._next_sort_order(connection, country),
                )
                .returning(helplines)
            ).one()
        return _to_helpline(row)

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
        with self._database.begin() as connection:
            current_country = connection.execute(
                select(helplines.c.country).where(helplines.c.id == helpline_id)
            ).scalar_one()
            values: dict[str, Any] = {
                "country": country,
                "name": details.name,
                "number": details.number,
                "hours": details.hours,
            }
            if country is not None and country != current_country:
                values["sort_order"] = self._next_sort_order(connection, country)
            row = connection.execute(
                update(helplines)
                .where(helplines.c.id == helpline_id)
                .values(**values)
                .returning(helplines)
            ).one()
        return _to_helpline(row)

    def delete(self, helpline_id: UUID) -> None:
        """Remove a Helpline.

        Args:
            helpline_id: The Helpline's ID.
        """
        with self._database.begin() as connection:
            connection.execute(delete(helplines).where(helplines.c.id == helpline_id))

    def set_sort_orders(self, sort_orders: Mapping[UUID, int]) -> None:
        """Save new sort orders for several Helplines in one step.

        Args:
            sort_orders: The new sort order for each Helpline ID.
        """
        with self._database.begin() as connection:
            for helpline_id, sort_order in sort_orders.items():
                connection.execute(
                    update(helplines)
                    .where(helplines.c.id == helpline_id)
                    .values(sort_order=sort_order)
                )

    @staticmethod
    def _next_sort_order(connection: Connection, country: str) -> int:
        """Work out the sort order that puts a Helpline last in its country.

        Args:
            connection: The open database connection.
            country: Two-letter country code.

        Returns:
            One more than the country's highest sort order, or 0.
        """
        highest = connection.execute(
            select(func.max(helplines.c.sort_order)).where(
                helplines.c.country == country
            )
        ).scalar()
        return 0 if highest is None else int(highest) + 1


class PostgresSafeguardEventRepository:
    """Stores Safeguard Events in Postgres. There is no column for message text."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, event: SafeguardEvent) -> None:
        """Save a Safeguard Event.

        Args:
            event: The event to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(safeguard_events).values(
                    id=event.id,
                    user_id=event.user_id,
                    risk_type=event.risk_type.value,
                    created_at=event.created_at,
                    helplines_country=event.helplines_country,
                )
            )

    def happened_since(self, user_id: UUID, since: datetime) -> bool:
        """Say whether a User had a Safeguard Event after a time.

        Args:
            user_id: The User's ID.
            since: The time; events at it or before are left out.

        Returns:
            True when there is one.
        """
        with self._database.connect() as connection:
            found = connection.execute(
                select(safeguard_events.c.id)
                .where(
                    safeguard_events.c.user_id == user_id,
                    safeguard_events.c.created_at > since,
                )
                .limit(1)
            ).first()
        return found is not None

    def happened_from(self, user_id: UUID, start: datetime) -> bool:
        """Say whether a User had a Safeguard Event at a time or after it.

        Args:
            user_id: The User's ID.
            start: The time; events before it are left out.

        Returns:
            True when there is one.
        """
        with self._database.connect() as connection:
            found = connection.execute(
                select(safeguard_events.c.id)
                .where(
                    safeguard_events.c.user_id == user_id,
                    safeguard_events.c.created_at >= start,
                )
                .limit(1)
            ).first()
        return found is not None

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
        statement = (
            select(
                safeguard_events,
                users.c.name.label("user_name"),
                users.c.email.label("user_email"),
            )
            .select_from(safeguard_events.join(users))
            .order_by(safeguard_events.c.created_at.desc())
        )
        if since is not None:
            statement = statement.where(safeguard_events.c.created_at >= since)
        if risk_type is not None:
            statement = statement.where(safeguard_events.c.risk_type == risk_type.value)
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [
            SafeguardEventOverview(
                event=SafeguardEvent(
                    id=row.id,
                    user_id=row.user_id,
                    risk_type=RiskType(row.risk_type),
                    created_at=row.created_at,
                    helplines_country=row.helplines_country,
                ),
                user_name=row.user_name,
                user_email=row.user_email,
            )
            for row in rows
        ]

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Safeguard Events.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(safeguard_events).where(safeguard_events.c.user_id == user_id)
            )


class PostgresNeedRepository:
    """Stores Needs in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_all(self) -> list[Need]:
        """List every Need in sort order.

        Returns:
            The Needs.
        """
        with self._database.connect() as connection:
            rows = connection.execute(select(needs).order_by(needs.c.sort_order)).all()
            ruled_out = _ruled_out_move_ids(connection, [row.id for row in rows])
        return [_to_need(row, ruled_out[row.id]) for row in rows]

    def get(self, need_id: UUID) -> Need | None:
        """Find one Need.

        Args:
            need_id: The Need's ID.

        Returns:
            The Need, or None if there is no such Need.
        """
        with self._database.connect() as connection:
            row = connection.execute(select(needs).where(needs.c.id == need_id)).first()
            if row is None:
                return None
            ruled_out = _ruled_out_move_ids(connection, [need_id])
        return _to_need(row, ruled_out[need_id])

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
        with _refusing_taken_names(), self._database.begin() as connection:
            highest = connection.execute(select(func.max(needs.c.sort_order))).scalar()
            row = connection.execute(
                insert(needs)
                .values(
                    id=uuid4(),
                    name=details.name,
                    when_it_fits=details.when_it_fits,
                    how_to_reply=details.how_to_reply,
                    sort_order=0 if highest is None else int(highest) + 1,
                    is_fallback=False,
                    curiosities=details.curiosities,
                )
                .returning(needs)
            ).one()
            _save_ruled_out_moves(connection, row.id, details.ruled_out_move_ids)
        return _to_need(row, details.ruled_out_move_ids)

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
        with _refusing_taken_names(), self._database.begin() as connection:
            row = connection.execute(
                update(needs)
                .where(needs.c.id == need_id)
                .values(
                    name=details.name,
                    when_it_fits=details.when_it_fits,
                    how_to_reply=details.how_to_reply,
                    curiosities=details.curiosities,
                )
                .returning(needs)
            ).one()
            _save_ruled_out_moves(connection, need_id, details.ruled_out_move_ids)
        return _to_need(row, details.ruled_out_move_ids)

    def delete(self, need_id: UUID) -> None:
        """Remove a Need.

        Args:
            need_id: The Need's ID.
        """
        with self._database.begin() as connection:
            connection.execute(delete(needs).where(needs.c.id == need_id))

    def set_sort_orders(self, sort_orders: Mapping[UUID, int]) -> None:
        """Save new sort orders for several Needs in one step.

        Args:
            sort_orders: The new sort order for each Need ID.
        """
        with self._database.begin() as connection:
            for need_id, sort_order in sort_orders.items():
                connection.execute(
                    update(needs)
                    .where(needs.c.id == need_id)
                    .values(sort_order=sort_order)
                )


class PostgresMoveRepository:
    """Stores Moves in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_all(self) -> list[Move]:
        """List every Move in sort order.

        Returns:
            The Moves.
        """
        with self._database.connect() as connection:
            rows = connection.execute(select(moves).order_by(moves.c.sort_order)).all()
        return [_to_move(row) for row in rows]

    def get(self, move_id: UUID) -> Move | None:
        """Find one Move.

        Args:
            move_id: The Move's ID.

        Returns:
            The Move, or None if there is no such Move.
        """
        with self._database.connect() as connection:
            row = connection.execute(select(moves).where(moves.c.id == move_id)).first()
        return None if row is None else _to_move(row)

    def add(self, details: MoveDetails) -> Move:
        """Add a Move last in the list.

        Args:
            details: Its name, when it fits, how to do it and needed Feature.

        Returns:
            The saved Move.

        Raises:
            NameTakenError: If another Move already has the name, ignoring case.
        """
        with _refusing_taken_names(), self._database.begin() as connection:
            highest = connection.execute(select(func.max(moves.c.sort_order))).scalar()
            row = connection.execute(
                insert(moves)
                .values(
                    id=uuid4(),
                    **_move_values(details),
                    sort_order=0 if highest is None else int(highest) + 1,
                )
                .returning(moves)
            ).one()
        return _to_move(row)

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
        with _refusing_taken_names(), self._database.begin() as connection:
            row = connection.execute(
                update(moves)
                .where(moves.c.id == move_id)
                .values(**_move_values(details))
                .returning(moves)
            ).one()
        return _to_move(row)

    def delete(self, move_id: UUID) -> None:
        """Remove a Move, and with it every Need's rule-out of it.

        Args:
            move_id: The Move's ID.
        """
        with self._database.begin() as connection:
            connection.execute(delete(moves).where(moves.c.id == move_id))

    def set_sort_orders(self, sort_orders: Mapping[UUID, int]) -> None:
        """Save new sort orders for several Moves in one step.

        Args:
            sort_orders: The new sort order for each Move ID.
        """
        with self._database.begin() as connection:
            for move_id, sort_order in sort_orders.items():
                connection.execute(
                    update(moves)
                    .where(moves.c.id == move_id)
                    .values(sort_order=sort_order)
                )


class PostgresUnderstandingRepository:
    """Stores Understandings in Postgres, each with its Message."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, understanding: Understanding) -> None:
        """Save an Understanding.

        Args:
            understanding: The Understanding to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(understandings).values(
                    id=understanding.id,
                    user_id=understanding.user_id,
                    conversation_id=understanding.conversation_id,
                    message_id=understanding.message_id,
                    form=asdict(understanding.form),
                    is_fallback=understanding.is_fallback,
                    made_at=understanding.made_at,
                )
            )

    def list_for_conversation(self, conversation_id: UUID) -> list[Understanding]:
        """List a Conversation's Understandings, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Understandings.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(understandings)
                .where(understandings.c.conversation_id == conversation_id)
                .order_by(understandings.c.position)
            ).all()
        return [
            Understanding(
                id=row.id,
                user_id=row.user_id,
                conversation_id=row.conversation_id,
                message_id=row.message_id,
                form=_to_understanding_form(row.form),
                made_at=row.made_at,
                is_fallback=row.is_fallback,
            )
            for row in rows
        ]


def _to_said_read_unclear(stored: Any) -> SaidReadUnclear:
    """Turn a saved said / read / unclear part back into one.

    Args:
        stored: The part as saved; missing in forms saved before it was
            asked for.

    Returns:
        The part; empty when it wasn't saved.
    """
    if not isinstance(stored, dict):
        return SaidReadUnclear()
    return SaidReadUnclear(
        said=stored.get("said", ""),
        read=stored.get("read", ""),
        unclear=stored.get("unclear", ""),
    )


def _to_understanding_form(stored: dict[str, Any]) -> UnderstandingForm:
    """Turn a saved form back into an Understanding form.

    Forms saved before the Understanding only read (ADR-0021) also hold the
    Need and Moves it once picked; those are ignored. They have no "said",
    "means", feelings or wants, which read as empty, and those saved before
    "struggling" and "asked_for_photo" were asked for read them as false.

    Args:
        stored: The form as saved.

    Returns:
        The form.
    """
    return UnderstandingForm(
        said=stored.get("said", ""),
        means=stored.get("means", ""),
        feelings=_to_said_read_unclear(stored.get("feelings")),
        mood=stored["mood"],
        intensity=MoodIntensity(stored["intensity"]),
        wants=_to_said_read_unclear(stored.get("wants")),
        cause_known=stored["cause_known"],
        look_up_past=tuple(stored.get("look_up_past", [])),
        struggling=stored.get("struggling", False),
        asked_for_photo=stored.get("asked_for_photo", False),
    )


class PostgresReplyPlanRepository:
    """Stores Reply Plans in Postgres, each with its Message."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, reply_plan: ReplyPlan) -> None:
        """Save a Reply Plan.

        Args:
            reply_plan: The Reply Plan to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(reply_plans).values(
                    id=reply_plan.id,
                    user_id=reply_plan.user_id,
                    conversation_id=reply_plan.conversation_id,
                    message_id=reply_plan.message_id,
                    form=_reply_plan_form_values(reply_plan.form),
                    need=reply_plan.need,
                    lead_move=reply_plan.lead_move,
                    support_move=reply_plan.support_move,
                    next_move=reply_plan.next_move,
                    next_move_why=reply_plan.next_move_why,
                    is_fallback=reply_plan.is_fallback,
                    asked_why=reply_plan.asked_why,
                    made_at=reply_plan.made_at,
                )
            )

    def count_since(self, user_id: UUID, since: datetime) -> int:
        """Count the Reply Plans made for a User after a time, in any Conversation.

        Args:
            user_id: The User's ID.
            since: The time; Reply Plans made at it or before are left out.

        Returns:
            How many there are.
        """
        with self._database.connect() as connection:
            count = connection.execute(
                select(func.count())
                .select_from(reply_plans)
                .where(
                    reply_plans.c.user_id == user_id,
                    reply_plans.c.made_at > since,
                )
            ).scalar_one()
        return int(count)

    def list_for_conversation(self, conversation_id: UUID) -> list[ReplyPlan]:
        """List a Conversation's Reply Plans, oldest first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Reply Plans.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(reply_plans)
                .where(reply_plans.c.conversation_id == conversation_id)
                .order_by(reply_plans.c.position)
            ).all()
        return [_to_reply_plan(row) for row in rows]

    def get(self, reply_plan_id: UUID) -> ReplyPlan | None:
        """Read one Reply Plan.

        Args:
            reply_plan_id: The Reply Plan's ID.

        Returns:
            The Reply Plan; None if there is none with that ID.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(reply_plans).where(reply_plans.c.id == reply_plan_id)
            ).one_or_none()
        return _to_reply_plan(row) if row is not None else None


def _to_reply_plan(row: Row[Any]) -> ReplyPlan:
    """Turn a Reply Plan row into a ReplyPlan.

    Args:
        row: The database row.

    Returns:
        The Reply Plan.
    """
    return ReplyPlan(
        id=row.id,
        user_id=row.user_id,
        conversation_id=row.conversation_id,
        message_id=row.message_id,
        form=_to_reply_plan_form(row.form),
        need=row.need,
        asked_why=row.asked_why,
        made_at=row.made_at,
        lead_move=row.lead_move,
        support_move=row.support_move,
        next_move=row.next_move,
        next_move_why=row.next_move_why,
        is_fallback=row.is_fallback,
    )


def _reply_plan_form_values(form: ReplyPlanForm) -> dict[str, Any]:
    """Turn a Reply Plan form into JSON to save.

    Args:
        form: The form.

    Returns:
        The form, with each Thread's, Curiosity's, Knowledge document's and
        Pattern's ID as text, the Learning Aim's too.
    """
    values = asdict(form)
    for field_name in ("bring_up", "left_alone"):
        values[field_name] = [
            {**item, "thread_id": str(item["thread_id"])} for item in values[field_name]
        ]
    values["curiosities"] = [
        {**item, "curiosity_id": str(item["curiosity_id"])}
        for item in values["curiosities"]
    ]
    if values["knowledge"] is not None:
        values["knowledge"]["documents"] = [
            {**item, "document_id": str(item["document_id"])}
            for item in values["knowledge"]["documents"]
        ]
    values["patterns_used"] = [
        {**item, "pattern_id": str(item["pattern_id"])}
        for item in values["patterns_used"]
    ]
    for field_name in (
        "pattern_offered",
        "pattern_to_share",
        "pattern_raised",
        "pattern_named",
    ):
        if values[field_name] is not None:
            values[field_name] = {
                **values[field_name],
                "pattern_id": str(values[field_name]["pattern_id"]),
            }
    if values["learning_aim"] is not None:
        aim = values["learning_aim"]
        for id_name in ("curiosity_id", "thread_id"):
            aim[id_name] = str(aim[id_name]) if aim[id_name] else None
    return values


def _to_knowledge_lookup(stored: dict[str, Any] | None) -> KnowledgeLookup | None:
    """Turn a saved Knowledge lookup back into one.

    Args:
        stored: The lookup as saved; None if no Knowledge was chosen.

    Returns:
        The lookup; None if none was saved or it has no document left.
    """
    if stored is None:
        return None
    documents = tuple(
        ChosenKnowledgeDocument(
            document_id=UUID(item["document_id"]), title=item["title"]
        )
        for item in stored["documents"]
        if isinstance(item, dict)
    )
    if not documents:
        return None
    return KnowledgeLookup(documents=documents, search=stored["search"])


def _to_reply_plan_form(stored: dict[str, Any]) -> ReplyPlanForm:
    """Turn a saved form back into a Reply Plan form.

    A form saved before Reply Plans formed a Read, weighed a Check-in,
    used or shared Patterns, said why no Curiosity was asked or held a
    Learning Aim, reads as having none.

    Args:
        stored: The form as saved.

    Returns:
        The form.
    """
    return ReplyPlanForm(
        need=stored["need"],
        guidance=stored["guidance"],
        lead_move=stored["lead_move"],
        lead_move_why=stored["lead_move_why"],
        support_move=stored["support_move"],
        support_move_why=stored["support_move_why"],
        next_move=stored["next_move"],
        next_move_why=stored["next_move_why"],
        memory_categories=tuple(stored["memory_categories"]),
        threads_touched=tuple(stored["threads_touched"]),
        bring_up=tuple(
            ThreadToBringUp(
                thread_id=UUID(item["thread_id"]),
                title=item["title"],
                how=BringUpWay(item["how"]),
                why=item["why"],
            )
            for item in stored["bring_up"]
        ),
        left_alone=tuple(
            ThreadLeftAlone(
                thread_id=UUID(item["thread_id"]),
                title=item["title"],
                reason=item["reason"],
            )
            for item in stored["left_alone"]
        ),
        curiosities=tuple(
            CuriosityToRaise(
                curiosity_id=UUID(item["curiosity_id"]),
                question=item["question"],
                why=item["why"],
                how=BringUpWay(item["how"]),
                guess=item["guess"],
                how_sure=HowSure(item["how_sure"]) if item["how_sure"] else None,
                goal=item.get("goal"),
                guess_kind=(
                    GuessKind(item["guess_kind"]) if item.get("guess_kind") else None
                ),
                outcome=(
                    CuriosityOutcome(item["outcome"]) if item.get("outcome") else None
                ),
            )
            for item in stored["curiosities"]
        ),
        knowledge=_to_knowledge_lookup(stored["knowledge"]),
        photo_fits=stored["photo_fits"],
        ask_why=stored["ask_why"],
        where_we_are=stored.get("where_we_are", ""),
        read=stored.get("read", ""),
        say_read=stored.get("say_read", False),
        check_in=_to_chosen_check_in(stored.get("check_in")),
        patterns_used=tuple(
            _to_pattern_picked(item) for item in stored.get("patterns_used", [])
        ),
        pattern_offered=(
            _to_pattern_picked(stored["pattern_offered"])
            if stored.get("pattern_offered")
            else None
        ),
        pattern_to_share=(
            _to_pattern_picked(stored["pattern_to_share"])
            if stored.get("pattern_to_share")
            else None
        ),
        pattern_raised=(
            _to_pattern_picked(stored["pattern_raised"])
            if stored.get("pattern_raised")
            else None
        ),
        pattern_named=(
            _to_pattern_picked(stored["pattern_named"])
            if stored.get("pattern_named")
            else None
        ),
        asked_for_patterns=stored.get("asked_for_patterns", False),
        curiosity_not_asked_why=stored.get("curiosity_not_asked_why", ""),
        curiosity_taken=(
            ThreadReaction(stored["curiosity_taken"])
            if stored.get("curiosity_taken")
            else None
        ),
        follow_up_curiosity=stored.get("follow_up_curiosity", False),
        learning_aim=_to_learning_aim(stored.get("learning_aim")),
    )


def _to_learning_aim(stored: dict[str, Any] | None) -> LearningAim | None:
    """Turn a saved Learning Aim back into one.

    Args:
        stored: The aim as saved; None for a form saved without one.

    Returns:
        The aim; None if none was saved.
    """
    if stored is None:
        return None
    return LearningAim(
        aim=stored["aim"],
        source=LearningAimSource(stored["source"]),
        status=LearningAimStatus(stored["status"]),
        curiosity_id=UUID(stored["curiosity_id"]) if stored["curiosity_id"] else None,
        curiosity_question=stored["curiosity_question"],
        thread_id=UUID(stored["thread_id"]) if stored["thread_id"] else None,
        thread_title=stored["thread_title"],
        learned_so_far=tuple(stored["learned_so_far"]),
        still_missing=tuple(stored["still_missing"]),
        changed_because=stored["changed_because"],
    )


def _to_pattern_picked(stored: dict[str, Any]) -> PatternPicked:
    """Turn a saved Pattern the Reply Plan picked back into one.

    Args:
        stored: The Pattern as saved.

    Returns:
        The Pattern picked.
    """
    return PatternPicked(
        pattern_id=UUID(stored["pattern_id"]), pattern=stored["pattern"]
    )


def _to_chosen_check_in(stored: dict[str, Any] | None) -> ChosenCheckIn | None:
    """Turn a saved Check-in choice back into one.

    Args:
        stored: The choice as saved; None if none was chosen.

    Returns:
        The choice; None if none was saved.
    """
    if stored is None:
        return None
    return ChosenCheckIn(kind=stored["kind"], note=stored["note"])


class PostgresMemoryCategoryRepository:
    """Stores Memory Categories in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_all(self) -> list[MemoryCategory]:
        """List every Memory Category, archived ones included, in sort order.

        Returns:
            The categories.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(memory_categories).order_by(memory_categories.c.sort_order)
            ).all()
        return [_to_memory_category(row) for row in rows]

    def list_overviews(self) -> list[MemoryCategoryOverview]:
        """List every Memory Category with its Memory Item count, in sort order.

        Returns:
            The categories, archived ones included.
        """
        item_count = func.count(memory_items.c.id).label("item_count")
        with self._database.connect() as connection:
            rows = connection.execute(
                select(memory_categories, item_count)
                .outerjoin(
                    memory_items, memory_items.c.category_id == memory_categories.c.id
                )
                .group_by(memory_categories.c.id)
                .order_by(memory_categories.c.sort_order)
            ).all()
        return [
            MemoryCategoryOverview(
                category=_to_memory_category(row), item_count=row.item_count
            )
            for row in rows
        ]

    def get(self, category_id: UUID) -> MemoryCategory | None:
        """Find a Memory Category.

        Args:
            category_id: The category's ID.

        Returns:
            The category, or None if there is none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(memory_categories).where(memory_categories.c.id == category_id)
            ).first()
        return _to_memory_category(row) if row else None

    def add(self, details: MemoryCategoryDetails) -> MemoryCategory:
        """Save a new, active Memory Category last in the list.

        Args:
            details: Its name, description and "always include".

        Returns:
            The saved category.
        """
        with self._database.begin() as connection:
            highest = connection.execute(
                select(func.max(memory_categories.c.sort_order))
            ).scalar()
            row = connection.execute(
                insert(memory_categories)
                .values(
                    id=uuid4(),
                    name=details.name,
                    description=details.description,
                    always_include=details.always_include,
                    archived=False,
                    sort_order=0 if highest is None else int(highest) + 1,
                )
                .returning(memory_categories)
            ).one()
        return _to_memory_category(row)

    def update(self, category: MemoryCategory) -> MemoryCategory:
        """Save a Memory Category's name, description and flags.

        Args:
            category: The category with its new values.

        Returns:
            The saved category.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(memory_categories)
                .where(memory_categories.c.id == category.id)
                .values(
                    name=category.name,
                    description=category.description,
                    always_include=category.always_include,
                    archived=category.archived,
                )
                .returning(memory_categories)
            ).one()
        return _to_memory_category(row)


LIFE_THREAD_COLUMNS = [
    column for column in life_threads.c if column.name not in {"embedding", "name_keys"}
]


def _to_life_thread(row: Row[Any]) -> LifeThread:
    """Turn a `life_threads` row into a LifeThread.

    Args:
        row: The row.

    Returns:
        The Life Thread.
    """
    return LifeThread(
        id=row.id,
        user_id=row.user_id,
        title=row.title,
        story=row.story,
        people=tuple(row.people),
        is_open=row.is_open,
        started_at=row.started_at,
        updated_at=row.updated_at,
        last_raised_at=row.last_raised_at,
        last_raised_conversation_id=row.last_raised_conversation_id,
        last_reaction=(
            ThreadReaction(row.last_reaction) if row.last_reaction else None
        ),
    )


class PostgresLifeThreadRepository:
    """Stores Life Threads in Postgres, each with its name keys and embedding."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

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
        if limit < 1:
            return []
        is_named = life_threads.c.name_keys.overlap(list(named))
        if embedding is None:
            found = is_named
            closest_first = []
        else:
            distance = life_threads.c.embedding.cosine_distance(embedding)
            found = or_(is_named, distance <= 1 - min_closeness)
            closest_first = [distance.asc().nulls_last()]
        statement = (
            select(*LIFE_THREAD_COLUMNS)
            .where(life_threads.c.user_id == user_id, found)
            .order_by(
                life_threads.c.is_open.desc(),
                is_named.desc(),
                *closest_first,
                life_threads.c.updated_at.desc(),
            )
            .limit(limit)
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [_to_life_thread(row) for row in rows]

    def list_raised_in(self, conversation_id: UUID) -> list[LifeThread]:
        """List the Threads last brought up in a Conversation.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Threads, oldest started first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(*LIFE_THREAD_COLUMNS)
                .where(life_threads.c.last_raised_conversation_id == conversation_id)
                .order_by(life_threads.c.started_at)
            ).all()
        return [_to_life_thread(row) for row in rows]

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
        if not thread_ids:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(life_threads_in_mind)
                .values(
                    [
                        {
                            "conversation_id": conversation_id,
                            "life_thread_id": thread_id,
                            "came_to_mind_at": at,
                        }
                        for thread_id in thread_ids
                    ]
                )
                .on_conflict_do_nothing()
            )

    def list_in_mind(self, conversation_id: UUID) -> list[LifeThread]:
        """List the Threads that came to mind in a Conversation.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Threads, the first to come to mind first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(*LIFE_THREAD_COLUMNS)
                .join(
                    life_threads_in_mind,
                    life_threads_in_mind.c.life_thread_id == life_threads.c.id,
                )
                .where(life_threads_in_mind.c.conversation_id == conversation_id)
                .order_by(
                    life_threads_in_mind.c.came_to_mind_at, life_threads.c.started_at
                )
            ).all()
        return [_to_life_thread(row) for row in rows]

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
        with self._database.begin() as connection:
            if added:
                connection.execute(
                    insert(life_threads).values(
                        [
                            {
                                **asdict(to_save.thread),
                                "people": list(to_save.thread.people),
                                "last_reaction": to_save.thread.last_reaction,
                                "name_keys": list(to_save.name_keys),
                                "embedding": to_save.embedding,
                            }
                            for to_save in added
                        ]
                    )
                )
            if changed:
                connection.execute(
                    update(life_threads)
                    .where(life_threads.c.id == bindparam("thread_id"))
                    .values(
                        title=bindparam("new_title"),
                        story=bindparam("new_story"),
                        people=bindparam("new_people"),
                        name_keys=bindparam("new_name_keys"),
                        is_open=bindparam("new_is_open"),
                        updated_at=bindparam("new_updated_at"),
                        last_reaction=bindparam("new_last_reaction"),
                        embedding=func.coalesce(
                            bindparam(
                                "new_embedding", type_=life_threads.c.embedding.type
                            ),
                            life_threads.c.embedding,
                        ),
                    ),
                    [
                        {
                            "thread_id": to_save.thread.id,
                            "new_title": to_save.thread.title,
                            "new_story": to_save.thread.story,
                            "new_people": list(to_save.thread.people),
                            "new_name_keys": list(to_save.name_keys),
                            "new_is_open": to_save.thread.is_open,
                            "new_updated_at": to_save.thread.updated_at,
                            "new_last_reaction": to_save.thread.last_reaction,
                            "new_embedding": to_save.embedding,
                        }
                        for to_save in changed
                    ],
                )

    def mark_raised(
        self, thread_ids: Sequence[UUID], conversation_id: UUID, raised_at: datetime
    ) -> None:
        """Note that Threads were just brought up in a Conversation.

        The last reaction stays until the Conversation's end records a new
        one, so a brushed-off Thread raised while User Memory is off still
        waits.

        Args:
            thread_ids: The Threads' IDs.
            conversation_id: The Conversation they were brought up in.
            raised_at: When the reply that brought them up was sent.
        """
        if not thread_ids:
            return
        with self._database.begin() as connection:
            connection.execute(
                update(life_threads)
                .where(life_threads.c.id.in_(thread_ids))
                .values(
                    last_raised_at=raised_at,
                    last_raised_conversation_id=conversation_id,
                )
            )

    def list_for_user(self, user_id: UUID) -> list[LifeThread]:
        """List a User's Threads, open first, then the latest updated.

        Args:
            user_id: The User's ID.

        Returns:
            The Threads.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(*LIFE_THREAD_COLUMNS)
                .where(life_threads.c.user_id == user_id)
                .order_by(
                    life_threads.c.is_open.desc(), life_threads.c.updated_at.desc()
                )
            ).all()
        return [_to_life_thread(row) for row in rows]

    def delete(self, user_id: UUID, thread_id: UUID) -> bool:
        """Delete one of a User's Threads.

        Args:
            user_id: The User's ID.
            thread_id: The Thread's ID.

        Returns:
            True if it was deleted; False if the User has no such Thread.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(life_threads)
                .where(
                    life_threads.c.user_id == user_id, life_threads.c.id == thread_id
                )
                .returning(life_threads.c.id)
            ).first()
        return deleted is not None

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Life Threads.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(life_threads).where(life_threads.c.user_id == user_id)
            )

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
        if limit < 1:
            return []
        distance = life_threads.c.embedding.cosine_distance(embedding)
        statement = (
            select(*LIFE_THREAD_COLUMNS)
            .where(
                life_threads.c.user_id == user_id,
                life_threads.c.embedding.is_not(None),
                life_threads.c.id.not_in(list(leave_out)),
            )
            .order_by(distance, life_threads.c.started_at)
            .limit(limit)
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [_to_life_thread(row) for row in rows]


PATTERN_COLUMNS = [column for column in patterns.c if column.name != "embedding"]
HAS_NO_PATTERN_TYPE = patterns.c.pattern_type_id.is_(None)
HAS_PATTERN_TYPE = patterns.c.pattern_type_id.is_not(None)


def _to_pattern(row: Row[Any], evidence: Sequence[PatternEvidence]) -> Pattern:
    """Turn a `patterns` row and its evidence into a Pattern.

    Args:
        row: The row.
        evidence: Its evidence, oldest first.

    Returns:
        The Pattern.
    """
    return Pattern(
        id=row.id,
        user_id=row.user_id,
        pattern=row.pattern,
        state=PatternState(row.state),
        evidence=tuple(evidence),
        started_at=row.started_at,
        updated_at=row.updated_at,
        confirmed_at=row.confirmed_at,
        matched_pattern_type_id=row.matched_pattern_type_id,
        general_description=row.general_description,
        unmatched_entry_id=row.unmatched_entry_id,
        situation=row.situation,
    )


def to_observation(row: Row[Any]) -> Observation:
    """Turn an `observations` row into an Observation.

    Args:
        row: The row.

    Returns:
        The Observation.
    """
    return Observation(
        id=row.id,
        user_id=row.user_id,
        conversation_id=row.conversation_id,
        pattern_type_id=row.pattern_type_id,
        pattern_type_version=row.pattern_type_version,
        sign_id=row.sign_id,
        direction=ObservationDirection(row.direction),
        quote=row.quote,
        context=row.context,
        day=row.day,
        thread_id=row.life_thread_id,
        about=row.about,
        tags=SituationTags(
            relationship=Relationship(row.relationship) if row.relationship else None,
            power=Power(row.power) if row.power else None,
            setting=SituationSetting(row.setting) if row.setting else None,
            stance=Stance(row.stance) if row.stance else None,
            audience=Audience(row.audience) if row.audience else None,
            stakes=Stakes(row.stakes) if row.stakes else None,
            state_going_in=(
                StateGoingIn(row.state_going_in) if row.state_going_in else None
            ),
        ),
        evidence_kind=EvidenceKind(row.evidence_kind),
        second_pattern_type_id=row.second_pattern_type_id,
        second_pattern_type_version=row.second_pattern_type_version,
        situational=row.situational,
        tagged_at=row.tagged_at,
        excluded=row.excluded,
        ruled_out_topic=row.ruled_out_topic,
        raised_by_user=row.raised_by_user,
    )


class PostgresObservationRepository:
    """Stores Observations in Postgres, apart from the messages they quote."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add_many(self, new_observations: Sequence[Observation]) -> None:
        """Save new Observations, all together.

        Args:
            new_observations: The Observations; none saves nothing.
        """
        if not new_observations:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(observations),
                [
                    {
                        "id": observation.id,
                        "user_id": observation.user_id,
                        "conversation_id": observation.conversation_id,
                        "pattern_type_id": observation.pattern_type_id,
                        "pattern_type_version": observation.pattern_type_version,
                        "sign_id": observation.sign_id,
                        "direction": observation.direction.value,
                        "quote": observation.quote,
                        "context": observation.context,
                        "day": observation.day,
                        "life_thread_id": observation.thread_id,
                        "about": observation.about,
                        "relationship": _value_or_none(observation.tags.relationship),
                        "power": _value_or_none(observation.tags.power),
                        "setting": _value_or_none(observation.tags.setting),
                        "stance": _value_or_none(observation.tags.stance),
                        "audience": _value_or_none(observation.tags.audience),
                        "stakes": _value_or_none(observation.tags.stakes),
                        "state_going_in": _value_or_none(
                            observation.tags.state_going_in
                        ),
                        "evidence_kind": observation.evidence_kind.value,
                        "second_pattern_type_id": observation.second_pattern_type_id,
                        "second_pattern_type_version": (
                            observation.second_pattern_type_version
                        ),
                        "situational": observation.situational,
                        "tagged_at": observation.tagged_at,
                        "excluded": observation.excluded,
                        "ruled_out_topic": observation.ruled_out_topic,
                        "raised_by_user": observation.raised_by_user,
                    }
                    for observation in new_observations
                ],
            )

    def settle(self, settled: Sequence[Observation]) -> None:
        """Save unclear Observations made clear, with the Pattern Type now named.

        Args:
            settled: The Observations, each with one Pattern Type and its
                sign; none saves nothing.
        """
        if not settled:
            return
        with self._database.begin() as connection:
            connection.execute(
                update(observations)
                .where(observations.c.id == bindparam("observation_id"))
                .values(
                    pattern_type_id=bindparam("new_pattern_type_id"),
                    pattern_type_version=bindparam("new_pattern_type_version"),
                    sign_id=bindparam("new_sign_id"),
                    second_pattern_type_id=None,
                    second_pattern_type_version=None,
                    situational=bindparam("new_situational"),
                ),
                [
                    {
                        "observation_id": observation.id,
                        "new_pattern_type_id": observation.pattern_type_id,
                        "new_pattern_type_version": observation.pattern_type_version,
                        "new_sign_id": observation.sign_id,
                        "new_situational": observation.situational,
                    }
                    for observation in settled
                ],
            )

    def list_for_user(self, user_id: UUID) -> list[Observation]:
        """List a User's Observations, oldest tagged first.

        Args:
            user_id: The User's ID.

        Returns:
            The Observations.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(observations)
                .where(observations.c.user_id == user_id)
                .order_by(observations.c.position)
            ).all()
        return [to_observation(row) for row in rows]

    def delete(self, user_id: UUID, observation_id: UUID) -> bool:
        """Delete one of a User's Observations.

        Args:
            user_id: The User's ID.
            observation_id: The Observation's ID.

        Returns:
            True if it was deleted; False if the User has no such Observation.
        """
        with self._database.begin() as connection:
            deleted_id = connection.execute(
                delete(observations)
                .where(
                    observations.c.id == observation_id,
                    observations.c.user_id == user_id,
                )
                .returning(observations.c.id)
            ).scalar_one_or_none()
        return deleted_id is not None

    def delete_of_pattern_type(self, user_id: UUID, pattern_type_id: str) -> None:
        """Delete a User's Observations whose first Pattern Type is the one given.

        An unclear Observation that names it second is kept: it belongs
        first to another Pattern.

        Args:
            user_id: The User's ID.
            pattern_type_id: The Pattern Type's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(observations).where(
                    observations.c.user_id == user_id,
                    observations.c.pattern_type_id == pattern_type_id,
                )
            )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Observations, exclusion flags and deleted-quote records.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(observations).where(observations.c.user_id == user_id)
            )
            connection.execute(
                delete(pattern_exclusion_flags).where(
                    pattern_exclusion_flags.c.user_id == user_id
                )
            )
            connection.execute(
                delete(deleted_quotes).where(deleted_quotes.c.user_id == user_id)
            )

    def note_deleted_quotes(self, deleted: Sequence[DeletedQuote]) -> None:
        """Keep a record of quotes a User deleted, so none is kept again.

        Args:
            deleted: The records; one already kept is left as it is.
        """
        if not deleted:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(deleted_quotes).on_conflict_do_nothing(),
                [
                    {
                        "user_id": record.user_id,
                        "conversation_id": record.conversation_id,
                        "text_hash": record.text_hash,
                        "span_start": record.span_start,
                        "span_end": record.span_end,
                        "deleted_at": record.deleted_at,
                    }
                    for record in deleted
                ],
            )

    def list_deleted_quotes(
        self, user_id: UUID, conversation_id: UUID
    ) -> list[DeletedQuote]:
        """List the records of quotes a User deleted from one Conversation.

        Args:
            user_id: The User's ID.
            conversation_id: The Conversation the quotes were said in.

        Returns:
            The records; none when they deleted no quote from it.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(deleted_quotes).where(
                    deleted_quotes.c.user_id == user_id,
                    deleted_quotes.c.conversation_id == conversation_id,
                )
            ).all()
        return [
            DeletedQuote(
                user_id=row.user_id,
                conversation_id=row.conversation_id,
                text_hash=row.text_hash,
                span_start=row.span_start,
                span_end=row.span_end,
                deleted_at=row.deleted_at,
            )
            for row in rows
        ]

    def replace_exclusion_flags(
        self, user_id: UUID, flags: Sequence[ExclusionFlag]
    ) -> None:
        """Save the exclusions that apply to a User now, in place of the old ones.

        Args:
            user_id: The User's ID.
            flags: The exclusions that apply now; none clears them.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(pattern_exclusion_flags).where(
                    pattern_exclusion_flags.c.user_id == user_id
                )
            )
            if flags:
                connection.execute(
                    insert(pattern_exclusion_flags),
                    [
                        {
                            "user_id": user_id,
                            "pattern_type_id": flag.pattern_type_id,
                            "exclusion": flag.exclusion,
                            "evidence": flag.evidence.value,
                            "flagged_at": flag.flagged_at,
                        }
                        for flag in flags
                    ],
                )

    def list_exclusion_flags(self, user_id: UUID) -> list[ExclusionFlag]:
        """List the exclusions that apply to a User now.

        Args:
            user_id: The User's ID.

        Returns:
            The flags from the last time their Observations were tagged.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(pattern_exclusion_flags)
                .where(pattern_exclusion_flags.c.user_id == user_id)
                .order_by(
                    pattern_exclusion_flags.c.pattern_type_id,
                    pattern_exclusion_flags.c.exclusion,
                )
            ).all()
        return [
            ExclusionFlag(
                user_id=row.user_id,
                pattern_type_id=row.pattern_type_id,
                exclusion=row.exclusion,
                evidence=ExcludedEvidence(row.evidence),
                flagged_at=row.flagged_at,
            )
            for row in rows
        ]


def _value_or_none(tag: StrEnum | None) -> str | None:
    """Store a tag that may be empty.

    Args:
        tag: The tag.

    Returns:
        Its value; None when empty.
    """
    return tag.value if tag else None


class PostgresPatternRepository:
    """Stores Patterns in Postgres, each with its evidence and embedding."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_for_user(self, user_id: UUID) -> list[Pattern]:
        """List a User's Patterns, oldest started first, with their evidence.

        Args:
            user_id: The User's ID.

        Returns:
            The Patterns, each with its evidence oldest first.
        """
        return self._list(
            and_(patterns.c.user_id == user_id, HAS_NO_PATTERN_TYPE),
            [patterns.c.started_at, patterns.c.id],
        )

    def list_not_matched(self) -> list[Pattern]:
        """List every User's Patterns with no Pattern Type and none matched.

        Returns:
            The Patterns, each User's together, oldest started first, each
            with its evidence oldest first.
        """
        return self._list(
            and_(HAS_NO_PATTERN_TYPE, patterns.c.matched_pattern_type_id.is_(None)),
            [patterns.c.user_id, patterns.c.started_at, patterns.c.id],
        )

    def save_match(self, pattern_id: UUID, pattern_type_id: str) -> None:
        """Save the Pattern Type a Pattern with none of its own was found to fit.

        Args:
            pattern_id: The Pattern's ID.
            pattern_type_id: The Pattern Type's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(patterns)
                .where(patterns.c.id == pattern_id, HAS_NO_PATTERN_TYPE)
                .values(matched_pattern_type_id=pattern_type_id)
            )

    def find_close_ids(
        self, user_id: UUID, embedding: list[float], min_closeness: float
    ) -> list[UUID]:
        """Find the User's Patterns at least as close in meaning as asked.

        Patterns with no embedding are never found.

        Args:
            user_id: The User's ID; only their Patterns are searched.
            embedding: What the Patterns are compared with.
            min_closeness: How close in meaning a Pattern must be, from 0 to 1.

        Returns:
            The Patterns' IDs, closest first.
        """
        distance = patterns.c.embedding.cosine_distance(embedding)
        with self._database.connect() as connection:
            return list(
                connection.execute(
                    select(patterns.c.id)
                    .where(
                        patterns.c.user_id == user_id,
                        HAS_NO_PATTERN_TYPE,
                        patterns.c.embedding.is_not(None),
                        distance <= 1 - min_closeness,
                    )
                    .order_by(distance, patterns.c.started_at)
                ).scalars()
            )

    def keep_in_mind(
        self, conversation_id: UUID, pattern_ids: Sequence[UUID], at: datetime
    ) -> None:
        """Note that Patterns came to mind in a Conversation, so they stay in mind.

        A Pattern already in mind keeps when it first came to mind.

        Args:
            conversation_id: The Conversation's ID.
            pattern_ids: The Patterns' IDs.
            at: When they came to mind.
        """
        if not pattern_ids:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(patterns_in_mind)
                .values(
                    [
                        {
                            "conversation_id": conversation_id,
                            "pattern_id": pattern_id,
                            "came_to_mind_at": at,
                        }
                        for pattern_id in pattern_ids
                    ]
                )
                .on_conflict_do_nothing()
            )

    def list_in_mind_ids(self, conversation_id: UUID) -> list[UUID]:
        """List the Patterns that came to mind in a Conversation.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Patterns' IDs, the first to come to mind first.
        """
        with self._database.connect() as connection:
            return list(
                connection.execute(
                    select(patterns_in_mind.c.pattern_id)
                    .join(patterns)
                    .where(patterns_in_mind.c.conversation_id == conversation_id)
                    .order_by(patterns_in_mind.c.came_to_mind_at, patterns.c.started_at)
                ).scalars()
            )

    def _list(
        self,
        which: ColumnElement[bool],
        order: Sequence[ColumnElement[Any]],
    ) -> list[Pattern]:
        """List the Patterns that match, in the given order, with evidence.

        Args:
            which: Which Patterns to list.
            order: The order to list them in.

        Returns:
            The Patterns, each with its evidence oldest first.
        """
        with self._database.connect() as connection:
            pattern_rows = connection.execute(
                select(*PATTERN_COLUMNS).where(which).order_by(*order)
            ).all()
            evidence_rows = connection.execute(
                select(
                    pattern_evidence.c.id,
                    pattern_evidence.c.pattern_id,
                    pattern_evidence.c.day,
                    pattern_evidence.c.life_thread_id,
                    pattern_evidence.c.line,
                    life_threads.c.title,
                )
                .join(patterns)
                .join(life_threads)
                .where(which)
                .order_by(pattern_evidence.c.day, pattern_evidence.c.position)
            ).all()
        evidence_by_pattern: dict[UUID, list[PatternEvidence]] = {}
        for row in evidence_rows:
            evidence_by_pattern.setdefault(row.pattern_id, []).append(
                PatternEvidence(
                    id=row.id,
                    day=row.day,
                    thread_id=row.life_thread_id,
                    thread_title=row.title,
                    line=row.line,
                )
            )
        return [
            _to_pattern(row, evidence_by_pattern.get(row.id, []))
            for row in pattern_rows
        ]

    def save_many(
        self, added: Sequence[PatternToSave], changed: Sequence[PatternToSave]
    ) -> None:
        """Add new Patterns and save changed ones, in one step.

        Evidence not kept yet is added, unless its Life Thread or Pattern was
        deleted meanwhile; evidence already kept is left as it is. A Pattern left
        with no evidence is deleted. A changed Pattern saved with no
        embedding keeps the one it had.

        Args:
            added: The new Patterns.
            changed: The changed Patterns.
        """
        if not added and not changed:
            return
        with self._database.begin() as connection:
            if added:
                connection.execute(
                    insert(patterns).values(
                        [
                            {
                                "id": to_save.pattern.id,
                                "user_id": to_save.pattern.user_id,
                                "pattern": to_save.pattern.pattern,
                                "state": to_save.pattern.state.value,
                                "started_at": to_save.pattern.started_at,
                                "updated_at": to_save.pattern.updated_at,
                                "confirmed_at": to_save.pattern.confirmed_at,
                                "general_description": (
                                    to_save.pattern.general_description
                                ),
                                "unmatched_entry_id": (
                                    to_save.pattern.unmatched_entry_id
                                ),
                                "situation": to_save.pattern.situation,
                                "embedding": to_save.embedding,
                            }
                            for to_save in added
                        ]
                    )
                )
            if changed:
                connection.execute(
                    update(patterns)
                    .where(patterns.c.id == bindparam("pattern_id"))
                    .values(
                        pattern=bindparam("new_pattern"),
                        state=bindparam("new_state"),
                        updated_at=bindparam("new_updated_at"),
                        confirmed_at=bindparam("new_confirmed_at"),
                        general_description=bindparam("new_general_description"),
                        unmatched_entry_id=bindparam("new_unmatched_entry_id"),
                        situation=bindparam("new_situation"),
                        embedding=func.coalesce(
                            bindparam("new_embedding", type_=patterns.c.embedding.type),
                            patterns.c.embedding,
                        ),
                    ),
                    [
                        {
                            "pattern_id": to_save.pattern.id,
                            "new_pattern": to_save.pattern.pattern,
                            "new_state": to_save.pattern.state.value,
                            "new_updated_at": to_save.pattern.updated_at,
                            "new_confirmed_at": to_save.pattern.confirmed_at,
                            "new_general_description": (
                                to_save.pattern.general_description
                            ),
                            "new_unmatched_entry_id": (
                                to_save.pattern.unmatched_entry_id
                            ),
                            "new_situation": to_save.pattern.situation,
                            "new_embedding": to_save.embedding,
                        }
                        for to_save in changed
                    ],
                )
            saved = [*added, *changed]
            evidence = [
                (to_save.pattern.id, item)
                for to_save in saved
                for item in to_save.pattern.evidence
            ]
            existing_thread_ids = set(
                connection.execute(
                    select(life_threads.c.id).where(
                        life_threads.c.id.in_({item.thread_id for _, item in evidence})
                    )
                ).scalars()
            )
            existing_pattern_ids = set(
                connection.execute(
                    select(patterns.c.id).where(
                        patterns.c.id.in_({pattern_id for pattern_id, _ in evidence})
                    )
                ).scalars()
            )
            evidence_to_add = [
                {
                    "id": item.id,
                    "pattern_id": pattern_id,
                    "life_thread_id": item.thread_id,
                    "day": item.day,
                    "line": item.line,
                }
                for pattern_id, item in evidence
                if item.thread_id in existing_thread_ids
                and pattern_id in existing_pattern_ids
            ]
            if evidence_to_add:
                connection.execute(
                    insert(pattern_evidence)
                    .values(evidence_to_add)
                    .on_conflict_do_nothing()
                )
            for user_id in {to_save.pattern.user_id for to_save in saved}:
                _delete_patterns_without_evidence(connection, user_id)

    def delete_without_evidence(self, user_id: UUID) -> None:
        """Delete a User's Patterns that have no evidence left.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            _delete_patterns_without_evidence(connection, user_id)

    def list_of_pattern_types(self, user_id: UUID) -> list[CatalogPattern]:
        """List a User's Patterns of Pattern Types, oldest started first.

        Args:
            user_id: The User's ID.

        Returns:
            The Patterns.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(*PATTERN_COLUMNS)
                .where(patterns.c.user_id == user_id, HAS_PATTERN_TYPE)
                .order_by(patterns.c.started_at, patterns.c.id)
            ).all()
        return [
            CatalogPattern(
                id=row.id,
                user_id=row.user_id,
                pattern_type_id=row.pattern_type_id,
                state=PatternState(row.state),
                started_at=row.started_at,
                updated_at=row.updated_at,
                blocked_by=ReadyCheck(row.blocked_by) if row.blocked_by else None,
                narrowings=tuple(
                    PatternNarrowing(
                        tag=Condition(narrowing["tag"]),
                        holds_with=tuple(narrowing["holds_with"]),
                        not_with=tuple(narrowing["not_with"]),
                    )
                    for narrowing in row.narrowings
                ),
                other_side_asked_at=row.other_side_asked_at,
                other_side_found_better=row.other_side_found_better,
                shared_at=row.shared_at,
                shared_wording=row.shared_wording,
            )
            for row in rows
        ]

    def save_moves(
        self,
        added: Sequence[CatalogPattern],
        changed: Sequence[CatalogPattern],
        deleted_ids: Sequence[UUID],
        moves: Sequence[PatternMove],
    ) -> None:
        """Save what scoring or the ready gate changed in a User's Patterns, at once.

        Args:
            added: Patterns noticed for the first time.
            changed: Patterns that moved or that the ready gate judged, with
                their state, blocking check, narrowings, when the other
                side was last argued, when they were shared and the
                wording they were told in.
            deleted_ids: Patterns with no Observations left; their moves stay.
            moves: The moves, added to the log in order.
        """
        if not added and not changed and not deleted_ids and not moves:
            return
        with self._database.begin() as connection:
            if deleted_ids:
                connection.execute(
                    delete(patterns).where(
                        patterns.c.id.in_(deleted_ids), HAS_PATTERN_TYPE
                    )
                )
            if added:
                connection.execute(
                    insert(patterns),
                    [
                        {
                            "id": pattern.id,
                            "user_id": pattern.user_id,
                            "pattern_type_id": pattern.pattern_type_id,
                            "state": pattern.state.value,
                            "started_at": pattern.started_at,
                            "updated_at": pattern.updated_at,
                        }
                        for pattern in added
                    ],
                )
            if changed:
                connection.execute(
                    update(patterns)
                    .where(patterns.c.id == bindparam("pattern_id"))
                    .values(
                        state=bindparam("new_state"),
                        updated_at=bindparam("new_updated_at"),
                        blocked_by=bindparam("new_blocked_by"),
                        narrowings=bindparam("new_narrowings", type_=JSONB),
                        other_side_asked_at=bindparam("new_other_side_asked_at"),
                        other_side_found_better=bindparam(
                            "new_other_side_found_better"
                        ),
                        shared_at=bindparam("new_shared_at"),
                        shared_wording=bindparam("new_shared_wording"),
                    ),
                    [
                        {
                            "pattern_id": pattern.id,
                            "new_state": pattern.state.value,
                            "new_updated_at": pattern.updated_at,
                            "new_blocked_by": _value_or_none(pattern.blocked_by),
                            "new_narrowings": [
                                {
                                    "tag": narrowing.tag.value,
                                    "holds_with": list(narrowing.holds_with),
                                    "not_with": list(narrowing.not_with),
                                }
                                for narrowing in pattern.narrowings
                            ],
                            "new_other_side_asked_at": pattern.other_side_asked_at,
                            "new_other_side_found_better": (
                                pattern.other_side_found_better
                            ),
                            "new_shared_at": pattern.shared_at,
                            "new_shared_wording": pattern.shared_wording,
                        }
                        for pattern in changed
                    ],
                )
            if moves:
                connection.execute(
                    insert(pattern_moves),
                    [
                        {
                            "id": move.id,
                            "user_id": move.user_id,
                            "pattern_id": move.pattern_id,
                            "pattern_type_id": move.pattern_type_id,
                            "from_state": _value_or_none(move.from_state),
                            "to_state": move.to_state.value,
                            "cause": move.cause.value,
                            "conversation_id": move.conversation_id,
                            "points": move.points,
                            "situations": move.situations,
                            "moved_at": move.moved_at,
                            "blocked_by": _value_or_none(move.blocked_by),
                            "reason": _value_or_none(move.reason),
                        }
                        for move in moves
                    ],
                )

    def list_moves(self, user_id: UUID) -> list[PatternMove]:
        """List every move of a User's Patterns, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The moves, including those of Patterns since deleted.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(pattern_moves)
                .where(pattern_moves.c.user_id == user_id)
                .order_by(pattern_moves.c.position)
            ).all()
        return [
            PatternMove(
                id=row.id,
                user_id=row.user_id,
                pattern_id=row.pattern_id,
                pattern_type_id=row.pattern_type_id,
                from_state=PatternState(row.from_state) if row.from_state else None,
                to_state=PatternState(row.to_state),
                cause=PatternMoveCause(row.cause),
                conversation_id=row.conversation_id,
                points=row.points,
                situations=row.situations,
                moved_at=row.moved_at,
                blocked_by=ReadyCheck(row.blocked_by) if row.blocked_by else None,
                reason=PatternMoveReason(row.reason) if row.reason else None,
            )
            for row in rows
        ]

    def count_shared_since(
        self, user_ids: Sequence[UUID], since: datetime
    ) -> dict[UUID, int]:
        """Count the Patterns shared with many Users since a time, in one query.

        It counts the logged moves to shared, so a Pattern deleted since
        still counts.

        Args:
            user_ids: The Users' IDs.
            since: Only Patterns shared after this are counted.

        Returns:
            Each User's count; a User with none is left out.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(pattern_moves.c.user_id, func.count().label("shared_count"))
                .where(
                    pattern_moves.c.user_id.in_(user_ids),
                    pattern_moves.c.to_state == PatternState.SHARED.value,
                    pattern_moves.c.moved_at > since,
                )
                .group_by(pattern_moves.c.user_id)
            ).all()
        return {row.user_id: row.shared_count for row in rows}

    def list_users_with_pattern_ready_by(
        self, user_ids: Sequence[UUID], ready_by: datetime
    ) -> set[UUID]:
        """Find which of many Users have a Pattern ready since a time, in one query.

        Args:
            user_ids: The Users' IDs.
            ready_by: Only a Pattern that became ready at or before this
                counts.

        Returns:
            The IDs of the Users with such a Pattern.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(patterns.c.user_id)
                .where(
                    patterns.c.user_id.in_(user_ids),
                    patterns.c.state == PatternState.READY.value,
                    patterns.c.updated_at <= ready_by,
                )
                .distinct()
            ).all()
        return {row.user_id for row in rows}

    def add_prediction(self, prediction: Prediction) -> None:
        """Save a Prediction given for a shared Pattern.

        Args:
            prediction: The Prediction.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(predictions).values(
                    id=prediction.id,
                    user_id=prediction.user_id,
                    pattern_id=prediction.pattern_id,
                    wording=prediction.wording,
                    made_at=prediction.made_at,
                    outcome=_value_or_none(prediction.outcome),
                    outcome_at=prediction.outcome_at,
                    outcome_conversation_id=prediction.outcome_conversation_id,
                    wording_number=prediction.wording_number,
                )
            )

    def save_prediction_outcomes(self, settled: Sequence[Prediction]) -> None:
        """Save how some Predictions went.

        Args:
            settled: The Predictions, each with its outcome and when it
                was read or set.
        """
        if not settled:
            return
        with self._database.begin() as connection:
            connection.execute(
                update(predictions)
                .where(predictions.c.id == bindparam("prediction_id"))
                .values(
                    outcome=bindparam("new_outcome"),
                    outcome_at=bindparam("new_outcome_at"),
                    outcome_conversation_id=bindparam("new_conversation_id"),
                ),
                [
                    {
                        "prediction_id": prediction.id,
                        "new_outcome": _value_or_none(prediction.outcome),
                        "new_outcome_at": prediction.outcome_at,
                        "new_conversation_id": prediction.outcome_conversation_id,
                    }
                    for prediction in settled
                ],
            )

    def list_predictions(self, user_id: UUID) -> list[Prediction]:
        """List the Predictions given to a User, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Predictions.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(predictions)
                .where(predictions.c.user_id == user_id)
                .order_by(predictions.c.made_at, predictions.c.id)
            ).all()
        return [
            Prediction(
                id=row.id,
                user_id=row.user_id,
                pattern_id=row.pattern_id,
                wording=row.wording,
                made_at=row.made_at,
                outcome=PredictionOutcome(row.outcome) if row.outcome else None,
                outcome_at=row.outcome_at,
                outcome_conversation_id=row.outcome_conversation_id,
                wording_number=row.wording_number,
            )
            for row in rows
        ]

    def add_reactions(self, reactions: Sequence[ReactionToPattern]) -> None:
        """Save how a User took Patterns in one Conversation.

        A Pattern keeps one reaction per Conversation: a second one read
        from the same Conversation is left out.

        Args:
            reactions: The reactions.
        """
        if not reactions:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(pattern_reactions).on_conflict_do_nothing(
                    constraint="uq_pattern_reactions_pattern_id_conversation_id"
                ),
                [
                    {
                        "id": reaction.id,
                        "user_id": reaction.user_id,
                        "pattern_id": reaction.pattern_id,
                        "reaction": reaction.reaction.value,
                        "conversation_id": reaction.conversation_id,
                        "reacted_at": reaction.reacted_at,
                    }
                    for reaction in reactions
                ],
            )

    def list_reactions(self, user_id: UUID) -> list[ReactionToPattern]:
        """List how a User took the Patterns they were told, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The reactions.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(pattern_reactions)
                .where(pattern_reactions.c.user_id == user_id)
                .order_by(pattern_reactions.c.reacted_at, pattern_reactions.c.id)
            ).all()
        return [
            ReactionToPattern(
                id=row.id,
                user_id=row.user_id,
                pattern_id=row.pattern_id,
                reaction=PatternReaction(row.reaction),
                conversation_id=row.conversation_id,
                reacted_at=row.reacted_at,
            )
            for row in rows
        ]

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Patterns, the log of their moves and "never again" marks.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(delete(patterns).where(patterns.c.user_id == user_id))
            connection.execute(
                delete(pattern_moves).where(pattern_moves.c.user_id == user_id)
            )
            connection.execute(
                delete(patterns_never_again).where(
                    patterns_never_again.c.user_id == user_id
                )
            )

    def mark_never_again(
        self, user_id: UUID, pattern_type_id: str, marked_at: datetime
    ) -> None:
        """Mark a Pattern Type as never to be noted or shared for a User again.

        Args:
            user_id: The User's ID.
            pattern_type_id: The Pattern Type's ID.
            marked_at: When it was marked; one already marked stays as it is.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(patterns_never_again)
                .values(
                    user_id=user_id,
                    pattern_type_id=pattern_type_id,
                    marked_at=marked_at,
                )
                .on_conflict_do_nothing()
            )

    def list_never_again(self, user_id: UUID) -> frozenset[str]:
        """List the Pattern Types never to be noted or shared for a User again.

        Args:
            user_id: The User's ID.

        Returns:
            Their IDs; none when the User marked none.
        """
        with self._database.connect() as connection:
            marked = connection.execute(
                select(patterns_never_again.c.pattern_type_id).where(
                    patterns_never_again.c.user_id == user_id
                )
            ).scalars()
            return frozenset(marked)


def _delete_patterns_without_evidence(connection: Connection, user_id: UUID) -> None:
    """Delete a User's Patterns that have no evidence left.

    Args:
        connection: The connection, inside a transaction.
        user_id: The User's ID.
    """
    has_evidence = (
        select(pattern_evidence.c.id)
        .where(pattern_evidence.c.pattern_id == patterns.c.id)
        .exists()
    )
    connection.execute(
        delete(patterns).where(
            patterns.c.user_id == user_id, HAS_NO_PATTERN_TYPE, ~has_evidence
        )
    )


class PostgresUserPortraitRepository:
    """Stores User Portraits in Postgres, one row per User.

    A cleared Portrait keeps its row, with no text, so the time it was
    cleared still stops older saves.
    """

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def find(self, user_id: UUID) -> UserPortrait | None:
        """Find a User's Portrait.

        Args:
            user_id: The User's ID.

        Returns:
            The Portrait; None if they have none, or it was cleared.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(user_portraits).where(
                    user_portraits.c.user_id == user_id,
                    user_portraits.c.text.is_not(None),
                )
            ).one_or_none()
        if row is None:
            return None
        return UserPortrait(
            user_id=row.user_id, text=row.text, written_at=row.written_at
        )

    def save(self, portrait: UserPortrait) -> None:
        """Save a User's Portrait, unless a newer one or a clear came first.

        A rewrite asked for before its `written_at` is done by this save.

        Args:
            portrait: The Portrait; `written_at` is when what it was written
                from was read.
        """
        statement = insert(user_portraits).values(
            user_id=portrait.user_id,
            text=portrait.text,
            written_at=portrait.written_at,
        )
        stored = user_portraits.c
        with self._database.begin() as connection:
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[stored.user_id],
                    set_={
                        "text": statement.excluded.text,
                        "written_at": statement.excluded.written_at,
                        "rewrite_requested_at": case(
                            (
                                stored.rewrite_requested_at
                                <= statement.excluded.written_at,
                                None,
                            ),
                            else_=stored.rewrite_requested_at,
                        ),
                    },
                    where=or_(
                        stored.written_at.is_(None),
                        stored.written_at <= statement.excluded.written_at,
                    ),
                )
            )

    def clear(self, user_id: UUID, cleared_at: datetime) -> bool:
        """Clear a User's Portrait, so no Portrait written before now lands.

        Args:
            user_id: The User's ID.
            cleared_at: When it is being cleared.

        Returns:
            True if they had a Portrait.
        """
        with self._database.begin() as connection:
            had_text = connection.execute(
                select(user_portraits.c.text.is_not(None))
                .where(user_portraits.c.user_id == user_id)
                .with_for_update()
            ).scalar_one_or_none()
            connection.execute(
                update(user_portraits)
                .where(user_portraits.c.user_id == user_id)
                .values(text=None, written_at=cleared_at, rewrite_requested_at=None)
            )
        return bool(had_text)

    def request_rewrite(self, user_id: UUID, requested_at: datetime) -> None:
        """Ask for a User's Portrait to be written again, after a deletion.

        Args:
            user_id: The User's ID.
            requested_at: When the deletion happened.
        """
        statement = insert(user_portraits).values(
            user_id=user_id, rewrite_requested_at=requested_at
        )
        with self._database.begin() as connection:
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[user_portraits.c.user_id],
                    set_={"rewrite_requested_at": requested_at},
                )
            )

    def list_rewrite_requests(self) -> list[UUID]:
        """List the Users whose Portrait must be written again.

        Returns:
            Their IDs, the longest waiting first.
        """
        with self._database.connect() as connection:
            return list(
                connection.execute(
                    select(user_portraits.c.user_id)
                    .where(user_portraits.c.rewrite_requested_at.is_not(None))
                    .order_by(user_portraits.c.rewrite_requested_at)
                ).scalars()
            )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Portrait and any rewrite asked for.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(user_portraits).where(user_portraits.c.user_id == user_id)
            )


def _to_exploration(row: Row[Any]) -> Exploration:
    """Turn an `explorations` row into an Exploration.

    Args:
        row: The row.

    Returns:
        The Exploration.
    """
    return Exploration(
        id=row.id,
        user_id=row.user_id,
        pattern_id=row.pattern_id,
        pattern_type_id=row.pattern_type_id,
        state=ExplorationState(row.state),
        created_at=row.created_at,
        updated_at=row.updated_at,
        rested_at=row.rested_at,
        woke_at=row.woke_at,
        kind=ExplorationKind(row.kind),
        pattern_area=PatternArea(row.pattern_area) if row.pattern_area else None,
    )


def _to_exploration_try(row: Row[Any]) -> ExplorationTry:
    """Turn an `exploration_tries` row into a try.

    Args:
        row: The row.

    Returns:
        The try.
    """
    return ExplorationTry(
        curiosity_id=row.curiosity_id,
        exploration_id=row.exploration_id,
        user_id=row.user_id,
        need=ExplorationNeed(row.need),
        approach=ExplorationApproach(row.approach),
        created_at=row.created_at,
        observation_id=row.observation_id,
        condition=Condition(row.condition) if row.condition else None,
        condition_value=row.condition_value,
        outcome=TryOutcome(row.outcome) if row.outcome else None,
        thought_experiment_id=row.thought_experiment_id,
    )


class PostgresExplorationRepository:
    """Stores Explorations and their tries in Postgres.

    An Exploration goes with its Pattern, and a try with its aimed Curiosity.
    """

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_for_user(self, user_id: UUID) -> list[Exploration]:
        """List a User's Explorations, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Explorations.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(explorations)
                .where(explorations.c.user_id == user_id)
                .order_by(explorations.c.created_at, explorations.c.id)
            ).all()
        return [_to_exploration(row) for row in rows]

    def list_tries(self, user_id: UUID) -> list[ExplorationTry]:
        """List every try of a User's, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The tries.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(exploration_tries)
                .where(exploration_tries.c.user_id == user_id)
                .order_by(exploration_tries.c.created_at)
            ).all()
        return [_to_exploration_try(row) for row in rows]

    def save_agenda(self, changes: AgendaChanges) -> None:
        """Save what keeping a User's Agenda changed, in one step.

        A new aimed Curiosity whose Observation was deleted meanwhile is not
        added, nor is its try: the Observations still there are locked until
        the step ends.

        Args:
            changes: The changes.
        """
        with self._database.begin() as connection:
            if changes.added:
                connection.execute(
                    insert(explorations).values(
                        [asdict(exploration) for exploration in changes.added]
                    )
                )
            if changes.changed:
                connection.execute(
                    update(explorations)
                    .where(explorations.c.id == bindparam("exploration_id"))
                    .values(
                        state=bindparam("new_state"),
                        updated_at=bindparam("new_updated_at"),
                        rested_at=bindparam("new_rested_at"),
                        woke_at=bindparam("new_woke_at"),
                    ),
                    [
                        {
                            "exploration_id": exploration.id,
                            "new_state": exploration.state,
                            "new_updated_at": exploration.updated_at,
                            "new_rested_at": exploration.rested_at,
                            "new_woke_at": exploration.woke_at,
                        }
                        for exploration in changes.changed
                    ],
                )
            if changes.judged:
                connection.execute(
                    update(exploration_tries)
                    .where(exploration_tries.c.curiosity_id == bindparam("try_id"))
                    .values(outcome=bindparam("new_outcome")),
                    [
                        {"try_id": attempt.curiosity_id, "new_outcome": attempt.outcome}
                        for attempt in changes.judged
                    ],
                )
            if changes.closed_curiosity_ids:
                connection.execute(
                    update(curiosities)
                    .where(
                        curiosities.c.id.in_(changes.closed_curiosity_ids),
                        curiosities.c.state == CuriosityState.WAITING,
                    )
                    .values(state=CuriosityState.CLOSED)
                )
            self._add_aimed(connection, changes)

    def _add_aimed(self, connection: Connection, changes: AgendaChanges) -> None:
        """Add the new aimed Curiosities and their tries, if their aim is still there.

        Args:
            connection: The connection the step runs on.
            changes: The changes.
        """
        observation_ids = {
            curiosity.source_observation_id for curiosity in changes.new_curiosities
        } - {None}
        found = set(
            connection.execute(
                select(observations.c.id)
                .where(observations.c.id.in_(observation_ids))
                .with_for_update(read=True)
            ).scalars()
        )
        added = [
            curiosity
            for curiosity in changes.new_curiosities
            if curiosity.source_observation_id in found | {None}
        ]
        if not added:
            return
        added_ids = {curiosity.id for curiosity in added}
        connection.execute(
            insert(curiosities).values(
                [
                    {**asdict(curiosity), "reaction": curiosity.reaction}
                    for curiosity in added
                ]
            )
        )
        connection.execute(
            insert(exploration_tries).values(
                [
                    asdict(attempt)
                    for attempt in changes.new_tries
                    if attempt.curiosity_id in added_ids
                ]
            )
        )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Explorations and their tries.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(exploration_tries).where(exploration_tries.c.user_id == user_id)
            )
            connection.execute(
                delete(explorations).where(explorations.c.user_id == user_id)
            )


UNMATCHED_ENTRY_COLUMNS = [
    column for column in unmatched_entries.c if column.name != "embedding"
]
UNMATCHED_ENTRIES_LOCK_KEY = 1717
USERS_OF_UNMATCHED_ENTRY = func.count(patterns.c.user_id.distinct())


def _to_counted_unmatched_entry(row: Row[Any]) -> CountedUnmatchedEntry:
    """Turn an `unmatched_entries` row with its User count into an entry.

    Args:
        row: The row, with `user_count`.

    Returns:
        The entry and how many Users it appears for.
    """
    return CountedUnmatchedEntry(
        entry=UnmatchedEntry(
            id=row.id,
            description=row.description,
            mark=UnmatchedMark(row.mark),
            folded_into_pattern_type_id=row.folded_into_pattern_type_id,
            users_when_marked=row.users_when_marked,
            marked_at=row.marked_at,
        ),
        user_count=row.user_count,
    )


def _select_counted_unmatched_entries() -> Select[Any]:
    """Build the query for every entry with how many Users it appears for.

    A User counts once per entry, through their unmatched Patterns the
    matching command linked to no Pattern Type.

    Returns:
        The query, one row per entry, with `user_count`.
    """
    return (
        select(*UNMATCHED_ENTRY_COLUMNS, USERS_OF_UNMATCHED_ENTRY.label("user_count"))
        .outerjoin(
            patterns,
            and_(
                patterns.c.unmatched_entry_id == unmatched_entries.c.id,
                patterns.c.state == PatternState.UNMATCHED.value,
                patterns.c.matched_pattern_type_id.is_(None),
            ),
        )
        .group_by(unmatched_entries.c.id)
    )


class PostgresUnmatchedEntryRepository:
    """Stores unmatched entries in Postgres, each with its embedding."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def join_or_add(
        self,
        new_entry: UnmatchedEntry,
        embedding: list[float],
        min_closeness: float,
        created_at: datetime,
    ) -> UUID:
        """Find the entry a general description belongs under, or add one.

        A transaction-wide advisory lock makes this one at a time across
        every backend, so two Conversations ending at the same moment never
        add two entries for the same thing.

        Args:
            new_entry: The entry to add when none is close enough, holding
                the general description.
            embedding: The general description embedded.
            min_closeness: How close in meaning an entry must be to be
                joined, from 0 to 1.
            created_at: When the new entry is added.

        Returns:
            The ID of the closest entry at least that close, the oldest
            first when two are as close; the new entry's ID if it was added.
        """
        distance = unmatched_entries.c.embedding.cosine_distance(embedding)
        with self._database.begin() as connection:
            connection.execute(
                select(func.pg_advisory_xact_lock(UNMATCHED_ENTRIES_LOCK_KEY))
            )
            closest_id: UUID | None = connection.execute(
                select(unmatched_entries.c.id)
                .where(distance <= 1 - min_closeness)
                .order_by(distance, unmatched_entries.c.created_at)
                .limit(1)
            ).scalar_one_or_none()
            if closest_id is not None:
                return closest_id
            connection.execute(
                insert(unmatched_entries).values(
                    id=new_entry.id,
                    description=new_entry.description,
                    embedding=embedding,
                    mark=new_entry.mark.value,
                    folded_into_pattern_type_id=(new_entry.folded_into_pattern_type_id),
                    users_when_marked=new_entry.users_when_marked,
                    marked_at=new_entry.marked_at,
                    created_at=created_at,
                )
            )
        return new_entry.id

    def list_counted(self) -> list[CountedUnmatchedEntry]:
        """List the entries that appear for at least one User.

        Returns:
            The entries, most Users first, then oldest first.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                _select_counted_unmatched_entries()
                .having(USERS_OF_UNMATCHED_ENTRY > 0)
                .order_by(
                    USERS_OF_UNMATCHED_ENTRY.desc(),
                    unmatched_entries.c.created_at,
                    unmatched_entries.c.id,
                )
            ).all()
        return [_to_counted_unmatched_entry(row) for row in rows]

    def get_counted(self, entry_id: UUID) -> CountedUnmatchedEntry | None:
        """Get one entry with how many Users it appears for now.

        Args:
            entry_id: The entry's ID.

        Returns:
            The entry, also when it appears for no User; None if there is
            no such entry.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                _select_counted_unmatched_entries().where(
                    unmatched_entries.c.id == entry_id
                )
            ).first()
        return _to_counted_unmatched_entry(row) if row else None

    def save_mark(self, entry: UnmatchedEntry) -> None:
        """Save an entry's mark.

        Args:
            entry: The entry with its new mark, the Pattern Type it is
                folded into, the Users it appeared for and when.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(unmatched_entries)
                .where(unmatched_entries.c.id == entry.id)
                .values(
                    mark=entry.mark.value,
                    folded_into_pattern_type_id=entry.folded_into_pattern_type_id,
                    users_when_marked=entry.users_when_marked,
                    marked_at=entry.marked_at,
                )
            )


def _to_thought_experiment(row: Row[Any]) -> ThoughtExperiment:
    """Turn a `thought_experiments` row into a Thought Experiment.

    Args:
        row: The row.

    Returns:
        The Thought Experiment.
    """
    return ThoughtExperiment(
        id=row.id,
        details=ThoughtExperimentDetails(
            wording=row.wording,
            pattern_type_id=row.pattern_type_id,
            other_pattern_type_id=row.other_pattern_type_id,
            sensitivity=CuriositySensitivity(row.sensitivity),
            starter=row.starter,
            on=row.is_on,
        ),
        created_at=row.created_at,
        updated_at=row.updated_at,
        archived_at=row.archived_at,
        seed_key=row.seed_key,
    )


def _thought_experiment_values(details: ThoughtExperimentDetails) -> dict[str, Any]:
    """Turn what an Admin set on a Thought Experiment into column values.

    Args:
        details: What an Admin set.

    Returns:
        The values for its columns.
    """
    return {
        "wording": details.wording,
        "pattern_type_id": details.pattern_type_id,
        "other_pattern_type_id": details.other_pattern_type_id,
        "sensitivity": details.sensitivity,
        "starter": details.starter,
        "is_on": details.on,
    }


class PostgresThoughtExperimentRepository:
    """Stores Thought Experiments in Postgres. None is ever deleted."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_all(self) -> list[ThoughtExperiment]:
        """List every Thought Experiment, archived ones too, oldest first.

        Returns:
            The Thought Experiments.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(thought_experiments).order_by(
                    thought_experiments.c.created_at, thought_experiments.c.id
                )
            ).all()
        return [_to_thought_experiment(row) for row in rows]

    def get(self, thought_experiment_id: UUID) -> ThoughtExperiment | None:
        """Find one Thought Experiment.

        Args:
            thought_experiment_id: Its ID.

        Returns:
            It, or None if there is no such one.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(thought_experiments).where(
                    thought_experiments.c.id == thought_experiment_id
                )
            ).one_or_none()
        return _to_thought_experiment(row) if row else None

    def add(self, thought_experiment: ThoughtExperiment) -> None:
        """Store a new Thought Experiment.

        Args:
            thought_experiment: It, with its ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(thought_experiments).values(
                    id=thought_experiment.id,
                    created_at=thought_experiment.created_at,
                    updated_at=thought_experiment.updated_at,
                    archived_at=thought_experiment.archived_at,
                    seed_key=thought_experiment.seed_key,
                    **_thought_experiment_values(thought_experiment.details),
                )
            )

    def update(
        self,
        thought_experiment_id: UUID,
        details: ThoughtExperimentDetails,
        now: datetime,
    ) -> ThoughtExperiment:
        """Change what an Admin set on a Thought Experiment.

        Args:
            thought_experiment_id: Its ID; it exists.
            details: Its new values.
            now: When it changed.

        Returns:
            It, saved.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(thought_experiments)
                .where(thought_experiments.c.id == thought_experiment_id)
                .values(updated_at=now, **_thought_experiment_values(details))
                .returning(thought_experiments)
            ).one()
        return _to_thought_experiment(row)

    def archive(self, thought_experiment_id: UUID, now: datetime) -> ThoughtExperiment:
        """Archive a Thought Experiment, so it is never asked again.

        Args:
            thought_experiment_id: Its ID; it exists.
            now: When it was archived.

        Returns:
            It, saved.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(thought_experiments)
                .where(thought_experiments.c.id == thought_experiment_id)
                .values(archived_at=now, updated_at=now)
                .returning(thought_experiments)
            ).one()
        return _to_thought_experiment(row)

    def close_waiting(self, thought_experiment_id: UUID) -> None:
        """Close every waiting Curiosity that would put it to a User.

        Both an Exploration's try and a starter for a new User.

        Args:
            thought_experiment_id: Its ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(curiosities)
                .where(
                    curiosities.c.state == CuriosityState.WAITING,
                    or_(
                        curiosities.c.thought_experiment_id == thought_experiment_id,
                        curiosities.c.id.in_(
                            select(exploration_tries.c.curiosity_id).where(
                                exploration_tries.c.thought_experiment_id
                                == thought_experiment_id
                            )
                        ),
                    ),
                )
                .values(state=CuriosityState.CLOSED)
            )

    def asked_counts(self) -> dict[UUID, int]:
        """Count how many times each Thought Experiment was put to a User.

        Returns:
            How many of its Curiosities were asked, by its ID, whether for an
            Exploration or as a starter; one never asked is left out.
        """
        put = func.coalesce(
            curiosities.c.thought_experiment_id,
            exploration_tries.c.thought_experiment_id,
        )
        with self._database.connect() as connection:
            rows = connection.execute(
                select(put, func.count())
                .select_from(
                    curiosities.outerjoin(
                        exploration_tries,
                        exploration_tries.c.curiosity_id == curiosities.c.id,
                    )
                )
                .where(put.is_not(None), curiosities.c.raised_at.is_not(None))
                .group_by(put)
            ).all()
        return {row[0]: row[1] for row in rows}


def _to_curiosity(row: Row[Any]) -> Curiosity:
    """Turn a `curiosities` row into a Curiosity.

    Args:
        row: The row.

    Returns:
        The Curiosity.
    """
    return Curiosity(
        id=row.id,
        user_id=row.user_id,
        question=row.question,
        why=row.why,
        not_before=row.not_before,
        sensitivity=CuriositySensitivity(row.sensitivity),
        state=CuriosityState(row.state),
        created_at=row.created_at,
        aim=CuriosityAim(row.aim),
        source_memory_item_id=row.source_memory_item_id,
        source_life_thread_id=row.source_life_thread_id,
        raised_at=row.raised_at,
        raised_conversation_id=row.raised_conversation_id,
        reaction=ThreadReaction(row.reaction) if row.reaction else None,
        guess=row.guess,
        how_sure=HowSure(row.how_sure) if row.how_sure else None,
        exploration_id=row.exploration_id,
        source_observation_id=row.source_observation_id,
        thought_experiment_id=row.thought_experiment_id,
        not_after=row.not_after,
        pattern_id=row.pattern_id,
        prediction_id=row.prediction_id,
        goal=row.goal,
        guess_kind=GuessKind(row.guess_kind) if row.guess_kind else None,
        outcome=CuriosityOutcome(row.outcome) if row.outcome else None,
        guess_result=GuessResult(row.guess_result) if row.guess_result else None,
        pattern_type_id=row.pattern_type_id,
        sign_id=row.sign_id,
        times_raised=row.times_raised,
    )


class PostgresCuriosityRepository:
    """Stores Curiosities in Postgres.

    The source Memory Item and Life Thread columns delete a Curiosity with
    its source.
    """

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_waiting(self, user_id: UUID) -> list[Curiosity]:
        """List a User's waiting Curiosities, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Curiosities.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(
                    curiosities.c.user_id == user_id,
                    curiosities.c.state == CuriosityState.WAITING,
                )
                .order_by(curiosities.c.position)
            ).all()
        return [_to_curiosity(row) for row in rows]

    def list_raised_in(self, conversation_id: UUID) -> list[Curiosity]:
        """List the Curiosities raised in a Conversation, first raised first.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The Curiosities.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(curiosities.c.raised_conversation_id == conversation_id)
                .order_by(curiosities.c.raised_at, curiosities.c.position)
            ).all()
        return [_to_curiosity(row) for row in rows]

    def list_aimed(self, user_id: UUID) -> list[Curiosity]:
        """List a User's aimed Curiosities, in any state, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Curiosities with the aim of an Exploration's need, of any
            kind of aim.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(
                    curiosities.c.user_id == user_id,
                    curiosities.c.aim.in_(AGENDA_AIMS),
                )
                .order_by(curiosities.c.position)
            ).all()
        return [_to_curiosity(row) for row in rows]

    def list_starters(self, user_id: UUID) -> list[Curiosity]:
        """List a User's starter Thought Experiment Curiosities, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Curiosities with the starter aim, in any state.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(
                    curiosities.c.user_id == user_id,
                    curiosities.c.aim == CuriosityAim.STARTER,
                )
                .order_by(curiosities.c.position)
            ).all()
        return [_to_curiosity(row) for row in rows]

    def list_about_predictions(self, user_id: UUID) -> list[Curiosity]:
        """List a User's Curiosities about Predictions, oldest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Curiosities with the Prediction aim, in any state.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(
                    curiosities.c.user_id == user_id,
                    curiosities.c.aim == CuriosityAim.PREDICTION,
                )
                .order_by(curiosities.c.position)
            ).all()
        return [_to_curiosity(row) for row in rows]

    def list_asked_to_drop(self, user_id: UUID) -> list[Curiosity]:
        """List the Curiosities a User asked Zeph to drop, newest raised first.

        Args:
            user_id: The User's ID.

        Returns:
            The Curiosities.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(
                    curiosities.c.user_id == user_id,
                    curiosities.c.reaction == ThreadReaction.ASKED_TO_DROP,
                )
                .order_by(curiosities.c.raised_at.desc(), curiosities.c.position)
            ).all()
        return [_to_curiosity(row) for row in rows]

    def list_recently_raised(self, user_id: UUID, limit: int) -> list[Curiosity]:
        """List the Curiosities most recently raised with a User, newest first.

        One raised and since closed, or waiting to be asked again, still
        counts: it was raised.

        Args:
            user_id: The User's ID.
            limit: The most to return.

        Returns:
            The Curiosities.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(
                    curiosities.c.user_id == user_id,
                    curiosities.c.raised_at.is_not(None),
                )
                .order_by(curiosities.c.raised_at.desc(), curiosities.c.position)
                .limit(limit)
            ).all()
        return [_to_curiosity(row) for row in rows]

    def save_changes(self, changes: CuriosityChanges) -> None:
        """Add, update and record reactions to Curiosities, in one step.

        A new one whose Memory Item or Life Thread was deleted meanwhile is
        not added: the sources still there are locked until the step ends,
        so they can't be deleted halfway. An updated one is saved only while
        it is still waiting, and a reaction or a judged outcome only on one
        that is still raised. Reactions are saved before outcomes.

        Args:
            changes: The changes.
        """
        with self._database.begin() as connection:
            added = self._with_sources_still_there(connection, changes.added)
            if added:
                connection.execute(
                    insert(curiosities).values(
                        [
                            {**asdict(curiosity), "reaction": curiosity.reaction}
                            for curiosity in added
                        ]
                    )
                )
            if changes.updated:
                connection.execute(
                    update(curiosities)
                    .where(
                        curiosities.c.id == bindparam("curiosity_id"),
                        curiosities.c.state == CuriosityState.WAITING,
                    )
                    .values(
                        question=bindparam("new_question"),
                        why=bindparam("new_why"),
                        not_before=bindparam("new_not_before"),
                        not_after=bindparam("new_not_after"),
                        sensitivity=bindparam("new_sensitivity"),
                        state=bindparam("new_state"),
                        goal=bindparam("new_goal"),
                    ),
                    [
                        {
                            "curiosity_id": curiosity.id,
                            "new_question": curiosity.question,
                            "new_why": curiosity.why,
                            "new_not_before": curiosity.not_before,
                            "new_not_after": curiosity.not_after,
                            "new_sensitivity": curiosity.sensitivity,
                            "new_state": curiosity.state,
                            "new_goal": curiosity.goal,
                        }
                        for curiosity in changes.updated
                    ],
                )
            if changes.reactions:
                connection.execute(
                    update(curiosities)
                    .where(
                        curiosities.c.id == bindparam("curiosity_id"),
                        curiosities.c.state == CuriosityState.RAISED,
                    )
                    .values(reaction=bindparam("new_reaction")),
                    [
                        {"curiosity_id": curiosity_id, "new_reaction": reaction}
                        for curiosity_id, reaction in changes.reactions.items()
                    ],
                )
            if changes.judged:
                connection.execute(
                    update(curiosities)
                    .where(
                        curiosities.c.id == bindparam("curiosity_id"),
                        curiosities.c.state == CuriosityState.RAISED,
                    )
                    .values(
                        outcome=bindparam("new_outcome"),
                        guess_result=bindparam("new_guess_result"),
                        not_before=bindparam("new_not_before"),
                        not_after=bindparam("new_not_after"),
                        state=bindparam("new_state"),
                        goal=bindparam("new_goal"),
                    ),
                    [
                        {
                            "curiosity_id": curiosity.id,
                            "new_outcome": curiosity.outcome,
                            "new_guess_result": curiosity.guess_result,
                            "new_not_before": curiosity.not_before,
                            "new_not_after": curiosity.not_after,
                            "new_state": curiosity.state,
                            "new_goal": curiosity.goal,
                        }
                        for curiosity in changes.judged
                    ],
                )

    def _with_sources_still_there(
        self, connection: Connection, added: Sequence[Curiosity]
    ) -> list[Curiosity]:
        """Keep the new Curiosities whose source, if any, still exists.

        Args:
            connection: The connection the step runs on; the sources found
                are locked against deletion until it ends.
            added: The new Curiosities.

        Returns:
            Those to add.
        """
        item_ids = {curiosity.source_memory_item_id for curiosity in added} - {None}
        thread_ids = {curiosity.source_life_thread_id for curiosity in added} - {None}
        found_items = set(
            connection.execute(
                select(memory_items.c.id)
                .where(memory_items.c.id.in_(item_ids))
                .with_for_update(read=True)
            ).scalars()
        )
        found_threads = set(
            connection.execute(
                select(life_threads.c.id)
                .where(life_threads.c.id.in_(thread_ids))
                .with_for_update(read=True)
            ).scalars()
        )
        return [
            curiosity
            for curiosity in added
            if curiosity.source_memory_item_id in found_items | {None}
            and curiosity.source_life_thread_id in found_threads | {None}
        ]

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
        with self._database.connect() as connection:
            rows = connection.execute(
                select(curiosities)
                .where(
                    curiosities.c.user_id.in_(user_ids),
                    curiosities.c.state == CuriosityState.WAITING,
                )
                .order_by(curiosities.c.position)
            ).all()
        waiting_by_user: dict[UUID, list[Curiosity]] = {}
        for row in rows:
            waiting_by_user.setdefault(row.user_id, []).append(_to_curiosity(row))
        return waiting_by_user

    def mark_raised(
        self,
        curiosity_ids: Sequence[UUID],
        conversation_id: UUID | None,
        raised_at: datetime,
    ) -> None:
        """Note that waiting Curiosities were just raised, counting the try.

        How the User took it the time before, if it was raised before, is
        cleared until they react again.

        Args:
            curiosity_ids: The Curiosities' IDs; any no longer waiting is
                left as it is.
            conversation_id: The Conversation they were raised in; None when
                a Check-in raised them and no Conversation has started yet.
            raised_at: When the reply or Check-in that raised them was sent.
        """
        if not curiosity_ids:
            return
        with self._database.begin() as connection:
            connection.execute(
                update(curiosities)
                .where(
                    curiosities.c.id.in_(curiosity_ids),
                    curiosities.c.state == CuriosityState.WAITING,
                )
                .values(
                    state=CuriosityState.RAISED,
                    raised_at=raised_at,
                    raised_conversation_id=conversation_id,
                    reaction=None,
                    times_raised=curiosities.c.times_raised + 1,
                )
            )

    def link_to_conversation(self, curiosity_id: UUID, conversation_id: UUID) -> None:
        """Note the Conversation a Check-in's Curiosity was raised in.

        Args:
            curiosity_id: The Curiosity's ID; left as it is unless it was
                raised with no Conversation.
            conversation_id: The Conversation the User's reply started.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(curiosities)
                .where(
                    curiosities.c.id == curiosity_id,
                    curiosities.c.state == CuriosityState.RAISED,
                    curiosities.c.raised_conversation_id.is_(None),
                )
                .values(raised_conversation_id=conversation_id)
            )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Curiosities.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(curiosities).where(curiosities.c.user_id == user_id)
            )


class PostgresUserMemoryRepository:
    """Stores Memory Items, Day Summaries and Shared Photos in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_items(self, user_id: UUID) -> list[MemoryItem]:
        """List a User's Memory Items in the order they were saved.

        Args:
            user_id: The User's ID.

        Returns:
            The Memory Items.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(memory_items)
                .where(memory_items.c.user_id == user_id)
                .order_by(memory_items.c.position)
            ).all()
        return [_to_memory_item(row) for row in rows]

    def delete_item(self, user_id: UUID, item_id: UUID) -> bool:
        """Delete one of a User's Memory Items.

        Args:
            user_id: The User's ID.
            item_id: The Memory Item's ID.

        Returns:
            True if it was deleted; False if the User has no such item.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(memory_items)
                .where(memory_items.c.user_id == user_id, memory_items.c.id == item_id)
                .returning(memory_items.c.id)
            ).first()
        return deleted is not None

    def delete_all_items(self, user_id: UUID) -> None:
        """Delete every one of a User's Memory Items.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(memory_items).where(memory_items.c.user_id == user_id)
            )

    def replace_onboarding_items(self, user_id: UUID, items: list[MemoryItem]) -> None:
        """Swap the User's Memory Items from onboarding for new ones, in one step.

        Args:
            user_id: The User's ID.
            items: The new Memory Items from onboarding.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(memory_items).where(
                    memory_items.c.user_id == user_id,
                    memory_items.c.source == MemorySource.ONBOARDING.value,
                )
            )
            if items:
                connection.execute(
                    insert(memory_items).values(
                        [_memory_item_values(item) for item in items]
                    )
                )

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
        statement = (
            select(*SUMMARY_COLUMNS)
            .where(day_summaries.c.user_id == user_id)
            .order_by(day_summaries.c.day.desc())
            .limit(limit)
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [_to_summary(row) for row in rows]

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
        if not days:
            return []
        statement = (
            select(*SUMMARY_COLUMNS)
            .where(day_summaries.c.user_id == user_id, day_summaries.c.day.in_(days))
            .order_by(day_summaries.c.day.desc())
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [_to_summary(row) for row in rows]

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
        if not embeddings or limit < 1:
            return []
        distance = func.least(
            *(
                day_summaries.c.embedding.cosine_distance(embedding)
                for embedding in embeddings
            )
        )
        statement = (
            select(*SUMMARY_COLUMNS)
            .where(
                day_summaries.c.user_id == user_id,
                day_summaries.c.embedding.is_not(None),
                day_summaries.c.id.not_in(leave_out),
                distance <= 1 - min_closeness,
            )
            .order_by(distance)
            .limit(limit)
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [_to_summary(row) for row in rows]

    def delete_summary(self, user_id: UUID, summary_id: UUID) -> bool:
        """Delete one of a User's Day Summaries.

        Args:
            user_id: The User's ID.
            summary_id: The Day Summary's ID.

        Returns:
            True if it was deleted; False if the User has no such summary.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(day_summaries)
                .where(
                    day_summaries.c.user_id == user_id,
                    day_summaries.c.id == summary_id,
                )
                .returning(day_summaries.c.id)
            ).first()
        return deleted is not None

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
        with self._database.begin() as connection:
            if summary is not None:
                rewritten = {
                    "summary": summary.summary,
                    "mood": summary.mood,
                    "written_at": summary.written_at,
                    "embedding": summary_embedding,
                    "offered": summary.offered,
                }
                connection.execute(
                    insert(day_summaries)
                    .values(
                        id=summary.id,
                        user_id=summary.user_id,
                        day=summary.day,
                        **rewritten,
                    )
                    .on_conflict_do_update(
                        index_elements=[day_summaries.c.user_id, day_summaries.c.day],
                        set_=rewritten,
                    )
                )
            if changes.added:
                connection.execute(
                    insert(memory_items).values(
                        [_memory_item_values(item) for item in changes.added]
                    )
                )
            for item in changes.updated:
                connection.execute(
                    update(memory_items)
                    .where(memory_items.c.id == item.id)
                    .values(
                        category_id=item.category_id,
                        content=item.content,
                        source=item.source.value,
                        source_conversation_id=item.source_conversation_id,
                        updated_at=item.updated_at,
                    )
                )
            if changes.removed_ids:
                connection.execute(
                    delete(memory_items).where(
                        memory_items.c.id.in_(changes.removed_ids)
                    )
                )
            if changes.new_shared_photos:
                connection.execute(
                    insert(shared_photos).values(
                        [asdict(photo) for photo in changes.new_shared_photos]
                    )
                )
            connection.execute(
                update(conversations)
                .where(conversations.c.id == conversation_id)
                .values(processed_at=processed_at)
            )

    def list_shared_photos(self, user_id: UUID) -> list[SharedPhoto]:
        """List a User's Shared Photos, newest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Shared Photos.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(shared_photos)
                .where(shared_photos.c.user_id == user_id)
                .order_by(shared_photos.c.sent_at.desc(), shared_photos.c.id)
            ).all()
        return [_to_shared_photo(row) for row in rows]

    def list_users_with_shared_photos(self, user_ids: Sequence[UUID]) -> set[UUID]:
        """Find which of many Users have any Shared Photos, in one query.

        Args:
            user_ids: The Users' IDs.

        Returns:
            The IDs of those with at least one Shared Photo.
        """
        with self._database.connect() as connection:
            found = connection.execute(
                select(shared_photos.c.user_id)
                .where(shared_photos.c.user_id.in_(user_ids))
                .distinct()
            ).scalars()
            return set(found)

    def get_shared_photo(self, user_id: UUID, photo_id: UUID) -> SharedPhoto | None:
        """Find one of a User's Shared Photos.

        Args:
            user_id: The User's ID.
            photo_id: The Shared Photo's ID.

        Returns:
            The Shared Photo, or None if the User has no such photo.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(shared_photos).where(
                    shared_photos.c.user_id == user_id,
                    shared_photos.c.id == photo_id,
                )
            ).first()
        return None if row is None else _to_shared_photo(row)

    def delete_shared_photo(self, user_id: UUID, photo_id: UUID) -> bool:
        """Delete one of a User's Shared Photos.

        Args:
            user_id: The User's ID.
            photo_id: The Shared Photo's ID.

        Returns:
            True if it was deleted; False if the User has no such photo.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(shared_photos)
                .where(
                    shared_photos.c.user_id == user_id,
                    shared_photos.c.id == photo_id,
                )
                .returning(shared_photos.c.id)
            ).first()
        return deleted is not None

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Memory Items, Day Summaries and Shared Photos.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(memory_items).where(memory_items.c.user_id == user_id)
            )
            connection.execute(
                delete(day_summaries).where(day_summaries.c.user_id == user_id)
            )
            connection.execute(
                delete(shared_photos).where(shared_photos.c.user_id == user_id)
            )


KNOWLEDGE_DOCUMENT_COLUMNS = [
    column for column in knowledge_documents.c if column.name not in {"content", "text"}
]


class PostgresKnowledgeDocumentRepository:
    """Stores Knowledge documents and their uploaded files in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_all(self) -> list[KnowledgeDocument]:
        """List every Knowledge document, newest upload first.

        Returns:
            The documents.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(*KNOWLEDGE_DOCUMENT_COLUMNS).order_by(
                    knowledge_documents.c.created_at.desc(),
                    knowledge_documents.c.title,
                )
            ).all()
        return [_to_knowledge_document(row) for row in rows]

    def get(self, document_id: UUID) -> KnowledgeDocument | None:
        """Find a Knowledge document.

        Args:
            document_id: The document's ID.

        Returns:
            The document, or None if there is none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(*KNOWLEDGE_DOCUMENT_COLUMNS).where(
                    knowledge_documents.c.id == document_id
                )
            ).first()
        return _to_knowledge_document(row) if row else None

    def get_content(self, document_id: UUID) -> bytes:
        """Read a Knowledge document's uploaded file.

        Args:
            document_id: The document's ID.

        Returns:
            The file's bytes.
        """
        with self._database.connect() as connection:
            content: bytes = connection.execute(
                select(knowledge_documents.c.content).where(
                    knowledge_documents.c.id == document_id
                )
            ).scalar_one()
        return content

    def get_text(self, document_id: UUID) -> str | None:
        """Read the text a Knowledge document's replies draw on.

        Args:
            document_id: The document's ID.

        Returns:
            The saved text, or None if none has been saved.
        """
        with self._database.connect() as connection:
            text: str | None = connection.execute(
                select(knowledge_documents.c.text).where(
                    knowledge_documents.c.id == document_id
                )
            ).scalar()
        return text

    def save_text(
        self, document_id: UUID, text: str, edited: bool
    ) -> KnowledgeDocument | None:
        """Save the text a Knowledge document's replies draw on.

        Args:
            document_id: The document's ID.
            text: The text.
            edited: Whether an Admin wrote it, rather than it being read from
                the file.

        Returns:
            The saved document, or None if it has been deleted.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(knowledge_documents)
                .where(knowledge_documents.c.id == document_id)
                .values(text=text, text_edited=edited)
                .returning(*KNOWLEDGE_DOCUMENT_COLUMNS)
            ).first()
        return _to_knowledge_document(row) if row else None

    def update_details(
        self, document_id: UUID, change: KnowledgeDetailsChange
    ) -> KnowledgeDocument | None:
        """Save new details on a Knowledge document.

        Args:
            document_id: The document's ID.
            change: The details to change; a None field is kept.

        Returns:
            The saved document, or None if there is none.
        """
        values = {
            name: value for name, value in asdict(change).items() if value is not None
        }
        if not values:
            return self.get(document_id)
        with self._database.begin() as connection:
            row = connection.execute(
                update(knowledge_documents)
                .where(knowledge_documents.c.id == document_id)
                .values(**values)
                .returning(*KNOWLEDGE_DOCUMENT_COLUMNS)
            ).first()
        return _to_knowledge_document(row) if row else None

    def fill_blank_when_it_helps(self, document_id: UUID, when_it_helps: str) -> None:
        """Save a Knowledge document's "when it helps" only if it is still blank.

        Checked in the same step as the save, so a description an Admin
        saved meanwhile is never overwritten.

        Args:
            document_id: The document's ID.
            when_it_helps: The description.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(knowledge_documents)
                .where(
                    knowledge_documents.c.id == document_id,
                    knowledge_documents.c.when_it_helps == "",
                )
                .values(when_it_helps=when_it_helps)
            )

    def replace_file(
        self, document_id: UUID, file: KnowledgeFile
    ) -> KnowledgeDocument | None:
        """Give a Knowledge document a new file and make it pending.

        Its saved text and edited flag are cleared, so the new file is read.

        Args:
            document_id: The document's ID.
            file: The new file.

        Returns:
            The saved document, or None if there is none.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(knowledge_documents)
                .where(knowledge_documents.c.id == document_id)
                .values(
                    file_name=file.file_name,
                    file_type=file.file_type.value,
                    content=file.content,
                    text=None,
                    text_edited=False,
                    status=KnowledgeStatus.PENDING.value,
                    failure_reason=None,
                )
                .returning(*KNOWLEDGE_DOCUMENT_COLUMNS)
            ).first()
        return _to_knowledge_document(row) if row else None

    def add(self, upload: KnowledgeUpload, created_at: datetime) -> KnowledgeDocument:
        """Save a new, pending Knowledge document with its file.

        Args:
            upload: The document and its file.
            created_at: When it was uploaded.

        Returns:
            The saved document.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                insert(knowledge_documents)
                .values(
                    id=uuid4(),
                    title=upload.title,
                    source=upload.source,
                    tradition=upload.tradition,
                    file_name=upload.file_name,
                    file_type=upload.file_type.value,
                    content=upload.content,
                    status=KnowledgeStatus.PENDING.value,
                    created_at=created_at,
                )
                .returning(*KNOWLEDGE_DOCUMENT_COLUMNS)
            ).one()
        return _to_knowledge_document(row)

    def set_status(
        self, document_id: UUID, status: KnowledgeStatus, failure_reason: str | None
    ) -> KnowledgeDocument | None:
        """Save where a Knowledge document is in being made ready.

        Args:
            document_id: The document's ID.
            status: Its new status.
            failure_reason: Why it failed; None unless it failed.

        Returns:
            The saved document, or None if it has been deleted.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(knowledge_documents)
                .where(knowledge_documents.c.id == document_id)
                .values(status=status.value, failure_reason=failure_reason)
                .returning(*KNOWLEDGE_DOCUMENT_COLUMNS)
            ).first()
        return _to_knowledge_document(row) if row else None

    def delete(self, document_id: UUID) -> None:
        """Remove a Knowledge document and its file.

        Args:
            document_id: The document's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(knowledge_documents).where(
                    knowledge_documents.c.id == document_id
                )
            )


class PostgresUsageRepository:
    """Stores what each User used on each day in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def claim_web_search(self, user_id: UUID, day: date, daily_limit: int) -> bool:
        """Count one web search for a User's day, in one step, if under the limit.

        Args:
            user_id: The User's ID.
            day: The User's day.
            daily_limit: The most web searches allowed in a day.

        Returns:
            True if the search was counted; False if the limit was reached,
            so two searches at once can never go over it. A refused search
            marks the web search limit reached for that day.
        """
        return self._claim(
            user_id, day, daily_limit, "web_search_count", "web_search_limit_reached"
        )

    def count_web_searches(self, user_id: UUID, day: date) -> int:
        """Count a User's web searches on a day.

        Args:
            user_id: The User's ID.
            day: The User's day.

        Returns:
            How many web searches they made.
        """
        return self._count(user_id, day, "web_search_count")

    def count_messages(self, user_id: UUID, day: date) -> int:
        """Count a User's messages on a day.

        Args:
            user_id: The User's ID.
            day: The User's day.

        Returns:
            How many of their messages counted toward the daily message limit.
        """
        return self._count(user_id, day, "message_count")

    def count_messages_on_days(self, days: Mapping[UUID, date]) -> dict[UUID, int]:
        """Count many Users' messages, each on their own day, in one query.

        Args:
            days: Each User's ID and their day.

        Returns:
            Each User's count; 0 if nothing was recorded that day.
        """
        if not days:
            return {}
        with self._database.connect() as connection:
            rows = connection.execute(
                select(daily_usage.c.user_id, daily_usage.c.message_count).where(
                    tuple_(daily_usage.c.user_id, daily_usage.c.day).in_(
                        list(days.items())
                    )
                )
            ).all()
        counts = dict.fromkeys(days, 0)
        counts |= {row.user_id: row.message_count or 0 for row in rows}
        return counts

    def _count(self, user_id: UUID, day: date, count_column: str) -> int:
        """Read one daily count for a User's day.

        Args:
            user_id: The User's ID.
            day: The User's day.
            count_column: The column holding the count.

        Returns:
            The count; 0 if nothing was recorded that day.
        """
        with self._database.connect() as connection:
            count = connection.execute(
                select(daily_usage.c[count_column]).where(
                    daily_usage.c.user_id == user_id, daily_usage.c.day == day
                )
            ).scalar()
        return count or 0

    def claim_message(self, user_id: UUID, day: date, daily_limit: int) -> bool:
        """Count one message for a User's day, in one step, if under the limit.

        Args:
            user_id: The User's ID.
            day: The User's day.
            daily_limit: The most messages allowed in a day.

        Returns:
            True if the message was counted; False if the limit was reached.
            A refused message marks the message limit reached for that day.
        """
        return self._claim(
            user_id, day, daily_limit, "message_count", "message_limit_reached"
        )

    def _claim(
        self,
        user_id: UUID,
        day: date,
        daily_limit: int,
        count_column: str,
        reached_column: str,
    ) -> bool:
        """Add one to a daily count in one step if under the limit, else mark it.

        Args:
            user_id: The User's ID.
            day: The User's day.
            daily_limit: The most allowed in a day.
            count_column: The count to add to.
            reached_column: The flag set when the limit turns one away.

        Returns:
            True if it was counted; False if the limit was reached.
        """
        count = daily_usage.c[count_column]
        key = {"user_id": user_id, "day": day}
        with self._database.begin() as connection:
            claimed = False
            if daily_limit >= 1:
                counted = connection.execute(
                    insert(daily_usage)
                    .values(**key, **{count_column: 1})
                    .on_conflict_do_update(
                        index_elements=[daily_usage.c.user_id, daily_usage.c.day],
                        set_={count_column: count + 1},
                        where=count < daily_limit,
                    )
                    .returning(count)
                ).first()
                claimed = counted is not None
            if not claimed:
                connection.execute(
                    insert(daily_usage)
                    .values(**key, **{reached_column: True})
                    .on_conflict_do_update(
                        index_elements=[daily_usage.c.user_id, daily_usage.c.day],
                        set_={reached_column: True},
                    )
                )
        return claimed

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
        statement = insert(daily_usage).values(
            user_id=user_id, day=day, tokens_in=tokens_in, tokens_out=tokens_out
        )
        with self._database.begin() as connection:
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[daily_usage.c.user_id, daily_usage.c.day],
                    set_={
                        "tokens_in": daily_usage.c.tokens_in + tokens_in,
                        "tokens_out": daily_usage.c.tokens_out + tokens_out,
                    },
                )
            )

    def list_since(self, first_day: date) -> list[DailyUsage]:
        """List every User's usage from a day on.

        Args:
            first_day: The earliest day to list.

        Returns:
            One entry per User per day, newest day first, then by User.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(
                    daily_usage,
                    users.c.name.label("user_name"),
                    users.c.email.label("user_email"),
                    users.c.time_zone.label("user_time_zone"),
                )
                .join(users, users.c.id == daily_usage.c.user_id)
                .where(daily_usage.c.day >= first_day)
                .order_by(
                    daily_usage.c.day.desc(),
                    func.lower(func.coalesce(users.c.name, users.c.email)),
                    users.c.id,
                )
            ).all()
        return [
            DailyUsage(
                day=row.day,
                user_id=row.user_id,
                user_name=row.user_name,
                user_email=row.user_email,
                user_time_zone=row.user_time_zone,
                message_count=row.message_count,
                tokens_in=row.tokens_in,
                tokens_out=row.tokens_out,
                web_search_count=row.web_search_count,
                message_limit_reached=row.message_limit_reached,
                web_search_limit_reached=row.web_search_limit_reached,
            )
            for row in rows
        ]

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Usage.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(daily_usage).where(daily_usage.c.user_id == user_id)
            )


class PostgresStickerRepository:
    """Stores the Sticker Library in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_all(self) -> list[LibrarySticker]:
        """List every sticker in the order they were added.

        Returns:
            The stickers.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(stickers).order_by(stickers.c.position)
            ).all()
        return [_to_library_sticker(row) for row in rows]

    def get(self, sticker_id: UUID) -> LibrarySticker | None:
        """Find a sticker.

        Args:
            sticker_id: The sticker's ID.

        Returns:
            The sticker, or None if there is none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(stickers).where(stickers.c.id == sticker_id)
            ).first()
        return _to_library_sticker(row) if row else None

    def add_new(self, new_stickers: list[ChannelSticker], added_at: datetime) -> int:
        """Add stickers without a note, skipping any already in the library.

        Args:
            new_stickers: The stickers, in order.
            added_at: When they are being added.

        Returns:
            How many were added.
        """
        if not new_stickers:
            return 0
        rows = [
            {
                "id": uuid4(),
                "file_id": sticker.file_id,
                "file_unique_id": sticker.file_unique_id,
                "emoji": sticker.emoji,
                "set_name": sticker.set_name,
                "preview_file_id": sticker.preview_file_id,
                "note": "",
                "added_at": added_at,
            }
            for sticker in new_stickers
        ]
        with self._database.begin() as connection:
            added = connection.execute(
                insert(stickers)
                .values(rows)
                .on_conflict_do_nothing(index_elements=[stickers.c.file_unique_id])
                .returning(stickers.c.id)
            ).all()
        return len(added)

    def save_note(self, sticker_id: UUID, note: str) -> LibrarySticker | None:
        """Save a sticker's "when to use" note.

        Args:
            sticker_id: The sticker's ID.
            note: The note.

        Returns:
            The saved sticker, or None if there is none.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(stickers)
                .where(stickers.c.id == sticker_id)
                .values(note=note)
                .returning(stickers)
            ).first()
        return _to_library_sticker(row) if row else None

    def delete(self, sticker_id: UUID) -> bool:
        """Remove a sticker.

        Args:
            sticker_id: The sticker's ID.

        Returns:
            True if it was removed; False if there was none.
        """
        with self._database.begin() as connection:
            removed = connection.execute(
                delete(stickers)
                .where(stickers.c.id == sticker_id)
                .returning(stickers.c.id)
            ).first()
        return removed is not None


class PostgresPersonalStickerRepository:
    """Stores the stickers kept from each User in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_for_user(self, user_id: UUID) -> list[PersonalSticker]:
        """List a User's Personal Stickers, most recently used first.

        Args:
            user_id: The User.

        Returns:
            The stickers.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(personal_stickers)
                .where(personal_stickers.c.user_id == user_id)
                .order_by(
                    personal_stickers.c.last_used_at.desc(), personal_stickers.c.id
                )
            ).all()
        return [_to_personal_sticker(row) for row in rows]

    def get(self, user_id: UUID, sticker_id: UUID) -> PersonalSticker | None:
        """Find one of a User's Personal Stickers.

        Args:
            user_id: The User it must belong to.
            sticker_id: The sticker's ID.

        Returns:
            The sticker, or None if the User has none with that ID.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(personal_stickers).where(
                    personal_stickers.c.user_id == user_id,
                    personal_stickers.c.id == sticker_id,
                )
            ).first()
        return _to_personal_sticker(row) if row else None

    def save_many(self, stickers: list[PersonalSticker]) -> None:
        """Keep stickers, replacing the User's own copy of the same sticker.

        A sticker the User already has, by its unchanging ID, keeps its ID,
        when it was first kept and its later last use; the rest is replaced.

        Args:
            stickers: The stickers to keep.
        """
        if not stickers:
            return
        statement = insert(personal_stickers).values(
            [asdict(sticker) for sticker in stickers]
        )
        with self._database.begin() as connection:
            connection.execute(
                statement.on_conflict_do_update(
                    index_elements=[
                        personal_stickers.c.user_id,
                        personal_stickers.c.file_unique_id,
                    ],
                    set_={
                        "file_id": statement.excluded.file_id,
                        "emoji": statement.excluded.emoji,
                        "set_name": statement.excluded.set_name,
                        "preview_file_id": statement.excluded.preview_file_id,
                        "note": statement.excluded.note,
                        "last_used_at": func.greatest(
                            personal_stickers.c.last_used_at,
                            statement.excluded.last_used_at,
                        ),
                    },
                )
            )

    def mark_used(self, user_id: UUID, sticker_id: UUID, used_at: datetime) -> None:
        """Note that one of a User's Personal Stickers was just sent.

        Args:
            user_id: The User it belongs to.
            sticker_id: The sticker's ID.
            used_at: When it was sent.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(personal_stickers)
                .where(
                    personal_stickers.c.user_id == user_id,
                    personal_stickers.c.id == sticker_id,
                )
                .values(last_used_at=used_at)
            )

    def keep_most_recently_used(self, user_id: UUID, limit: int) -> None:
        """Drop a User's Personal Stickers used longest ago, beyond a limit.

        Args:
            user_id: The User.
            limit: How many to keep.
        """
        kept_ids = (
            select(personal_stickers.c.id)
            .where(personal_stickers.c.user_id == user_id)
            .order_by(personal_stickers.c.last_used_at.desc(), personal_stickers.c.id)
            .limit(limit)
        )
        with self._database.begin() as connection:
            connection.execute(
                delete(personal_stickers).where(
                    personal_stickers.c.user_id == user_id,
                    personal_stickers.c.id.not_in(kept_ids),
                )
            )

    def delete(self, user_id: UUID, sticker_id: UUID) -> bool:
        """Remove one of a User's Personal Stickers.

        Args:
            user_id: The User it must belong to.
            sticker_id: The sticker's ID.

        Returns:
            True if it was removed; False if the User had none with that ID.
        """
        with self._database.begin() as connection:
            removed = connection.execute(
                delete(personal_stickers)
                .where(
                    personal_stickers.c.user_id == user_id,
                    personal_stickers.c.id == sticker_id,
                )
                .returning(personal_stickers.c.id)
            ).first()
        return removed is not None

    def count_for_user(self, user_id: UUID) -> int:
        """Count a User's Personal Stickers.

        Args:
            user_id: The User.

        Returns:
            How many they have.
        """
        with self._database.connect() as connection:
            count: int = connection.execute(
                select(func.count())
                .select_from(personal_stickers)
                .where(personal_stickers.c.user_id == user_id)
            ).scalar_one()
        return count

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Personal Stickers.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(personal_stickers).where(personal_stickers.c.user_id == user_id)
            )


def _clear_check_in_now_if_decided(
    check_in_now: CheckInNowRequest | None,
) -> dict[str, Any]:
    """Build the User changes that clear the Check in Now a decision was for.

    A Check in Now asked for since, or one waiting during a scheduled
    decision, is kept.

    Args:
        check_in_now: The Check in Now the decision was for; None for a
            scheduled one.

    Returns:
        The column values to set on the User's row.
    """
    requested_at = check_in_now.requested_at if check_in_now is not None else None
    is_decided = users.c.check_in_now_requested_at.is_not_distinct_from(
        bindparam(
            "decided_request_at",
            requested_at,
            type_=users.c.check_in_now_requested_at.type,
        )
    )
    return {
        "check_in_now_requested_by": case(
            (is_decided, None), else_=users.c.check_in_now_requested_by
        ),
        "check_in_now_requested_at": case(
            (is_decided, None), else_=users.c.check_in_now_requested_at
        ),
    }


class PostgresCheckInRepository:
    """Stores Check-in Kinds and Check-in decisions in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_kinds(self) -> list[CheckInKind]:
        """List every Check-in Kind in order.

        Returns:
            The Check-in Kinds.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(check_in_kinds).order_by(check_in_kinds.c.sort_order)
            ).all()
        return [_to_check_in_kind(row) for row in rows]

    def list_kind_overviews(self, sent_since: datetime) -> list[CheckInKindOverview]:
        """List every Check-in Kind in order with how often it was sent lately.

        Args:
            sent_since: Only Check-ins sent after this are counted.

        Returns:
            The Check-in Kinds with their send counts.
        """
        sent_count = func.count(check_ins.c.id).label("sent_count")
        with self._database.connect() as connection:
            rows = connection.execute(
                select(check_in_kinds, sent_count)
                .outerjoin(
                    check_ins,
                    (check_ins.c.kind_id == check_in_kinds.c.id)
                    & (check_ins.c.decided_at > sent_since),
                )
                .group_by(check_in_kinds.c.id)
                .order_by(check_in_kinds.c.sort_order)
            ).all()
        return [
            CheckInKindOverview(kind=_to_check_in_kind(row), sent_count=row.sent_count)
            for row in rows
        ]

    def get_kind(self, kind_id: UUID) -> CheckInKind | None:
        """Find one Check-in Kind.

        Args:
            kind_id: The Check-in Kind's ID.

        Returns:
            The Check-in Kind, or None if there is no such Kind.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                select(check_in_kinds).where(check_in_kinds.c.id == kind_id)
            ).first()
        return _to_check_in_kind(row) if row else None

    def add_kind(self, details: CheckInKindDetails) -> CheckInKind:
        """Add a Check-in Kind last in the list.

        Args:
            details: Its name and description.

        Returns:
            The saved Check-in Kind.
        """
        with self._database.begin() as connection:
            highest = connection.execute(
                select(func.max(check_in_kinds.c.sort_order))
            ).scalar()
            row = connection.execute(
                insert(check_in_kinds)
                .values(
                    id=uuid4(),
                    name=details.name,
                    description=details.description,
                    sort_order=0 if highest is None else int(highest) + 1,
                    sends_shared_photo=False,
                    raises_curiosity=False,
                    shares_pattern=False,
                )
                .returning(check_in_kinds)
            ).one()
        return _to_check_in_kind(row)

    def update_kind(self, kind: CheckInKind) -> CheckInKind:
        """Save a Check-in Kind's name and description.

        Args:
            kind: The Check-in Kind with its new values.

        Returns:
            The saved Check-in Kind.
        """
        with self._database.begin() as connection:
            row = connection.execute(
                update(check_in_kinds)
                .where(check_in_kinds.c.id == kind.id)
                .values(name=kind.name, description=kind.description)
                .returning(check_in_kinds)
            ).one()
        return _to_check_in_kind(row)

    def delete_kind(self, kind_id: UUID) -> bool:
        """Remove a Check-in Kind; past Check-ins of it keep no Kind.

        Args:
            kind_id: The Check-in Kind's ID.

        Returns:
            True if it was removed; False if there was no such Kind.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(check_in_kinds)
                .where(check_in_kinds.c.id == kind_id)
                .returning(check_in_kinds.c.id)
            ).first()
        return deleted is not None

    def list_due_users(self, now: datetime) -> list[User]:
        """List onboarded Users with Check-ins on whose next one is due.

        Users whose Check-ins are off on the Admin side, for everyone or for
        them, are left out but stay due, unless a Check in Now is waiting.

        Args:
            now: The time to check at.

        Returns:
            The Users whose next due time is at or before now; a User with no
            due time is never due.
        """
        check_ins_feature = Feature.CHECK_INS.value
        admin_side_on = func.coalesce(
            user_feature_switches.c.is_on,
            feature_switches.c.is_on,
            feature_details(Feature.CHECK_INS).on_by_default,
        )
        statement = (
            select(users)
            .select_from(
                users.outerjoin(
                    user_feature_switches,
                    and_(
                        user_feature_switches.c.user_id == users.c.id,
                        user_feature_switches.c.feature == check_ins_feature,
                    ),
                ).outerjoin(
                    feature_switches, feature_switches.c.feature == check_ins_feature
                )
            )
            .where(
                users.c.check_ins_enabled.is_(True),
                users.c.onboarding_completed_at.is_not(None),
                users.c.check_in_next_due_at <= now,
                or_(
                    admin_side_on.is_(True),
                    users.c.check_in_now_requested_at.is_not(None),
                ),
            )
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [_to_user(row) for row in rows]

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
        conditions: list[ColumnElement[bool]] = [users.c.check_ins_enabled.is_(True)]
        if search:
            pattern = f"%{search}%"
            conditions.append(
                or_(users.c.name.ilike(pattern), users.c.email.ilike(pattern))
            )
        with self._database.connect() as connection:
            total = connection.execute(
                select(func.count()).select_from(users).where(*conditions)
            ).scalar_one()
            rows = connection.execute(
                select(users)
                .where(*conditions)
                .order_by(
                    users.c.check_in_next_due_at.asc().nulls_last(),
                    users.c.name,
                    users.c.id,
                )
                .limit(limit)
                .offset(offset)
            ).all()
        return UserPage(users=[_to_user(row) for row in rows], total=total)

    def save_next_due_times(self, changes: Sequence[NextDueTimeChange]) -> None:
        """Save many Users' next due times, and why each is held back, in one statement.

        A User whose due time changed since it was read is left as it is, so
        a settings change made meanwhile is kept. The Due Time a User was
        first held back at is kept, so their rhythm counts from it.

        Args:
            changes: Each User's due time as read, the one to save, and why
                they are held back.
        """
        if not changes:
            return
        due_type = users.c.check_in_next_due_at.type
        statement = (
            update(users)
            .where(
                users.c.id == bindparam("changed_user_id"),
                users.c.check_in_next_due_at.is_not_distinct_from(
                    bindparam("read_as", type_=due_type)
                ),
            )
            .values(
                check_in_next_due_at=bindparam("becomes", type_=due_type),
                check_in_held_back_reason=bindparam("held_back_reason"),
                check_in_held_back_until=bindparam(
                    "held_back_until", type_=users.c.check_in_held_back_until.type
                ),
                check_in_held_back_due_at=func.coalesce(
                    users.c.check_in_held_back_due_at,
                    bindparam("read_as", type_=due_type),
                ),
            )
        )
        with self._database.begin() as connection:
            connection.execute(
                statement,
                [
                    {
                        "changed_user_id": change.user_id,
                        "read_as": change.read_as,
                        "becomes": change.becomes,
                        "held_back_reason": (
                            change.held_back.reason.value
                            if change.held_back is not None
                            else None
                        ),
                        "held_back_until": (
                            change.held_back.until
                            if change.held_back is not None
                            else None
                        ),
                    }
                    for change in changes
                ],
            )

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
        if not user_ids:
            return
        with self._database.begin() as connection:
            connection.execute(
                update(users)
                .where(users.c.id.in_(user_ids))
                .values(
                    check_in_now_requested_by=requested_by,
                    check_in_now_requested_at=now,
                    check_in_next_due_at=now,
                    check_in_held_back_reason=None,
                    check_in_held_back_until=None,
                )
            )

    def set_due_now_unless_due_later(self, user_id: UUID, now: datetime) -> None:
        """Make a User with Check-ins on due now, unless they are due later.

        A due time of now also wins over a tick that read the old one and is
        holding the User back meanwhile.

        Args:
            user_id: The User's ID.
            now: The current time.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(users)
                .where(
                    users.c.id == user_id,
                    users.c.check_ins_enabled.is_(True),
                    or_(
                        users.c.check_in_next_due_at.is_(None),
                        users.c.check_in_next_due_at <= now,
                    ),
                )
                .values(check_in_next_due_at=now)
            )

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
        return self._add_if_still_due(
            check_in, due_at_read, next_due_at, check_in_now, pause_until_resumed
        )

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
        return self._add_if_still_due(
            check_in, due_at_read, next_due_at, check_in_now, pause_until_resumed=False
        )

    def _add_if_still_due(
        self,
        check_in: CheckIn,
        due_at_read: datetime | None,
        next_due_at: datetime,
        check_in_now: CheckInNowRequest | None,
        pause_until_resumed: bool,
    ) -> bool:
        """Move the User's due time on and save the Check-in, if still due.

        The User's row is only changed if their due time is still the one
        read, and the Check-in is only saved if it was, in one transaction.

        Args:
            check_in: The Check-in decision.
            due_at_read: The User's due time as read for the decision.
            next_due_at: When the User's next Check-in may be sent.
            check_in_now: The Check in Now it was decided for; None for a
                scheduled one.
            pause_until_resumed: Whether to also pause the User's Check-ins
                until they resume.

        Returns:
            True if it was saved.
        """
        user_changes: dict[str, Any] = {
            "check_in_next_due_at": next_due_at,
            "check_in_held_back_reason": None,
            "check_in_held_back_until": None,
            "check_in_held_back_due_at": None,
            **_clear_check_in_now_if_decided(check_in_now),
        }
        if pause_until_resumed:
            user_changes |= {"check_ins_paused": True, "check_ins_paused_until": None}
        due_type = users.c.check_in_next_due_at.type
        with self._database.begin() as connection:
            claimed = connection.execute(
                update(users)
                .where(
                    users.c.id == check_in.user_id,
                    users.c.check_in_next_due_at.is_not_distinct_from(
                        bindparam("due_at_read", due_at_read, type_=due_type)
                    ),
                )
                .values(**user_changes)
                .returning(users.c.id)
            ).first()
            if claimed is None:
                return False
            self._insert(connection, check_in)
        return True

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

        Args:
            check_in: The saved Check-in to remove.
            next_due_at: When the User's next Check-in may be sent.
            end_pause: Whether to end the pause that saving it started.
            skipped: A Skipped Check-in to save in its place; None for none.
            held_back_due_at: The Due Time it was first due at; None for
                none.
            check_in_now: The Check in Now it was sent for, put back to wait
                again; None for none.
        """
        user_changes: dict[str, Any] = {
            "check_in_next_due_at": next_due_at,
            "check_in_held_back_due_at": held_back_due_at,
        }
        if check_in_now is not None:
            user_changes |= {
                "check_in_now_requested_by": check_in_now.requested_by,
                "check_in_now_requested_at": check_in_now.requested_at,
            }
        if end_pause:
            user_changes |= {"check_ins_paused": False, "check_ins_paused_until": None}
        with self._database.begin() as connection:
            connection.execute(delete(check_ins).where(check_ins.c.id == check_in.id))
            if skipped is not None:
                self._insert(connection, skipped)
            connection.execute(
                update(users)
                .where(users.c.id == check_in.user_id)
                .values(**user_changes)
            )

    def remove_shared_photo(self, check_in_id: UUID) -> None:
        """Mark a sent Check-in as having sent no Shared Photo.

        Args:
            check_in_id: The Check-in's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                update(check_ins)
                .where(check_ins.c.id == check_in_id)
                .values(shared_photo_id=None)
            )

    def list_recent(self, user_id: UUID, limit: int) -> list[CheckIn]:
        """List a User's newest Check-in decisions, newest first.

        Args:
            user_id: The User's ID.
            limit: The most to list.

        Returns:
            The Check-ins.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                self._select_check_ins()
                .where(check_ins.c.user_id == user_id)
                .order_by(check_ins.c.decided_at.desc())
                .limit(limit)
            ).all()
        return [self._to_check_in(row) for row in rows]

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
        newest_first = func.row_number().over(
            partition_by=check_ins.c.user_id, order_by=check_ins.c.decided_at.desc()
        )
        ranked = (
            self._select_check_ins()
            .add_columns(newest_first.label("place"))
            .where(check_ins.c.user_id.in_(user_ids))
        )
        if sent_only:
            ranked = ranked.where(check_ins.c.outcome != CheckInOutcome.SKIPPED.value)
        ranked_check_ins = ranked.subquery()
        with self._database.connect() as connection:
            rows = connection.execute(
                select(ranked_check_ins)
                .where(ranked_check_ins.c.place <= limit)
                .order_by(ranked_check_ins.c.user_id, ranked_check_ins.c.place)
            ).all()
        recent_by_user: dict[UUID, list[CheckIn]] = {}
        for row in rows:
            recent_by_user.setdefault(row.user_id, []).append(self._to_check_in(row))
        return recent_by_user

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
        with self._database.connect() as connection:
            rows = connection.execute(
                select(check_ins.c.user_id, func.count().label("sent_count"))
                .join(check_in_kinds, check_ins.c.kind_id == check_in_kinds.c.id)
                .where(
                    check_ins.c.user_id.in_(user_ids),
                    check_ins.c.outcome == CheckInOutcome.SENT.value,
                    check_ins.c.decided_at > since,
                    check_in_kinds.c.raises_curiosity,
                )
                .group_by(check_ins.c.user_id)
            ).all()
        return {row.user_id: row.sent_count for row in rows}

    def list_log(self, since: datetime) -> list[CheckInLogEntry]:
        """List every User's Check-in decisions since a time, newest first.

        Args:
            since: Only decisions after this are listed.

        Returns:
            The decisions with who each User is and, for a Check in Now,
            which Admin asked.
        """
        requesters = users.alias("requesters")
        with self._database.connect() as connection:
            rows = connection.execute(
                self._select_check_ins()
                .add_columns(
                    users.c.name.label("user_name"),
                    users.c.email.label("user_email"),
                    func.coalesce(requesters.c.name, requesters.c.email).label(
                        "requested_by_name"
                    ),
                )
                .join(users, users.c.id == check_ins.c.user_id)
                .outerjoin(requesters, requesters.c.id == check_ins.c.requested_by)
                .where(check_ins.c.decided_at > since)
                .order_by(check_ins.c.decided_at.desc())
            ).all()
        return [
            CheckInLogEntry(
                check_in=self._to_check_in(row),
                user_name=row.user_name,
                user_email=row.user_email,
                requested_by_name=row.requested_by_name,
            )
            for row in rows
        ]

    def claim_reply(
        self,
        user_id: UUID,
        conversation_id: UUID,
        replied_at: datetime,
        sent_since: datetime,
        woven_in_only: bool = False,
    ) -> CheckIn | None:
        """Mark the User's newest sent Check-in replied, if it can still be.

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
        newest_id = (
            select(check_ins.c.id)
            .where(
                check_ins.c.user_id == user_id,
                check_ins.c.outcome != CheckInOutcome.SKIPPED.value,
            )
            .order_by(check_ins.c.decided_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        conditions = [
            check_ins.c.id == newest_id,
            check_ins.c.replied_at.is_(None),
            check_ins.c.decided_at > sent_since,
        ]
        if woven_in_only:
            conditions.append(check_ins.c.woven_in.is_(True))
        with self._database.begin() as connection:
            claimed_id = connection.execute(
                update(check_ins)
                .where(*conditions)
                .values(
                    replied_at=replied_at, replied_in_conversation_id=conversation_id
                )
                .returning(check_ins.c.id)
            ).scalar()
            if claimed_id is None:
                return None
            row = connection.execute(
                self._select_check_ins().where(check_ins.c.id == claimed_id)
            ).one()
        return self._to_check_in(row)

    def find_replied_in(self, conversation_id: UUID) -> CheckIn | None:
        """Find the Check-in the User replied to in a Conversation.

        Args:
            conversation_id: The Conversation's ID.

        Returns:
            The newest Check-in replied to in it; None for none.
        """
        with self._database.connect() as connection:
            row = connection.execute(
                self._select_check_ins()
                .where(check_ins.c.replied_in_conversation_id == conversation_id)
                .order_by(check_ins.c.decided_at.desc())
                .limit(1)
            ).one_or_none()
        return self._to_check_in(row) if row is not None else None

    @staticmethod
    def _insert(connection: Connection, check_in: CheckIn) -> None:
        """Save one Check-in decision on an open connection.

        Args:
            connection: The connection, inside a transaction.
            check_in: The Check-in decision.
        """
        connection.execute(
            insert(check_ins).values(
                id=check_in.id,
                user_id=check_in.user_id,
                outcome=check_in.outcome.value,
                kind_id=check_in.kind_id,
                message=check_in.message,
                skip_reason=check_in.skip_reason,
                decided_at=check_in.decided_at,
                replied_at=check_in.replied_at,
                shared_photo_id=check_in.shared_photo_id,
                curiosity_id=check_in.curiosity_id,
                requested_by=check_in.requested_by,
                woven_in=check_in.woven_in,
                learning_aim_reply_plan_id=check_in.learning_aim_reply_plan_id,
            )
        )

    @staticmethod
    def _select_check_ins() -> Select[Any]:
        """Select Check-ins with their Check-in Kind's name.

        Returns:
            The select statement.
        """
        return select(check_ins, check_in_kinds.c.name.label("kind_name")).join(
            check_in_kinds, check_ins.c.kind_id == check_in_kinds.c.id, isouter=True
        )

    @staticmethod
    def _to_check_in(row: Row[Any]) -> CheckIn:
        """Turn a Check-in row with its Kind's name into a CheckIn.

        Args:
            row: The database row.

        Returns:
            The Check-in.
        """
        return CheckIn(
            id=row.id,
            user_id=row.user_id,
            outcome=CheckInOutcome(row.outcome),
            decided_at=row.decided_at,
            kind_id=row.kind_id,
            kind_name=row.kind_name,
            message=row.message,
            skip_reason=row.skip_reason,
            replied_at=row.replied_at,
            shared_photo_id=row.shared_photo_id,
            curiosity_id=row.curiosity_id,
            requested_by=row.requested_by,
            woven_in=row.woven_in,
            learning_aim_reply_plan_id=row.learning_aim_reply_plan_id,
        )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's Check-in history.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(delete(check_ins).where(check_ins.c.user_id == user_id))


class PostgresFeatureSwitchRepository:
    """Stores each Feature's switches, for everyone and per User, in Postgres."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def list_for_everyone(self) -> list[FeatureSwitch]:
        """List the stored switches for everyone.

        Returns:
            The switches that are stored, in no set order.
        """
        statement = select(
            feature_switches.c.feature,
            feature_switches.c.is_on,
            feature_switches.c.changed_at,
            users.c.email,
        ).select_from(feature_switches.outerjoin(users))
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [
            FeatureSwitch(
                feature=Feature(row.feature),
                on=row.is_on,
                changed_by_email=row.email,
                changed_at=row.changed_at,
            )
            for row in rows
            if row.feature in Feature
        ]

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
        values = {"is_on": on, "changed_at": changed_at, "changed_by": changed_by}
        with self._database.begin() as connection:
            connection.execute(
                insert(feature_switches)
                .values(feature=feature.value, **values)
                .on_conflict_do_update(index_elements=["feature"], set_=values)
            )

    def list_for_user(self, user_id: UUID) -> list[FeatureSwitch]:
        """List the switches stored for one User.

        Only switches set to "on" or "off" are stored.

        Args:
            user_id: The User.

        Returns:
            The User's switches, in no set order.
        """
        return self.list_for_users([user_id]).get(user_id, [])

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
        statement = (
            select(
                user_feature_switches.c.user_id,
                user_feature_switches.c.feature,
                user_feature_switches.c.is_on,
                user_feature_switches.c.changed_at,
                users.c.email,
            )
            .select_from(
                user_feature_switches.outerjoin(
                    users, users.c.id == user_feature_switches.c.changed_by
                )
            )
            .where(user_feature_switches.c.user_id.in_(user_ids))
        )
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        switches_by_user: dict[UUID, list[FeatureSwitch]] = {}
        for row in rows:
            if row.feature in Feature:
                switches_by_user.setdefault(row.user_id, []).append(
                    FeatureSwitch(
                        feature=Feature(row.feature),
                        on=row.is_on,
                        changed_by_email=row.email,
                        changed_at=row.changed_at,
                    )
                )
        return switches_by_user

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
        values = {"is_on": on, "changed_at": changed_at, "changed_by": changed_by}
        with self._database.begin() as connection:
            connection.execute(
                insert(user_feature_switches)
                .values(user_id=user_id, feature=feature.value, **values)
                .on_conflict_do_update(
                    index_elements=["user_id", "feature"], set_=values
                )
            )

    def remove_for_user(self, user_id: UUID, feature: Feature) -> None:
        """Remove a Feature's switch for one User, so it follows everyone's.

        Args:
            user_id: The User.
            feature: The Feature.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(user_feature_switches).where(
                    user_feature_switches.c.user_id == user_id,
                    user_feature_switches.c.feature == feature.value,
                )
            )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's own Feature Switches.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(user_feature_switches).where(
                    user_feature_switches.c.user_id == user_id
                )
            )


class _TransactionConnection:
    """Lends every repository the one connection of an open transaction."""

    def __init__(self, connection: Connection) -> None:
        """Set up the lender.

        Args:
            connection: The transaction's connection.
        """
        self._connection = connection

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        """Lend the transaction's connection, leaving it open.

        Yields:
            The connection.
        """
        yield self._connection

    def begin(self) -> AbstractContextManager[Connection]:
        """Lend the transaction's connection; its changes are saved with the rest.

        Returns:
            The connection, as a context manager.
        """
        return self.connect()


class PostgresTransaction:
    """One Postgres transaction across every repository."""

    def __init__(self, connection: Connection) -> None:
        """Set up the transaction.

        Args:
            connection: The connection the transaction runs on.
        """
        self._connection = connection
        self._repositories = _build_repositories(
            _TransactionConnection(connection), self._join
        )

    @property
    def repositories(self) -> Repositories:
        """The repositories, each working inside this transaction."""
        return self._repositories

    def lock_admins(self) -> list[UUID]:
        """Lock the Admin rows until the transaction ends, and list them.

        Rows are locked in ID order, so two transactions locking them never
        deadlock.

        Returns:
            The IDs of the Users who are Admins.
        """
        return list(
            self._connection.execute(
                select(users.c.id)
                .where(users.c.role == UserRole.ADMIN.value)
                .order_by(users.c.id)
                .with_for_update()
            ).scalars()
        )

    def lock_user(self, user_id: UUID) -> None:
        """Lock one User's row until the transaction ends.

        Args:
            user_id: The User's ID.
        """
        self._connection.execute(
            select(users.c.id).where(users.c.id == user_id).with_for_update()
        )

    @contextmanager
    def _join(self) -> Iterator["PostgresTransaction"]:
        """Join this transaction, for a transaction started inside it.

        Yields:
            This transaction.
        """
        yield self


@contextmanager
def _begin_transaction(engine: Engine) -> Iterator[Transaction]:
    """Start a transaction, saved when the block ends and undone if it fails.

    Args:
        engine: The database engine.

    Yields:
        The transaction.
    """
    with engine.begin() as connection:
        yield PostgresTransaction(connection)


def build_postgres_repositories(engine: Engine) -> Repositories:
    """Build every repository on one Postgres engine.

    Args:
        engine: The database engine.

    Returns:
        The repositories.
    """
    return _build_repositories(engine, partial(_begin_transaction, engine))


def _to_model_call_content(values: dict[str, Any]) -> ModelCallContent:
    """Read a model call's stored content.

    Args:
        values: The stored JSON.

    Returns:
        The content.
    """
    return ModelCallContent(
        instructions=values["instructions"],
        history=tuple(
            ChatLine(role=ChatRole(line["role"]), text=line["text"])
            for line in values["history"]
        ),
        tools_offered=tuple(OfferedTool(**tool) for tool in values["tools_offered"]),
        tool_calls=tuple(ToolCallRecord(**call) for call in values["tool_calls"]),
        response=values["response"],
        reasoning=values["reasoning"],
    )


def _to_understanding_shape(values: dict[str, Any]) -> UnderstandingShape:
    """Read an Understanding call's stored shape.

    Shapes stored before the Understanding only read (ADR-0021) also hold
    the Need, Moves and Thread counts, which are ignored, and read as not
    struggling.

    Args:
        values: The stored JSON.

    Returns:
        The shape.
    """
    return UnderstandingShape(
        intensity=MoodIntensity(values["intensity"]),
        cause_known=values["cause_known"],
        struggling=values.get("struggling", False),
        past_look_ups=values["past_look_ups"],
    )


def _to_reply_plan_shape(values: dict[str, Any]) -> ReplyPlanShape:
    """Read a Reply Plan call's stored shape.

    A shape saved before Reply Plans formed a Read, or weighed a Check-in,
    reads as forming none and being offered none; one saved before
    Curiosities, Agenda aims or Learning Aims were recorded has none
    recorded.

    Args:
        values: The stored JSON.

    Returns:
        The shape.
    """
    return ReplyPlanShape(
        need=values["need"],
        threads_reminded=values["threads_reminded"],
        threads_led_with=values["threads_led_with"],
        threads_woven_in=values["threads_woven_in"],
        threads_left_alone=values["threads_left_alone"],
        threads_held_back=values["threads_held_back"],
        lead_move=values["lead_move"],
        support_move=values["support_move"],
        next_move=values["next_move"],
        read_formed=values.get("read_formed", False),
        read_said=values.get("read_said", False),
        check_in_kinds_offered=values.get("check_in_kinds_offered", 0),
        pattern_used=values.get("pattern_used", False),
        pattern_offered=values.get("pattern_offered", False),
        check_in_kind=values.get("check_in_kind"),
        curiosities_offered=values.get("curiosities_offered"),
        curiosity_asked=values.get("curiosity_asked"),
        pattern_to_share_offered=values.get("pattern_to_share_offered"),
        pattern_share_planned=values.get("pattern_share_planned"),
        pattern_shared=values.get("pattern_shared"),
        agenda_aims=(
            tuple(AimKind(aim) for aim in values["agenda_aims"])
            if values.get("agenda_aims") is not None
            else None
        ),
        learning_aim=(
            _to_learning_aim_shape(values["learning_aim"])
            if values.get("learning_aim")
            else None
        ),
    )


def _to_learning_aim_shape(values: dict[str, Any]) -> LearningAimShape:
    """Read the stored shape of a Reply Plan's Learning Aim.

    Args:
        values: The stored JSON.

    Returns:
        The shape.
    """
    return LearningAimShape(
        source=LearningAimSource(values["source"]),
        status=LearningAimStatus(values["status"]),
        changed=values["changed"],
        brushed_off=values["brushed_off"],
        learned=values["learned"],
        missing=values["missing"],
    )


def _to_check_in_shape(values: dict[str, Any]) -> CheckInShape | None:
    """Read a brought-up check's stored shape.

    Args:
        values: The stored JSON.

    Returns:
        The shape; None for one saved by the old woven-in Check-in model,
        which decided rather than checked.
    """
    if "brought_up" not in values:
        return None
    return CheckInShape(kind=values["kind"], brought_up=values["brought_up"])


def to_model_call(row: Row[Any]) -> ModelCall:
    """Turn a `model_calls` row into a model call.

    Args:
        row: The row.

    Returns:
        The model call.
    """
    return ModelCall(
        id=row.id,
        trace=ModelCallTrace(id=row.trace_id, kind=TraceKind(row.trace_kind)),
        user_id=row.user_id,
        step=ModelStep(row.step),
        model=row.model,
        thinking=row.thinking,
        started_at=row.started_at,
        duration_ms=row.duration_ms,
        tokens_in=row.tokens_in,
        tokens_out=row.tokens_out,
        error=row.error,
        tools_called=tuple(row.tools_called),
        content=_to_model_call_content(row.content) if row.content else None,
        understanding_shape=(
            _to_understanding_shape(row.understanding_shape)
            if row.understanding_shape
            else None
        ),
        check_in_shape=(
            _to_check_in_shape(row.check_in_shape) if row.check_in_shape else None
        ),
        reply_plan_shape=(
            _to_reply_plan_shape(row.reply_plan_shape) if row.reply_plan_shape else None
        ),
        tagging_shape=TaggingShape(**row.tagging_shape) if row.tagging_shape else None,
        curiosity_keeping_shape=(
            CuriosityKeepingShape(**row.curiosity_keeping_shape)
            if row.curiosity_keeping_shape
            else None
        ),
    )


class PostgresModelCallRepository:
    """Stores the Model Call Log in Postgres, one row per model call."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add(self, call: ModelCall) -> None:
        """Save one model call.

        Args:
            call: The call to save.
        """
        with self._database.begin() as connection:
            connection.execute(
                insert(model_calls).values(
                    id=call.id,
                    trace_id=call.trace.id,
                    trace_kind=call.trace.kind.value,
                    user_id=call.user_id,
                    step=call.step.value,
                    model=call.model,
                    thinking=call.thinking,
                    started_at=call.started_at,
                    duration_ms=call.duration_ms,
                    tokens_in=call.tokens_in,
                    tokens_out=call.tokens_out,
                    error=call.error,
                    tools_called=list(call.tools_called),
                    content=asdict(call.content) if call.content else None,
                    understanding_shape=(
                        asdict(call.understanding_shape)
                        if call.understanding_shape
                        else None
                    ),
                    check_in_shape=(
                        asdict(call.check_in_shape) if call.check_in_shape else None
                    ),
                    reply_plan_shape=(
                        asdict(call.reply_plan_shape) if call.reply_plan_shape else None
                    ),
                    tagging_shape=(
                        asdict(call.tagging_shape) if call.tagging_shape else None
                    ),
                    curiosity_keeping_shape=(
                        asdict(call.curiosity_keeping_shape)
                        if call.curiosity_keeping_shape
                        else None
                    ),
                )
            )

    def set_understanding_shape(
        self, trace_id: UUID, shape: UnderstandingShape
    ) -> None:
        """Save the Understanding's shape on a trace's newest Understanding call.

        Args:
            trace_id: The trace's ID.
            shape: The Understanding's shape.
        """
        newest_understanding_call = (
            select(model_calls.c.id)
            .where(
                model_calls.c.trace_id == trace_id,
                model_calls.c.step == ModelStep.UNDERSTANDING.value,
            )
            .order_by(model_calls.c.position.desc())
            .limit(1)
            .scalar_subquery()
        )
        with self._database.begin() as connection:
            connection.execute(
                update(model_calls)
                .where(model_calls.c.id == newest_understanding_call)
                .values(understanding_shape=asdict(shape))
            )

    def set_reply_plan_shape(self, trace_id: UUID, shape: ReplyPlanShape) -> None:
        """Save the Reply Plan's shape on a trace's newest Reply Plan call.

        Args:
            trace_id: The trace's ID.
            shape: The Reply Plan's shape.
        """
        newest_reply_plan_call = (
            select(model_calls.c.id)
            .where(
                model_calls.c.trace_id == trace_id,
                model_calls.c.step == ModelStep.REPLY_PLAN.value,
            )
            .order_by(model_calls.c.position.desc())
            .limit(1)
            .scalar_subquery()
        )
        with self._database.begin() as connection:
            connection.execute(
                update(model_calls)
                .where(model_calls.c.id == newest_reply_plan_call)
                .values(reply_plan_shape=asdict(shape))
            )

    def set_check_in_shape(self, trace_id: UUID, shape: CheckInShape) -> None:
        """Save a woven-in Check-in decision's shape on a trace's newest Check-in call.

        Args:
            trace_id: The trace's ID.
            shape: The decision's shape.
        """
        newest_check_in_call = (
            select(model_calls.c.id)
            .where(
                model_calls.c.trace_id == trace_id,
                model_calls.c.step == ModelStep.CHECK_IN.value,
            )
            .order_by(model_calls.c.position.desc())
            .limit(1)
            .scalar_subquery()
        )
        with self._database.begin() as connection:
            connection.execute(
                update(model_calls)
                .where(model_calls.c.id == newest_check_in_call)
                .values(check_in_shape=asdict(shape))
            )

    def set_tagging_shape(self, trace_id: UUID, shape: TaggingShape) -> None:
        """Save a Pattern tagging call's shape on a trace's newest tagging call.

        Args:
            trace_id: The trace's ID.
            shape: How many Observations were tagged and dropped.
        """
        newest_tagging_call = (
            select(model_calls.c.id)
            .where(
                model_calls.c.trace_id == trace_id,
                model_calls.c.step == ModelStep.PATTERN_TAGGING.value,
            )
            .order_by(model_calls.c.position.desc())
            .limit(1)
            .scalar_subquery()
        )
        with self._database.begin() as connection:
            connection.execute(
                update(model_calls)
                .where(model_calls.c.id == newest_tagging_call)
                .values(tagging_shape=asdict(shape))
            )

    def set_curiosity_keeping_shape(
        self, trace_id: UUID, shape: CuriosityKeepingShape
    ) -> None:
        """Save a Curiosity keeping call's shape on a trace's newest such call.

        Args:
            trace_id: The trace's ID.
            shape: How many Curiosities were written from Learning Aims and
                how many aims were skipped as brushed off.
        """
        newest_keeping_call = (
            select(model_calls.c.id)
            .where(
                model_calls.c.trace_id == trace_id,
                model_calls.c.step == ModelStep.CURIOSITIES.value,
            )
            .order_by(model_calls.c.position.desc())
            .limit(1)
            .scalar_subquery()
        )
        with self._database.begin() as connection:
            connection.execute(
                update(model_calls)
                .where(model_calls.c.id == newest_keeping_call)
                .values(curiosity_keeping_shape=asdict(shape))
            )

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
        started_at = func.min(model_calls.c.started_at)
        error_count = func.count(model_calls.c.error)
        statement = (
            self._trace_overview_select().order_by(started_at.desc()).limit(limit)
        )
        if user_id is not None:
            statement = statement.where(model_calls.c.user_id == user_id)
        if since is not None:
            statement = statement.having(started_at >= since)
        if step is not None:
            statement = statement.having(func.bool_or(model_calls.c.step == step.value))
        if errors_only:
            statement = statement.having(error_count > 0)
        with self._database.connect() as connection:
            rows = connection.execute(statement).all()
        return [self._to_trace_overview(row) for row in rows]

    def get_trace(self, trace_id: UUID) -> ModelCallTraceDetails | None:
        """Read one trace with every call in it.

        Args:
            trace_id: The trace's ID.

        Returns:
            The trace, or None if there is no such trace.
        """
        with self._database.connect() as connection:
            overview_row = connection.execute(
                self._trace_overview_select().where(model_calls.c.trace_id == trace_id)
            ).one_or_none()
            if overview_row is None:
                return None
            call_rows = connection.execute(
                select(model_calls)
                .where(model_calls.c.trace_id == trace_id)
                .order_by(model_calls.c.position)
            ).all()
        return ModelCallTraceDetails(
            overview=self._to_trace_overview(overview_row),
            calls=tuple(to_model_call(row) for row in call_rows),
        )

    def delete_started_before(self, cutoff: datetime) -> None:
        """Delete every call that started before a time.

        Args:
            cutoff: Calls that started before this are deleted.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(model_calls).where(model_calls.c.started_at < cutoff)
            )

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete a User's calls.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(model_calls).where(model_calls.c.user_id == user_id)
            )

    @staticmethod
    def _trace_overview_select() -> Select[Any]:
        """Build the query that sums each trace's calls, with who it was for.

        Returns:
            The query, grouped by trace.
        """
        return (
            select(
                model_calls.c.trace_id,
                model_calls.c.trace_kind,
                model_calls.c.user_id,
                users.c.name.label("user_name"),
                users.c.email.label("user_email"),
                func.min(model_calls.c.started_at).label("started_at"),
                func.array_agg(
                    aggregate_order_by(model_calls.c.step, model_calls.c.position)
                ).label("steps"),
                func.sum(model_calls.c.tokens_in).label("tokens_in"),
                func.sum(model_calls.c.tokens_out).label("tokens_out"),
                func.sum(model_calls.c.duration_ms).label("duration_ms"),
                func.count(model_calls.c.error).label("error_count"),
                func.bool_or(model_calls.c.content.is_not(None)).label("has_content"),
            )
            .select_from(model_calls.join(users))
            .group_by(
                model_calls.c.trace_id,
                model_calls.c.trace_kind,
                model_calls.c.user_id,
                users.c.name,
                users.c.email,
            )
        )

    @staticmethod
    def _to_trace_overview(row: Row[Any]) -> ModelCallTraceOverview:
        """Turn a summed trace row into a trace overview.

        Args:
            row: The row from `_trace_overview_select`.

        Returns:
            The trace overview.
        """
        return ModelCallTraceOverview(
            trace=ModelCallTrace(id=row.trace_id, kind=TraceKind(row.trace_kind)),
            user_id=row.user_id,
            user_name=row.user_name,
            user_email=row.user_email,
            started_at=row.started_at,
            steps=tuple(ModelStep(step) for step in row.steps),
            tokens_in=row.tokens_in,
            tokens_out=row.tokens_out,
            duration_ms=row.duration_ms,
            error_count=row.error_count,
            has_content=row.has_content,
        )


MOVE_OUTCOME_COLUMNS = [
    column for column in move_outcomes.c if column.name not in {"embedding", "position"}
]


def _to_move_outcome(row: Row[Any]) -> MoveOutcome:
    """Turn a `move_outcomes` row into a MoveOutcome.

    Args:
        row: The row.

    Returns:
        The Move Outcome.
    """
    return MoveOutcome(
        id=row.id,
        user_id=row.user_id,
        move=row.move,
        role=MoveRole(row.role),
        situation=row.situation,
        feeling=row.feeling,
        result=MoveResult(row.result),
        why=row.why,
        made_at=row.made_at,
    )


class PostgresMoveOutcomeRepository:
    """Stores Move Outcomes in Postgres, each with its embedding."""

    def __init__(self, database: Database) -> None:
        """Set up the repository.

        Args:
            database: Where to run queries: the engine, or one transaction.
        """
        self._database = database

    def add_many(self, outcomes: Sequence[MoveOutcomeToSave]) -> None:
        """Save new Move Outcomes, in one step.

        Args:
            outcomes: The Move Outcomes, each with its embedding.
        """
        if not outcomes:
            return
        with self._database.begin() as connection:
            connection.execute(
                insert(move_outcomes).values(
                    [
                        {**asdict(to_save.outcome), "embedding": to_save.embedding}
                        for to_save in outcomes
                    ]
                )
            )

    def list_for_user(self, user_id: UUID) -> list[MoveOutcome]:
        """List a User's Move Outcomes, newest made first.

        Args:
            user_id: The User's ID.

        Returns:
            The Move Outcomes.
        """
        with self._database.connect() as connection:
            rows = connection.execute(
                select(*MOVE_OUTCOME_COLUMNS)
                .where(move_outcomes.c.user_id == user_id)
                .order_by(move_outcomes.c.made_at.desc(), move_outcomes.c.position)
            ).all()
        return [_to_move_outcome(row) for row in rows]

    def delete(self, user_id: UUID, outcome_id: UUID) -> bool:
        """Delete one of a User's Move Outcomes.

        Args:
            user_id: The User's ID.
            outcome_id: The Move Outcome's ID.

        Returns:
            True if it was deleted; False if the User has no such Move Outcome.
        """
        with self._database.begin() as connection:
            deleted = connection.execute(
                delete(move_outcomes)
                .where(
                    move_outcomes.c.user_id == user_id,
                    move_outcomes.c.id == outcome_id,
                )
                .returning(move_outcomes.c.id)
            ).first()
        return deleted is not None

    def delete_for_user(self, user_id: UUID) -> None:
        """Delete every one of a User's Move Outcomes.

        Args:
            user_id: The User's ID.
        """
        with self._database.begin() as connection:
            connection.execute(
                delete(move_outcomes).where(move_outcomes.c.user_id == user_id)
            )

    def find_by_meaning(
        self,
        user_id: UUID,
        embedding: list[float],
        min_closeness: float,
        limit: int,
    ) -> list[MoveOutcome]:
        """Find a User's Move Outcomes closest in meaning to a search.

        Closeness is cosine similarity. Move Outcomes with no embedding are
        never found. The search stays within the User's own rows, found by
        the user index.

        Args:
            user_id: The User's ID; only their Move Outcomes are searched.
            embedding: The search's embedding.
            min_closeness: How close a Move Outcome's situation and feeling
                must be, from 0 to 1.
            limit: The most to return.

        Returns:
            The closest Move Outcomes, closest first.
        """
        if limit < 1:
            return []
        distance = move_outcomes.c.embedding.cosine_distance(embedding)
        with self._database.connect() as connection:
            rows = connection.execute(
                select(*MOVE_OUTCOME_COLUMNS)
                .where(
                    move_outcomes.c.user_id == user_id,
                    move_outcomes.c.embedding.is_not(None),
                    distance <= 1 - min_closeness,
                )
                .order_by(distance, move_outcomes.c.position)
                .limit(limit)
            ).all()
        return [_to_move_outcome(row) for row in rows]


def _build_repositories(
    database: Database,
    transaction: Callable[[], AbstractContextManager[Transaction]],
) -> Repositories:
    """Build every repository on one database.

    Args:
        database: Where to run queries: the engine, or one transaction.
        transaction: Starts a transaction across the repositories.

    Returns:
        The repositories.
    """
    return Repositories(
        users=PostgresUserRepository(database),
        telegram_connections=PostgresTelegramConnectionRepository(database),
        connection_tokens=PostgresConnectionTokenRepository(database),
        conversations=PostgresConversationRepository(database),
        platform_settings=PostgresPlatformSettingsRepository(database),
        copy=PostgresCopyRepository(database),
        pattern_catalog=PostgresPatternCatalogRepository(database),
        helplines=PostgresHelplineRepository(database),
        safeguard_events=PostgresSafeguardEventRepository(database),
        memory_categories=PostgresMemoryCategoryRepository(database),
        needs=PostgresNeedRepository(database),
        moves=PostgresMoveRepository(database),
        understandings=PostgresUnderstandingRepository(database),
        reply_plans=PostgresReplyPlanRepository(database),
        user_memory=PostgresUserMemoryRepository(database),
        life_threads=PostgresLifeThreadRepository(database),
        patterns=PostgresPatternRepository(database),
        observations=PostgresObservationRepository(database),
        curiosities=PostgresCuriosityRepository(database),
        explorations=PostgresExplorationRepository(database),
        thought_experiments=PostgresThoughtExperimentRepository(database),
        unmatched_entries=PostgresUnmatchedEntryRepository(database),
        move_outcomes=PostgresMoveOutcomeRepository(database),
        user_portraits=PostgresUserPortraitRepository(database),
        knowledge_documents=PostgresKnowledgeDocumentRepository(database),
        usage=PostgresUsageRepository(database),
        stickers=PostgresStickerRepository(database),
        personal_stickers=PostgresPersonalStickerRepository(database),
        check_ins=PostgresCheckInRepository(database),
        feature_switches=PostgresFeatureSwitchRepository(database),
        pending_auth_account_deletions=PostgresPendingAuthAccountDeletionRepository(
            database
        ),
        model_calls=PostgresModelCallRepository(database),
        transaction=transaction,
    )
