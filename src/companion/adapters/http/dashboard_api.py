from collections.abc import Callable
from datetime import date, datetime, time
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from companion.core.check_ins import CheckInService, CheckInsPage, RecentCheckIn
from companion.core.home import Home, HomeService
from companion.core.life_map import LifeMapService, ShownLifeMapArea
from companion.core.me import Me, MeService
from companion.core.models import (
    ChangePlanStatus,
    ChatSetting,
    CheckInChanges,
    CheckInFrequency,
    CheckInOutcome,
    CheckInSettings,
    CheckInStatus,
    ConnectionToken,
    ConnectionTokenStatus,
    DaySummary,
    Directness,
    JourneyStage,
    JourneyStepName,
    LifeArea,
    LifeThread,
    MemoryGroup,
    MemoryItem,
    MemorySource,
    MoveOutcome,
    MoveResult,
    MoveRole,
    OnboardingAnswers,
    Pattern,
    PatternStatus,
    PauseLength,
    PersonalSticker,
    PreferenceChanges,
    ReviewResult,
    SharedPhoto,
    Tier,
    User,
    UserRole,
)
from companion.core.personal_stickers import PersonalStickerService
from companion.core.photos import PhotoService
from companion.core.platform_settings import PlatformSettingsService
from companion.core.telegram_connection import TelegramConnectionService
from companion.core.user_data import UserDataService
from companion.core.user_memory import UserMemoryService
from companion.core.users import UserService


class MeResponse(BaseModel):
    """The signed-in User, with their profile and preferences."""

    id: str
    email: str | None
    name: str | None
    onboarding_reasons: list[str]
    onboarding_note: str | None
    country: str | None
    time_zone: str | None
    ai_notice_acknowledged_at: datetime | None
    photo_viewing_enabled: bool
    photo_viewing_available: bool
    directness: Directness
    personal_stickers_available: bool
    onboarding_completed_at: datetime | None
    role: UserRole
    changed_in_chat: dict[ChatSetting, datetime]
    tier: Tier


DEFAULT_CHECK_INS = CheckInSettings()


class OnboardingRequest(BaseModel):
    """Everything a new User answers during onboarding."""

    name: str
    ai_notice_acknowledged: bool
    onboarding_reasons: list[Annotated[str, Field(max_length=200)]] = Field(
        default_factory=list, max_length=20
    )
    onboarding_note: str | None = Field(default=None, max_length=2000)
    country: str
    time_zone: str
    check_ins_enabled: bool = DEFAULT_CHECK_INS.enabled
    check_in_frequency: CheckInFrequency = DEFAULT_CHECK_INS.frequency
    quiet_hours_start: time = DEFAULT_CHECK_INS.quiet_hours_start
    quiet_hours_end: time = DEFAULT_CHECK_INS.quiet_hours_end


class PreferencesRequest(BaseModel):
    """Preferences to change; a field left out stays as it is."""

    name: str | None = None
    photo_viewing_enabled: bool | None = None
    directness: Directness | None = None
    country: str | None = None
    time_zone: str | None = None


class CheckInSettingsRequest(BaseModel):
    """Check-in settings to change; a field left out stays as it is."""

    enabled: bool | None = None
    frequency: CheckInFrequency | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None


class PauseRequest(BaseModel):
    """How long to pause Check-ins for."""

    length: PauseLength


class RecentCheckInResponse(BaseModel):
    """A Check-in sent or skipped and whether the User replied; never a reason.

    `skipped_for_daily_limit` says whether it was skipped because the User had
    used up the day's daily message limit.
    """

    id: str
    outcome: CheckInOutcome
    kind: str | None
    decided_at: datetime
    status: CheckInStatus
    skipped_for_daily_limit: bool


class CheckInKindSummaryResponse(BaseModel):
    """A Check-in Kind as Users see it, read-only."""

    name: str
    description: str


class CheckInsResponse(BaseModel):
    """A User's Check-in settings and recent Check-ins; never a next time.

    `changed_by_admin` says when an Admin last changed each setting, until
    the User changes it themselves.
    """

    enabled: bool
    available: bool
    frequency: CheckInFrequency
    quiet_hours_start: time
    quiet_hours_end: time
    paused: bool
    paused_until: datetime | None
    recent: list[RecentCheckInResponse]
    kinds: list[CheckInKindSummaryResponse]
    changed_by_admin: dict[ChatSetting, datetime]


class PlatformContentResponse(BaseModel):
    """Admin-managed settings the Dashboard shows to Users."""

    onboarding_reason_choices: list[str]
    message_retention_days: int


class ConnectionTokenResponse(BaseModel):
    """A connection token and how to use it."""

    token: str
    deep_link_url: str
    bot_username: str
    expires_at: datetime
    status: ConnectionTokenStatus


class TelegramConnectionResponse(BaseModel):
    """A made Telegram Connection."""

    telegram_username: str | None
    connected_at: datetime


