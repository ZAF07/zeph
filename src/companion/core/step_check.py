"""The Step Check: judges a flagged Journey step once the reply is sent (ADR-0045).

A Stage Planner never marks its own work. When it flags "check step exit",
this runs after the reply is sent and before the User's next Message is
handled (on their line of replies). Explore is judged by code's "ready to
share" rule, with no model call. Share, Validate, Recognise and each Reflect
step are judged by one model call against the step's Admin-written Exit
criteria, and code applies the verdict only when its quote is the User's
own words, word for word, keeping it with the exchange around it and a
note. At Validate recognised and at Recognise the Recognition points met
are kept the same way, and recognition decides whether the Formulation is
recognised. At Conversation end it runs once more as the final sweep, at
Recognise. A Reflect step is reached or, for Origins and Links, skipped;
What I see now keeps their words as the Reflection. An Act step is applied
by Conversation-end judging's own rules: Choose a change keeps the goal,
Pick a practice a practice among those shown (never one made up), Plan the
plan and its times, Try and follow up each try, and Review its result; the
goal and each try keep the exchange they were said in.
"""

import logging
from collections.abc import Mapping, Sequence
from uuid import UUID

from companion.core.act_planner import open_act_journey
from companion.core.act_steps import ActStepReader
from companion.core.formulations import FormulationKeeper
from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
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
    EvidenceContext,
    Formulation,
    FormulationChanges,
    Journey,
    JourneyStepName,
    ModelStep,
    RecognitionPointMet,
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
from companion.core.recognition import Recognition, is_at_recognise
from companion.core.recognition_rules import describe_points
from companion.core.reflect_planner import open_reflect_journey
from companion.core.stage_planner import (
    describe_steps_so_far,
)
from companion.core.step_check_rules import (
    StepVerdict,
    act_judgement,
    apply_reflect_verdict,
    checked_points,
    evidence_for,
    needs_model_call,
    read_step_verdict,
    rejected,
    revised_in_place,
    revised_into_new,
    share_reached,
    try_already_kept,
    validate_recognised,
)
from companion.core.transcripts import to_transcript_lines
from companion.core.understand_planner import (
    POINT_STEPS,
    open_understand_journey,
    reach_explore_if_ready,
)
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)


