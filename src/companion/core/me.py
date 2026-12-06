from dataclasses import dataclass

from companion.core.features import FeatureService
from companion.core.models import Feature, Tier, User
from companion.core.tiers import TierService


@dataclass(frozen=True)
class Me:
    """The signed-in User as the Dashboard shows them.

    Attributes:
        user: The User.
        photo_viewing_available: Whether the Admin side allows Photo Viewing
            for them.
        personal_stickers_available: Whether Personal Stickers works for
            them; they have no switch of their own.
        tier: Their Tier.
    """

    user: User
    photo_viewing_available: bool
    personal_stickers_available: bool
    tier: Tier


class MeService:
    """Describes the signed-in User, with which of their Features work."""

    def __init__(self, features: FeatureService, tiers: TierService) -> None:
        """Set up the service.

        Args:
            features: Says which Features are available for the User.
            tiers: Says which Tier the User has.
        """
        self._features = features
        self._tiers = tiers

    def describe(self, user: User) -> Me:
        """Describe a User, with which of their Features are available.

        Args:
            user: The User.

        Returns:
            The User with their Feature availability and Tier.
        """
        return Me(
            user=user,
            photo_viewing_available=self._features.available_for(
                user.id, Feature.PHOTO_VIEWING
            ),
            personal_stickers_available=self._features.works_for(
                user.id, Feature.PERSONAL_STICKERS
            ),
            tier=self._tiers.status_for(user.id).tier,
        )
