from collections.abc import Callable
from datetime import date, datetime, time
from typing import Annotated, Any
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, ConfigDict, StrictBool

from companion.core.admin_users import AdminUserService
from companion.core.check_in_kinds import CheckInKindService
from companion.core.check_in_schedule import CheckInScheduleService
from companion.core.check_ins import CheckInService, LoggedCheckIn
from companion.core.features import FeatureService, feature_details
from companion.core.helplines import HelplineService
from companion.core.knowledge import (
    MAX_UPLOAD_BYTES,
    KnowledgeService,
    knowledge_file_type,
)
from companion.core.memory_categories import MemoryCategoryService
from companion.core.model_call_log import ModelCallLog
from companion.core.models import (
    AdminCheckInChanges,
    AimKind,
    ChatSetting,
    CheckInFrequency,
    CheckInKind,
    CheckInKindDetails,
    CheckInNowResult,
    CheckInOutcome,
    CheckInScheduleEntry,
    CheckInStatus,
    CuriosityTreatment,
    Familiarity,
    Feature,
    FeatureReason,
    FeatureStatus,
    FeatureSwitch,
    Helpline,
    HelplineDetails,
    HoldBackReason,
    KnowledgeDetailsChange,
    KnowledgeDocument,
    KnowledgeDocumentWithText,
    KnowledgeFile,
    KnowledgeFileType,
    KnowledgeStatus,
    KnowledgeUpload,
    LearningAimShape,
    LearningAimSource,
    LearningAimStatus,
    LibrarySticker,
    MemoryCategory,
    MemoryCategoryDetails,
    ModelCall,
    ModelCallContent,
    ModelCallTraceDetails,
    ModelCallTraceOverview,
    ModelStep,
    MoodIntensity,
    Move,
    MoveDetails,
    MoveDirection,
    Need,
    NeedDetails,
    PatternState,
    PauseLength,
    ReplyPlanShape,
    RiskType,
    SafeguardEventOverview,
    StoredSetting,
    TraceKind,
    UnderstandingShape,
    User,
    UserFeatureSwitch,
    UserOverview,
    UserRole,
)
from companion.core.moves import MoveService
from companion.core.needs import NeedService
from companion.core.personal_stickers import PersonalStickerService
from companion.core.platform_settings import (
    CORE_SERVICES,
    EDITABLE_SETTINGS_BY_KEY,
    PlatformSettingsService,
)
from companion.core.safeguard import Safeguard
from companion.core.stickers import StickerLibraryService
from companion.core.usage import UsageLimiter


class AdminUserResponse(BaseModel):
    """A User as Admins see them: activity counts, never message text."""

    id: str
    name: str | None
    email: str | None
    role: UserRole
    signed_up_at: datetime
    telegram_connected: bool
    conversation_count: int
    messages_sent: int
    life_thread_count: int
    move_outcome_count: int
    has_portrait: bool
    pattern_counts: dict[PatternState, int]
    kept_quote_count: int
    familiarity: Familiarity


class HeldBackResponse(BaseModel):
    """Why a User's due Check-in is held back right now, and until when if known."""

    reason: HoldBackReason
    until: datetime | None


class CheckInScheduleEntryResponse(BaseModel):
    """One opted-in User on the Check-in Schedule. Never message content."""

    user_id: str
    name: str | None
    email: str | None
    time_zone: str | None
    next_due_at: datetime | None
    frequency: CheckInFrequency
    quiet_hours_start: time
    quiet_hours_end: time
    paused: bool
    paused_until: datetime | None
    check_ins_work: bool
    held_back: HeldBackResponse | None
    changed_by_admin: list[ChatSetting]
    check_in_now_waiting: bool


class CheckInScheduleResponse(BaseModel):
    """One page of the Check-in Schedule, and when it was read."""

    entries: list[CheckInScheduleEntryResponse]
    total: int
    page: int
    page_size: int
    now: datetime


class AdminCheckInSettingsRequest(BaseModel):
    """Check-in settings an Admin changes for a User; a field left out stays.

    There is no on/off switch: Admins can't opt a User in or out, so any
    other field is refused.
    """

    model_config = ConfigDict(extra="forbid")

    frequency: CheckInFrequency | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None


class CheckInNowRequestBody(BaseModel):
    """The Users an Admin asks a Check in Now for."""

    user_ids: list[UUID]


class CheckInNowResultResponse(BaseModel):
    """What happened to a Check in Now asked for one User."""

    user_id: str
    result: CheckInNowResult


class CheckInNowResponse(BaseModel):
    """What happened to a Check in Now for each User, in the order asked."""

    results: list[CheckInNowResultResponse]


class AdminPauseRequest(BaseModel):
    """How long an Admin pauses a User's Check-ins for."""

    length: PauseLength


class RoleRequest(BaseModel):
    """The role to give a User."""

    role: UserRole


class RoleResponse(BaseModel):
    """A User's role after a change."""

    id: str
    role: UserRole


class AdminUserListResponse(BaseModel):
    """Every User, newest sign-up first."""

    users: list[AdminUserResponse]


class SettingResponse(BaseModel):
    """A platform setting's hint, value and when it was last saved."""

    hint: str
    value: Any
    updated_at: datetime
    updated_by: str | None


class SettingsResponse(BaseModel):
    """Every setting Admins may change, by key."""

    settings: dict[str, SettingResponse]


class SettingsUpdateRequest(BaseModel):
    """New values for some settings, by key; others stay as they are."""

    values: dict[str, Any]


class FeatureResponse(BaseModel):
    """A Feature's switch for everyone and its last change."""

    feature: Feature
    name: str
    description: str
    on: bool
    changed_by_email: str | None
    changed_at: datetime | None


class FeaturesResponse(BaseModel):
    """Every Feature's switch for everyone, in a set order."""

    features: list[FeatureResponse]


class FeatureSwitchRequest(BaseModel):
    """Whether a Feature should be on for everyone."""

    on: StrictBool


class UserFeatureResponse(BaseModel):
    """Whether a Feature works for one User, why, and the switch for them."""

    feature: Feature
    name: str
    works: bool
    reason: FeatureReason
    switch: UserFeatureSwitch
    changed_by_email: str | None
    changed_at: datetime | None


class UserFeaturesResponse(BaseModel):
    """Every Feature's status for one User, in a set order.

    Admins see only how many Personal Stickers the User has, never which.
    """

    features: list[UserFeatureResponse]
    personal_sticker_count: int


class UserFeatureSwitchRequest(BaseModel):
    """Whether a Feature should be default, on or off for one User."""

    switch: UserFeatureSwitch


class ExtraPromptResponse(BaseModel):
    """A text setting shown with a core service's prompt."""

    key: str
    label: str
    hint: str


class LimitResponse(BaseModel):
    """A whole-number setting limiting what a core service is given."""

    key: str
    label: str
    hint: str


class ExtraPromptGroupResponse(BaseModel):
    """A named group of text settings shown with a core service's prompt."""

    name: str
    prompts: list[ExtraPromptResponse]


class CoreServiceResponse(BaseModel):
    """A core service whose prompt and model Admins can change."""

    name: str
    runs_when: str
    description: str
    prompt_key: str
    model_key: str
    thinking_key: str
    extra_prompts: list[ExtraPromptResponse]
    extra_prompt_groups: list[ExtraPromptGroupResponse]
    limits: list[LimitResponse]


class CoreServicesResponse(BaseModel):
    """The core services, the models Admins can pick and how each can think."""

    services: list[CoreServiceResponse]
    model_choices: list[str]
    models_that_cannot_think: list[str]
    models_that_always_think: list[str]


class HelplineResponse(BaseModel):
    """A Helpline; the international fallback has no country."""

    id: str
    country: str | None
    name: str
    number: str
    hours: str | None
    sort_order: int


class HelplinesResponse(BaseModel):
    """Every country's Helplines, by country and order, and the fallback."""

    helplines: list[HelplineResponse]
    international_fallback: HelplineResponse


class CountryHelplinesResponse(BaseModel):
    """One country's Helplines in order."""

    helplines: list[HelplineResponse]


class HelplineDetailsRequest(BaseModel):
    """A Helpline's name, number and hours."""

    name: str
    number: str
    hours: str | None = None

    def to_details(self) -> HelplineDetails:
        """Turn the request into Helpline details.

        Returns:
            The details.
        """
        return HelplineDetails(name=self.name, number=self.number, hours=self.hours)