class TelegramConnectionStatusResponse(BaseModel):
    """A User's Telegram Connection and their newest connection token."""

    connection: TelegramConnectionResponse | None
    latest_token: ConnectionTokenResponse | None


class MemoryItemResponse(BaseModel):
    """A Memory Item and where it came from."""

    id: str
    content: str
    source: MemorySource
    created_at: datetime
    updated_at: datetime


class MemoryGroupResponse(BaseModel):
    """A User's Memory Items in one Memory Category."""

    category: str
    items: list[MemoryItemResponse]


class RememberedItemResponse(MemoryItemResponse):
    """A Memory Item with the name of its Memory Category."""

    category: str


class HomeCheckInsResponse(BaseModel):
    """A User's Check-in status and the last Check-in sent; never a next time."""

    enabled: bool
    available: bool
    frequency: CheckInFrequency
    quiet_hours_start: time
    quiet_hours_end: time
    paused: bool
    paused_until: datetime | None
    pause_changed_in_chat_at: datetime | None
    last_sent: RecentCheckInResponse | None


class HomeJourneyResponse(BaseModel):
    """An active Journey on Home: its stage, next step and possible reason."""

    id: str
    stage: JourneyStage
    next_step: JourneyStepName
    hypothesis: str


class RecognisedFormulationResponse(BaseModel):
    """A possible reason the User recognised about themselves."""

    id: str
    hypothesis: str
    recognised_at: datetime


class ChangePlanResponse(BaseModel):
    """A Change Plan: the change a User wants and how it is going."""

    id: str
    goal: str
    practice_name: str
    plan_when: str
    plan_where: str
    plan_how_often: str
    tries: int
    review_result: ReviewResult | None
    status: ChangePlanStatus
    created_at: datetime


class ReflectionResponse(BaseModel):
    """What the User said they now see, in their own words."""

    id: str
    text: str
    created_at: datetime


class HomeResponse(BaseModel):
    """What the Dashboard home shows a User."""

    name: str | None
    time_zone: str | None
    telegram_connection: TelegramConnectionResponse | None
    telegram_chat_url: str
    last_conversation_at: datetime | None
    check_ins: HomeCheckInsResponse
    goals: list[MemoryItemResponse]
    recently_remembered: list[RememberedItemResponse]
    tier: Tier
    journeys: list[HomeJourneyResponse]
    recognised: list[RecognisedFormulationResponse]
    reflections: list[ReflectionResponse]
    change_plans: list[ChangePlanResponse]


class MemoryItemsResponse(BaseModel):
    """A User's Memory Items by Memory Category, in category order."""

    groups: list[MemoryGroupResponse]


class DaySummaryResponse(BaseModel):
    """A Day Summary: its day, how the User seemed and what Zeph offered."""

    id: str
    day: date
    summary: str
    mood: str
    offered: str
    written_at: datetime


class DaySummariesResponse(BaseModel):
    """A User's Day Summaries, newest day first."""

    summaries: list[DaySummaryResponse]


class LifeThreadResponse(BaseModel):
    """A Life Thread's story, whether it is open, and when it last changed."""

    id: str
    title: str
    story: str
    is_open: bool
    updated_at: datetime


class LifeThreadsResponse(BaseModel):
    """A User's Life Threads, open first, then the latest updated."""

    threads: list[LifeThreadResponse]


class PatternResponse(BaseModel):
    """A Pattern: the User's own situation and response, and how well supported."""

    id: str
    name: str
    description: str
    situation: str
    response: str
    status: PatternStatus


class PatternsResponse(BaseModel):
    """A User's Patterns: Established first, then Emerging, then Faded."""

    patterns: list[PatternResponse]


class LifeMapAreaResponse(BaseModel):
    """One life area on a User's Life Map: its wording and what Zeph knows."""

    area: LifeArea
    name: str
    description: str
    known: str | None
    updated_at: datetime | None


class LifeMapResponse(BaseModel):
    """A User's Life Map: every life area, in the fixed order."""

    areas: list[LifeMapAreaResponse]


def to_life_map_area_response(shown: ShownLifeMapArea) -> LifeMapAreaResponse:
    """Turn one life area of a User's Life Map into its API shape.

    Args:
        shown: The life area's wording and what Zeph knows about it.

    Returns:
        The response; `known` and `updated_at` are null when Zeph knows
        nothing yet.
    """
    return LifeMapAreaResponse(
        area=shown.details.area,
        name=shown.details.name,
        description=shown.details.description,
        known=shown.entry.known if shown.entry else None,
        updated_at=shown.entry.updated_at if shown.entry else None,
    )


class MoveOutcomeResponse(BaseModel):
    """What was learned about one Move: the moment, how it went and why."""

    id: str
    move: str
    role: MoveRole
    situation: str
    feeling: str
    result: MoveResult
    why: str
    made_at: datetime


