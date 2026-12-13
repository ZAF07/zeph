"""The Journey check: moves an Understand Journey's state before planning (ADR-0051).

On every Understand turn, before the Understand Stage Planner, one model
call reads the User's latest message with the Journey's state, its
Admin-written Exit criteria, the Formulation, what they said so far and the
recent messages, and says whether the state changes. Code applies it, only
when its quote is the User's own words, word for word: Get context moves to
Share; at Share their yes means this turn's reply says the possible reason
(Share is reached once it was sent); Explore it together ends Aware,
Revised (it stays in Explore it together), Rejected or Inconclusive (the
planner rests it once the reply saying so was sent). The planner then
plans from the new state on the same turn.

The same answer updates the Journey's memory (`core/journey_memory.py`):
questions answered, words that fit or don't, how offered knowledge landed
and a sharper Scope, each quote kept only when it is word for word theirs.

The planner depends on the `JourneyChecker` port, not on this class.
"""

import logging
from dataclasses import dataclass, replace
from functools import partial
from typing import Protocol
from uuid import UUID

from companion.core.formulation_revision import FormulationReviser
from companion.core.formulations import FormulationKeeper
from companion.core.journey_check_rules import (
    JourneyCheckVerdict,
    StateChange,
    describe_for_journey_check,
    read_journey_check,
)
from companion.core.journey_evidence import evidence_context_for
from companion.core.journey_memory import JourneyMemoryKeeper
from companion.core.journey_memory_rules import NumberedMemory
from companion.core.journey_rules import next_step
from companion.core.journeys import StageJourneyMaker
from companion.core.models import (
    ChatLine,
    ChatRole,
    EvidenceContext,
    Formulation,
    Journey,
    JourneyStepName,
    ModelStep,
    TheirYes,
    UserSnapshot,
)
from companion.core.platform_settings import (
    JOURNEY_CHECK_MODEL,
    JOURNEY_CHECK_PROMPT,
    JOURNEY_CHECK_THINKING,
    JOURNEY_EVIDENCE_CONTEXT_MESSAGES,
    thinking_to_use,
)
from companion.core.ports import Clock, Repositories
from companion.core.recent_messages import RecentMessages
from companion.core.understand_states import aware, ready_to_share, rejected
from companion.core.undo_log import UndoLog
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class JourneyCheckOutcome:
    """What the Journey check left for the planner.

    Attributes:
        journey_id: The Understand Journey to plan on: the new Formulation's
            after a revise into a new one, the same one otherwise.
        their_yes: Their yes at Share, so this turn's reply says the
            possible reason; None otherwise.
        left_inconclusive: Whether the check judged the Journey
            Inconclusive, so this turn's reply says so plainly and leaves
            it; the Journey rests once that reply was sent.
        unsure_words: Their words showing they are still unsure, when the
            Journey was left Inconclusive on a quote; "" otherwise.
        spoke_to_it: Whether their message spoke to the Journey: the check
            kept an answer or words from it, or moved the state on their
            words. Such a message is never a Drift.
    """

    journey_id: UUID
    their_yes: TheirYes | None = None
    left_inconclusive: bool = False
    unsure_words: str = ""
    spoke_to_it: bool = False


class JourneyChecker(Protocol):
    """The port the Understand Stage Planner moves a Journey's state through."""

    def check(
        self,
        snapshot: UserSnapshot,
        recent: RecentMessages,
        journey: Journey,
        formulation: Formulation,
        undo_log: UndoLog,
    ) -> JourneyCheckOutcome:
        """Judge the User's latest message and apply any state change.

        Args:
            snapshot: The User being answered.
            recent: The Recent Messages, ending with their latest message.
            journey: The open Understand Journey.
            formulation: Its Formulation.
            undo_log: Puts back what it saves if the reply is dropped.

        Returns:
            The Journey to plan on and any yes to hearing the possible reason.
        """
        ...


