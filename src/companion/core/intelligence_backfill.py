import logging
from uuid import UUID

from companion.core.curiosities import CURIOSITY_WAIT_AGAIN_BY_DIRECTNESS
from companion.core.formulation_curiosities import FormulationFollowUp
from companion.core.model_call_log import start_trace
from companion.core.models import (
    Conversation,
    Feature,
    PlatformSettings,
    TraceKind,
    UserSnapshot,
)
from companion.core.ports import Clock, Repositories
from companion.core.post_conversation import PostConversationProcessor
from companion.core.user_snapshot import UserSnapshotLoader

logger = logging.getLogger(__name__)


class IntelligenceBackfill:
    """Runs the Intelligence Engine once on Conversations ended before it existed.

    Migration 0136 marked every Conversation already processed. On each tick,
    each User's oldest marked Conversation goes through Observations,
    Patterns and Formulations, as if it had just ended, and its mark is
    cleared. Nothing else from Conversation end runs again: the Day Summary,
    Memory Items, Life Threads, Curiosities, Move Outcomes and Portrait were
    kept when it really ended. Once a User has no marked Conversation left,
    their Formulation Curiosities are planned (code only, no model call), so
    a Formulation ready to share is waiting for the next Check-in. With no
    marked Conversation left anywhere, it does nothing.
    """

    def __init__(
        self,
        repositories: Repositories,
        user_snapshots: UserSnapshotLoader,
        post_conversation: PostConversationProcessor,
        clock: Clock,
    ) -> None:
        """Set up the backfill.

        Args:
            repositories: Where Conversations, Formulations and Curiosities
                are stored.
            user_snapshots: Reads each User and their Features.
            post_conversation: Runs the Intelligence Engine on a
                Conversation's messages.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._user_snapshots = user_snapshots
        self._post_conversation = post_conversation
        self._formulation_follow_up = FormulationFollowUp(repositories, clock)

    def run_next(self, settings: PlatformSettings) -> None:
        """Backfill each User's oldest marked Conversation, then share where done.

        A Conversation whose backfill fails is logged and not tried again,
        so nothing is ever added twice; the other Users still go ahead.

        Args:
            settings: The platform settings, read once for the tick.
        """
        conversations = self._repositories.conversations
        backfilled: dict[UUID, UserSnapshot] = {}
        for conversation in conversations.list_next_to_backfill():
            snapshot = self._backfill(conversation, settings)
            if snapshot is not None:
                backfilled[conversation.user_id] = snapshot
        if not backfilled:
            return
        still_awaiting = conversations.users_awaiting_backfill()
        for user_id, snapshot in backfilled.items():
            if user_id not in still_awaiting:
                self._plan_formulation_curiosities(snapshot)

    def _backfill(
        self, conversation: Conversation, settings: PlatformSettings
    ) -> UserSnapshot | None:
        """Clear one Conversation's mark, then learn from its messages.

        Args:
            conversation: The Conversation to learn from.
            settings: The platform settings, read once for the tick.

        Returns:
            Its User; None when the User is gone or the backfill failed.
        """
        self._repositories.conversations.mark_backfilled(conversation.id)
        try:
            snapshot = self._user_snapshots.find(
                conversation.user_id,
                settings,
                start_trace(TraceKind.CONVERSATION_END),
            )
            if snapshot is None:
                return None
            messages = self._repositories.conversations.list_messages(conversation.id)
            if messages:
                self._post_conversation.learn_from(snapshot, messages)
            return snapshot
        except Exception:
            logger.exception("Could not backfill a Conversation")
            return None

    def _plan_formulation_curiosities(self, snapshot: UserSnapshot) -> None:
        """Plan a User's Formulation Curiosities, logging a failure instead of raising.

        Args:
            snapshot: The User whose backfill is done.
        """
        if not snapshot.works(Feature.CURIOSITIES):
            return
        try:
            follow_up = self._formulation_follow_up
            follow_up.follow_up(
                snapshot,
                follow_up.load(snapshot.user.id),
                {},
                snapshot.settings.get(
                    CURIOSITY_WAIT_AGAIN_BY_DIRECTNESS[snapshot.user.directness]
                ),
            )
        except Exception:
            logger.exception("Could not plan Formulation Curiosities after backfill")