class MoveOutcomesResponse(BaseModel):
    """A User's Move Outcomes, newest made first."""

    move_outcomes: list[MoveOutcomeResponse]


class UserPortraitResponse(BaseModel):
    """A User's User Portrait and when it was last written."""

    text: str
    updated_at: datetime


class UserPortraitBody(BaseModel):
    """A User's User Portrait, or null if they have none."""

    portrait: UserPortraitResponse | None


class SharedPhotoResponse(BaseModel):
    """A Shared Photo, without the chat channel's IDs."""

    id: str
    description: str
    note: str
    caption: str
    sent_at: datetime


class SharedPhotosResponse(BaseModel):
    """A User's Shared Photos, newest first."""

    photos: list[SharedPhotoResponse]


class PersonalStickerResponse(BaseModel):
    """A Personal Sticker, without the chat channel's IDs."""

    id: str
    emoji: str | None
    note: str
    has_image: bool
    kept_at: datetime


class PersonalStickersResponse(BaseModel):
    """A User's Personal Stickers, most recently used first."""

    stickers: list[PersonalStickerResponse]


def to_memory_item_response(item: MemoryItem) -> MemoryItemResponse:
    """Describe a Memory Item for the Dashboard.

    Args:
        item: The Memory Item.

    Returns:
        The response body.
    """
    return MemoryItemResponse(
        id=str(item.id),
        content=item.content,
        source=item.source,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def to_life_thread_response(thread: LifeThread) -> LifeThreadResponse:
    """Describe a Life Thread for the Dashboard.

    Args:
        thread: The Life Thread.

    Returns:
        Its title, story, whether it is open and when it last changed.
    """
    return LifeThreadResponse(
        id=str(thread.id),
        title=thread.title,
        story=thread.story,
        is_open=thread.is_open,
        updated_at=thread.updated_at,
    )


def to_pattern_response(pattern: Pattern) -> PatternResponse:
    """Describe a Pattern for the Dashboard.

    Args:
        pattern: The Pattern.

    Returns:
        Its name, description, situation, response and status.
    """
    return PatternResponse(
        id=str(pattern.id),
        name=pattern.name,
        description=pattern.description,
        situation=pattern.situation,
        response=pattern.response,
        status=pattern.status,
    )


def to_move_outcome_response(outcome: MoveOutcome) -> MoveOutcomeResponse:
    """Describe a Move Outcome for the Dashboard.

    Args:
        outcome: The Move Outcome.

    Returns:
        The Move, its role, the situation, how they felt, the result, why
        and when.
    """
    return MoveOutcomeResponse(
        id=str(outcome.id),
        move=outcome.move,
        role=outcome.role,
        situation=outcome.situation,
        feeling=outcome.feeling,
        result=outcome.result,
        why=outcome.why,
        made_at=outcome.made_at,
    )


def to_memory_items_response(groups: list[MemoryGroup]) -> MemoryItemsResponse:
    """Describe a User's Memory Items for the Dashboard.

    Args:
        groups: The Memory Items by Memory Category.

    Returns:
        The response body.
    """
    return MemoryItemsResponse(
        groups=[
            MemoryGroupResponse(
                category=group.category.name,
                items=[to_memory_item_response(item) for item in group.items],
            )
            for group in groups
        ]
    )


def to_summary_response(summary: DaySummary) -> DaySummaryResponse:
    """Describe a Day Summary for the Dashboard.

    Args:
        summary: The Day Summary.

    Returns:
        The response body.
    """
    return DaySummaryResponse(
        id=str(summary.id),
        day=summary.day,
        summary=summary.summary,
        mood=summary.mood,
        offered=summary.offered,
        written_at=summary.written_at,
    )


def to_shared_photo_response(photo: SharedPhoto) -> SharedPhotoResponse:
    """Describe a Shared Photo for the Dashboard; never its chat channel IDs.

    Args:
        photo: The Shared Photo.

    Returns:
        The response body.
    """
    return SharedPhotoResponse(
        id=str(photo.id),
        description=photo.description,
        note=photo.note,
        caption=photo.caption,
        sent_at=photo.sent_at,
    )


def to_personal_sticker_response(sticker: PersonalSticker) -> PersonalStickerResponse:
    """Describe a Personal Sticker for the Dashboard; never its chat channel IDs.

    Args:
        sticker: The Personal Sticker.

    Returns:
        The response body.
    """
    return PersonalStickerResponse(
        id=str(sticker.id),
        emoji=sticker.emoji,
        note=sticker.note,
        has_image=sticker.preview_file_id is not None,
        kept_at=sticker.kept_at,
    )


def to_recent_check_in_response(recent: RecentCheckIn) -> RecentCheckInResponse:
    """Describe a Check-in for the Dashboard; never its message or skip reason.

    Args:
        recent: The Check-in and what happened after it.

    Returns:
        The response body.
    """
    return RecentCheckInResponse(
        id=str(recent.check_in.id),
        outcome=recent.check_in.outcome,
        kind=recent.check_in.kind_name,
        decided_at=recent.check_in.decided_at,
        status=recent.status,
        skipped_for_daily_limit=recent.check_in.skipped_for_daily_limit,
    )


def to_me_response(me: Me) -> MeResponse:
    """Describe a User for the Dashboard.

    Args:
        me: The User, with which of their Features are available.

    Returns:
        The response body.
    """
    user = me.user
    return MeResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        onboarding_reasons=list(user.onboarding_reasons),
        onboarding_note=user.onboarding_note,
        country=user.country,
        time_zone=user.time_zone,
        ai_notice_acknowledged_at=user.ai_notice_acknowledged_at,
        photo_viewing_enabled=user.photo_viewing_enabled,
        photo_viewing_available=me.photo_viewing_available,
        directness=user.directness,
        personal_stickers_available=me.personal_stickers_available,
        onboarding_completed_at=user.onboarding_completed_at,
        role=user.role,
        changed_in_chat=user.settings_changed_in_chat,
        tier=me.tier,
    )


