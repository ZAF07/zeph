"""The Step Check: judges a flagged Journey step once the reply is sent (ADR-0045).

A Stage Planner never marks its own work. When it flags "check step exit",
this runs after the reply is sent and before the User's next Message is
handled (on their line of replies). Explore is judged by code's "ready to
share" rule, with no model call. Share and Validate are judged by one model
call against the step's Admin-written Exit criteria, and code applies the
verdict only when its quote is the User's own words, word for word, keeping
it with the exchange around it and a note.
"""

import logging
from uuid import UUID

from companion.core.formulations import FormulationKeeper
from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
    next_step,
)
from companion.core.journeys import formulations_by_id
from companion.core.models import (
    ChatLine,
    ChatRole,
    ConversationMessage,
    EvidenceContext,
    Formulation,
    FormulationChanges,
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
from companion.core.ports import Clock, Repositories
from companion.core.step_check_rules import (
    StepVerdict,
    evidence_for,
    needs_model_call,
    read_step_verdict,
    rejected,
    revised_in_place,
    revised_into_new,
    share_reached,
    validate_recognised,
)
from companion.core.transcripts import to_transcript_lines
from companion.core.understand_planner import (
    describe_steps_so_far,
    open_understand_journey,
    reach_explore_if_ready,
)
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)


def describe_for_step_check(
    snapshot: UserSnapshot,
    journey: Journey,
    step: JourneyStepName,
    formulation: Formulation,
    messages: list[ConversationMessage],
) -> str:
    """Write what the Step Check is given.

    Args:
        snapshot: The User whose step it is.
        journey: The Journey.
        step: The step to judge.
        formulation: The Journey's Formulation.
        messages: The Conversation's messages, oldest first, ending with the
            reply just sent.

    Returns:
        The step, its goal and Exit criteria, the possible reason, the
        evidence so far and the Conversation.
    """
    transcript = to_transcript_lines(messages, snapshot.user.time_zone)
    return (
        f"The step: Understand, {STEP_NAMES[step]}.\n"
        f"Its goal: {STEP_GOALS[step]}\n"
        f"Its Exit criteria:\n"
        f"{snapshot.settings.get(EXIT_CRITERIA_SETTINGS[step])}\n\n"
        f"The possible reason it is about: {formulation.hypothesis}\n\n"
        f"What they said at earlier steps, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"The Conversation so far, ending with Zeph's reply just sent:\n"
        f"{transcript}"
    )


class StepCheck:
    """Judges a flagged step after the reply is sent, and applies it."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
        formulation_keeper: FormulationKeeper,
    ) -> None:
        """Set up the Step Check.

        Args:
            repositories: Where Journeys, Formulations and messages are
                stored.
            chat_model: Judges the step and records the tokens used.
            clock: Tells the current time.
            formulation_keeper: Rewrites a Formulation the User revised.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._formulation_keeper = formulation_keeper

    def check(
        self, snapshot: UserSnapshot, conversation_id: UUID, stage_plan: StagePlan
    ) -> None:
        """Judge and apply the step a sent reply's form flagged, if it did.

        Nothing happens when the form didn't flag it, or the Journey has
        moved on from that step or ended meanwhile.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            stage_plan: The Stage Planner's form for the reply.
        """
        if not stage_plan.form.check_step_exit:
            return
        opened = open_understand_journey(
            self._repositories.journeys.list_for_user(snapshot.user.id),
            formulations_by_id(self._repositories, snapshot.user.id),
            stage_plan.journey_id,
        )
        if opened is None:
            return
        journey, formulation = opened
        step = next_step(journey)
        if step is None or step.step != stage_plan.step:
            return
        if step.step == JourneyStepName.EXPLORE:
            reach_explore_if_ready(
                self._repositories, snapshot, journey, formulation, self._clock.now()
            )
            return
        if not needs_model_call(step.step):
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
        self._apply(snapshot, journey, formulation, verdict, context)

    def _apply(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        formulation: Formulation,
        verdict: StepVerdict,
        context: EvidenceContext,
    ) -> None:
        """Apply a checked verdict and save it.

        Args:
            snapshot: The User.
            journey: The Understand Journey.
            formulation: Its Formulation.
            verdict: The verdict, its quote found in their messages.
            context: The quote's exchange and note.
        """
        quote = verdict.quote or ""
        now = self._clock.now()
        if verdict.result == StepCheckResult.REACHED:
            journey, formulation = share_reached(
                journey, formulation, quote, context, now
            )
            self._save(journey, [formulation])
        elif verdict.result == StepCheckResult.RECOGNISED:
            self._save(validate_recognised(journey, quote, context, now), [])
        elif verdict.result == StepCheckResult.REJECTED:
            journey, formulation = rejected(journey, formulation, quote, context, now)
            self._save(journey, [formulation])
        elif verdict.result == StepCheckResult.REVISED:
            self._revise(
                snapshot,
                journey,
                formulation,
                describe_evidence("What doesn't fit", quote, context),
            )

    def _revise(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        formulation: Formulation,
        doesnt_fit: str,
    ) -> None:
        """Rewrite a revised Formulation at once and move its Journey.

        The same knowledge rewrites it, its evidence is reassessed and its
        Journey goes back to Explore; other knowledge makes a new
        Formulation with its own Understand Journey, and the old one is Set
        aside as revised with its Journey ended. When the Formulation call
        gives nothing usable, nothing changes and Validate stays open, so
        a later Step Check can try again.

        Args:
            snapshot: The User.
            journey: The Understand Journey.
            formulation: Its Formulation.
            doesnt_fit: What doesn't fit, as written for a model.
        """
        revision = self._formulation_keeper.revise(snapshot, formulation, doesnt_fit)
        if revision is None:
            logger.warning("A revised Formulation got no usable rewrite; left as is")
            return
        now = self._clock.now()
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            if revision.same_knowledge:
                reopened, revised = revised_in_place(journey, revision.formulation, now)
                repositories.formulations.save_changes(
                    FormulationChanges(updated=(revised,))
                )
                repositories.formulations.reassess_evidence(revision.evidence)
                repositories.formulations.update_statuses([revised])
                repositories.journeys.save(reopened)
                return
            into_new = revised_into_new(journey, formulation, revision.formulation, now)
            repositories.formulations.save_changes(
                FormulationChanges(added=(into_new.new,), evidence=revision.evidence)
            )
            repositories.formulations.update_statuses([into_new.old])
            repositories.journeys.save(into_new.old_journey)
            repositories.journeys.save(into_new.new_journey)

    def _save(self, journey: Journey, formulations: list[Formulation]) -> None:
        """Save a Journey and its Formulation's status together.

        Args:
            journey: The Journey as it should be stored.
            formulations: The Formulations whose status changed.
        """
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            repositories.journeys.save(journey)
            if formulations:
                repositories.formulations.update_statuses(formulations)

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
        settings = snapshot.settings
        try:
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.STEP_CHECK,
                model=settings.get(STEP_CHECK_MODEL),
                thinking=thinking_to_use(
                    settings, STEP_CHECK_MODEL, STEP_CHECK_THINKING
                ),
                instructions=settings.get(STEP_CHECK_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
        except Exception:
            logger.exception("The Step Check call failed")
            return None
        verdict = read_step_verdict(answer, step)
        if verdict is None:
            logger.warning("The Step Check's answer couldn't be read")
        return verdict
