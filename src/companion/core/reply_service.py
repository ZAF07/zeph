import logging
from dataclasses import replace
from uuid import UUID

from companion.core.act_planner import ActStagePlanner, PlannedDirectAsk
from companion.core.casual_planner import CasualPlanner
from companion.core.conversation_director import ConversationDirector
from companion.core.conversations import ConversationService, ReplyPartlySentError
from companion.core.curiosities import CuriosityRaiser
from companion.core.direction_rules import drift_action
from companion.core.gap_match import GapMatcher
from companion.core.knowledge_retrieval import KnowledgeRetrieval
from companion.core.leads import describe_lead_for_stage_planner
from companion.core.life_threads import ThreadReminder
from companion.core.memory_retrieval import MemoryRetrieval, SavedMemory
from companion.core.model_call_log import ModelCallLog
from companion.core.models import (
    Direction,
    DirectionRecord,
    KnowledgeLookup,
    MessageToAnswer,
    StagePlan,
    Understanding,
    UserSnapshot,
)
from companion.core.move_outcomes import MoveOutcomeFinder
from companion.core.platform_settings import JOURNEY_DRIFT_LIMIT
from companion.core.promised_topics import describe_promised_topic_for_stage_planner
from companion.core.recent_messages import RecentMessages, RecentMessagesReader
from companion.core.reflect_planner import ReflectStagePlanner
from companion.core.reply_attempt import ReplyAttempt
from companion.core.reply_brief import ReplyBrief
from companion.core.reply_gate import ReplyGate, ReplyNeeded, Stopped
from companion.core.response_composition import ResponseComposer
from companion.core.stage_planner import (
    HeldBack,
    PlannedStage,
    describe_hold_back,
    held_back_note,
)
from companion.core.step_check import StepCheck
from companion.core.understand_planner import (
    UnderstandStagePlanner,
)
from companion.core.understanding import (
    UnderstandingService,
    newest_incoming_message_id,
)
from companion.core.woven_check_ins import (
    WovenCheckIns,
    format_woven_check_in_for_reply,
)

logger = logging.getLogger(__name__)


