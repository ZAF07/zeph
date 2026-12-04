import logging
from uuid import UUID

from companion.core.curiosities import wait_before_asking_again
from companion.core.formulation_curiosities import FormulationFollowUp
from companion.core.model_call_log import start_trace
from companion.core.models import (
    Conversation,
    Feature,
    FormulationReaction,
    PlatformSettings,
    TraceKind,
    UserSnapshot,
)
from companion.core.ports import Repositories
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
        formulation_follow_up: FormulationFollowUp,
    ) -> None:
        """Set up the backfill.

        Args:
            repositories: Where Conversations are stored.
            user_snapshots: Reads each User and their Features.
            post_conversation: Runs the Intelligence Engine on a
                Conversation's messages.
            formulation_follow_up: Plans the Curiosities that share and
                explore a User's Formulations.
        """
        self._repositories = repositories
        self._user_snapshots = user_snapshots
        self._post_conversation = post_conversation
        self._formulation_follow_up = formulation_follow_up

    def run_next(self, settings: PlatformSettings) -> set[UUID]:
        """Backfill each User's oldest marked Conversation, then share where done.

        A Conversation whose backfill fails is logged and not tried again,
        so nothing is ever added twice; the other Users still go ahead. A
        User whose last marked Conversation was taken this tick has their
        Formulation Curiosities planned, even when its backfill failed.

        Args:
            settings: The platform settings, read once for the tick.

        Returns:
            The Users with a Conversation still awaiting the backfill, whose
            ended Conversations must wait.
        """
        conversations = self._repositories.conversations
        taken = conversations.list_next_to_backfill()
        if not taken:
            return set()
        for conversation in taken:
            self._backfill(conversation, settings)
        still_awaiting = conversations.users_awaiting_backfill()
        for conversation in taken:
            if conversation.user_id not in still_awaiting:
                self._plan_formulation_curiosities(conversation.user_id, settings)
        return still_awaiting

    def _find_user(
        self, user_id: UUID, settings: PlatformSettings
    ) -> UserSnapshot | None:
        """Read a User and their Features for the backfill.

        Args:
            user_id: The User's ID.
            settings: The platform settings, read once for the tick.

        Returns:
            The User; None when they are gone.
        """
        return self._user_snapshots.find(
            user_id, settings, start_trace(TraceKind.CONVERSATION_END)
        )

    def _backfill(self, conversation: Conversation, settings: PlatformSettings) -> None:
        """Clear one Conversation's mark, then learn from its messages.

        A failure is logged, not raised.

        Args:
            conversation: The Conversation to learn from.
            settings: The platform settings, read once for the tick.
        """
        self._repositories.conversations.mark_backfilled(conversation.id)
        try:
            snapshot = self._find_user(conversation.user_id, settings)
            if snapshot is None:
                return
            messages = self._repositories.conversations.list_messages(conversation.id)
            if messages:
                self._post_conversation.learn_from(snapshot, messages)
        except Exception:
            logger.exception("Could not backfill a Conversation")

    def _plan_formulation_curiosities(
        self, user_id: UUID, settings: PlatformSettings
    ) -> None:
        """Plan a User's Formulation Curiosities, logging a failure instead of raising.

        Args:
            user_id: The User whose backfill is done.
            settings: The platform settings, read once for the tick.
        """
        no_reactions: dict[UUID, FormulationReaction] = {}
        try:
            snapshot = self._find_user(user_id, settings)
            if snapshot is None or not snapshot.works(Feature.CURIOSITIES):
                return
            follow_up = self._formulation_follow_up
            follow_up.follow_up(
                snapshot,
                follow_up.load(user_id),
                no_reactions,
                wait_before_asking_again(snapshot),
            )
        except Exception:
            logger.exception("Could not plan Formulation Curiosities after backfill")