class HelplineRequest(HelplineDetailsRequest):
    """A country Helpline as an Admin enters it."""

    country: str


class MoveRequest(BaseModel):
    """Which way to move a Helpline, Need or Move in its list."""

    direction: MoveDirection


class SafeguardEventResponse(BaseModel):
    """A Safeguard Event: who, when and what kind of risk. Never message text."""

    id: str
    user_id: str
    user_name: str | None
    user_email: str | None
    risk_type: RiskType
    created_at: datetime
    helplines_country: str | None


class SafeguardEventsResponse(BaseModel):
    """Safeguard Events, newest first."""

    events: list[SafeguardEventResponse]


class CheckInKindResponse(BaseModel):
    """A Check-in Kind as Admins see it, with its fixed behaviour.

    `sends_shared_photo`, `raises_curiosity` and `shares_pattern` say
    whether it sends a Shared Photo, asks a Curiosity or shares a ready
    Pattern; Admins can't change them.
    """

    id: str
    name: str
    description: str
    sends_shared_photo: bool
    raises_curiosity: bool
    shares_pattern: bool


class CheckInKindOverviewResponse(CheckInKindResponse):
    """A Check-in Kind and how many Check-ins of it were sent in 30 days."""

    sent_last_30_days: int


class CheckInKindsResponse(BaseModel):
    """Every Check-in Kind in order."""

    kinds: list[CheckInKindOverviewResponse]


class CheckInKindRequest(BaseModel):
    """A Check-in Kind's name and description."""

    name: str
    description: str

    def to_details(self) -> CheckInKindDetails:
        """Turn the request into Check-in Kind details.

        Returns:
            The details.
        """
        return CheckInKindDetails(name=self.name, description=self.description)


class NeedResponse(BaseModel):
    """A Need as Admins see it."""

    id: str
    name: str
    when_it_fits: str
    how_to_reply: str
    is_fallback: bool
    ruled_out_move_ids: list[str]
    curiosities: CuriosityTreatment


class NeedsResponse(BaseModel):
    """Every Need in order."""

    needs: list[NeedResponse]


class NeedRequest(BaseModel):
    """A Need's texts, the Moves it rules out and how Curiosities are treated."""

    name: str
    when_it_fits: str
    how_to_reply: str
    ruled_out_move_ids: list[UUID]
    curiosities: CuriosityTreatment

    def to_details(self) -> NeedDetails:
        """Turn the request into Need details.

        Returns:
            The details.
        """
        return NeedDetails(
            name=self.name,
            when_it_fits=self.when_it_fits,
            how_to_reply=self.how_to_reply,
            ruled_out_move_ids=frozenset(self.ruled_out_move_ids),
            curiosities=self.curiosities,
        )


class MoveResponse(BaseModel):
    """A Move as Admins see it."""

    id: str
    name: str
    when_it_fits: str
    how_to_do_it: str
    needed_feature: Feature | None
    asks_a_question: bool


class MovesResponse(BaseModel):
    """Every Move in order."""

    moves: list[MoveResponse]


class MoveDetailsRequest(BaseModel):
    """A Move's text, the Feature it needs and whether it asks a question."""

    name: str
    when_it_fits: str
    how_to_do_it: str
    needed_feature: Feature | None
    asks_a_question: bool = False

    def to_details(self) -> MoveDetails:
        """Turn the request into Move details.

        Returns:
            The details.
        """
        return MoveDetails(
            name=self.name,
            when_it_fits=self.when_it_fits,
            how_to_do_it=self.how_to_do_it,
            needed_feature=self.needed_feature,
            asks_a_question=self.asks_a_question,
        )


class CheckInLogEntryResponse(BaseModel):
    """A Check-in decision: who, when, sent or skipped and why. Never the message."""

    id: str
    user_id: str
    user_name: str | None
    user_email: str | None
    decided_at: datetime
    outcome: CheckInOutcome
    kind: str | None
    skip_reason: str | None
    status: CheckInStatus
    requested_by: str | None
    woven_in: bool


class CheckInLogResponse(BaseModel):
    """Check-in decisions, newest first."""

    entries: list[CheckInLogEntryResponse]


class DailyUsageResponse(BaseModel):
    """What one User used on one of their days. Counts only."""

    day: date
    user_id: str
    user_name: str | None
    user_email: str | None
    message_count: int
    tokens_in: int
    tokens_out: int
    web_search_count: int
    message_limit_reached: bool
    web_search_limit_reached: bool


class UsageResponse(BaseModel):
    """Usage per User per day, newest day first, with the limits in force."""

    rows: list[DailyUsageResponse]
    daily_message_limit: int
    web_search_daily_limit: int


class ChatLineResponse(BaseModel):
    """One line a model call was given."""

    role: str
    text: str


class OfferedToolResponse(BaseModel):
    """A tool a model call was offered."""

    name: str
    description: str
    parameters: dict[str, Any]


class ToolCallResponse(BaseModel):
    """A tool call a model made, with what it was told back."""

    name: str
    arguments: dict[str, Any]
    result: str


class ModelCallContentResponse(BaseModel):
    """What a model call was given and answered. Only ever kept for Admins and Evals."""

    instructions: str
    history: list[ChatLineResponse]
    tools_offered: list[OfferedToolResponse]
    tool_calls: list[ToolCallResponse]
    response: str
    reasoning: str | None


class UnderstandingShapeResponse(BaseModel):
    """The shape of an Understanding: intensity, flags and counts, never words."""

    intensity: MoodIntensity
    cause_known: bool
    struggling: bool
    past_look_ups: int


class LearningAimShapeResponse(BaseModel):
    """The shape of a Reply Plan's Learning Aim: source, status, counts; never words."""

    source: LearningAimSource
    status: LearningAimStatus
    changed: bool
    brushed_off: bool
    learned: int
    missing: int


class ReplyPlanShapeResponse(BaseModel):
    """The shape of a Reply Plan: the Need, Move names, counts, Read and Pattern facts.

    Never any words.
    """

    need: str
    lead_move: str | None
    support_move: str | None
    next_move: str | None
    threads_reminded: int
    threads_led_with: int
    threads_woven_in: int
    threads_left_alone: int
    threads_held_back: int
    read_formed: bool
    read_said: bool
    check_in_kinds_offered: int
    check_in_kind: str | None
    pattern_used: bool
    pattern_offered: bool
    curiosities_offered: int | None
    curiosity_asked: bool | None
    pattern_to_share_offered: bool | None
    pattern_share_planned: bool | None
    pattern_shared: bool | None
    agenda_aims: list[AimKind] | None
    learning_aim: LearningAimShapeResponse | None


class CheckInShapeResponse(BaseModel):
    """The shape of a brought-up check on a Woven-in Check-in, never words."""

    kind: str
    brought_up: bool


class TaggingShapeResponse(BaseModel):
    """How many Observations a Pattern tagging call wrote and code dropped."""

    tagged: int
    dropped: int


class CuriosityKeepingShapeResponse(BaseModel):
    """How many Curiosities came from aims, and aims skipped as brushed off."""

    written_from_aims: int
    skipped_as_brushed_off: int


class ModelCallResponse(BaseModel):
    """One model call in a trace; `content` is null unless full content was kept."""

    id: str
    step: ModelStep
    model: str
    thinking: bool
    started_at: datetime
    duration_ms: int
    tokens_in: int
    tokens_out: int
    error: str | None
    tools_called: list[str]
    content: ModelCallContentResponse | None
    understanding_shape: UnderstandingShapeResponse | None
    check_in_shape: CheckInShapeResponse | None
    reply_plan_shape: ReplyPlanShapeResponse | None
    tagging_shape: TaggingShapeResponse | None
    curiosity_keeping_shape: CuriosityKeepingShapeResponse | None


class ModelCallTraceResponse(BaseModel):
    """A Model Call Log trace: who and when, with totals of its calls."""

    trace_id: str
    kind: TraceKind
    user_id: str
    user_name: str | None
    user_email: str | None
    started_at: datetime
    steps: list[ModelStep]
    tokens_in: int
    tokens_out: int
    duration_ms: int
    error_count: int
    has_content: bool


class ModelCallTracesResponse(BaseModel):
    """Model Call Log traces, newest first."""

    traces: list[ModelCallTraceResponse]


class ModelCallTraceDetailsResponse(ModelCallTraceResponse):
    """One Model Call Log trace with every call in it, in order."""

    calls: list[ModelCallResponse]


