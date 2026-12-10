from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from companion.core.check_ins import CheckInService, RecentCheckIn
from companion.core.features import FeatureService
from companion.core.formulation_rules import is_recognised
from companion.core.journey_rules import (
    counts_toward_active,
    is_formulation_understand_journey,
    is_paused_by_tier,
    next_step,
)
from companion.core.models import (
    ChangePlan,
    Feature,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStepName,
    MemoryItem,
    PlatformSettings,
    Reflection,
    TelegramConnection,
    Tier,
    User,
)
from companion.core.platform_settings import HOME_GOALS_MEMORY_CATEGORY
from companion.core.ports import Repositories
from companion.core.tiers import TierService

RECENTLY_REMEMBERED_LIMIT = 3


@dataclass(frozen=True)
class RememberedItem:
    """A Memory Item and the name of its Memory Category.

    Attributes:
        item: The Memory Item.
        category: Its Memory Category's name.
    """

    item: MemoryItem
    category: str


@dataclass(frozen=True)
class HomeJourney:
    """An active Journey as Home shows it: its stage and next step.

    Attributes:
        id: The Journey's ID.
        stage: The stage it is in.
        next_step: Its next step.
        hypothesis: The possible reason it is about; "" for none.
    """

    id: UUID
    stage: JourneyStage
    next_step: JourneyStepName
    hypothesis: str


@dataclass(frozen=True)
class Home:
    """What the Dashboard home shows a User. Never a next Check-in time.

    Attributes:
        telegram_connection: The User's Telegram Connection, if they have one.
        last_conversation_at: When the newest message in their newest
            Conversation was sent, if they have had one.
        check_ins_available: Whether the Admin side allows Check-ins for them.
        check_ins_paused: Whether their Check-ins are paused right now.
        last_check_in: The newest Check-in sent to them, if any.
        goals: Their Memory Items in the Goals Memory Category, newest first.
        recently_remembered: Their newest Memory Items, newest first.
        tier: Their Tier, for the Plan card.
        journeys: Their started, active Journeys within their Tier, oldest
            first.
        recognised: The Formulations they recognised, first recognised
            first.
        reflections: Their Reflections, newest first.
        change_plans: Their Change Plans, newest first.
    """

    telegram_connection: TelegramConnection | None
    last_conversation_at: datetime | None
    check_ins_available: bool
    check_ins_paused: bool
    last_check_in: RecentCheckIn | None
    goals: list[MemoryItem]
    recently_remembered: list[RememberedItem]
    tier: Tier
    journeys: list[HomeJourney]
    recognised: list[Formulation]
    reflections: list[Reflection]
    change_plans: list[ChangePlan]


class HomeService:
    """Gathers what the Dashboard home shows, from data that already exists."""

    def __init__(
        self,
        repositories: Repositories,
        check_in_service: CheckInService,
        features: FeatureService,
        tiers: TierService,
    ) -> None:
        """Set up the service.

        Args:
            repositories: Where connections, Conversations, User Memory,
                Memory Categories and settings are stored.
            check_in_service: Tells whether Check-ins are paused and which
                was sent last.
            features: Says whether the Admin side allows Check-ins and User
                Memory.
            tiers: Says which Tier the User has.
        """
        self._repositories = repositories
        self._check_in_service = check_in_service
        self._features = features
        self._tiers = tiers

    def get(self, user: User) -> Home:
        """Gather a User's Dashboard home.

        The platform settings are read once for the whole home.

        Args:
            user: The signed-in User.

        Returns:
            Their Telegram Connection, Check-in status, Goals, newest Memory
            Items, their Tier, active Journeys, recognised Formulations,
            Reflections and Change Plans.
        """
        settings = self._repositories.platform_settings.load()
        latest_conversation = self._repositories.conversations.get_latest_for_user(
            user.id
        )
        goals, recently_remembered = self._goals_and_recently_remembered(user, settings)
        tier = self._tiers.status_for(user.id).tier
        formulations = self._repositories.formulations.list_for_user(user.id)
        return Home(
            telegram_connection=self._repositories.telegram_connections.get_by_user(
                user.id
            ),
            last_conversation_at=(
                latest_conversation.last_message_at if latest_conversation else None
            ),
            check_ins_available=self._features.available_for(
                user.id, Feature.CHECK_INS
            ),
            check_ins_paused=self._check_in_service.is_paused(user),
            last_check_in=self._check_in_service.last_sent(user, settings),
            goals=goals,
            recently_remembered=recently_remembered,
            tier=tier,
            journeys=self._journeys(user, tier, formulations),
            recognised=sorted(
                (item for item in formulations if is_recognised(item)),
                key=lambda item: (item.recognised_at, item.id),
            ),
            reflections=self._repositories.reflections.list_for_user(user.id),
            change_plans=self._repositories.change_plans.list_for_user(user.id),
        )

    def _journeys(
        self, user: User, tier: Tier, formulations: list[Formulation]
    ) -> list[HomeJourney]:
        """List a User's started, active Journeys with their next step.

        Args:
            user: The User.
            tier: Their Tier; a Journey above it is paused, so not shown.
            formulations: Their Formulations.

        Returns:
            Each Journey's stage, next step and what it is about: its
            possible reason, or for an Understand Journey what they asked
            help with.
        """
        hypotheses = {item.id: item.hypothesis for item in formulations}
        shown: list[HomeJourney] = []
        for journey in self._repositories.journeys.list_for_user(user.id):
            step = next_step(journey)
            if (
                step is None
                or not counts_toward_active(journey)
                or is_formulation_understand_journey(journey)
                or is_paused_by_tier(journey, tier)
            ):
                continue
            shown.append(
                HomeJourney(
                    id=journey.id,
                    stage=journey.stage,
                    next_step=step.step,
                    hypothesis=self._about(journey, hypotheses),
                )
            )
        return shown

    def _about(self, journey: Journey, hypotheses: Mapping[UUID, str]) -> str:
        """Say what a Journey on Home is about.

        Args:
            journey: The Journey.
            hypotheses: The User's Formulations' hypotheses, by ID.

        Returns:
            Its Formulation's hypothesis; for an Understand Journey, what
            they asked help with; "" for neither.
        """
        if journey.formulation_id is not None:
            return hypotheses.get(journey.formulation_id, "")
        if journey.observation_id is not None:
            observation = self._repositories.observations.get(journey.observation_id)
            return observation.description if observation is not None else ""
        return ""

    def _goals_and_recently_remembered(
        self, user: User, settings: PlatformSettings
    ) -> tuple[list[MemoryItem], list[RememberedItem]]:
        """Pick a User's Goals and newest Memory Items.

        Args:
            user: The User.
            settings: Holds which Memory Category is the Goals one.

        Returns:
            Their Memory Items in the Goals Memory Category, and their
            newest few Memory Items with category names, each newest first.
        """
        category_names = {
            category.id: category.name
            for category in self._repositories.memory_categories.list_all()
        }
        goals_name = settings.get(HOME_GOALS_MEMORY_CATEGORY)
        newest_first = sorted(
            self._repositories.user_memory.list_items(user.id),
            key=lambda item: item.updated_at,
            reverse=True,
        )
        goals = [
            item
            for item in newest_first
            if category_names.get(item.category_id) == goals_name
        ]
        recently_remembered = [
            RememberedItem(item=item, category=category_names[item.category_id])
            for item in newest_first[:RECENTLY_REMEMBERED_LIMIT]
        ]
        return goals, recently_remembered
