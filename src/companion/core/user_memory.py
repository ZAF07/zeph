import logging
from dataclasses import replace
from uuid import UUID, uuid4

from companion.core.errors import NotFoundError
from companion.core.models import (
    DaySummary,
    LifeThread,
    MemoryCategory,
    MemoryGroup,
    MemoryItem,
    MemorySource,
    MoveOutcome,
    Pattern,
    User,
    UserPortrait,
)
from companion.core.patterns import shown_status
from companion.core.platform_settings import (
    ONBOARDING_NAME_MEMORY_CATEGORY,
    ONBOARDING_REASONS_MEMORY_CATEGORY,
    PATTERN_FADE,
)
from companion.core.ports import Clock, Repositories

logger = logging.getLogger(__name__)


class MemoryNotFoundError(NotFoundError):
    """Raised when a User has no Memory Item with that ID."""

    shown_message = "Memory not found"


class DaySummaryNotFoundError(MemoryNotFoundError):
    """Raised when a User has no Day Summary with that ID."""

    shown_message = "Day Summary not found"


class LifeThreadNotFoundError(MemoryNotFoundError):
    """Raised when a User has no Life Thread with that ID."""

    shown_message = "Life Thread not found"


class PatternNotFoundError(MemoryNotFoundError):
    """Raised when a User has no Pattern with that ID."""

    shown_message = "Pattern not found"


class ReflectionNotFoundError(MemoryNotFoundError):
    """Raised when a User has no Reflection with that ID."""

    shown_message = "Reflection not found"


class ChangePlanNotFoundError(MemoryNotFoundError):
    """Raised when a User has no Change Plan with that ID."""

    shown_message = "Change Plan not found"


class MoveOutcomeNotFoundError(MemoryNotFoundError):
    """Raised when a User has no Move Outcome with that ID."""

    shown_message = "Move Outcome not found"


class UserPortraitNotFoundError(MemoryNotFoundError):
    """Raised when a User has no User Portrait."""

    shown_message = "User Portrait not found"