class MemoryCategoryResponse(BaseModel):
    """A Memory Category as Admins see it."""

    id: str
    name: str
    description: str
    always_include: bool
    archived: bool


class MemoryCategoryOverviewResponse(MemoryCategoryResponse):
    """A Memory Category and how many Memory Items, across all Users, are in it."""

    item_count: int


class MemoryCategoriesResponse(BaseModel):
    """Every Memory Category in order, archived ones included."""

    categories: list[MemoryCategoryOverviewResponse]


class MemoryCategoryRequest(BaseModel):
    """A Memory Category's name, description and "always include"."""

    name: str
    description: str
    always_include: bool = False

    def to_details(self) -> MemoryCategoryDetails:
        """Turn the request into Memory Category details.

        Returns:
            The details.
        """
        return MemoryCategoryDetails(
            name=self.name,
            description=self.description,
            always_include=self.always_include,
        )


class KnowledgeDocumentResponse(BaseModel):
    """A Knowledge document as Admins see it, without its file."""

    id: str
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


class KnowledgeDocumentWithTextResponse(KnowledgeDocumentResponse):
    """A Knowledge document with the text replies draw on; null until read."""

    text: str | None


class KnowledgeDetailsRequest(BaseModel):
    """Details to change on a Knowledge document; a field left out is kept."""

    title: str | None = None
    source: str | None = None
    tradition: str | None = None
    when_it_helps: str | None = None


class KnowledgeTextRequest(BaseModel):
    """The text an Admin wrote for a Knowledge document."""

    text: str


class KnowledgeDocumentsResponse(BaseModel):
    """Every Knowledge document, newest upload first."""

    documents: list[KnowledgeDocumentResponse]


class StickerResponse(BaseModel):
    """A sticker in the Sticker Library as Admins see it."""

    id: str
    emoji: str | None
    set_name: str | None
    note: str
    has_image: bool
    added_at: datetime


class StickersResponse(BaseModel):
    """Every sticker in the Sticker Library, in the order they were added."""

    stickers: list[StickerResponse]


class StickerImportRequest(BaseModel):
    """The name of a sticker set to add."""

    set_name: str


class StickerImportResponse(BaseModel):
    """How many stickers a sticker set added."""

    added_count: int


class StickerNoteRequest(BaseModel):
    """When a sticker should be used; "" means the Companion won't send it."""

    note: str


def to_sticker_response(sticker: LibrarySticker) -> StickerResponse:
    """Describe a sticker for the admin area.

    Args:
        sticker: The sticker.

    Returns:
        The response body.
    """
    return StickerResponse(
        id=str(sticker.id),
        emoji=sticker.emoji,
        set_name=sticker.set_name,
        note=sticker.note,
        has_image=sticker.preview_file_id is not None,
        added_at=sticker.added_at,
    )


def to_knowledge_document_response(
    document: KnowledgeDocument,
) -> KnowledgeDocumentResponse:
    """Describe a Knowledge document for the admin area.

    Args:
        document: The document.

    Returns:
        The response body.
    """
    return KnowledgeDocumentResponse(
        id=str(document.id),
        title=document.title,
        source=document.source,
        tradition=document.tradition,
        file_name=document.file_name,
        file_type=document.file_type,
        status=document.status,
        failure_reason=document.failure_reason,
        text_edited=document.text_edited,
        created_at=document.created_at,
        when_it_helps=document.when_it_helps,
    )


def to_knowledge_document_with_text_response(
    document_with_text: KnowledgeDocumentWithText,
) -> KnowledgeDocumentWithTextResponse:
    """Describe a Knowledge document and its text for the admin area.

    Args:
        document_with_text: The document and its text.

    Returns:
        The response body.
    """
    return KnowledgeDocumentWithTextResponse(
        **to_knowledge_document_response(document_with_text.document).model_dump(),
        text=document_with_text.text,
    )


def to_knowledge_file(file: UploadFile) -> KnowledgeFile:
    """Read an uploaded Knowledge file, up to one byte over the size limit.

    Args:
        file: The uploaded file.

    Returns:
        The file's name, kind and bytes.

    Raises:
        InvalidKnowledgeDocumentError: If it is not text, Markdown or PDF.
    """
    file_name = file.filename or ""
    return KnowledgeFile(
        file_name=file_name,
        file_type=knowledge_file_type(file_name),
        content=file.file.read(MAX_UPLOAD_BYTES + 1),
    )


def to_check_in_kind_response(kind: CheckInKind) -> CheckInKindResponse:
    """Describe a Check-in Kind for the admin area.

    Args:
        kind: The Check-in Kind.

    Returns:
        The response body.
    """
    return CheckInKindResponse(
        id=str(kind.id),
        name=kind.name,
        description=kind.description,
        sends_shared_photo=kind.sends_shared_photo,
        raises_curiosity=kind.raises_curiosity,
        shares_pattern=kind.shares_pattern,
    )


def to_need_response(need: Need) -> NeedResponse:
    """Describe a Need for the admin area.

    Args:
        need: The Need.

    Returns:
        The response body.
    """
    return NeedResponse(
        id=str(need.id),
        name=need.name,
        when_it_fits=need.when_it_fits,
        how_to_reply=need.how_to_reply,
        is_fallback=need.is_fallback,
        ruled_out_move_ids=sorted(str(move_id) for move_id in need.ruled_out_move_ids),
        curiosities=need.curiosities,
    )


def to_needs_response(needs: list[Need]) -> NeedsResponse:
    """Describe every Need for the admin area.

    Args:
        needs: The Needs, in order.

    Returns:
        The response body.
    """
    return NeedsResponse(needs=[to_need_response(need) for need in needs])


def to_move_response(move: Move) -> MoveResponse:
    """Describe a Move for the admin area.

    Args:
        move: The Move.

    Returns:
        The response.
    """
    return MoveResponse(
        id=str(move.id),
        name=move.name,
        when_it_fits=move.when_it_fits,
        how_to_do_it=move.how_to_do_it,
        needed_feature=move.needed_feature,
        asks_a_question=move.asks_a_question,
    )


def to_moves_response(moves: list[Move]) -> MovesResponse:
    """Describe every Move for the admin area.

    Args:
        moves: The Moves, in order.

    Returns:
        The response.
    """
    return MovesResponse(moves=[to_move_response(move) for move in moves])


def to_check_in_log_entry_response(logged: LoggedCheckIn) -> CheckInLogEntryResponse:
    """Describe a Check-in decision for the admin area; never its message.

    Args:
        logged: The decision, who it was for and what happened after.

    Returns:
        The response body.
    """
    check_in = logged.entry.check_in
    return CheckInLogEntryResponse(
        id=str(check_in.id),
        user_id=str(check_in.user_id),
        user_name=logged.entry.user_name,
        user_email=logged.entry.user_email,
        decided_at=check_in.decided_at,
        outcome=check_in.outcome,
        kind=check_in.kind_name,
        skip_reason=check_in.skip_reason,
        status=logged.status,
        requested_by=logged.entry.requested_by_name,
        woven_in=check_in.woven_in,
    )


def to_memory_category_response(category: MemoryCategory) -> MemoryCategoryResponse:
    """Describe a Memory Category for the admin area.

    Args:
        category: The category.

    Returns:
        The response body.
    """
    return MemoryCategoryResponse(
        id=str(category.id),
        name=category.name,
        description=category.description,
        always_include=category.always_include,
        archived=category.archived,
    )


def to_helpline_response(helpline: Helpline) -> HelplineResponse:
    """Describe a Helpline for the admin area.

    Args:
        helpline: The Helpline.

    Returns:
        The response body.
    """
    return HelplineResponse(
        id=str(helpline.id),
        country=helpline.country,
        name=helpline.details.name,
        number=helpline.details.number,
        hours=helpline.details.hours,
        sort_order=helpline.sort_order,
    )


def to_safeguard_event_response(
    overview: SafeguardEventOverview,
) -> SafeguardEventResponse:
    """Describe a Safeguard Event for the admin area.

    Args:
        overview: The event and who the User is.

    Returns:
        The response body.
    """
    return SafeguardEventResponse(
        id=str(overview.event.id),
        user_id=str(overview.event.user_id),
        user_name=overview.user_name,
        user_email=overview.user_email,
        risk_type=overview.event.risk_type,
        created_at=overview.event.created_at,
        helplines_country=overview.event.helplines_country,
    )


