import logging
import threading
from functools import partial
from uuid import UUID

from companion.core.curiosities import wait_before_asking_again
from companion.core.formulation_curiosities import FormulationFollowUp
from companion.core.formulations import FormulationKeeper
from companion.core.model_call_log import start_trace
from companion.core.models import (
    Conversation,
    Feature,
    FormulationReaction,
    PlatformSettings,
    TraceKind,
    UserSnapshot,
)
from companion.core.ports import Repositories, UserWorkQueue
from companion.core.post_conversation import PostConversationProcessor
from companion.core.user_snapshot import UserSnapshotLoader

logger = logging.getLogger(__name__)


class IntelligenceBackfill:
    """Runs the Intelligence Engine once on Conversations ended before it existed.

    Migrations 0136 and 0137 marked the Conversations to learn from. Each
    User still awaiting the backfill gets one piece of background work that
    goes through all their marked Conversations, oldest first, with no wait
    between them; Users run side by side. Each Conversation gets
    Observations and Patterns only. After the last one, the User's
    Formulations are written once from all the evidence and their
    Formulation Curiosities are planned (code only), so a Formulation ready
    to share waits for the next Check-in. Nothing else from Conversation end
    runs again: the Day Summary, Memory Items, Life Threads, Curiosities,
    Move Outcomes and Portrait were kept when it really ended.

    A Conversation's mark is cleared only after its work, and the last one's
    only after the Formulations and the share step, so a restart loses
    nothing: the next start takes it again, skipping the Observation step
    when its Observations are already saved.
    """

    def __init__(
        self,
        repositories: Repositories,
        user_snapshots: UserSnapshotLoader,
        post_conversation: PostConversationProcessor,
        formulation_keeper: FormulationKeeper,
        formulation_follow_up: FormulationFollowUp,
        work_queue: UserWorkQueue,
    ) -> None:
        """Set up the backfill.

        Args:
            repositories: Where Conversations and Observations are stored.
            user_snapshots: Reads each User and their Features.
            post_conversation: Writes a Conversation's Observations and
                links them to Patterns.
            formulation_keeper: Writes and updates the User's Formulations.
            formulation_follow_up: Plans the Curiosities that share and
                explore a User's Formulations.
            work_queue: Runs each User's backfill in the background.
        """
        self._repositories = repositories
        self._user_snapshots = user_snapshots
        self._post_conversation = post_conversation
        self._formulation_keeper = formulation_keeper
        self._formulation_follow_up = formulation_follow_up
        self._work_queue = work_queue
        self._queued_users: set[UUID] = set()
        self._queued_users_lock = threading.Lock()

    def start(self, settings: PlatformSettings) -> set[UUID]:
        """Queue the backfill of each User awaiting it and not queued yet.

        Args:
            settings: The platform settings, read once for the tick.

        Returns:
            The Users with a Conversation still awaiting the backfill, whose
            ended Conversations must wait.
        """
        awaiting = self._repositories.conversations.users_awaiting_backfill()
        with self._queued_users_lock:
            to_queue = awaiting - self._queued_users
            self._queued_users |= to_queue
        for user_id in to_queue:
            self._work_queue.add(
                f"backfill:{user_id}", partial(self._backfill_user, user_id, settings)
            )
        return awaiting

    def _backfill_user(self, user_id: UUID, settings: PlatformSettings) -> None:
        """Backfill all of a User's marked Conversations, then their Formulations.

        Args:
            user_id: The User's ID.
            settings: The platform settings read when the work was queued.
        """
        conversations = self._repositories.conversations
        try:
            snapshot = self._find_user(user_id, settings)
            to_backfill = conversations.list_to_backfill(user_id)
            if not to_backfill:
                return
            *earlier, last = to_backfill
            for conversation in earlier:
                self._learn_from(snapshot, conversation)
                conversations.mark_backfilled(conversation.id)
            self._learn_from(snapshot, last)
            if snapshot is not None:
                self._keep_formulations(snapshot)
                self._plan_formulation_curiosities(snapshot)
            conversations.mark_backfilled(last.id)
        finally:
            with self._queued_users_lock:
                self._queued_users.discard(user_id)

    def _find_user(
        self, user_id: UUID, settings: PlatformSettings
    ) -> UserSnapshot | None:
        """Read a User and their Features for the backfill.

        Args:
            user_id: The User's ID.
            settings: The platform settings.

        Returns:
            The User; None when they are gone.
        """
        return self._user_snapshots.find(
            user_id, settings, start_trace(TraceKind.CONVERSATION_END)
        )

    def _learn_from(
        self, snapshot: UserSnapshot | None, conversation: Conversation
    ) -> None:
        """Write one Conversation's Observations and Patterns, logging a failure.

        Skipped when the User is gone or its Observations are already saved.

        Args:
            snapshot: The User whose Conversation it was; None when gone.
            conversation: The Conversation to learn from.
        """
        if snapshot is None:
            return
        try:
            if self._repositories.observations.exist_for_conversation(conversation.id):
                return
            messages = self._repositories.conversations.list_messages(conversation.id)
            if messages:
                self._post_conversation.learn_observations_and_patterns(
                    snapshot, messages
                )
        except Exception:
            logger.exception("Could not backfill a Conversation")

    def _keep_formulations(self, snapshot: UserSnapshot) -> None:
        """Write the User's Formulations from all their evidence, logging a failure.

        Args:
            snapshot: The User whose backfill is done.
        """
        try:
            self._formulation_keeper.keep_all_for(snapshot)
        except Exception:
            logger.exception("Could not keep Formulations after backfill")

    def _plan_formulation_curiosities(self, snapshot: UserSnapshot) -> None:
        """Plan a User's Formulation Curiosities, logging a failure instead of raising.

        Args:
            snapshot: The User whose backfill is done.
        """
        if not snapshot.works(Feature.CURIOSITIES):
            return
        no_reactions: dict[UUID, FormulationReaction] = {}
        try:
            follow_up = self._formulation_follow_up
            follow_up.follow_up(
                snapshot,
                follow_up.load(snapshot.user.id),
                no_reactions,
                wait_before_asking_again(snapshot),
            )
        except Exception:
            logger.exception("Could not plan Formulation Curiosities after backfill")