def describe_for_step_check(
    snapshot: UserSnapshot,
    journey: Journey,
    step: JourneyStepName,
    formulation: Formulation | None,
    messages: list[ConversationMessage],
    points: Sequence[RecognitionPointMet],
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
        points: The Recognition points kept for the Formulation.
        act_section: For an Act step, the time where they are, what the
            step reads (the goal and the tries with their context, the
            practices shown) and how to give the practice, plan or Review
            result; "" otherwise.

    Returns:
        The step, its goal and Exit criteria, the possible reason, the
        evidence so far, at Validate and Recognise the Recognition points
        met and missing (at Validate with Recognise's Exit criteria, which
        define them), any Act section, and the Conversation.
    """
    transcript = to_transcript_lines(messages, snapshot.user.time_zone)
    act_part = f"{act_section}\n\n" if act_section else ""
    points_section = (
        f"{describe_points(points, formulation)}\n\n"
        if step in POINT_STEPS and formulation is not None
        else ""
    )
    if step == JourneyStepName.VALIDATE:
        points_section = (
            f"What counts for each Recognition point (Recognise's Exit criteria):\n"
            f"{snapshot.settings.get(EXIT_CRITERIA_SETTINGS[JourneyStepName.RECOGNISE])}"
            f"\n\n{points_section}"
        )
    return (
        f"The step: {journey.stage.value.title()}, {STEP_NAMES[step]}.\n"
        f"Its goal: {STEP_GOALS[step]}\n"
        f"Its Exit criteria:\n"
        f"{snapshot.settings.get(EXIT_CRITERIA_SETTINGS[step])}\n\n"
        f"The possible reason it is about: "
        f"{formulation.hypothesis if formulation is not None else 'none'}\n\n"
        f"What they said at earlier steps, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{points_section}"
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
    """Judges a flagged step after the reply is sent, and applies it."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
        formulation_keeper: FormulationKeeper,
        recognition: Recognition,
        embedder: Embedder,
    ) -> None:
        """Set up the Step Check.

        Args:
            repositories: Where Journeys, Formulations, Change Plans and
                messages are stored.
            chat_model: Judges the step and records the tokens used.
            clock: Tells the current time.
            formulation_keeper: Rewrites a Formulation the User revised.
            recognition: Keeps the Recognition points met and recognises a
                Formulation.
            embedder: Finds the practices Pick a practice could offer.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._formulation_keeper = formulation_keeper
        self._recognition = recognition
        self._act_steps = ActStepReader(repositories, embedder)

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
        journeys = self._repositories.journeys.list_for_user(snapshot.user.id)
        formulations = formulations_by_id(self._repositories, snapshot.user.id)
        reflect = open_reflect_journey(journeys, formulations, stage_plan.journey_id)
        if reflect is not None:
            self._check_reflect(snapshot, conversation_id, stage_plan, *reflect)
            return
        act = open_act_journey(journeys, stage_plan.journey_id)
        if act is not None:
            self._check_act(snapshot, conversation_id, stage_plan, act, formulations)
            return
        opened = open_understand_journey(journeys, formulations, stage_plan.journey_id)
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
        if needs_model_call(step.step):
            self._judge(snapshot, conversation_id, journey, formulation, step.step)

    def final_sweep(self, snapshot: UserSnapshot, conversation_id: UUID) -> None:
        """Check the Recognition points once more as a Conversation ends.

        Each Understand Journey planned in the Conversation whose next step
        is Recognise is judged at Recognise, then every Formulation at
        Recognise is recognised if its points are met, so one that new
        Observations made Supported and relevant has Recognise reached too.

        Args:
            snapshot: The User whose Conversation ended.
            conversation_id: The ended Conversation.
        """
        planned = {
            plan.journey_id
            for plan in self._repositories.stage_plans.list_for_conversation(
                conversation_id
            )
        }
        journeys = self._repositories.journeys.list_for_user(snapshot.user.id)
        formulations = formulations_by_id(self._repositories, snapshot.user.id)
        for journey in journeys:
            formulation = (
                formulations.get(journey.formulation_id)
                if journey.formulation_id is not None
                else None
            )
            if (
                journey.id in planned
                and formulation is not None
                and is_at_recognise(journey)
            ):
                self._judge(
                    snapshot,
                    conversation_id,
                    journey,
                    formulation,
                    JourneyStepName.RECOGNISE,
                )
        self._recognition.recognise_all_at_recognise(snapshot)

    def _judge(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        journey: Journey,
        formulation: Formulation,
        step: JourneyStepName,
    ) -> None:
        """Ask the model to judge a step, then apply what code keeps of it.

        Args:
            snapshot: The User.
            conversation_id: The Conversation judged.
            journey: The Understand Journey.
            formulation: Its Formulation.
            step: The step to judge.
        """
        messages = self._repositories.conversations.list_messages(conversation_id)
        points = (
            self._repositories.recognition_points.list_for_formulation(formulation.id)
            if step in POINT_STEPS
            else []
        )
        verdict = self._ask(
            snapshot,
            describe_for_step_check(
                snapshot, journey, step, formulation, messages, points
            ),
            step,
        )
        if verdict is None:
            return
        context_messages = snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES)
        if verdict.result != StepCheckResult.NOT_REACHED:
            context = evidence_for(verdict, messages, context_messages)
            if context is None:
                logger.warning(
                    "Refused a Step Check whose quote isn't in the User's messages"
                )
                return
            self._apply(snapshot, journey, formulation, verdict, context)
        if verdict.points:
            self._recognition.keep_points(
                snapshot,
                formulation,
                conversation_id,
                checked_points(verdict.points, messages, context_messages),
            )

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
                snapshot, journey, step.step, formulation, messages, []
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
            practices=(
                tuple(
                    self._act_steps.practices_to_offer(
                        snapshot, journey, formulation, change_plan
                    )
                )
                if step.step == JourneyStepName.PICK_A_PRACTICE
                else ()
            ),
        )
        messages = self._repositories.conversations.list_messages(conversation_id)
        act_section = (
            f"Time where they are: {format_local_time(snapshot.local_now)}\n"
            f"What the step reads:\n"
            f"{self._act_steps.describe(snapshot, journey, step.step, formulations)}"
            f"\nHow to answer for this step:{describe_act_extras(item)}"
        )
        verdict = self._ask(
            snapshot,
            describe_for_step_check(
                snapshot, journey, step.step, formulation, messages, [], act_section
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
            self._revise(snapshot, journey, formulation, quote, context)

    def _revise(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        formulation: Formulation,
        quote: str,
        context: EvidenceContext,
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
            quote: Their words saying what doesn't fit, found in their
                messages; kept on the rewritten Formulation.
            context: The quote's exchange and note.
        """
        revision = self._formulation_keeper.revise(
            snapshot,
            formulation,
            describe_evidence("What doesn't fit", quote, context),
        )
        if revision is None:
            logger.warning("A revised Formulation got no usable rewrite; left as is")
            return
        now = self._clock.now()
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            if revision.same_knowledge:
                reopened, revised = revised_in_place(
                    journey, revision.formulation, quote, now
                )
                repositories.formulations.save_changes(
                    FormulationChanges(updated=(revised,))
                )
                repositories.formulations.reassess_evidence(revision.evidence)
                repositories.formulations.update_statuses([revised])
                repositories.journeys.save(reopened)
                return
            into_new = revised_into_new(
                journey, formulation, revision.formulation, quote, now
            )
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
        try:
            answer = ask_step_check_model(self._chat_model, snapshot, description)
        except Exception:
            logger.exception("The Step Check call failed")
            return None
        verdict = read_step_verdict(answer, step, snapshot.user.time_zone)
        if verdict is None:
            logger.warning("The Step Check's answer couldn't be read")
        return verdict