def to_model_call_trace_response(
    overview: ModelCallTraceOverview,
) -> ModelCallTraceResponse:
    """Describe a Model Call Log trace for the admin area.

    Args:
        overview: The trace and who it was for.

    Returns:
        The response body.
    """
    return ModelCallTraceResponse(
        trace_id=str(overview.trace.id),
        kind=overview.trace.kind,
        user_id=str(overview.user_id),
        user_name=overview.user_name,
        user_email=overview.user_email,
        started_at=overview.started_at,
        steps=list(overview.steps),
        tokens_in=overview.tokens_in,
        tokens_out=overview.tokens_out,
        duration_ms=overview.duration_ms,
        error_count=overview.error_count,
        has_content=overview.has_content,
    )


def to_model_call_content_response(
    content: ModelCallContent,
) -> ModelCallContentResponse:
    """Describe what a model call was given and answered.

    Args:
        content: The call's content.

    Returns:
        The response body.
    """
    return ModelCallContentResponse(
        instructions=content.instructions,
        history=[
            ChatLineResponse(role=line.role.value, text=line.text)
            for line in content.history
        ],
        tools_offered=[
            OfferedToolResponse(
                name=tool.name, description=tool.description, parameters=tool.parameters
            )
            for tool in content.tools_offered
        ],
        tool_calls=[
            ToolCallResponse(
                name=call.name, arguments=call.arguments, result=call.result
            )
            for call in content.tool_calls
        ],
        response=content.response,
        reasoning=content.reasoning,
    )


def to_understanding_shape_response(
    shape: UnderstandingShape,
) -> UnderstandingShapeResponse:
    """Describe an Understanding's shape for the admin area.

    Args:
        shape: The shape.

    Returns:
        The response body.
    """
    return UnderstandingShapeResponse(
        intensity=shape.intensity,
        cause_known=shape.cause_known,
        struggling=shape.struggling,
        past_look_ups=shape.past_look_ups,
    )


def to_reply_plan_shape_response(shape: ReplyPlanShape) -> ReplyPlanShapeResponse:
    """Describe a Reply Plan's shape for the admin area.

    Args:
        shape: The shape.

    Returns:
        The response body.
    """
    return ReplyPlanShapeResponse(
        need=shape.need,
        lead_move=shape.lead_move,
        support_move=shape.support_move,
        next_move=shape.next_move,
        threads_reminded=shape.threads_reminded,
        threads_led_with=shape.threads_led_with,
        threads_woven_in=shape.threads_woven_in,
        threads_left_alone=shape.threads_left_alone,
        threads_held_back=shape.threads_held_back,
        read_formed=shape.read_formed,
        read_said=shape.read_said,
        check_in_kinds_offered=shape.check_in_kinds_offered,
        check_in_kind=shape.check_in_kind,
        pattern_used=shape.pattern_used,
        pattern_offered=shape.pattern_offered,
        curiosities_offered=shape.curiosities_offered,
        curiosity_asked=shape.curiosity_asked,
        pattern_to_share_offered=shape.pattern_to_share_offered,
        pattern_share_planned=shape.pattern_share_planned,
        pattern_shared=shape.pattern_shared,
        agenda_aims=list(shape.agenda_aims) if shape.agenda_aims is not None else None,
        learning_aim=(
            to_learning_aim_shape_response(shape.learning_aim)
            if shape.learning_aim
            else None
        ),
    )


def to_learning_aim_shape_response(
    shape: LearningAimShape,
) -> LearningAimShapeResponse:
    """Describe a Reply Plan's Learning Aim shape for the admin area.

    Args:
        shape: The shape.

    Returns:
        The response body.
    """
    return LearningAimShapeResponse(
        source=shape.source,
        status=shape.status,
        changed=shape.changed,
        brushed_off=shape.brushed_off,
        learned=shape.learned,
        missing=shape.missing,
    )


def to_model_call_response(call: ModelCall) -> ModelCallResponse:
    """Describe one model call in a trace for the admin area.

    Args:
        call: The model call.

    Returns:
        The response body; `content` is null unless it was kept.
    """
    return ModelCallResponse(
        id=str(call.id),
        step=call.step,
        model=call.model,
        thinking=call.thinking,
        started_at=call.started_at,
        duration_ms=call.duration_ms,
        tokens_in=call.tokens_in,
        tokens_out=call.tokens_out,
        error=call.error,
        tools_called=list(call.tools_called),
        content=(
            to_model_call_content_response(call.content) if call.content else None
        ),
        understanding_shape=(
            to_understanding_shape_response(call.understanding_shape)
            if call.understanding_shape
            else None
        ),
        check_in_shape=(
            CheckInShapeResponse(
                kind=call.check_in_shape.kind,
                brought_up=call.check_in_shape.brought_up,
            )
            if call.check_in_shape
            else None
        ),
        reply_plan_shape=(
            to_reply_plan_shape_response(call.reply_plan_shape)
            if call.reply_plan_shape
            else None
        ),
        tagging_shape=(
            TaggingShapeResponse(
                tagged=call.tagging_shape.tagged, dropped=call.tagging_shape.dropped
            )
            if call.tagging_shape
            else None
        ),
        curiosity_keeping_shape=(
            CuriosityKeepingShapeResponse(
                written_from_aims=call.curiosity_keeping_shape.written_from_aims,
                skipped_as_brushed_off=call.curiosity_keeping_shape.skipped_as_brushed_off,
            )
            if call.curiosity_keeping_shape
            else None
        ),
    )


def to_model_call_trace_details_response(
    details: ModelCallTraceDetails,
) -> ModelCallTraceDetailsResponse:
    """Describe one Model Call Log trace with its calls for the admin area.

    Args:
        details: The trace and its calls.

    Returns:
        The response body.
    """
    return ModelCallTraceDetailsResponse(
        **to_model_call_trace_response(details.overview).model_dump(),
        calls=[to_model_call_response(call) for call in details.calls],
    )


def to_settings_response(settings: list[StoredSetting]) -> SettingsResponse:
    """Describe settings for the admin area, each with its hint.

    Args:
        settings: The editable settings.

    Returns:
        The response body.
    """
    return SettingsResponse(
        settings={
            setting.key: SettingResponse(
                hint=EDITABLE_SETTINGS_BY_KEY[setting.key].hint,
                value=setting.value,
                updated_at=setting.updated_at,
                updated_by=setting.updated_by_name,
            )
            for setting in settings
        }
    )


def to_extra_prompt_response(key: str) -> ExtraPromptResponse:
    """Describe a text setting shown with a core service's prompt.

    Args:
        key: The setting's key.

    Returns:
        The setting's key, label and hint.
    """
    setting = EDITABLE_SETTINGS_BY_KEY[key]
    return ExtraPromptResponse(key=key, label=setting.label, hint=setting.hint)


def to_limit_response(key: str) -> LimitResponse:
    """Describe a whole-number setting shown on a core service's card.

    Args:
        key: The setting's key.

    Returns:
        The setting's key, label and hint.
    """
    setting = EDITABLE_SETTINGS_BY_KEY[key]
    return LimitResponse(key=key, label=setting.label, hint=setting.hint)


def to_feature_response(switch: FeatureSwitch) -> FeatureResponse:
    """Describe a Feature's switch for everyone for the admin area.

    Args:
        switch: The switch.

    Returns:
        The response body.
    """
    details = feature_details(switch.feature)
    return FeatureResponse(
        feature=switch.feature,
        name=details.name,
        description=details.description,
        on=switch.on,
        changed_by_email=switch.changed_by_email,
        changed_at=switch.changed_at,
    )


def to_user_feature_response(status: FeatureStatus) -> UserFeatureResponse:
    """Describe a Feature's status for one User for the admin area.

    Args:
        status: The status.

    Returns:
        The response body.
    """
    return UserFeatureResponse(
        feature=status.feature,
        name=feature_details(status.feature).name,
        works=status.works,
        reason=status.reason,
        switch=status.switch,
        changed_by_email=status.changed_by_email,
        changed_at=status.changed_at,
    )


def to_admin_user_response(overview: UserOverview) -> AdminUserResponse:
    """Describe a User for the admin area.

    Args:
        overview: The User and their activity counts.

    Returns:
        The response body.
    """
    return AdminUserResponse(
        id=str(overview.user.id),
        name=overview.user.name,
        email=overview.user.email,
        role=overview.user.role,
        signed_up_at=overview.user.created_at,
        telegram_connected=overview.telegram_connected,
        conversation_count=overview.conversation_count,
        messages_sent=overview.messages_sent,
        life_thread_count=overview.life_thread_count,
        move_outcome_count=overview.move_outcome_count,
        pattern_counts=dict(overview.pattern_counts),
        kept_quote_count=overview.kept_quote_count,
        familiarity=overview.user.familiarity,
        has_portrait=overview.has_portrait,
    )


