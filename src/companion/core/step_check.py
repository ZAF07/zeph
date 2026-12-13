"""The Step Check: judges a flagged Reflect or Act step after the reply (ADR-0045).

A Stage Planner never marks its own work. When the Reflect or Act Stage
Planner flags "check step exit", this runs after the reply is sent and
before the User's next Message is handled (on their line of replies). Each
step is judged by one model call against the step's Admin-written Exit
criteria, and code applies the verdict only when its quote is the User's
own words, word for word, keeping it with the exchange around it and a
note. Understand Journeys never get a Step Check: the Journey check moves
their state before planning (ADR-0051). A Reflect step is reached or, for
Origins and Links, skipped; What I see now keeps their words as the
Reflection. An Act step is applied by Conversation-end judging's own rules:
Choose a change keeps the goal, Pick a practice a practice among those
shown (never one made up), Plan the plan and its times, Try and follow up
each try, and Review its result; the goal and each try keep the exchange
they were said in.
"""

import logging
from collections.abc import Mapping
from uuid import UUID

from companion.core.act_planner import open_act_journey
from companion.core.act_steps import ActStepReader
from companion.core.formulation_rules import hypothesis_with_scope
from companion.core.journey_evidence import WITH_CONTEXT
from companion.core.journey_judging import (
    JourneyItem,
    apply_to_act_step,
    describe_act_extras,
)
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
    formulation_of,
    limits_from,
    next_step,
)
from companion.core.journeys import formulations_by_id
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    ConversationMessage,
    Formulation,
    Journey,
    JourneyStepName,
    ModelStep,
    StagePlan,
    StepCheckResult,
    UserSnapshot,
)
from companion.core.platform_settings import (
    JOURNEY_EVIDENCE_CONTEXT_MESSAGES,
    STEP_CHECK_MODEL,
    STEP_CHECK_PROMPT,
    STEP_CHECK_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.reflect_planner import open_reflect_journey
from companion.core.stage_planner import describe_steps_so_far
from companion.core.step_check_rules import (
    StepVerdict,
    act_judgement,
    apply_reflect_verdict,
    evidence_for,
    read_step_verdict,
    try_already_kept,
)
from companion.core.transcripts import to_transcript_lines
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)


def describe_for_step_check(
    snapshot: UserSnapshot,
    journey: Journey,
    step: JourneyStepName,
    formulation: Formulation | None,
    messages: list[ConversationMessage],
    act_section: str = "",
) -> str:
    """Write what the Step Check is given.

    Args:
        snapshot: The User whose step it is.
        journey: The Journey.
        step: The step to judge.
        formulation: The Journey's Formulation; None for an Act Journey with
            none.
        messages: The Conversation's messages, oldest first, ending with the
            reply just sent.
        act_section: For an Act step, the time where they are, what the
            step reads (the goal and the tries with their context, the
            practices shown) and how to give the practice, plan or Review
            result; "" otherwise.

    Returns:
        The step, its goal and Exit criteria, the possible reason, the
        evidence so far, any Act section, and the Conversation.
    """
    transcript = to_transcript_lines(messages, snapshot.user.time_zone)
    act_part = f"{act_section}\n\n" if act_section else ""
    possible_reason = (
        hypothesis_with_scope(formulation) if formulation is not None else "none"
    )
    return (
        f"The step: {journey.stage.value.title()}, {STEP_NAMES[step]}.\n"
        f"Its goal: {STEP_GOALS[step]}\n"
        f"Its Exit criteria:\n"
        f"{snapshot.settings.get(EXIT_CRITERIA_SETTINGS[step])}\n\n"
        f"The possible reason it is about: {possible_reason}\n\n"
        f"What they said at earlier steps, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{act_part}"
        f"The Conversation so far, ending with Zeph's reply just sent:\n"
        f"{transcript}"
    )