class UserMemoryService:
    """Lets a User see and delete their User Memory, and seeds it at onboarding.

    Deleting a Memory Item, Life Thread, Move Outcome or Day Summary asks
    for the User Portrait to be written again without it. Deleting a Memory
    Item or Life Thread also deletes the Life Map's summary of each life
    area it is tagged with, since that summary may repeat it; the area is
    written again the next time a Conversation touches it.
    """

    def __init__(
        self,
        repositories: Repositories,
        clock: Clock,
    ) -> None:
        """Set up the service.

        Args:
            repositories: Where User Memory, Memory Categories and settings
                are stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def list_groups(self, user_id: UUID) -> list[MemoryGroup]:
        """List a User's Memory Items by Memory Category, in category order.

        Archived categories are included so their Memory Items stay visible;
        categories with no items for the User are left out.

        Args:
            user_id: The User's ID.

        Returns:
            One group per category that has items.
        """
        items = self._repositories.user_memory.list_items(user_id)
        groups = [
            MemoryGroup(
                category=category,
                items=[item for item in items if item.category_id == category.id],
            )
            for category in self._repositories.memory_categories.list_all()
        ]
        return [group for group in groups if group.items]

    def delete_item(self, user_id: UUID, item_id: UUID) -> None:
        """Delete one of a User's Memory Items.

        Args:
            user_id: The User's ID.
            item_id: The Memory Item's ID.

        Raises:
            MemoryNotFoundError: If the User has no such Memory Item.
        """
        with self._repositories.transaction() as transaction:
            in_transaction = transaction.repositories
            areas = [
                area
                for item in in_transaction.user_memory.list_items(user_id)
                if item.id == item_id
                for area in item.life_areas
            ]
            if not in_transaction.user_memory.delete_item(user_id, item_id):
                raise MemoryNotFoundError
            in_transaction.life_map.delete_areas(user_id, areas)
        self._rewrite_portrait(user_id)

    def delete_all_items(self, user_id: UUID) -> None:
        """Delete every one of a User's Memory Items; Summaries stay.

        Their Life Map goes too, since it is written from the Memory Items.

        Args:
            user_id: The User's ID.
        """
        with self._repositories.transaction() as transaction:
            transaction.repositories.user_memory.delete_all_items(user_id)
            transaction.repositories.life_map.delete_for_user(user_id)
        self._rewrite_portrait(user_id)

    def list_summaries(self, user_id: UUID) -> list[DaySummary]:
        """List a User's Day Summaries, newest first.

        Args:
            user_id: The User's ID.

        Returns:
            The Day Summaries.
        """
        return self._repositories.user_memory.list_summaries(user_id)

    def delete_summary(self, user_id: UUID, summary_id: UUID) -> None:
        """Delete one of a User's Day Summaries.

        Args:
            user_id: The User's ID.
            summary_id: The Day Summary's ID.

        Raises:
            DaySummaryNotFoundError: If the User has no such
                Day Summary.
        """
        if not self._repositories.user_memory.delete_summary(user_id, summary_id):
            raise DaySummaryNotFoundError
        self._rewrite_portrait(user_id)

    def list_threads(self, user_id: UUID) -> list[LifeThread]:
        """List a User's Life Threads, open first, then the latest updated.

        Args:
            user_id: The User's ID.

        Returns:
            The Life Threads.
        """
        return self._repositories.life_threads.list_for_user(user_id)

    def delete_thread(self, user_id: UUID, thread_id: UUID) -> None:
        """Delete one of a User's Life Threads, so it is never brought up again.

        Curiosities that came from it go with it.

        Args:
            user_id: The User's ID.
            thread_id: The Life Thread's ID.

        Raises:
            LifeThreadNotFoundError: If the User has no such Life Thread.
        """
        with self._repositories.transaction() as transaction:
            in_transaction = transaction.repositories
            areas = [
                area
                for thread in in_transaction.life_threads.list_for_user(user_id)
                if thread.id == thread_id
                for area in thread.life_areas
            ]
            if not in_transaction.life_threads.delete(user_id, thread_id):
                raise LifeThreadNotFoundError
            in_transaction.life_map.delete_areas(user_id, areas)
        self._rewrite_portrait(user_id)

    def list_patterns(self, user_id: UUID) -> list[Pattern]:
        """List a User's Patterns: Established, then Emerging, then Faded.

        Args:
            user_id: The User's ID.

        Returns:
            The Patterns.
        """
        now = self._clock.now()
        fade_after = self._repositories.platform_settings.load().get(PATTERN_FADE)
        return [
            replace(pattern, status=shown_status(pattern, now, fade_after))
            for pattern in self._repositories.patterns.list_for_user(user_id)
        ]

    def delete_pattern(self, user_id: UUID, pattern_id: UUID) -> None:
        """Delete one of a User's Patterns, so Zeph forgets it.

        Its evidence links go with it, and so do the Observations linked
        to it and to no other Pattern, so it isn't built again from them.

        Args:
            user_id: The User's ID.
            pattern_id: The Pattern's ID.

        Raises:
            PatternNotFoundError: If the User has no such Pattern.
        """
        if not self._repositories.patterns.delete(user_id, pattern_id):
            raise PatternNotFoundError

    def delete_reflection(self, user_id: UUID, reflection_id: UUID) -> None:
        """Delete one of a User's Reflections.

        Args:
            user_id: The User's ID.
            reflection_id: The Reflection's ID.

        Raises:
            ReflectionNotFoundError: If the User has no such Reflection.
        """
        if not self._repositories.reflections.delete(user_id, reflection_id):
            raise ReflectionNotFoundError

    def delete_change_plan(self, user_id: UUID, change_plan_id: UUID) -> None:
        """Delete one of a User's Change Plans.

        Args:
            user_id: The User's ID.
            change_plan_id: The Change Plan's ID.

        Raises:
            ChangePlanNotFoundError: If the User has no such Change Plan.
        """
        if not self._repositories.change_plans.delete(user_id, change_plan_id):
            raise ChangePlanNotFoundError

    def list_move_outcomes(self, user_id: UUID) -> list[MoveOutcome]:
        """List a User's Move Outcomes, newest made first.

        Args:
            user_id: The User's ID.

        Returns:
            The Move Outcomes.
        """
        return self._repositories.move_outcomes.list_for_user(user_id)

    def delete_move_outcome(self, user_id: UUID, outcome_id: UUID) -> None:
        """Delete one of a User's Move Outcomes, so it is never used again.

        Args:
            user_id: The User's ID.
            outcome_id: The Move Outcome's ID.

        Raises:
            MoveOutcomeNotFoundError: If the User has no such Move Outcome.
        """
        if not self._repositories.move_outcomes.delete(user_id, outcome_id):
            raise MoveOutcomeNotFoundError
        self._rewrite_portrait(user_id)

    def find_portrait(self, user_id: UUID) -> UserPortrait | None:
        """Find a User's User Portrait.

        Args:
            user_id: The User's ID.

        Returns:
            The Portrait; None if they have none.
        """
        return self._repositories.user_portraits.find(user_id)

    def delete_portrait(self, user_id: UUID) -> None:
        """Clear a User's User Portrait.

        It is written again only at a later Conversation end; a Portrait
        being written as it is cleared never lands.

        Args:
            user_id: The User's ID.

        Raises:
            UserPortraitNotFoundError: If the User has no Portrait.
        """
        if not self._repositories.user_portraits.clear(user_id, self._clock.now()):
            raise UserPortraitNotFoundError

    def _rewrite_portrait(self, user_id: UUID) -> None:
        """Ask for the User's Portrait to be written again, after a deletion.

        The scheduler's next tick writes it, if they have one.

        Args:
            user_id: The User's ID.
        """
        self._repositories.user_portraits.request_rewrite(user_id, self._clock.now())

    def remember_onboarding(self, user: User) -> None:
        """Save the User's onboarding answers as Memory Items.

        Their name and "What brings you here?" answers go into the Memory
        Categories named in platform settings, replacing any earlier
        onboarding items so answering again never duplicates them.

        Args:
            user: The User who just finished onboarding.
        """
        settings = self._repositories.platform_settings.load()
        active_categories = {
            category.name: category
            for category in self._repositories.memory_categories.list_all()
            if not category.archived
        }
        name_category = active_categories.get(
            settings.get(ONBOARDING_NAME_MEMORY_CATEGORY)
        )
        reasons_category = active_categories.get(
            settings.get(ONBOARDING_REASONS_MEMORY_CATEGORY)
        )
        facts: list[tuple[MemoryCategory | None, str]] = []
        if user.name:
            facts.append((name_category, f"Goes by {user.name}"))
        if user.onboarding_reasons:
            facts.append(
                (
                    reasons_category,
                    "Came to Zeph for: " + ", ".join(user.onboarding_reasons),
                )
            )
        if user.onboarding_note:
            facts.append(
                (
                    reasons_category,
                    f"In their own words, what brings them here: "
                    f"{user.onboarding_note}",
                )
            )
        now = self._clock.now()
        items: list[MemoryItem] = []
        for category, content in facts:
            if category is None:
                logger.warning("No active Memory Category for an onboarding answer")
                continue
            items.append(
                MemoryItem(
                    id=uuid4(),
                    user_id=user.id,
                    category_id=category.id,
                    content=content,
                    source=MemorySource.ONBOARDING,
                    source_conversation_id=None,
                    created_at=now,
                    updated_at=now,
                )
            )
        self._repositories.user_memory.replace_onboarding_items(user.id, items)
