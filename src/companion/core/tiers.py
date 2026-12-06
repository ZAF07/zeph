from collections.abc import Sequence
from uuid import UUID

from companion.core.admin_users import UserNotFoundError
from companion.core.models import (
    EveryoneTier,
    OwnTier,
    Tier,
    User,
    UserTierStatus,
)
from companion.core.ports import Clock, Repositories

STARTING_TIER = Tier.UNDERSTAND


def everyone_tier_or_starting(saved: EveryoneTier | None) -> EveryoneTier:
    """Fill in the starting Tier where no Tier for everyone is saved.

    Args:
        saved: The saved Tier for everyone; None if it was never set.

    Returns:
        The saved one, or Understand with no change yet.
    """
    if saved is not None:
        return saved
    return EveryoneTier(tier=STARTING_TIER, changed_by_email=None, changed_at=None)


def tier_status(everyone: Tier, own: OwnTier | None) -> UserTierStatus:
    """Apply the rule for which Tier a User has.

    A User's own Tier, when an Admin set one, overrides everyone's.

    Args:
        everyone: The Tier for everyone.
        own: The User's own Tier; None when they follow everyone's.

    Returns:
        Their Tier, and whether it is their own.
    """
    return UserTierStatus(
        tier=own.tier if own is not None else everyone, own=own, everyone=everyone
    )


def tiers_for_users(
    repositories: Repositories, user_ids: Sequence[UUID]
) -> dict[UUID, Tier]:
    """Say which Tier each of many Users has, in two queries.

    Args:
        repositories: Where Tiers are stored.
        user_ids: The Users.

    Returns:
        Each User's Tier, by their ID.
    """
    everyone = everyone_tier_or_starting(repositories.tiers.get_for_everyone()).tier
    own_tiers = repositories.tiers.list_for_users(user_ids)
    return {
        user_id: tier_status(everyone, own_tiers.get(user_id)).tier
        for user_id in user_ids
    }


class TierService:
    """Keeps the Tier for everyone and each User's own Tier.

    It works like Feature switches: a User with no Tier of their own has
    everyone's. Replies read a User's Tier from their `UserSnapshot`, worked
    out with the same rule.
    """

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the service.

        Args:
            repositories: Where Tiers are stored.
            clock: Tells the current time, for each change.
        """
        self._repositories = repositories
        self._clock = clock

    def for_everyone(self) -> EveryoneTier:
        """Read the Tier for everyone with its last change.

        Returns:
            The Tier for everyone; Understand until an Admin changes it.
        """
        return everyone_tier_or_starting(self._repositories.tiers.get_for_everyone())

    def set_for_everyone(self, tier: Tier, admin: User) -> EveryoneTier:
        """Set the Tier for everyone.

        Args:
            tier: The new Tier.
            admin: The Admin making the change.

        Returns:
            The Tier for everyone after the change.
        """
        self._repositories.tiers.save_for_everyone(tier, self._clock.now(), admin.id)
        return self.for_everyone()

    def status_for(self, user_id: UUID) -> UserTierStatus:
        """Say which Tier a User has, and whether it is their own.

        Args:
            user_id: The User.

        Returns:
            Their Tier status.

        Raises:
            UserNotFoundError: If there is no such User.
        """
        self._require_user(user_id)
        return self._status(user_id)

    def set_for_user(
        self, user_id: UUID, tier: Tier | None, admin: User
    ) -> UserTierStatus:
        """Set one User's own Tier, or drop it so they follow everyone's.

        Setting them back to match everyone's Tier drops their own, like
        Feature switches.

        Args:
            user_id: The User.
            tier: Their own Tier; None, or everyone's Tier, to follow
                everyone's again.
            admin: The Admin making the change.

        Returns:
            Their Tier status after the change.

        Raises:
            UserNotFoundError: If there is no such User.
        """
        self._require_user(user_id)
        if tier is None or tier == self.for_everyone().tier:
            self._repositories.tiers.remove_for_user(user_id)
        else:
            self._repositories.tiers.save_for_user(
                user_id, tier, self._clock.now(), admin.id
            )
        return self._status(user_id)

    def tiers_for(self, user_ids: Sequence[UUID]) -> dict[UUID, Tier]:
        """Say which Tier each of many Users has, in two queries.

        Args:
            user_ids: The Users.

        Returns:
            Each User's Tier, by their ID.
        """
        return tiers_for_users(self._repositories, user_ids)

    def _status(self, user_id: UUID) -> UserTierStatus:
        """Work out a User's Tier status, without checking they exist.

        Args:
            user_id: The User.

        Returns:
            Their Tier status.
        """
        own = self._repositories.tiers.list_for_users([user_id]).get(user_id)
        return tier_status(self.for_everyone().tier, own)

    def _require_user(self, user_id: UUID) -> None:
        """Make sure a User exists.

        Args:
            user_id: The User.

        Raises:
            UserNotFoundError: If there is no such User.
        """
        if self._repositories.users.get(user_id) is None:
            raise UserNotFoundError(user_id)