class ReplyService:
    """Answers a connected User's Message, one step after another (ADR-0009).

    The steps run in this order (ADR-0021): the ReplyGate applies the house
    rules left once the Message's texts are saved and checked, then the
    Recent Messages are read (every message from the last hours, across
    Conversations), which the Understanding, Director, Casual Planner and
    reply all see; then the Understanding reads what the User said, means,
    feels and wants, deciding nothing (it and the Director are shown the
    Journey gaps the User filled since their last message); then the
    Conversation Director picks what the reply is for and keeps a
    Direction record. An Understand, Reflect or Act Direction is planned by
    that stage's Stage Planner (told to pull the User back when the Director
    counted a Drift, or, past the limit, asking whether they want to go on
    now or another time), its reply composed and sent, and, when its
    form flagged the step, the Step Check judges the step before the next
    Message is handled. A Stage Planner that holds its Journey back (a
    valid "not now", or no move even when asked once more) turns the
    Direction Casual, the Journey held, and the Casual Planner plans the
    reply. While a Promised Topic waits, the Stage Planner is told and may
    hold its Journey back for it, and code puts the topic in the Casual
    plan. An Act Tier User's Direct ask is planned by the Act
    Stage Planner: what their choice does (a Formulation made at once, its
    Observation, a Journey) is worked out before the reply is written and
    kept once it is sent, with the Direction it leads the next reply to.
    Every other Direction goes on as follows. The Companion is
    reminded of the User's
    Life Threads the Message touches, lists the Curiosities whose day has
    come, finds the User's past Move Outcomes closest to the Message and
    lists the Journey next steps it may take, in order;
    then the Casual Plan
    decides what the User needs and which Moves to make, which User Memory
    matters, which Threads and Curiosities to bring up, which of the
    knowledge entries found for the Message by meaning and keyword fit and,
    when code allows a due Check-in, whether one of its Kinds fits; then that
    memory, any older Conversations the Understanding asked to look up and
    the knowledge entries the Casual Planner chose are recalled; then the reply
    is composed, in its strict priority order, a small check asks whether
    it brought up the Check-in it was offered, and it is delivered, and the
    Threads and Curiosities it brought up are marked raised and the Journey
    step it took is kept. Once the reply is sent, the Gap Match keeps a Gap
    note for each gap in a Journey the reply wasn't on that the User's
    latest texts filled. An Overwhelmed
    User is offered none of their Shared Photos back unless they asked for
    one.
    Every step reads the User from the same snapshot.
    """

    def __init__(
        self,
        reply_gate: ReplyGate,
        conversations: ConversationService,
        thread_reminder: ThreadReminder,
        curiosity_raiser: CuriosityRaiser,
        move_outcome_finder: MoveOutcomeFinder,
        understanding: UnderstandingService,
        director: ConversationDirector,
        casual_planner: CasualPlanner,
        memory_retrieval: MemoryRetrieval,
        knowledge_retrieval: KnowledgeRetrieval,
        response_composer: ResponseComposer,
        woven_check_ins: WovenCheckIns,
        recent_messages: RecentMessagesReader,
        model_call_log: ModelCallLog,
        gap_matcher: GapMatcher,
        understand_planner: UnderstandStagePlanner,
        reflect_planner: ReflectStagePlanner,
        act_planner: ActStagePlanner,
        step_check: StepCheck,
    ) -> None:
        """Set up the service.

        Args:
            reply_gate: Applies the house rules to each Message.
            conversations: Sends composed replies.
            thread_reminder: Finds the Life Threads each Message touches and
                marks those brought up.
            curiosity_raiser: Lists the Curiosities whose day has come and
                marks raised those the reply really asked.
            move_outcome_finder: Finds the User's past Move Outcomes that fit
                each Message.
            understanding: Reads each Message before the reply is planned.
            director: Picks what each reply is for, after the Understanding.
            casual_planner: Plans each casual reply.
            memory_retrieval: Reads the User Memory and picks out what the
                Casual Planner chose.
            knowledge_retrieval: Finds the knowledge entries the Casual Plan
                may choose from, and writes out those it chose.
            response_composer: Writes the Companion's reply.
            woven_check_ins: Says which Check-in Kinds the Casual Planner may
                weave in, and saves, checks and takes back the one it chose.
            recent_messages: Reads the messages every step of the reply sees.
            model_call_log: Records whether the Curiosity was really asked,
                on the Casual Plan's shape.
            gap_matcher: Shows the Understanding and Director the Journey
                gaps the User filled since their last message, and keeps
                Gap notes once each reply is sent.
            understand_planner: Plans each reply on an Understand Journey.
            reflect_planner: Plans each reply on a Reflect Journey.
            act_planner: Plans each reply on an Act Journey or a Direct ask.
            step_check: Judges a flagged step once its reply is sent.
        """
        self._reply_gate = reply_gate
        self._conversations = conversations
        self._thread_reminder = thread_reminder
        self._curiosity_raiser = curiosity_raiser
        self._move_outcome_finder = move_outcome_finder
        self._understanding = understanding
        self._director = director
        self._casual_planner = casual_planner
        self._memory_retrieval = memory_retrieval
        self._knowledge_retrieval = knowledge_retrieval
        self._response_composer = response_composer
        self._woven_check_ins = woven_check_ins
        self._recent_messages = recent_messages
        self._model_call_log = model_call_log
        self._gap_matcher = gap_matcher
        self._understand_planner = understand_planner
        self._reflect_planner = reflect_planner
        self._act_planner = act_planner
        self._step_check = step_check

    def handle(
        self, message: MessageToAnswer, snapshot: UserSnapshot, attempt: ReplyAttempt
    ) -> None:
        """Answer one screened Message: apply the house rules, then reply if needed.

        When the ReplyGate stops the reply nothing is composed. The house
        rules are skipped when an earlier try at the Message passed them. A
        failing step raises, so the caller can send its fallback message; so
        does a try a new text dropped before any of it was sent. A due
        Check-in the Casual Planner chose is offered to the reply as an optional
        extra. Every step that saves something before the reply is sent notes
        how to take it back in the try's undo log, so a dropped try leaves
        no trace. One the brought-up check finds the reply left out, or offered
        to a reply that fails or is dropped before any of it is sent, is
        taken back, so it stays due; once part of a reply that brought it up
        is sent, it counts as sent and is never woven in again.

        Args:
            message: The Message to answer, its texts already saved and
                checked by the Safeguard.
            snapshot: The User who sent it, read once as the reply starts.
            attempt: This try at the Message, which a new text may drop.

        Raises:
            ReplyDroppedError: If a new text dropped the try before any of
                the reply was sent.
        """
        gate_result = attempt.apply_house_rules(
            lambda: self._reply_gate.check(message, snapshot)
        )
        if isinstance(gate_result, Stopped):
            return
        saved_memory = self._memory_retrieval.read(snapshot)
        recent = self._recent_messages.read(snapshot, message.conversation_id)
        gaps_filled = self._gap_matcher.filled_since_last_message(
            snapshot, message.conversation_id
        )
        undo_log = attempt.undo_log
        understanding = self._understanding.understand(
            snapshot, recent, saved_memory.portrait, undo_log, gaps_filled
        )
        attempt.raise_if_dropped()
        direction = self._director.direct(
            snapshot, understanding, recent, undo_log, gaps_filled
        )
        attempt.raise_if_dropped()
        reminded = self._thread_reminder.remind(
            snapshot, message.conversation_id, understanding.form.means
        )
        if direction.direct_ask:
            planned_ask = self._act_planner.plan_direct_ask(
                snapshot,
                understanding,
                recent,
                saved_memory,
                direction.journey_id,
                reminded,
                self._knowledge_retrieval.candidates(
                    snapshot, message.conversation_id, understanding.form.means
                ),
            )
            self._reply_on_direct_ask(
                message,
                snapshot,
                attempt,
                gate_result,
                recent,
                saved_memory,
                understanding,
                planned_ask,
            )
            return
        held_journey_id = direction.held_journey_id
        held_because = ""
        due = self._curiosity_raiser.due(
            snapshot,
            message.conversation_id,
            understanding.form.overwhelmed,
        )
        stage_planner = self._stage_planners().get(direction.direction)
        if stage_planner is not None and direction.journey_id is not None:
            planned_stage = stage_planner.plan(
                snapshot,
                understanding,
                recent,
                saved_memory,
                direction.journey_id,
                reminded,
                undo_log,
                drift=drift_action(
                    direction, snapshot.settings.get(JOURNEY_DRIFT_LIMIT)
                ),
                director_reason=direction.reason,
                promised_topic=describe_promised_topic_for_stage_planner(due.promised),
                lead=(
                    ""
                    if direction.journey_id == direction.due_journey_id
                    else describe_lead_for_stage_planner(
                        self._curiosity_raiser.lead_of_chat(
                            due, message.conversation_id
                        )
                    )
                ),
            )
            if isinstance(planned_stage, HeldBack):
                held_because = self._hold_back(direction, planned_stage)
                held_journey_id = planned_stage.journey_id
            elif planned_stage is not None:
                self._reply_on_stage(
                    message,
                    snapshot,
                    attempt,
                    gate_result,
                    recent,
                    saved_memory,
                    understanding,
                    planned_stage,
                )
                return
        move_outcomes = self._move_outcome_finder.find(
            snapshot, message.conversation_id
        )
        planned = self._casual_planner.plan(
            snapshot,
            understanding,
            recent,
            saved_memory,
            reminded,
            due,
            move_outcomes,
            undo_log,
            self._woven_check_ins.kinds_to_offer(snapshot, understanding.form),
            knowledge_candidates=self._knowledge_retrieval.candidates(
                snapshot, message.conversation_id, understanding.form.means
            ),
            held_journey_id=held_journey_id,
            held_because=held_because,
        )
        plan = planned.casual_plan.form
        attempt.raise_if_dropped()
        memory = self._memory_retrieval.recall(
            snapshot,
            saved_memory,
            plan.memory_categories,
            understanding.form.look_up_past,
        )
        knowledge_point = self._knowledge_retrieval.recall_point(
            snapshot, plan.knowledge, understanding.form.overwhelmed
        )
        offered = (
            self._woven_check_ins.save(snapshot, planned.check_in)
            if planned.check_in is not None
            else None
        )
        brief = replace(
            planned.brief,
            knowledge_point=knowledge_point,
            woven_check_in=(
                format_woven_check_in_for_reply(offered.woven)
                if offered is not None
                else ""
            ),
            shared_photo_ids=(
                tuple(memory.shared_photo_ids) if planned.may_send_photo else ()
            ),
        )
        try:
            attempt.raise_if_dropped()
            reply = self._response_composer.compose(
                recent,
                snapshot,
                brief,
                memory=memory.text,
                data_deletion_note=gate_result.data_deletion_note,
            )
            if offered is not None and not self._woven_check_ins.was_brought_up(
                snapshot, offered.woven, reply.texts
            ):
                self._woven_check_ins.take_back(snapshot, offered)
                offered = None
            self._conversations.deliver_reply(
                message.user_id,
                message.conversation_id,
                message.chat_id,
                reply.parts,
                snapshot.settings,
                reply.sticker.id if reply.sticker else None,
                reply.shared_photo.id if reply.shared_photo else None,
                before_sending=attempt.start_sending,
                reaction=reply.reaction,
            )
        except ReplyPartlySentError:
            raise
        except Exception:
            if offered is not None:
                self._woven_check_ins.take_back(snapshot, offered)
            raise
        self._thread_reminder.mark_raised(message.conversation_id, plan.bring_up)
        self._curiosity_raiser.record_reaction(due, plan.curiosity_taken)
        curiosities_asked = self._curiosity_raiser.mark_asked(
            snapshot, message.conversation_id, plan.curiosities, reply.texts
        )
        self._curiosity_raiser.settle_promised_topic(
            due, plan.promised_topic, message.conversation_id
        )
        self._curiosity_raiser.settle_lead(
            due, plan.lead_choice, message.conversation_id
        )
        if planned.shape is not None and plan.curiosities:
            shape = replace(planned.shape, curiosity_asked=bool(curiosities_asked))
            if shape != planned.shape:
                self._model_call_log.record_casual_plan_shape(snapshot, shape)
        self._match_gaps(snapshot, message.conversation_id)

    def _match_gaps(self, snapshot: UserSnapshot, conversation_id: UUID) -> None:
        """Keep Gap notes for what the User just said, once the reply is sent.

        It runs on the User's line of replies, so their next Message waits
        for it. A failure is logged, never raised, since the reply is sent.

        Args:
            snapshot: The User who was just answered.
            conversation_id: The Conversation the reply was sent in.
        """
        try:
            self._gap_matcher.match(snapshot, conversation_id)
        except Exception:
            logger.exception("The Gap Match failed; keeping no Gap notes")

    def _reply_on_stage(
        self,
        message: MessageToAnswer,
        snapshot: UserSnapshot,
        attempt: ReplyAttempt,
        gate_result: ReplyNeeded,
        recent: RecentMessages,
        saved_memory: SavedMemory,
        understanding: Understanding,
        planned: PlannedStage,
    ) -> None:
        """Compose and send a reply a Stage Planner planned, then check its step.

        Args:
            message: The Message being answered.
            snapshot: The User who sent it.
            attempt: This try at the Message.
            gate_result: What the house rules let through.
            recent: The Recent Messages.
            saved_memory: The User's saved memory.
            understanding: The Understanding of the Message.
            planned: What the Stage Planner planned.

        Raises:
            ReplyDroppedError: If a new text dropped the try before any of
                the reply was sent.
        """
        self._compose_and_deliver(
            message,
            snapshot,
            attempt,
            gate_result,
            recent,
            saved_memory,
            understanding,
            planned.brief,
            planned.knowledge,
            voices_point=True,
        )
        self._stage_planners()[planned.brief.direction].record_after_reply(
            snapshot, message.conversation_id, planned
        )
        self._check_step(snapshot, message.conversation_id, planned.stage_plan)
        self._match_gaps(snapshot, message.conversation_id)

    def _reply_on_direct_ask(
        self,
        message: MessageToAnswer,
        snapshot: UserSnapshot,
        attempt: ReplyAttempt,
        gate_result: ReplyNeeded,
        recent: RecentMessages,
        saved_memory: SavedMemory,
        understanding: Understanding,
        planned: PlannedDirectAsk,
    ) -> None:
        """Compose and send a reply on a Direct ask, then keep what it did.

        Args:
            message: The Message being answered.
            snapshot: The User who sent it.
            attempt: This try at the Message.
            gate_result: What the house rules let through.
            recent: The Recent Messages.
            saved_memory: The User's saved memory.
            understanding: The Understanding of the Message.
            planned: What the Act Stage Planner planned.

        Raises:
            ReplyDroppedError: If a new text dropped the try before any of
                the reply was sent.
        """
        self._compose_and_deliver(
            message,
            snapshot,
            attempt,
            gate_result,
            recent,
            saved_memory,
            understanding,
            planned.brief,
            planned.knowledge,
            voices_point=False,
        )
        self._act_planner.record_direct_ask(
            snapshot,
            message.conversation_id,
            newest_incoming_message_id(recent.messages),
            planned,
        )
        self._match_gaps(snapshot, message.conversation_id)

    def _compose_and_deliver(
        self,
        message: MessageToAnswer,
        snapshot: UserSnapshot,
        attempt: ReplyAttempt,
        gate_result: ReplyNeeded,
        recent: RecentMessages,
        saved_memory: SavedMemory,
        understanding: Understanding,
        brief: ReplyBrief,
        knowledge: KnowledgeLookup | None,
        voices_point: bool,
    ) -> None:
        """Recall what a Stage Planner's reply uses, then compose and send it.

        A Journey reply gets its planner's knowledge point; only a Direct
        ask still gets raw entries, since its reply offers the practices
        picked as they are.

        Args:
            message: The Message being answered.
            snapshot: The User who sent it.
            attempt: This try at the Message.
            gate_result: What the house rules let through.
            recent: The Recent Messages.
            saved_memory: The User's saved memory.
            understanding: The Understanding of the Message.
            brief: The planner's Reply Brief.
            knowledge: The Knowledge entries it picked; None for none.
            voices_point: Whether the reply voices the planner's knowledge
                point rather than the raw entries.

        Raises:
            ReplyDroppedError: If a new text dropped the try before any of
                the reply was sent.
        """
        memory = self._memory_retrieval.recall(
            snapshot, saved_memory, [], understanding.form.look_up_past
        )
        if voices_point:
            brief = replace(
                brief,
                knowledge_point=self._knowledge_retrieval.recall_point(
                    snapshot, knowledge, understanding.form.overwhelmed
                ),
            )
        else:
            brief = replace(
                brief, knowledge=self._knowledge_retrieval.recall(snapshot, knowledge)
            )
        attempt.raise_if_dropped()
        reply = self._response_composer.compose(
            recent,
            snapshot,
            brief,
            memory=memory.text,
            data_deletion_note=gate_result.data_deletion_note,
        )
        self._conversations.deliver_reply(
            message.user_id,
            message.conversation_id,
            message.chat_id,
            reply.parts,
            snapshot.settings,
            reply.sticker.id if reply.sticker else None,
            None,
            before_sending=attempt.start_sending,
            reaction=reply.reaction,
        )

    def _hold_back(self, direction: DirectionRecord, held_back: HeldBack) -> str:
        """Turn the reply Casual after its Stage Planner held its Journey back.

        Args:
            direction: The reply's Direction record, on the Journey's stage.
            held_back: What the planner held back, and why.

        Returns:
            Why it was held back, with the Director's reason, for the Casual
            Planner's Held Journey note.
        """
        self._director.hold_back(direction, held_back.not_now_reason)
        logger.info(
            "Stage Planner held Journey %s back (%s); Director's reason: %s",
            held_back.journey_id,
            describe_hold_back(held_back.not_now_reason),
            direction.reason,
        )
        return held_back_note(held_back, direction.reason)

    def _stage_planners(
        self,
    ) -> dict[
        Direction, UnderstandStagePlanner | ReflectStagePlanner | ActStagePlanner
    ]:
        """List the Stage Planner that plans each stage Direction.

        Returns:
            The planner for each Direction a Stage Planner plans.
        """
        return {
            Direction.UNDERSTAND: self._understand_planner,
            Direction.REFLECT: self._reflect_planner,
            Direction.ACT: self._act_planner,
        }

    def _check_step(
        self, snapshot: UserSnapshot, conversation_id: UUID, stage_plan: StagePlan
    ) -> None:
        """Run the Step Check on a sent reply's form, logging a failure.

        The reply is already sent, so a failure never reaches the User.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            stage_plan: The Stage Planner's form for the reply.
        """
        try:
            self._step_check.check(snapshot, conversation_id, stage_plan)
        except Exception:
            logger.exception("The Step Check failed")