def ask_step_check_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Step Check's model call, as the reply path makes it.

    The reply path and the Eval both call this.

    Args:
        chat_model: Checks the step and records the tokens used.
        snapshot: The User who was answered.
        description: What the Step Check is given.

    Returns:
        The model's answer, not yet read.
    """
    settings = snapshot.settings
    return chat_model.generate(
        snapshot=snapshot,
        step=ModelStep.STEP_CHECK,
        model=settings.get(STEP_CHECK_MODEL),
        thinking=thinking_to_use(settings, STEP_CHECK_MODEL, STEP_CHECK_THINKING),
        instructions=settings.get(STEP_CHECK_PROMPT),
        history=[ChatLine(role=ChatRole.USER, text=description)],
    )


class StepCheck:
    """Judges a flagged Reflect or Act step after the reply is sent, and applies it."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
        embedder: Embedder,
    ) -> None:
        """Set up the Step Check.

        Args:
            repositories: Where Journeys, Formulations, Change Plans and
                messages are stored.
            chat_model: Judges the step and records the tokens used.
            clock: Tells the current time.
            embedder: Finds the practices Pick a practice could offer.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._act_steps = ActStepReader(repositories, embedder)

    def check(
        self, snapshot: UserSnapshot, conversation_id: UUID, stage_plan: StagePlan
    ) -> None:
        """Judge and apply the step a sent reply's form flagged, if it did.

        Nothing happens when the form didn't flag it, the Journey isn't an
        open Reflect or Act one, or it has moved on from that step or ended
        meanwhile.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            stage_plan: The Stage Planner's form for the reply.
        """
        if not stage_plan.form.check_step_exit:
            return
        journeys = self._repositories.journeys.list_for_user(snapshot.user.id)
        formulations = formulations_by_id(self._repositories, snapshot.user.id)
        reflect = open_reflect_journey(journeys, formulations, stage_plan.journey_id)
        if reflect is not None:
            self._check_reflect(snapshot, conversation_id, stage_plan, *reflect)
            return
        act = open_act_journey(journeys, stage_plan.journey_id)
        if act is not None:
            self._check_act(snapshot, conversation_id, stage_plan, act, formulations)

    def _check_reflect(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        stage_plan: StagePlan,
        journey: Journey,
        formulation: Formulation,
    ) -> None:
        """Judge and apply a flagged Reflect step.

        Nothing happens when the Journey has moved on from that step, the
        verdict is "not reached" or unreadable, or its quote isn't their
        words. The Journey and any Reflection are saved together.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            stage_plan: The Reflect Stage Planner's form for the reply.
            journey: The Reflect Journey.
            formulation: Its Formulation.
        """
        step = next_step(journey)
        if step is None or step.step != stage_plan.step:
            return
        messages = self._repositories.conversations.list_messages(conversation_id)
        verdict = self._ask(
            snapshot,
            describe_for_step_check(
                snapshot, journey, step.step, formulation, messages
            ),
            step.step,
        )
        if verdict is None or verdict.result == StepCheckResult.NOT_REACHED:
            return
        context = evidence_for(
            verdict,
            messages,
            snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES),
        )
        if context is None:
            logger.warning(
                "Refused a Step Check whose quote isn't in the User's messages"
            )
            return
        moved, reflection = apply_reflect_verdict(
            journey,
            step.step,
            verdict.result,
            verdict.quote or "",
            context,
            self._clock.now(),
        )
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            repositories.journeys.save(moved)
            if reflection is not None:
                repositories.reflections.add(reflection)

    def _check_act(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        stage_plan: StagePlan,
        journey: Journey,
        formulations: Mapping[UUID, Formulation],
    ) -> None:
        """Judge and apply a flagged Act step, with Conversation-end's rules.

        Nothing happens when the Journey has moved on from that step, the
        verdict is "not reached" or unreadable, or its quote isn't their
        words. A practice not among those shown is refused. The Journey and
        its Change Plan are saved together.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            stage_plan: The Act Stage Planner's form for the reply.
            journey: The Act Journey.
            formulations: The User's Formulations, by ID.
        """
        step = next_step(journey)
        if step is None or step.step != stage_plan.step:
            return
        formulation = formulation_of(journey, formulations)
        change_plan = self._repositories.change_plans.get_for_journey(journey.id)
        item = JourneyItem(
            journey=journey,
            step=step,
            formulation=formulation,
            change_plan=change_plan,
            practices=self._act_steps.practices_shown_at(
                snapshot, journey, step.step, formulation, change_plan
            ),
        )
        messages = self._repositories.conversations.list_messages(conversation_id)
        step_reads = self._act_steps.describe(
            snapshot, journey, step.step, formulations, item.practices
        )
        act_section = (
            f"Time where they are: {format_local_time(snapshot.local_now)}\n"
            f"What the step reads:\n{step_reads}"
            f"\nHow to answer for this step:{describe_act_extras(item)}"
        )
        verdict = self._ask(
            snapshot,
            describe_for_step_check(
                snapshot, journey, step.step, formulation, messages, act_section
            ),
            step.step,
        )
        if verdict is None or verdict.result == StepCheckResult.NOT_REACHED:
            return
        if try_already_kept(step.step, verdict.quote, change_plan):
            logger.info("The Step Check found a try already kept; nothing to keep")
            return
        context = evidence_for(
            verdict,
            messages,
            snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES),
        )
        if context is None:
            logger.warning(
                "Refused a Step Check whose quote isn't in the User's messages"
            )
            return
        applied = apply_to_act_step(
            item,
            journey,
            act_judgement(verdict, context),
            self._clock.now(),
            limits_from(snapshot.settings),
        )
        if applied.journey is None:
            return
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            repositories.journeys.save(applied.journey)
            if applied.change_plan is not None:
                repositories.change_plans.save(applied.change_plan)

    def _ask(
        self, snapshot: UserSnapshot, description: str, step: JourneyStepName
    ) -> StepVerdict | None:
        """Ask the model to judge the step.

        Args:
            snapshot: The User.
            description: What it is given.
            step: The step judged.

        Returns:
            The verdict; None if the call failed or the answer can't be read.
        """
        try:
            answer = ask_step_check_model(self._chat_model, snapshot, description)
        except Exception:
            logger.exception("The Step Check call failed")
            return None
        verdict = read_step_verdict(answer, step, snapshot.user.time_zone)
        if verdict is None:
            logger.warning("The Step Check's answer couldn't be read")
        return verdict