def to_check_in_schedule_entry_response(
    entry: CheckInScheduleEntry,
) -> CheckInScheduleEntryResponse:
    """Describe one User's row on the Check-in Schedule for the admin API.

    Args:
        entry: The User, whether paused now and whether Check-ins work.

    Returns:
        The response body; the pause only while it lasts.
    """
    user = entry.user
    settings = user.check_ins
    held_back = settings.held_back
    return CheckInScheduleEntryResponse(
        user_id=str(user.id),
        name=user.name,
        email=user.email,
        time_zone=user.time_zone,
        next_due_at=settings.next_due_at,
        frequency=settings.frequency,
        quiet_hours_start=settings.quiet_hours_start,
        quiet_hours_end=settings.quiet_hours_end,
        paused=entry.paused,
        paused_until=settings.paused_until if entry.paused else None,
        check_ins_work=entry.check_ins_work,
        held_back=(
            HeldBackResponse(reason=held_back.reason, until=held_back.until)
            if held_back is not None
            else None
        ),
        changed_by_admin=list(user.settings_changed_by_admin),
        check_in_now_waiting=settings.check_in_now is not None,
    )


def build_admin_api_router(
    current_admin: Callable[..., User],
    admin_user_service: AdminUserService,
    feature_service: FeatureService,
    platform_settings_service: PlatformSettingsService,
    helpline_service: HelplineService,
    safeguard: Safeguard,
    memory_category_service: MemoryCategoryService,
    knowledge_service: KnowledgeService,
    sticker_library: StickerLibraryService,
    personal_sticker_service: PersonalStickerService,
    check_in_kind_service: CheckInKindService,
    check_in_service: CheckInService,
    check_in_schedule_service: CheckInScheduleService,
    usage_limiter: UsageLimiter,
    model_call_log: ModelCallLog,
    need_service: NeedService,
    move_service: MoveService,
) -> APIRouter:
    """Build the admin API routes.

    The Admin check sits on the router itself, so every route added here
    refuses anyone who is not an Admin.

    Args:
        current_admin: The dependency that lets only Admins through.
        admin_user_service: Lists Users and changes roles.
        feature_service: Reads and changes each Feature's switch.
        platform_settings_service: Reads and changes platform settings.
        helpline_service: Manages Helplines and the international fallback.
        safeguard: Lists Safeguard Events.
        memory_category_service: Manages Memory Categories.
        knowledge_service: Manages the Knowledge library.
        sticker_library: Manages the Sticker Library.
        personal_sticker_service: Counts each User's Personal Stickers.
        check_in_kind_service: Manages Check-in Kinds.
        check_in_service: Lists Check-in decisions.
        check_in_schedule_service: Lists opted-in Users' Check-ins and makes
            Admin Setting Changes.
        usage_limiter: Reports usage per User per day.
        model_call_log: Lists and opens Model Call Log traces.
        need_service: Manages Needs.
        move_service: Manages Moves.

    Returns:
        The router.
    """
    router = APIRouter(prefix="/api/admin", dependencies=[Depends(current_admin)])

    @router.get("/users")
    def list_users() -> AdminUserListResponse:
        """List every User with activity counts.

        Returns:
            The Users, newest sign-up first.
        """
        return AdminUserListResponse(
            users=[
                to_admin_user_response(overview)
                for overview in admin_user_service.list_users()
            ]
        )

    @router.put("/users/{user_id}/role")
    def change_role(user_id: UUID, request: RoleRequest) -> RoleResponse:
        """Promote a User to Admin or demote an Admin.

        Args:
            user_id: The User to change.
            request: Their new role.

        Returns:
            The User's role after the change.

        Raises:
            CoreError: 404 if there is no such User; 409 if they are the
                last Admin and would be demoted.
        """
        user = admin_user_service.change_role(user_id, request.role)
        return RoleResponse(id=str(user.id), role=user.role)

    @router.get("/users/{user_id}/features")
    def list_user_features(user_id: UUID) -> UserFeaturesResponse:
        """Return whether each Feature works for one User, and why.

        Args:
            user_id: The User.

        Returns:
            Each Feature's status for the User, and how many Personal
            Stickers they have.

        Raises:
            CoreError: 404 if there is no such User.
        """
        statuses = feature_service.statuses_for(user_id)
        return UserFeaturesResponse(
            features=[
                to_user_feature_response(feature_status) for feature_status in statuses
            ],
            personal_sticker_count=personal_sticker_service.count_for(user_id),
        )

    @router.put("/users/{user_id}/features/{feature}")
    def set_feature_for_user(
        admin: Annotated[User, Depends(current_admin)],
        user_id: UUID,
        feature: Feature,
        request: UserFeatureSwitchRequest,
    ) -> UserFeatureResponse:
        """Set a Feature to default, on or off for one User.

        Args:
            admin: The Admin making the change.
            user_id: The User.
            feature: The Feature.
            request: The new switch for this User.

        Returns:
            The Feature's status for the User after the change.

        Raises:
            CoreError: 404 if there is no such User.
        """
        feature_status = feature_service.set_for_user(
            user_id, feature, request.switch, admin
        )
        return to_user_feature_response(feature_status)

    @router.get("/features")
    def list_features() -> FeaturesResponse:
        """Return every Feature's switch for everyone.

        Returns:
            The switches with their last change.
        """
        return FeaturesResponse(
            features=[
                to_feature_response(switch)
                for switch in feature_service.list_for_everyone()
            ]
        )

    @router.put("/features/{feature}")
    def set_feature_for_everyone(
        admin: Annotated[User, Depends(current_admin)],
        feature: Feature,
        request: FeatureSwitchRequest,
    ) -> FeatureResponse:
        """Turn a Feature on or off for everyone.

        Args:
            admin: The Admin making the change.
            feature: The Feature.
            request: Whether it should be on.

        Returns:
            The Feature's switch after the change.
        """
        return to_feature_response(
            feature_service.set_for_everyone(feature, request.on, admin)
        )

    @router.get("/settings")
    def get_settings() -> SettingsResponse:
        """Return every setting Admins may change.

        Returns:
            The settings, by key.
        """
        return to_settings_response(platform_settings_service.list_editable())

    @router.patch("/settings")
    def update_settings(
        admin: Annotated[User, Depends(current_admin)],
        request: SettingsUpdateRequest,
    ) -> SettingsResponse:
        """Save new values for some settings, all together or not at all.

        Args:
            admin: The Admin making the change.
            request: The new values.

        Returns:
            Every editable setting after the change.

        Raises:
            CoreError: 422 if a key may not be changed or a value is not
                valid.
        """
        saved = platform_settings_service.update(admin, request.values)
        return to_settings_response(saved)

    @router.get("/core-services")
    def list_core_services() -> CoreServicesResponse:
        """Return the core services and the models Admins can pick.

        Returns:
            The services, each naming its prompt, model and any extra
            prompt settings.
        """
        return CoreServicesResponse(
            services=[
                CoreServiceResponse(
                    name=service.name,
                    runs_when=service.runs_when,
                    description=service.description,
                    prompt_key=service.prompt_key,
                    model_key=service.model_key,
                    thinking_key=service.thinking_key,
                    extra_prompts=[
                        to_extra_prompt_response(key)
                        for key in service.extra_prompt_keys
                    ],
                    extra_prompt_groups=[
                        ExtraPromptGroupResponse(
                            name=group.name,
                            prompts=[
                                to_extra_prompt_response(key) for key in group.keys
                            ],
                        )
                        for group in service.extra_prompt_groups
                    ],
                    limits=[to_limit_response(key) for key in service.limit_keys],
                )
                for service in CORE_SERVICES
            ],
            model_choices=platform_settings_service.model_choices(),
            models_that_cannot_think=(
                platform_settings_service.models_that_cannot_think()
            ),
            models_that_always_think=(
                platform_settings_service.models_that_always_think()
            ),
        )

    @router.get("/helplines")
    def list_helplines() -> HelplinesResponse:
        """Return every country's Helplines and the international fallback.

        Returns:
            The Helplines, by country and order, and the fallback.
        """
        return HelplinesResponse(
            helplines=[
                to_helpline_response(helpline)
                for helpline in helpline_service.list_countries()
            ],
            international_fallback=to_helpline_response(
                helpline_service.international_fallback()
            ),
        )

    @router.post("/helplines", status_code=status.HTTP_201_CREATED)
    def add_helpline(request: HelplineRequest) -> HelplineResponse:
        """Add a Helpline last in its country's list.

        Args:
            request: The Helpline.

        Returns:
            The saved Helpline.

        Raises:
            CoreError: 422 if the country or details are not valid.
        """
        helpline = helpline_service.add(request.country, request.to_details())
        return to_helpline_response(helpline)

    @router.put("/helplines/international-fallback")
    def update_international_fallback(
        request: HelplineDetailsRequest,
    ) -> HelplineResponse:
        """Change the international fallback.

        Args:
            request: Its new name, number and hours.

        Returns:
            The saved fallback.

        Raises:
            CoreError: 422 if the details are not valid.
        """
        fallback = helpline_service.update_international_fallback(request.to_details())
        return to_helpline_response(fallback)

    @router.put("/helplines/{helpline_id}")
    def update_helpline(
        helpline_id: UUID, request: HelplineRequest
    ) -> HelplineResponse:
        """Change a country Helpline.

        Args:
            helpline_id: The Helpline to change.
            request: Its new country, name, number and hours.

        Returns:
            The saved Helpline.

        Raises:
            CoreError: 404 if there is no such Helpline; 422 if the country
                or details are not valid.
        """
        helpline = helpline_service.update(
            helpline_id, request.country, request.to_details()
        )
        return to_helpline_response(helpline)

    @router.delete("/helplines/{helpline_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_helpline(helpline_id: UUID) -> Response:
        """Remove a country Helpline.

        Args:
            helpline_id: The Helpline to remove.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if there is no such Helpline; 409 if it is the
                international fallback.
        """
        helpline_service.delete(helpline_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.post("/helplines/{helpline_id}/move")
    def move_helpline(
        helpline_id: UUID, request: MoveRequest
    ) -> CountryHelplinesResponse:
        """Move a Helpline up or down in its country's list.

        Args:
            helpline_id: The Helpline to move.
            request: Which way to move it.

        Returns:
            Its country's Helplines in their new order.

        Raises:
            CoreError: 404 if there is no such country Helpline.
        """
        helplines = helpline_service.move(helpline_id, request.direction)
        return CountryHelplinesResponse(
            helplines=[to_helpline_response(helpline) for helpline in helplines]
        )

    @router.get("/safeguard-events")
    def list_safeguard_events(
        risk_type: RiskType | None = None,
        days: Annotated[int | None, Query(ge=1)] = None,
    ) -> SafeguardEventsResponse:
        """List Safeguard Events, newest first. Never includes message text.

        Args:
            risk_type: Only events of this crisis type; every type if left out.
            days: Only events from the last this many days; all time if left
                out.

        Returns:
            The events with who each User is.

        Raises:
            CoreError: 422 if `risk_type` is "none".
        """
        overviews = safeguard.list_events(days, risk_type)
        return SafeguardEventsResponse(
            events=[to_safeguard_event_response(overview) for overview in overviews]
        )

    @router.get("/memory-categories")
    def list_memory_categories() -> MemoryCategoriesResponse:
        """List every Memory Category with its Memory Item count.

        Returns:
            The categories in order, archived ones included.
        """
        return MemoryCategoriesResponse(
            categories=[
                MemoryCategoryOverviewResponse(
                    **to_memory_category_response(overview.category).model_dump(),
                    item_count=overview.item_count,
                )
                for overview in memory_category_service.list_overviews()
            ]
        )

    @router.post("/memory-categories", status_code=status.HTTP_201_CREATED)
    def add_memory_category(request: MemoryCategoryRequest) -> MemoryCategoryResponse:
        """Add an active Memory Category last in the list.

        Args:
            request: The category.

        Returns:
            The saved category.

        Raises:
            CoreError: 422 if the name or description is blank or the
                name is taken.
        """
        category = memory_category_service.add(request.to_details())
        return to_memory_category_response(category)

    @router.put("/memory-categories/{category_id}")
    def update_memory_category(
        admin: Annotated[User, Depends(current_admin)],
        category_id: UUID,
        request: MemoryCategoryRequest,
    ) -> MemoryCategoryResponse:
        """Change a Memory Category's name, description and "always include".

        Args:
            admin: The Admin making the change.
            category_id: The category to change.
            request: Its new name, description and "always include".

        Returns:
            The saved category.

        Raises:
            CoreError: 404 if there is no such category; 422 if the name
                or description is blank or the name is taken.
        """
        category = memory_category_service.update(
            admin, category_id, request.to_details()
        )
        return to_memory_category_response(category)

    @router.post("/memory-categories/{category_id}/archive")
    def archive_memory_category(category_id: UUID) -> MemoryCategoryResponse:
        """Archive a Memory Category: it keeps its items but gets no new ones.

        Args:
            category_id: The category to archive.

        Returns:
            The saved category.

        Raises:
            CoreError: 404 if there is no such category; 409 if it is a
                Required Memory Category.
        """
        return set_archived(category_id, archived=True)

    @router.post("/memory-categories/{category_id}/restore")
    def restore_memory_category(category_id: UUID) -> MemoryCategoryResponse:
        """Restore an archived Memory Category so it gets new items again.

        Args:
            category_id: The category to restore.

        Returns:
            The saved category.

        Raises:
            CoreError: 404 if there is no such category.
        """
        return set_archived(category_id, archived=False)

    def set_archived(category_id: UUID, archived: bool) -> MemoryCategoryResponse:
        """Archive or restore a Memory Category.

        Args:
            category_id: The category.
            archived: True to archive it, False to restore it.

        Returns:
            The saved category.

        Raises:
            CoreError: 404 if there is no such category; 409 if archiving
                a Required Memory Category.
        """
        category = memory_category_service.set_archived(category_id, archived)
        return to_memory_category_response(category)

    @router.get("/check-in-kinds")
    def list_check_in_kinds() -> CheckInKindsResponse:
        """List every Check-in Kind with its sends in the last 30 days.

        Returns:
            The Check-in Kinds in order.
        """
        return CheckInKindsResponse(
            kinds=[
                CheckInKindOverviewResponse(
                    **to_check_in_kind_response(overview.kind).model_dump(),
                    sent_last_30_days=overview.sent_count,
                )
                for overview in check_in_kind_service.list_overviews()
            ]
        )

    @router.post("/check-in-kinds", status_code=status.HTTP_201_CREATED)
    def add_check_in_kind(request: CheckInKindRequest) -> CheckInKindResponse:
        """Add a Check-in Kind last in the list.

        Args:
            request: The Check-in Kind.

        Returns:
            The saved Check-in Kind.

        Raises:
            CoreError: 422 if the name or description is blank or too
                long, or the name is taken.
        """
        kind = check_in_kind_service.add(request.to_details())
        return to_check_in_kind_response(kind)

    @router.put("/check-in-kinds/{kind_id}")
    def update_check_in_kind(
        kind_id: UUID, request: CheckInKindRequest
    ) -> CheckInKindResponse:
        """Change a Check-in Kind's name and description.

        Args:
            kind_id: The Check-in Kind to change.
            request: Its new name and description.

        Returns:
            The saved Check-in Kind.

        Raises:
            CoreError: 404 if there is no such Kind; 422 if the name or
                description is blank or too long, or the name is taken.
        """
        kind = check_in_kind_service.update(kind_id, request.to_details())
        return to_check_in_kind_response(kind)

    @router.delete("/check-in-kinds/{kind_id}", status_code=status.HTTP_204_NO_CONTENT)
    def remove_check_in_kind(kind_id: UUID) -> Response:
        """Remove a Check-in Kind; past Check-ins of it keep no Kind.

        Args:
            kind_id: The Check-in Kind to remove.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if there is no such Kind.
        """
        check_in_kind_service.remove(kind_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/needs")
    def list_needs() -> NeedsResponse:
        """List every Need in order.

        Returns:
            The Needs.
        """
        return to_needs_response(need_service.list_all())

    @router.post("/needs", status_code=status.HTTP_201_CREATED)
    def add_need(request: NeedRequest) -> NeedResponse:
        """Add a Need last in the list.

        Args:
            request: The Need.

        Returns:
            The saved Need.

        Raises:
            CoreError: 422 if a field is blank or too long, or the name is
                taken; 404 if a ruled-out Move doesn't exist.
        """
        return to_need_response(need_service.add(request.to_details()))

    @router.put("/needs/{need_id}")
    def update_need(need_id: UUID, request: NeedRequest) -> NeedResponse:
        """Change a Need's name, when it fits, how to reply and ruled-out Moves.

        Args:
            need_id: The Need to change.
            request: Its new values.

        Returns:
            The saved Need.

        Raises:
            CoreError: 404 if there is no such Need or a ruled-out Move
                doesn't exist; 422 if a field is blank or too long, or the
                name is taken.
        """
        return to_need_response(need_service.update(need_id, request.to_details()))

    @router.delete("/needs/{need_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_need(need_id: UUID) -> Response:
        """Remove a Need; saved Understandings keep its name.

        Args:
            need_id: The Need to remove.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if there is no such Need; 409 if it is the
                fallback Need.
        """
        need_service.delete(need_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.post("/needs/{need_id}/move")
    def move_need(need_id: UUID, request: MoveRequest) -> NeedsResponse:
        """Move a Need up or down in the list.

        Args:
            need_id: The Need to move.
            request: Which way to move it.

        Returns:
            Every Need in the new order.

        Raises:
            CoreError: 404 if there is no such Need.
        """
        return to_needs_response(need_service.move(need_id, request.direction))

    @router.get("/moves")
    def list_moves() -> MovesResponse:
        """List every Move in order.

        Returns:
            The Moves.
        """
        return to_moves_response(move_service.list_all())

    @router.post("/moves", status_code=status.HTTP_201_CREATED)
    def add_move(request: MoveDetailsRequest) -> MoveResponse:
        """Add a Move last in the list.

        Args:
            request: The Move.

        Returns:
            The saved Move.

        Raises:
            CoreError: 422 if a field is blank or too long; 409 if another
                Move already has the name.
        """
        return to_move_response(move_service.add(request.to_details()))

    @router.put("/moves/{move_id}")
    def update_move(move_id: UUID, request: MoveDetailsRequest) -> MoveResponse:
        """Change a Move's name, when it fits, how to do it and needed Feature.

        Args:
            move_id: The Move to change.
            request: Its new values.

        Returns:
            The saved Move.

        Raises:
            CoreError: 404 if there is no such Move; 422 if a field is blank
                or too long; 409 if another Move already has the name.
        """
        return to_move_response(move_service.update(move_id, request.to_details()))

    @router.delete("/moves/{move_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_move(move_id: UUID) -> Response:
        """Remove a Move and every Need's rule-out of it.

        Saved Understandings keep its name.

        Args:
            move_id: The Move to remove.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if there is no such Move.
        """
        move_service.delete(move_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.post("/moves/{move_id}/move")
    def move_move(move_id: UUID, request: MoveRequest) -> MovesResponse:
        """Move a Move up or down in the list.

        Args:
            move_id: The Move to move.
            request: Which way to move it.

        Returns:
            Every Move in the new order.

        Raises:
            CoreError: 404 if there is no such Move.
        """
        return to_moves_response(move_service.move(move_id, request.direction))

    @router.get("/check-ins")
    def list_check_in_log(
        days: Annotated[int, Query(ge=1, le=365)] = 7,
    ) -> CheckInLogResponse:
        """List Check-in sends and skips with skip reasons. Never message text.

        Args:
            days: Only decisions from the last this many days.

        Returns:
            The decisions with who each User is, newest first.
        """
        return CheckInLogResponse(
            entries=[
                to_check_in_log_entry_response(logged)
                for logged in check_in_service.list_log(days)
            ]
        )

    @router.get("/check-in-schedule")
    def list_check_in_schedule(
        search: str = "",
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> CheckInScheduleResponse:
        """List one page of the Users who opted in to Check-ins. Never message text.

        Args:
            search: Only Users whose name or email holds this.
            page: Which page, from 1.
            page_size: The most Users on a page.

        Returns:
            The page, soonest Due Time first, with how many Users match and
            when it was read.
        """
        found = check_in_schedule_service.list_page(search, page, page_size)
        return CheckInScheduleResponse(
            entries=[
                to_check_in_schedule_entry_response(entry) for entry in found.entries
            ],
            total=found.total,
            page=page,
            page_size=page_size,
            now=found.now,
        )

    @router.post("/check-in-schedule/check-in-now")
    def check_in_now(
        request: CheckInNowRequestBody,
        admin: Annotated[User, Depends(current_admin)],
    ) -> CheckInNowResponse:
        """Ask for a Check-in on the next tick for each of the Users.

        Args:
            request: The Users.
            admin: The Admin asking.

        Returns:
            Each User's result: requested, or refused and why.

        Raises:
            CoreError: 404 if any of them doesn't exist; nothing is saved.
        """
        results = check_in_schedule_service.check_in_now(request.user_ids, admin)
        return CheckInNowResponse(
            results=[
                CheckInNowResultResponse(user_id=str(user_id), result=result)
                for user_id, result in results.items()
            ]
        )

    @router.patch("/check-in-schedule/{user_id}")
    def change_user_check_ins(
        user_id: UUID, request: AdminCheckInSettingsRequest
    ) -> CheckInScheduleEntryResponse:
        """Change a User's Check-in Frequency or Quiet Hours for them.

        Args:
            user_id: The User.
            request: The settings to change.

        Returns:
            The User's row on the Schedule after the change.

        Raises:
            CoreError: 404 if there is no such User; 409 if they haven't
                opted in to Check-ins.
        """
        entry = check_in_schedule_service.change_settings(
            user_id,
            AdminCheckInChanges(
                frequency=request.frequency,
                quiet_hours_start=request.quiet_hours_start,
                quiet_hours_end=request.quiet_hours_end,
            ),
        )
        return to_check_in_schedule_entry_response(entry)

    @router.put("/check-in-schedule/{user_id}/pause")
    def pause_user_check_ins(
        user_id: UUID, request: AdminPauseRequest
    ) -> CheckInScheduleEntryResponse:
        """Pause a User's Check-ins for a day, a week or until resumed.

        Args:
            user_id: The User.
            request: How long to pause for.

        Returns:
            The User's row on the Schedule after the change.

        Raises:
            CoreError: 404 if there is no such User; 409 if they haven't
                opted in to Check-ins.
        """
        entry = check_in_schedule_service.pause(user_id, request.length)
        return to_check_in_schedule_entry_response(entry)

    @router.delete("/check-in-schedule/{user_id}/pause")
    def resume_user_check_ins(user_id: UUID) -> CheckInScheduleEntryResponse:
        """End the pause on a User's Check-ins.

        Args:
            user_id: The User.

        Returns:
            The User's row on the Schedule after the change.

        Raises:
            CoreError: 404 if there is no such User; 409 if they haven't
                opted in to Check-ins.
        """
        entry = check_in_schedule_service.resume(user_id)
        return to_check_in_schedule_entry_response(entry)

    @router.get("/usage")
    def list_usage(days: Annotated[int, Query(ge=1, le=365)] = 7) -> UsageResponse:
        """List tokens, messages and web searches per User per day.

        Args:
            days: How many days to list, today included.

        Returns:
            The usage, newest day first, and the current limits.
        """
        report = usage_limiter.report(days)
        return UsageResponse(
            rows=[
                DailyUsageResponse(
                    day=row.day,
                    user_id=str(row.user_id),
                    user_name=row.user_name,
                    user_email=row.user_email,
                    message_count=row.message_count,
                    tokens_in=row.tokens_in,
                    tokens_out=row.tokens_out,
                    web_search_count=row.web_search_count,
                    message_limit_reached=row.message_limit_reached,
                    web_search_limit_reached=row.web_search_limit_reached,
                )
                for row in report.rows
            ],
            daily_message_limit=report.daily_message_limit,
            web_search_daily_limit=report.web_search_daily_limit,
        )

    @router.get("/model-calls")
    def list_model_call_traces(
        user_id: UUID | None = None,
        days: Annotated[int | None, Query(ge=1)] = None,
        step: ModelStep | None = None,
        errors_only: bool = False,
    ) -> ModelCallTracesResponse:
        """List the newest Model Call Log traces. Never includes content.

        Args:
            user_id: Only this User's traces; every User's if left out.
            days: Only traces from the last this many days; all time if left
                out.
            step: Only traces with a call for this step; every step if left
                out.
            errors_only: Only traces with a failed call.

        Returns:
            The traces with who each was for.
        """
        overviews = model_call_log.list_traces(user_id, days, step, errors_only)
        return ModelCallTracesResponse(
            traces=[to_model_call_trace_response(overview) for overview in overviews]
        )

    @router.get("/model-calls/{trace_id}")
    def open_model_call_trace(trace_id: UUID) -> ModelCallTraceDetailsResponse:
        """Open one Model Call Log trace with every call in it.

        Content is there only for calls that kept it: an Admin's own chats
        and Eval runs.

        Args:
            trace_id: The trace.

        Returns:
            The trace and its calls, in order.

        Raises:
            CoreError: 404 if there is no such trace.
        """
        return to_model_call_trace_details_response(model_call_log.open_trace(trace_id))

    @router.get("/stickers")
    def list_stickers() -> StickersResponse:
        """List the Sticker Library.

        Returns:
            Every sticker, in the order they were added.
        """
        return StickersResponse(
            stickers=[
                to_sticker_response(sticker) for sticker in sticker_library.list_all()
            ]
        )

    @router.post("/stickers/import", status_code=status.HTTP_201_CREATED)
    def import_sticker_set(request: StickerImportRequest) -> StickerImportResponse:
        """Add every sticker in a sticker set, without notes.

        Args:
            request: The set's name.

        Returns:
            How many stickers were added; ones already there are skipped.

        Raises:
            CoreError: 404 if there is no such set; 422 if the name is
                blank; 502 if Telegram didn't answer.
        """
        added_count = sticker_library.import_set(request.set_name)
        return StickerImportResponse(added_count=added_count)

    @router.put("/stickers/{sticker_id}")
    def save_sticker_note(
        sticker_id: UUID, request: StickerNoteRequest
    ) -> StickerResponse:
        """Save when a sticker should be used.

        Args:
            sticker_id: The sticker.
            request: Its "when to use" note.

        Returns:
            The saved sticker.

        Raises:
            CoreError: 404 if there is no such sticker; 422 if the note
                is too long.
        """
        sticker = sticker_library.save_note(sticker_id, request.note)
        return to_sticker_response(sticker)

    @router.delete("/stickers/{sticker_id}", status_code=status.HTTP_204_NO_CONTENT)
    def remove_sticker(sticker_id: UUID) -> Response:
        """Remove a sticker so the Companion no longer sends it.

        Args:
            sticker_id: The sticker.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if there is no such sticker.
        """
        sticker_library.remove(sticker_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/stickers/{sticker_id}/image")
    def get_sticker_image(sticker_id: UUID) -> Response:
        """Return an image of a sticker.

        Args:
            sticker_id: The sticker.

        Returns:
            The image.

        Raises:
            CoreError: 404 if there is no such sticker.
            HTTPException: 404 if it has no image a browser can show.
        """
        image = sticker_library.get_image(sticker_id)
        if image is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "This sticker has no image")
        return Response(
            content=image.content,
            media_type=image.media_type,
            headers={"Cache-Control": "private, max-age=86400"},
        )

    @router.get("/knowledge-documents")
    def list_knowledge_documents() -> KnowledgeDocumentsResponse:
        """List every Knowledge document with its status.

        Returns:
            The documents, newest upload first.
        """
        return KnowledgeDocumentsResponse(
            documents=[
                to_knowledge_document_response(document)
                for document in knowledge_service.list_documents()
            ]
        )

    @router.post("/knowledge-documents", status_code=status.HTTP_201_CREATED)
    def upload_knowledge_document(
        background_tasks: BackgroundTasks,
        file: UploadFile,
        title: Annotated[str, Form()],
        source: Annotated[str, Form()],
        tradition: Annotated[str, Form()],
    ) -> KnowledgeDocumentResponse:
        """Upload a text, Markdown or PDF Knowledge document.

        The document is saved as pending and ingested after the response is
        sent; listing documents shows when it is ready or has failed.

        Args:
            background_tasks: Runs the ingestion after the response.
            file: The uploaded file.
            title: The document's title.
            source: Who wrote or translated it.
            tradition: The tradition it belongs to.

        Returns:
            The pending document.

        Raises:
            CoreError: 422 if the file type, file or details are not
                valid.
        """
        uploaded_file = to_knowledge_file(file)
        document = knowledge_service.upload(
            KnowledgeUpload(
                title=title,
                source=source,
                tradition=tradition,
                file_name=uploaded_file.file_name,
                file_type=uploaded_file.file_type,
                content=uploaded_file.content,
            )
        )
        background_tasks.add_task(knowledge_service.ingest, document.id)
        return to_knowledge_document_response(document)

    @router.get("/knowledge-documents/{document_id}")
    def get_knowledge_document(document_id: UUID) -> KnowledgeDocumentWithTextResponse:
        """Show a Knowledge document with the text replies draw on.

        Args:
            document_id: The document to show.

        Returns:
            The document and its text.

        Raises:
            CoreError: 404 if there is no such document.
        """
        document_with_text = knowledge_service.get_document(document_id)
        return to_knowledge_document_with_text_response(document_with_text)

    @router.patch("/knowledge-documents/{document_id}")
    def update_knowledge_document_details(
        document_id: UUID, request: KnowledgeDetailsRequest
    ) -> KnowledgeDocumentWithTextResponse:
        """Change a Knowledge document's title, source, tradition or "when it helps".

        Takes effect straight away, with no re-indexing.

        Args:
            document_id: The document to change.
            request: The details to change.

        Returns:
            The saved document and its text.

        Raises:
            CoreError: 404 if there is no such document; 422 if a given
                detail is blank.
        """
        document_with_text = knowledge_service.update_details(
            document_id,
            KnowledgeDetailsChange(
                title=request.title,
                source=request.source,
                tradition=request.tradition,
                when_it_helps=request.when_it_helps,
            ),
        )
        return to_knowledge_document_with_text_response(document_with_text)

    @router.put("/knowledge-documents/{document_id}/text")
    def save_knowledge_document_text(
        background_tasks: BackgroundTasks,
        document_id: UUID,
        request: KnowledgeTextRequest,
    ) -> KnowledgeDocumentWithTextResponse:
        """Save a Knowledge document's edited text and index it again.

        The document is pending until it is indexed after the response.

        Args:
            background_tasks: Runs the indexing after the response.
            document_id: The document to change.
            request: Its new text.

        Returns:
            The pending document and its text.

        Raises:
            CoreError: 404 if there is no such document; 409 if its file
                is still being read; 422 if the text is blank.
        """
        document_with_text = knowledge_service.save_text(document_id, request.text)
        background_tasks.add_task(knowledge_service.ingest, document_id)
        return to_knowledge_document_with_text_response(document_with_text)

    @router.put("/knowledge-documents/{document_id}/file")
    def replace_knowledge_document_file(
        background_tasks: BackgroundTasks, document_id: UUID, file: UploadFile
    ) -> KnowledgeDocumentWithTextResponse:
        """Replace a Knowledge document's file with a text, Markdown or PDF file.

        The document keeps its ID, details and added date, and is pending
        until the new file is read and indexed after the response.

        Args:
            background_tasks: Runs the reading and indexing after the response.
            document_id: The document to change.
            file: The new file.

        Returns:
            The pending document, with no text yet.

        Raises:
            CoreError: 404 if there is no such document; 409 if its last
                file is still being read; 422 if the file type or file is not
                valid.
        """
        document_with_text = knowledge_service.replace_file(
            document_id, to_knowledge_file(file)
        )
        background_tasks.add_task(knowledge_service.ingest, document_id)
        return to_knowledge_document_with_text_response(document_with_text)

    @router.post("/knowledge-documents/{document_id}/retry")
    def retry_knowledge_document(
        background_tasks: BackgroundTasks, document_id: UUID
    ) -> KnowledgeDocumentResponse:
        """Ingest a failed Knowledge document again.

        Args:
            background_tasks: Runs the ingestion after the response.
            document_id: The document to retry.

        Returns:
            The pending document.

        Raises:
            CoreError: 404 if there is no such document; 409 if it has
                not failed.
        """
        document = knowledge_service.retry(document_id)
        background_tasks.add_task(knowledge_service.ingest, document.id)
        return to_knowledge_document_response(document)

    @router.delete(
        "/knowledge-documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT
    )
    def delete_knowledge_document(document_id: UUID) -> Response:
        """Remove a Knowledge document and its chunks.

        Args:
            document_id: The document to remove.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if there is no such document.
        """
        knowledge_service.delete(document_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
