"""Journey memory: Zeph remembers what happened on a Journey (ADR-0051).

The Journey check updates it before planning, from the User's latest
message: a question answered, words that fit the Formulation or don't, how
offered knowledge landed, a sharper Scope. Every quote is kept only when it
is the User's own words, word for word. The Understand Stage Planner keeps
the question it plans, queued; once the reply was sent, an asked question
is marked asked and the knowledge the reply offered is logged.
"""

import logging
from collections.abc import Sequence
from datetime import datetime
from functools import partial
from uuid import UUID, uuid4

from companion.core.journey_evidence import evidence_context_for
from companion.core.journey_memory_rules import (
    MemoryUpdates,
    NumberedMemory,
    answer_question,
    mark_asked,
    number_memory,
    planned_question,
)
from companion.core.models import (
    ConversationMessage,
    Formulation,
    HowItLanded,
    JourneyQuestion,
    JourneyStepName,
    KnowledgeLookup,
    KnowledgeOffered,
    MatchingWords,
    StagePlanForm,
    UserSnapshot,
)
from companion.core.platform_settings import JOURNEY_EVIDENCE_CONTEXT_MESSAGES
from companion.core.ports import Clock, Repositories
from companion.core.undo_log import UndoLog

logger = logging.getLogger(__name__)


class JourneyMemoryKeeper:
    """Reads and keeps each Journey's memory."""

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the keeper.

        Args:
            repositories: Where Journey memory and Formulations are stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def read(self, journey_id: UUID) -> NumberedMemory:
        """Read a Journey's memory, numbered for a model to name its parts.

        Args:
            journey_id: The Journey.

        Returns:
            The memory with its open questions and knowledge offered numbered.
        """
        return number_memory(self._repositories.journey_memory.read(journey_id))

    def apply_updates(
        self,
        snapshot: UserSnapshot,
        journey_id: UUID,
        formulation: Formulation,
        updates: MemoryUpdates,
        numbered: NumberedMemory,
        messages: Sequence[ConversationMessage],
        undo_log: UndoLog,
    ) -> bool:
        """Apply the Journey check's memory updates, under the word-for-word rule.

        An answer or words whose quote none of the User's messages holds
        word for word, a question or knowledge number not listed, and
        words already kept are left out.

        Args:
            snapshot: The User.
            journey_id: The Journey.
            formulation: Its Formulation.
            updates: What the check said changes.
            numbered: The memory as the check saw it.
            messages: The recent messages, oldest first.
            undo_log: Puts the memory back as it was if the reply is dropped.

        Returns:
            Whether an answer to a Journey question or new words that speak
            to the possible reason were kept, so their message is on the
            Journey.
        """
        now = self._clock.now()
        size = snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES)
        answered_any = False
        store = self._repositories.journey_memory
        for answered in updates.answered:
            question = numbered.questions.get(answered.number)
            context = evidence_context_for(messages, answered.quote, None, size)
            if question is None or context is None:
                logger.warning("Refused a Journey question's answer")
                continue
            self._save_question(
                answer_question(question, answered.quote, context, now),
                question,
                undo_log,
            )
            answered_any = True
        kept_quotes = {item.quote for item in numbered.memory.words}
        new_words = []
        for said in updates.words:
            context = evidence_context_for(messages, said.quote, None, size)
            if context is None or said.quote in kept_quotes:
                continue
            kept_quotes.add(said.quote)
            new_words.append(
                MatchingWords(
                    id=uuid4(),
                    user_id=snapshot.user.id,
                    journey_id=journey_id,
                    quote=said.quote,
                    context=context,
                    fit=said.fit,
                    part=said.part,
                    kept_at=now,
                )
            )
        store.add_words(new_words)
        undo_log.add(lambda: store.delete_words([item.id for item in new_words]))
        for landed in updates.landed:
            offered = numbered.offered.get(landed.number)
            if offered is not None:
                store.set_landed(offered.id, landed.landed)
                undo_log.add(partial(store.set_landed, offered.id, offered.landed))
        if updates.scope and updates.scope != formulation.scope:
            formulations = self._repositories.formulations
            formulations.set_scope(formulation.id, updates.scope, now)
            undo_log.add(
                lambda: formulations.set_scope(
                    formulation.id, formulation.scope, formulation.updated_at
                )
            )
        return answered_any or bool(new_words)

    def keep_planned_question(
        self,
        snapshot: UserSnapshot,
        journey_id: UUID,
        state: JourneyStepName,
        form: StagePlanForm,
        numbered: NumberedMemory,
        undo_log: UndoLog,
    ) -> UUID | None:
        """Keep the question a plan made, before its reply is sent.

        Args:
            snapshot: The User.
            journey_id: The Journey.
            state: The Journey's state.
            form: The Stage Planner's form.
            numbered: The memory as the planner saw it.
            undo_log: Puts the question back as it was if the reply is
                dropped.

        Returns:
            The kept question's ID when this reply asks it, so it can be
            marked asked once sent; None otherwise.
        """
        question = planned_question(
            form,
            numbered,
            snapshot.user.id,
            journey_id,
            state,
            self._clock.now(),
        )
        if question is None:
            return None
        before = next(
            (item for item in numbered.memory.questions if item.id == question.id),
            None,
        )
        self._save_question(question, before, undo_log)
        return question.id if form.question_now else None

    def _save_question(
        self,
        question: JourneyQuestion,
        before: JourneyQuestion | None,
        undo_log: UndoLog,
    ) -> None:
        """Save a Journey question, to be put back if the reply is dropped.

        Args:
            question: The question as it should be stored.
            before: The question as it was stored; None for a new one.
            undo_log: Puts it back as it was, or deletes a new one, if the
                reply is dropped.
        """
        store = self._repositories.journey_memory
        store.save_question(question)
        if before is None:
            undo_log.add(lambda: store.delete_question(question.id))
        else:
            undo_log.add(lambda: store.save_question(before))

    def record_sent(
        self,
        snapshot: UserSnapshot,
        journey_id: UUID,
        form: StagePlanForm,
        knowledge: KnowledgeLookup | None,
        now: datetime,
    ) -> None:
        """Keep what a sent reply asked and offered.

        Args:
            snapshot: The User the reply went to.
            journey_id: The Journey it worked on.
            form: The saved form the reply was planned from.
            knowledge: The knowledge whose point the reply made; None for
                none.
            now: When the reply was sent.
        """
        store = self._repositories.journey_memory
        if form.question_id is not None:
            question = next(
                (
                    item
                    for item in store.read(journey_id).questions
                    if item.id == form.question_id
                ),
                None,
            )
            if question is not None:
                store.save_question(mark_asked(question, now))
        if knowledge is None or not knowledge.point:
            return
        store.add_offered(
            [
                KnowledgeOffered(
                    id=uuid4(),
                    user_id=snapshot.user.id,
                    journey_id=journey_id,
                    knowledge_version_id=entry.version_id,
                    name=entry.name,
                    said=knowledge.point,
                    landed=HowItLanded.NO_REACTION,
                    offered_at=now,
                )
                for entry in knowledge.entries
            ]
        )