def ask_journey_check_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Journey check's model call.

    Args:
        chat_model: Checks the state and records the tokens used.
        snapshot: The User being answered.
        description: What the Journey check is given.

    Returns:
        The model's answer, not yet read.
    """
    settings = snapshot.settings
    return chat_model.generate(
        snapshot=snapshot,
        step=ModelStep.JOURNEY_CHECK,
        model=settings.get(JOURNEY_CHECK_MODEL),
        thinking=thinking_to_use(settings, JOURNEY_CHECK_MODEL, JOURNEY_CHECK_THINKING),
        instructions=settings.get(JOURNEY_CHECK_PROMPT),
        history=[ChatLine(role=ChatRole.USER, text=description)],
    )


class JourneyCheck:
    """Judges an Understand Journey's state before planning, and applies it."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
        formulation_keeper: FormulationKeeper,
        journey_maker: StageJourneyMaker,
    ) -> None:
        """Set up the Journey check.

        Args:
            repositories: Where Journeys and Formulations are stored.
            chat_model: Judges the state and records the tokens used.
            clock: Tells the current time.
            formulation_keeper: Rewrites a Formulation the User revised.
            journey_maker: Makes the Reflect Journey once they are Aware.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._reviser = FormulationReviser(repositories, formulation_keeper, clock)
        self._journey_maker = journey_maker
        self._memory = JourneyMemoryKeeper(repositories, clock)

    def check(
        self,
        snapshot: UserSnapshot,
        recent: RecentMessages,
        journey: Journey,
        formulation: Formulation,
        undo_log: UndoLog,
    ) -> JourneyCheckOutcome:
        """Judge the User's latest message and apply any state change.

        A failed call, an unreadable answer or a change the state doesn't
        allow changes nothing. The memory updates are applied first, each
        under the word-for-word rule; then the state change, unless its
        quote is in none of their messages word for word. Everything it
        saves is put back as it was if the reply is dropped.

        Args:
            snapshot: The User being answered.
            recent: The Recent Messages, ending with their latest message.
            journey: The open Understand Journey.
            formulation: Its Formulation.
            undo_log: Puts back what it saves if the reply is dropped.

        Returns:
            The Journey to plan on, any yes to hearing the possible reason,
            and whether their message spoke to the Journey.
        """
        unchanged = JourneyCheckOutcome(journey_id=journey.id)
        step = next_step(journey)
        if step is None or step.step == JourneyStepName.AWARE:
            return unchanged
        numbered = self._memory.read(journey.id)
        verdict = self._ask(snapshot, journey, step.step, formulation, recent, numbered)
        if verdict is None:
            return unchanged
        kept = self._memory.apply_updates(
            snapshot,
            journey.id,
            formulation,
            verdict.memory_updates,
            numbered,
            recent.messages,
            undo_log,
        )
        if verdict.state_change == StateChange.NONE:
            return replace(unchanged, spoke_to_it=kept)
        context = evidence_context_for(
            recent.messages,
            verdict.quote,
            verdict.note,
            snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES),
        )
        if verdict.quote is not None and context is None:
            logger.warning(
                "Refused a Journey check whose quote isn't in the User's messages"
            )
            return replace(unchanged, spoke_to_it=kept)
        outcome = self._apply(
            snapshot, journey, formulation, verdict, context, undo_log
        )
        return replace(outcome, spoke_to_it=kept or verdict.quote is not None)

    def _apply(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        formulation: Formulation,
        verdict: JourneyCheckVerdict,
        context: EvidenceContext | None,
        undo_log: UndoLog,
    ) -> JourneyCheckOutcome:
        """Apply a checked state change and save it.

        Args:
            snapshot: The User.
            journey: The Understand Journey.
            formulation: Its Formulation.
            verdict: The verdict, any quote found in their messages.
            context: The quote's exchange and note; None for no quote.
            undo_log: Puts back what it saves if the reply is dropped.

        Returns:
            The Journey to plan on and any yes to hearing the possible reason.
        """
        now = self._clock.now()
        quote = verdict.quote or ""
        change = verdict.state_change
        if change == StateChange.TO_SHARE:
            journeys = self._repositories.journeys
            journeys.save(ready_to_share(journey, verdict.quote, context, now))
            undo_log.add(lambda: journeys.save(journey))
        elif change == StateChange.SHARED and context is not None:
            return JourneyCheckOutcome(
                journey_id=journey.id, their_yes=TheirYes(quote, context)
            )
        elif change == StateChange.AWARE:
            self._save(
                aware(journey, formulation, quote, context, now),
                (journey, formulation),
                undo_log,
            )
            for made in self._journey_maker.make(snapshot):
                undo_log.add(partial(self._repositories.journeys.delete, made.id))
        elif change == StateChange.REJECTED:
            self._save(
                rejected(journey, formulation, quote, context, now),
                (journey, formulation),
                undo_log,
            )
        elif change == StateChange.INCONCLUSIVE:
            return JourneyCheckOutcome(
                journey_id=journey.id, left_inconclusive=True, unsure_words=quote
            )
        elif change == StateChange.REVISED:
            carried_on = self._reviser.revise(
                snapshot, journey, formulation, quote, context, undo_log
            )
            if carried_on is not None and carried_on != journey.id:
                memory = self._repositories.journey_memory
                memory.move(journey.id, carried_on)
                undo_log.add(partial(memory.move, carried_on, journey.id))
            return JourneyCheckOutcome(journey_id=carried_on or journey.id)
        return JourneyCheckOutcome(journey_id=journey.id)

    def _save(
        self,
        changed: tuple[Journey, Formulation],
        before: tuple[Journey, Formulation],
        undo_log: UndoLog,
    ) -> None:
        """Save a Journey and its Formulation's status, to be put back if dropped.

        Args:
            changed: The Journey and Formulation as they should be stored.
            before: The Journey and Formulation as they were stored.
            undo_log: Puts them back as they were if the reply is dropped.
        """
        self._save_both(*changed)
        undo_log.add(lambda: self._save_both(*before))

    def _save_both(self, journey: Journey, formulation: Formulation) -> None:
        """Save a Journey and its Formulation's status together.

        Args:
            journey: The Journey as it should be stored.
            formulation: The Formulation as it should be stored.
        """
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            repositories.journeys.save(journey)
            repositories.formulations.update_statuses([formulation])

    def _ask(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        state: JourneyStepName,
        formulation: Formulation,
        recent: RecentMessages,
        numbered: NumberedMemory,
    ) -> JourneyCheckVerdict | None:
        """Ask the model whether the state changes.

        Args:
            snapshot: The User.
            journey: The Understand Journey.
            state: Its state now.
            formulation: Its Formulation.
            recent: The Recent Messages.
            numbered: The Journey's memory, numbered.

        Returns:
            The verdict; None if the call failed or the answer can't be read.
        """
        try:
            answer = ask_journey_check_model(
                self._chat_model,
                snapshot,
                describe_for_journey_check(
                    snapshot, journey, state, formulation, recent, numbered
                ),
            )
        except Exception:
            logger.exception("The Journey check call failed")
            return None
        verdict = read_journey_check(answer, state)
        if verdict is None:
            logger.warning("The Journey check's answer couldn't be read")
        return verdict
