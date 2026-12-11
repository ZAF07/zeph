import logging

from companion.core.check_ins import CheckInService
from companion.core.intelligence_backfill import IntelligenceBackfill
from companion.core.journey_follow_ups import JourneyFollowUps
from companion.core.message_retention import MessageRetention
from companion.core.named_time_sends import NamedTimeSends
from companion.core.platform_settings import CONVERSATION_QUIET_GAP
from companion.core.ports import Clock, Repositories
from companion.core.post_conversation import PostConversationProcessor
from companion.core.user_data import UserDataService
from companion.core.user_portrait import PortraitWriter

logger = logging.getLogger(__name__)


class ScheduledWork:
    """The work the scheduler runs on every tick."""

    def __init__(
        self,
        repositories: Repositories,
        post_conversation: PostConversationProcessor,
        intelligence_backfill: IntelligenceBackfill,
        portrait_writer: PortraitWriter,
        check_ins: CheckInService,
        message_retention: MessageRetention,
        user_data: UserDataService,
        clock: Clock,
        journey_follow_ups: JourneyFollowUps,
        named_time_sends: NamedTimeSends,
    ) -> None:
        """Set up the work.

        Args:
            repositories: Where Conversations and settings are stored.
            post_conversation: Processes each ended Conversation.
            intelligence_backfill: Runs the Intelligence Engine once on the
                Conversations ended before it existed.
            portrait_writer: Rewrites the User Portraits a deletion asked
                for.
            check_ins: Sends the Check-ins that are due.
            message_retention: Deletes messages older than the retention
                period.
            user_data: Deletes the auth accounts still to delete.
            clock: Tells the current time.
            journey_follow_ups: Sends the Journey Follow-ups whose agreed
                time has come, before any Check-in.
            named_time_sends: Sends the Promised Topics whose named time has
                come, before the Journey Follow-ups.
        """
        self._repositories = repositories
        self._post_conversation = post_conversation
        self._intelligence_backfill = intelligence_backfill
        self._portrait_writer = portrait_writer
        self._check_ins = check_ins
        self._message_retention = message_retention
        self._user_data = user_data
        self._clock = clock
        self._journey_follow_ups = journey_follow_ups
        self._named_time_sends = named_time_sends

    def tick(self) -> None:
        """End quiet Conversations and rests; Portraits, Follow-ups, Check-ins.

        Before the ended Conversations are processed, the one-time
        Intelligence backfill of each User awaiting it is queued, to run in the
        background. A User's ended Conversations wait until their backfill is
        done, so
        their Observations are always written oldest first. Old data is
        messages past the retention period and auth accounts still to delete.
        A Conversation whose processing fails, or an auth account whose
        deletion fails, is tried again on the next tick; the others still go
        ahead. Promised Topics and Leads a Check-in or named-time send raised
        with no reply in the reply window are settled first. Then Promised
        Topics whose named time has come go, then
        Journey Follow-ups, then Check-ins: a Check-in due soon after
        either is skipped. Journeys whose rest after a
        "no" or two brush-offs is over are made active again before the
        ended Conversations are processed, so Zeph never waits for the User
        to raise them. The platform settings are read once, at the start,
        for the whole tick; old data is tidied up last.
        """
        settings = self._repositories.platform_settings.load()
        conversations = self._repositories.conversations
        now = self._clock.now()
        conversations.end_quiet(
            quiet_since=now - settings.get(CONVERSATION_QUIET_GAP), ended_at=now
        )
        self._repositories.journeys.end_rests_over(now)
        awaiting_backfill = self._intelligence_backfill.start(settings)
        for conversation in conversations.list_ended_unprocessed():
            if conversation.user_id in awaiting_backfill:
                continue
            try:
                self._post_conversation.process(conversation, settings)
            except Exception:
                logger.exception("Could not process an ended Conversation")
        self._portrait_writer.rewrite_requested(settings)
        self._check_ins.settle_unanswered_openers(settings)
        self._named_time_sends.send_due(settings)
        self._journey_follow_ups.send_due(settings)
        self._check_ins.send_due(settings)
        self._message_retention.delete_expired(settings)
        self._user_data.delete_pending_auth_accounts()