def to_check_ins_response(page: CheckInsPage) -> CheckInsResponse:
    """Describe a User's Check-ins page for the Dashboard.

    Args:
        page: Their Check-in settings, recent Check-ins and Check-in Kinds.

    Returns:
        The response body, with the pause as it stands right now.
    """
    settings = page.settings
    return CheckInsResponse(
        enabled=settings.enabled,
        available=page.available,
        frequency=settings.frequency,
        quiet_hours_start=settings.quiet_hours_start,
        quiet_hours_end=settings.quiet_hours_end,
        paused=page.paused,
        paused_until=settings.paused_until if page.paused else None,
        recent=[to_recent_check_in_response(recent) for recent in page.recent],
        kinds=[
            CheckInKindSummaryResponse(name=kind.name, description=kind.description)
            for kind in page.kinds
        ],
        changed_by_admin=page.changed_by_admin,
    )


def build_dashboard_api_router(
    current_user: Callable[..., User],
    user_service: UserService,
    user_memory_service: UserMemoryService,
    life_map_service: LifeMapService,
    check_in_service: CheckInService,
    telegram_connection_service: TelegramConnectionService,
    user_data_service: UserDataService,
    home_service: HomeService,
    me_service: MeService,
    photo_service: PhotoService,
    personal_sticker_service: PersonalStickerService,
    platform_settings_service: PlatformSettingsService,
    telegram_bot_username: str,
) -> APIRouter:
    """Build the Dashboard API routes.

    Every route needs a valid bearer token; the User is created on their
    first request.

    Args:
        current_user: The dependency that finds the User making a request.
        user_service: Keeps the User's profile.
        user_memory_service: Shows and deletes the User's User Memory.
        life_map_service: Shows and deletes the User's Life Map.
        check_in_service: Keeps the User's Check-in settings.
        telegram_connection_service: Issues tokens and reports connection status.
        user_data_service: Deletes the User's data or account.
        home_service: Gathers what the Dashboard home shows.
        me_service: Describes the User with which of their Features work.
        photo_service: Lists, downloads and deletes the User's Shared Photos.
        personal_sticker_service: Lists, downloads and removes the User's
            Personal Stickers.
        platform_settings_service: Reads the Admin-managed wording shown on
            the Dashboard.
        telegram_bot_username: The Companion's Telegram @username, for deep links.

    Returns:
        The router.
    """
    router = APIRouter(prefix="/api")
    telegram_chat_url = f"https://t.me/{telegram_bot_username}"

    def me_response(user: User) -> MeResponse:
        """Describe a User, with which of their Features are available.

        Args:
            user: The User.

        Returns:
            The response body.
        """
        return to_me_response(me_service.describe(user))

    def check_ins_response(user: User) -> CheckInsResponse:
        """Describe a User's Check-ins page.

        Args:
            user: The User.

        Returns:
            The response body.
        """
        return to_check_ins_response(check_in_service.page(user))

    def to_token_response(
        token: ConnectionToken, token_status: ConnectionTokenStatus
    ) -> ConnectionTokenResponse:
        """Describe a connection token for the Dashboard.

        Args:
            token: The token.
            token_status: Its status right now.

        Returns:
            The response body.
        """
        return ConnectionTokenResponse(
            token=token.token,
            deep_link_url=f"{telegram_chat_url}?start={token.token}",
            bot_username=telegram_bot_username,
            expires_at=token.expires_at,
            status=token_status,
        )

    def to_home_response(user: User, home: Home) -> HomeResponse:
        """Describe a User's Dashboard home.

        Args:
            user: The User.
            home: What their home shows.

        Returns:
            The response body, with the pause as it stands right now.
        """
        settings = user.check_ins
        connection = home.telegram_connection
        return HomeResponse(
            name=user.name,
            time_zone=user.time_zone,
            telegram_connection=(
                TelegramConnectionResponse(
                    telegram_username=connection.telegram_username,
                    connected_at=connection.connected_at,
                )
                if connection
                else None
            ),
            telegram_chat_url=telegram_chat_url,
            last_conversation_at=home.last_conversation_at,
            check_ins=HomeCheckInsResponse(
                enabled=settings.enabled,
                available=home.check_ins_available,
                frequency=settings.frequency,
                quiet_hours_start=settings.quiet_hours_start,
                quiet_hours_end=settings.quiet_hours_end,
                paused=home.check_ins_paused,
                paused_until=settings.paused_until if home.check_ins_paused else None,
                pause_changed_in_chat_at=user.settings_changed_in_chat.get(
                    ChatSetting.CHECK_IN_PAUSE
                ),
                last_sent=(
                    to_recent_check_in_response(home.last_check_in)
                    if home.last_check_in
                    else None
                ),
            ),
            goals=[to_memory_item_response(item) for item in home.goals],
            recently_remembered=[
                RememberedItemResponse(
                    **to_memory_item_response(remembered.item).model_dump(),
                    category=remembered.category,
                )
                for remembered in home.recently_remembered
            ],
            tier=home.tier,
            journeys=[
                HomeJourneyResponse(
                    id=str(journey.id),
                    stage=journey.stage,
                    next_step=journey.next_step,
                    hypothesis=journey.hypothesis,
                )
                for journey in home.journeys
            ],
            recognised=[
                RecognisedFormulationResponse(
                    id=str(formulation.id),
                    hypothesis=formulation.hypothesis,
                    recognised_at=formulation.recognised_at,
                )
                for formulation in home.recognised
                if formulation.recognised_at is not None
            ],
            reflections=[
                ReflectionResponse(
                    id=str(reflection.id),
                    text=reflection.text,
                    created_at=reflection.created_at,
                )
                for reflection in home.reflections
            ],
            change_plans=[
                ChangePlanResponse(
                    id=str(change_plan.id),
                    goal=change_plan.goal,
                    practice_name=change_plan.practice_name,
                    plan_when=change_plan.plan_when,
                    plan_where=change_plan.plan_where,
                    plan_how_often=change_plan.plan_how_often,
                    tries=len(change_plan.tries),
                    review_result=change_plan.review_result,
                    status=change_plan.status,
                    created_at=change_plan.created_at,
                )
                for change_plan in home.change_plans
            ],
        )

    @router.get("/me")
    def get_me(user: Annotated[User, Depends(current_user)]) -> MeResponse:
        """Return the signed-in User, creating them on first visit.

        Args:
            user: The signed-in User.

        Returns:
            The User.
        """
        return me_response(user)

    @router.patch("/me")
    def update_me(
        user: Annotated[User, Depends(current_user)], request: PreferencesRequest
    ) -> MeResponse:
        """Change the User's name, own switches, directness, country or time zone.

        Args:
            user: The signed-in User.
            request: The preferences to change.

        Returns:
            The updated User.

        Raises:
            CoreError: 422 if a new value is not acceptable; 403 if it changes
                Photo Viewing while the Admin side has it off.
        """
        changes = PreferenceChanges(
            name=request.name,
            photo_viewing_enabled=request.photo_viewing_enabled,
            directness=request.directness,
            country=request.country,
            time_zone=request.time_zone,
        )
        return me_response(user_service.update_preferences(user, changes))

    @router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
    def delete_account(user: Annotated[User, Depends(current_user)]) -> Response:
        """Delete the User's account and everything of theirs.

        Args:
            user: The signed-in User.

        Returns:
            An empty response.

        Raises:
            CoreError: 409 if they are the only Admin.
        """
        user_data_service.delete_account(user)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.delete("/me/data", status_code=status.HTTP_204_NO_CONTENT)
    def delete_my_data(user: Annotated[User, Depends(current_user)]) -> Response:
        """Delete the User's messages, memory, Check-ins and Telegram Connection.

        Args:
            user: The signed-in User.

        Returns:
            An empty response.
        """
        user_data_service.delete_data(user)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.put("/onboarding")
    def complete_onboarding(
        user: Annotated[User, Depends(current_user)], request: OnboardingRequest
    ) -> MeResponse:
        """Save the User's onboarding answers and mark onboarding done.

        Args:
            user: The signed-in User.
            request: Their answers.

        Returns:
            The updated User.

        Raises:
            CoreError: 422 if the AI notice was not acknowledged or an answer
                is not acceptable.
        """
        answers = OnboardingAnswers(
            name=request.name,
            ai_notice_acknowledged=request.ai_notice_acknowledged,
            onboarding_reasons=tuple(request.onboarding_reasons),
            onboarding_note=request.onboarding_note,
            country=request.country,
            time_zone=request.time_zone,
            check_ins=CheckInChanges(
                enabled=request.check_ins_enabled,
                frequency=request.check_in_frequency,
                quiet_hours_start=request.quiet_hours_start,
                quiet_hours_end=request.quiet_hours_end,
            ),
        )
        return me_response(user_service.complete_onboarding(user, answers))

    @router.get("/home")
    def get_home(user: Annotated[User, Depends(current_user)]) -> HomeResponse:
        """Return what the Dashboard home shows the User.

        Args:
            user: The signed-in User.

        Returns:
            Their Telegram Connection, Check-in status, Goals, newest Memory
            Items and the AI notice.
        """
        return to_home_response(user, home_service.get(user))

    @router.get("/check-ins")
    def get_check_ins(user: Annotated[User, Depends(current_user)]) -> CheckInsResponse:
        """Return the User's Check-in settings and recent Check-ins.

        Args:
            user: The signed-in User.

        Returns:
            The settings and recent Check-ins.
        """
        return check_ins_response(user)

    @router.patch("/check-ins")
    def update_check_ins(
        user: Annotated[User, Depends(current_user)], request: CheckInSettingsRequest
    ) -> CheckInsResponse:
        """Change the User's Check-in frequency or quiet hours, or turn them off.

        Args:
            user: The signed-in User.
            request: The settings to change.

        Returns:
            The updated settings and recent Check-ins.

        Raises:
            CoreError: 403 if it turns Check-ins on or off while the Admin
                side has them off.
        """
        changes = CheckInChanges(
            enabled=request.enabled,
            frequency=request.frequency,
            quiet_hours_start=request.quiet_hours_start,
            quiet_hours_end=request.quiet_hours_end,
        )
        return check_ins_response(check_in_service.change_settings(user, changes))

    @router.put("/check-ins/pause")
    def pause_check_ins(
        user: Annotated[User, Depends(current_user)], request: PauseRequest
    ) -> CheckInsResponse:
        """Pause the User's Check-ins for a day, a week or until they resume.

        Args:
            user: The signed-in User.
            request: How long to pause for.

        Returns:
            The updated settings and recent Check-ins.
        """
        return check_ins_response(check_in_service.pause(user, request.length))

    @router.delete("/check-ins/pause")
    def resume_check_ins(
        user: Annotated[User, Depends(current_user)],
    ) -> CheckInsResponse:
        """End the pause on the User's Check-ins.

        Args:
            user: The signed-in User.

        Returns:
            The updated settings and recent Check-ins.
        """
        return check_ins_response(check_in_service.resume(user))

    @router.get("/platform-content")
    def get_platform_content(
        user: Annotated[User, Depends(current_user)],
    ) -> PlatformContentResponse:
        """Return the Admin-managed settings the Dashboard shows to Users.

        Args:
            user: The signed-in User.

        Returns:
            The onboarding choices and how long messages are kept.
        """
        content = platform_settings_service.dashboard_content()
        return PlatformContentResponse(
            onboarding_reason_choices=content.onboarding_reason_choices,
            message_retention_days=content.message_retention_days,
        )

    @router.get("/telegram-connection")
    def get_telegram_connection(
        user: Annotated[User, Depends(current_user)],
    ) -> TelegramConnectionStatusResponse:
        """Return the User's Telegram Connection and newest connection token.

        Args:
            user: The signed-in User.

        Returns:
            The connection status.
        """
        connection_status = telegram_connection_service.get_status(user.id)
        connection = connection_status.connection
        latest_token = connection_status.latest_token
        latest_token_status = connection_status.latest_token_status
        return TelegramConnectionStatusResponse(
            connection=(
                TelegramConnectionResponse(
                    telegram_username=connection.telegram_username,
                    connected_at=connection.connected_at,
                )
                if connection
                else None
            ),
            latest_token=(
                to_token_response(latest_token, latest_token_status)
                if latest_token and latest_token_status
                else None
            ),
        )

    @router.post("/telegram-connection/tokens", status_code=status.HTTP_201_CREATED)
    def create_connection_token(
        user: Annotated[User, Depends(current_user)],
    ) -> ConnectionTokenResponse:
        """Issue a new one-time connection token.

        Args:
            user: The signed-in User.

        Returns:
            The new token and its Telegram deep link.

        Raises:
            CoreError: 409 if the User hasn't finished onboarding.
        """
        token = telegram_connection_service.create_token(user)
        return to_token_response(token, ConnectionTokenStatus.ACTIVE)

    @router.get("/memory-items")
    def list_memory_items(
        user: Annotated[User, Depends(current_user)],
    ) -> MemoryItemsResponse:
        """Return the User's Memory Items by Memory Category.

        Args:
            user: The signed-in User.

        Returns:
            The Memory Items.
        """
        return to_memory_items_response(user_memory_service.list_groups(user.id))

    @router.delete("/memory-items", status_code=status.HTTP_204_NO_CONTENT)
    def delete_all_memory_items(
        user: Annotated[User, Depends(current_user)],
    ) -> Response:
        """Delete every one of the User's Memory Items; Summaries stay.

        Args:
            user: The signed-in User.

        Returns:
            An empty response.
        """
        user_memory_service.delete_all_items(user.id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.delete("/memory-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_memory_item(
        user: Annotated[User, Depends(current_user)], item_id: UUID
    ) -> Response:
        """Delete one of the User's Memory Items.

        Args:
            user: The signed-in User.
            item_id: The Memory Item's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Memory Item.
        """
        user_memory_service.delete_item(user.id, item_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/day-summaries")
    def list_day_summaries(
        user: Annotated[User, Depends(current_user)],
    ) -> DaySummariesResponse:
        """Return the User's Day Summaries, newest day first.

        Args:
            user: The signed-in User.

        Returns:
            The Day Summaries.
        """
        return DaySummariesResponse(
            summaries=[
                to_summary_response(summary)
                for summary in user_memory_service.list_summaries(user.id)
            ]
        )

    @router.delete(
        "/day-summaries/{summary_id}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def delete_day_summary(
        user: Annotated[User, Depends(current_user)], summary_id: UUID
    ) -> Response:
        """Delete one of the User's Day Summaries.

        Args:
            user: The signed-in User.
            summary_id: The Day Summary's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Day Summary.
        """
        user_memory_service.delete_summary(user.id, summary_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/life-threads")
    def list_life_threads(
        user: Annotated[User, Depends(current_user)],
    ) -> LifeThreadsResponse:
        """Return the User's Life Threads, open first, then the latest updated.

        Args:
            user: The signed-in User.

        Returns:
            The Life Threads.
        """
        return LifeThreadsResponse(
            threads=[
                to_life_thread_response(thread)
                for thread in user_memory_service.list_threads(user.id)
            ]
        )

    @router.delete("/life-threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_life_thread(
        user: Annotated[User, Depends(current_user)], thread_id: UUID
    ) -> Response:
        """Delete one of the User's Life Threads.

        Args:
            user: The signed-in User.
            thread_id: The Life Thread's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Life Thread.
        """
        user_memory_service.delete_thread(user.id, thread_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/patterns")
    def list_patterns(
        user: Annotated[User, Depends(current_user)],
    ) -> PatternsResponse:
        """Return the User's Patterns: Established, then Emerging, then Faded.

        Args:
            user: The signed-in User.

        Returns:
            The Patterns.
        """
        return PatternsResponse(
            patterns=[
                to_pattern_response(pattern)
                for pattern in user_memory_service.list_patterns(user.id)
            ]
        )

    @router.delete("/patterns/{pattern_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_pattern(
        user: Annotated[User, Depends(current_user)], pattern_id: UUID
    ) -> Response:
        """Delete one of the User's Patterns.

        Args:
            user: The signed-in User.
            pattern_id: The Pattern's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Pattern.
        """
        user_memory_service.delete_pattern(user.id, pattern_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.delete(
        "/reflections/{reflection_id}", status_code=status.HTTP_204_NO_CONTENT
    )
    def delete_reflection(
        user: Annotated[User, Depends(current_user)], reflection_id: UUID
    ) -> Response:
        """Delete one of the User's Reflections.

        Args:
            user: The signed-in User.
            reflection_id: The Reflection's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Reflection.
        """
        user_memory_service.delete_reflection(user.id, reflection_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.delete(
        "/change-plans/{change_plan_id}", status_code=status.HTTP_204_NO_CONTENT
    )
    def delete_change_plan(
        user: Annotated[User, Depends(current_user)], change_plan_id: UUID
    ) -> Response:
        """Delete one of the User's Change Plans.

        Args:
            user: The signed-in User.
            change_plan_id: The Change Plan's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Change Plan.
        """
        user_memory_service.delete_change_plan(user.id, change_plan_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/life-map")
    def list_life_map(
        user: Annotated[User, Depends(current_user)],
    ) -> LifeMapResponse:
        """Return the User's Life Map: what Zeph knows in each life area.

        Args:
            user: The signed-in User.

        Returns:
            Every life area, in the fixed order.
        """
        return LifeMapResponse(
            areas=[
                to_life_map_area_response(shown)
                for shown in life_map_service.list_for_user(user.id)
            ]
        )

    @router.delete("/life-map/{area}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_life_map_area(
        user: Annotated[User, Depends(current_user)], area: LifeArea
    ) -> Response:
        """Delete what Zeph knows about one life area of the User.

        Args:
            user: The signed-in User.
            area: The life area.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if their Life Map has nothing for that area.
        """
        life_map_service.delete_area(user.id, area)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/move-outcomes")
    def list_move_outcomes(
        user: Annotated[User, Depends(current_user)],
    ) -> MoveOutcomesResponse:
        """Return the User's Move Outcomes, newest made first.

        Args:
            user: The signed-in User.

        Returns:
            The Move Outcomes.
        """
        return MoveOutcomesResponse(
            move_outcomes=[
                to_move_outcome_response(outcome)
                for outcome in user_memory_service.list_move_outcomes(user.id)
            ]
        )

    @router.delete(
        "/move-outcomes/{outcome_id}", status_code=status.HTTP_204_NO_CONTENT
    )
    def delete_move_outcome(
        user: Annotated[User, Depends(current_user)], outcome_id: UUID
    ) -> Response:
        """Delete one of the User's Move Outcomes.

        Args:
            user: The signed-in User.
            outcome_id: The Move Outcome's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Move Outcome.
        """
        user_memory_service.delete_move_outcome(user.id, outcome_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/user-portrait")
    def get_user_portrait(
        user: Annotated[User, Depends(current_user)],
    ) -> UserPortraitBody:
        """Return the User's User Portrait.

        Args:
            user: The signed-in User.

        Returns:
            The Portrait, or null if they have none.
        """
        portrait = user_memory_service.find_portrait(user.id)
        return UserPortraitBody(
            portrait=(
                UserPortraitResponse(text=portrait.text, updated_at=portrait.written_at)
                if portrait
                else None
            )
        )

    @router.delete("/user-portrait", status_code=status.HTTP_204_NO_CONTENT)
    def delete_user_portrait(
        user: Annotated[User, Depends(current_user)],
    ) -> Response:
        """Clear the User's User Portrait.

        Args:
            user: The signed-in User.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no Portrait.
        """
        user_memory_service.delete_portrait(user.id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/shared-photos")
    def list_shared_photos(
        user: Annotated[User, Depends(current_user)],
    ) -> SharedPhotosResponse:
        """Return the User's Shared Photos, newest first.

        Args:
            user: The signed-in User.

        Returns:
            The Shared Photos.
        """
        return SharedPhotosResponse(
            photos=[
                to_shared_photo_response(photo)
                for photo in photo_service.list_shared(user.id)
            ]
        )

    @router.get("/shared-photos/{photo_id}/image")
    def get_shared_photo_image(
        user: Annotated[User, Depends(current_user)], photo_id: UUID
    ) -> Response:
        """Return the image of one of the User's Shared Photos.

        It is downloaded from the chat channel, so the bot token stays private.

        Args:
            user: The signed-in User.
            photo_id: The Shared Photo's ID.

        Returns:
            The image.

        Raises:
            CoreError: 404 if the User has no such Shared Photo.
            HTTPException: 404 if it couldn't be downloaded.
        """
        image = photo_service.shared_photo_image(user.id, photo_id)
        if image is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "This photo couldn't be downloaded"
            )
        return Response(
            content=image.content,
            media_type=image.media_type,
            headers={"Cache-Control": "private, max-age=86400"},
        )

    @router.delete("/shared-photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_shared_photo(
        user: Annotated[User, Depends(current_user)], photo_id: UUID
    ) -> Response:
        """Delete one of the User's Shared Photos.

        Args:
            user: The signed-in User.
            photo_id: The Shared Photo's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such Shared Photo.
        """
        photo_service.delete_shared(user.id, photo_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.get("/personal-stickers")
    def list_personal_stickers(
        user: Annotated[User, Depends(current_user)],
    ) -> PersonalStickersResponse:
        """Return the User's Personal Stickers, most recently used first.

        Args:
            user: The signed-in User.

        Returns:
            The Personal Stickers.
        """
        return PersonalStickersResponse(
            stickers=[
                to_personal_sticker_response(sticker)
                for sticker in personal_sticker_service.list_for(user.id)
            ]
        )

    @router.get("/personal-stickers/{sticker_id}/image")
    def get_personal_sticker_image(
        user: Annotated[User, Depends(current_user)], sticker_id: UUID
    ) -> Response:
        """Return the image of one of the User's Personal Stickers.

        It is downloaded from the chat channel, so the bot token stays private.

        Args:
            user: The signed-in User.
            sticker_id: The Personal Sticker's ID.

        Returns:
            The image.

        Raises:
            CoreError: 404 if the User has no such sticker.
            HTTPException: 404 if it has no image or it couldn't be
                downloaded.
        """
        image = personal_sticker_service.get_image(user.id, sticker_id)
        if image is None:
            raise HTTPException(
                status.HTTP_404_NOT_FOUND, "This sticker has no image to show"
            )
        return Response(
            content=image.content,
            media_type=image.media_type,
            headers={"Cache-Control": "private, max-age=86400"},
        )

    @router.delete(
        "/personal-stickers/{sticker_id}", status_code=status.HTTP_204_NO_CONTENT
    )
    def delete_personal_sticker(
        user: Annotated[User, Depends(current_user)], sticker_id: UUID
    ) -> Response:
        """Remove one of the User's Personal Stickers.

        Args:
            user: The signed-in User.
            sticker_id: The Personal Sticker's ID.

        Returns:
            An empty response.

        Raises:
            CoreError: 404 if the User has no such sticker.
        """
        personal_sticker_service.remove(user.id, sticker_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
