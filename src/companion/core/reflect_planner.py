"""The Reflect Stage Planner: plans a reply on one Reflect Journey (ADR-0044).

When the Conversation Director picks a Reflect Journey, this planner plans
the reply instead of the Casual Planner, following the Understand Stage
Planner's pattern. It is shown the shared base (User Portrait, Life Threads
and life areas, the Journey list), the Journey's step with its goal, Exit
criteria, the earlier steps' outcomes with context and the Journey's Gap
notes, the recognised Formulation, what the step reads (`reflect_steps`),
the concepts it thinks with in full (those linked `pairs_with` to the
Formulation's item, then up to 2 matched to the Journey's quotes and the
latest message, `stage_knowledge`), the stage's Admin-set Moves and its own
earlier forms for that Journey. It never sees Curiosities or Learning Aims.
Its form becomes a Reply Brief, carrying its knowledge point rather than any
raw item, and it may flag the step to be judged by the Step Check once the
reply is sent.
"""

import logging
from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.direction_rules import DriftAction, describe_drift_for_planner
from companion.core.formulation_rules import hypothesis_with_scope
from companion.core.journey_evidence import WITH_CONTEXT
from companion.core.journey_manager import JourneyManager
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
    awaits_invitation,
    next_step,
    skip_links_when_alone,
    step_terms_of,
)
from companion.core.journeys import (
    formulations_by_id,
    journey_names,
)
from companion.core.knowledge_retrieval import format_knowledge_for_planner
from companion.core.life_map import list_life_areas
from companion.core.life_threads import (
    RemindedThread,
    describe_reminded_threads,
)
from companion.core.memory_retrieval import SavedMemory, format_local_time
from companion.core.models import (
    Direction,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    KnowledgeEntry,
    KnowledgeLinkKind,
    KnowledgeType,
    ModelStep,
    Move,
    StagePlan,
    StagePlanForm,
    Understanding,
    UserSnapshot,
)
from companion.core.platform_settings import (
    REFLECT_STAGE_MOVES,
    REFLECT_STAGE_PLANNER_MODEL,
    REFLECT_STAGE_PLANNER_PROMPT,
    REFLECT_STAGE_PLANNER_THINKING,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.reflect_steps import (
    ORIGINS_GUIDANCE,
    WHAT_I_SEE_NOW_GUIDANCE,
    ReflectStepReader,
    has_other_recognised,
)
from companion.core.reply_brief import ReplyBrief
from companion.core.stage_knowledge import (
    STAGE_EXTRAS_CAP,
    StageKnowledgeSearch,
)
from companion.core.stage_planner import (
    EARLIER_PLANS_SHOWN,
    FALLBACK_AIM,
    INVITATION_BRIEF_LINE,
    HeldBack,
    PlannedStage,
    StagePlannerSettings,
    ask_stage_planner_model,
    describe_director_reason,
    describe_journey_gap_notes,
    describe_journey_list,
    describe_step_notes,
    describe_steps_so_far,
    format_earlier_stage_plan,
    knowledge_lookup,
    mood_lines,
    must_move_the_step,
    plan_ask_to_go_on,
    plan_or_hold_back,
    re_anchor_note,
    read_stage_plan_form,
    record_invitation_reply,
    save_stage_plan,
    stage_moves,
)
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
)
from companion.core.undo_log import UndoLog
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

REFLECT_KNOWLEDGE_TYPES = frozenset({KnowledgeType.CONCEPT})
KNOWLEDGE_HEADING = (
    "Concepts you may think with, each in full (those linked to the possible "
    f"reason first, then up to {STAGE_EXTRAS_CAP} matching what they said on "
    "this Journey):"
)
STEP_GUIDANCE: Mapping[JourneyStepName, str] = {
    JourneyStepName.ORIGINS: ORIGINS_GUIDANCE,
    JourneyStepName.WHAT_I_SEE_NOW: WHAT_I_SEE_NOW_GUIDANCE,
}


def describe_recognised_formulation(formulation: Formulation) -> str:
    """Write the Formulation a Reflect Journey is about.

    Args:
        formulation: The Formulation they recognised.

    Returns:
        The possible reason and how the evidence leads there.
    """
    return (
        f"The possible reason they recognised: {hypothesis_with_scope(formulation)}\n"
        f"How the evidence leads there: {formulation.reasoning}"
    )


def describe_for_reflect_planner(
    snapshot: UserSnapshot,
    understanding: Understanding,
    saved: SavedMemory,
    reminded: Sequence[RemindedThread],
    life_area_names: Sequence[str],
    journey_list: str,
    journey: Journey,
    name: str,
    step_notes: str,
    formulation: Formulation,
    step_reads: str,
    gap_notes: str,
    knowledge_entries: Mapping[int, KnowledgeEntry],
    moves: Sequence[Move],
    earlier: Sequence[StagePlan],
    recent: RecentMessages,
    drift: DriftAction = DriftAction.NONE,
    director_reason: str = "",
) -> str:
    """Write what the Reflect Stage Planner is given.

    Args:
        snapshot: The User being answered.
        understanding: The Understanding of their latest message.
        saved: The User's saved memory, for the User Portrait.
        reminded: The Life Threads in mind.
        life_area_names: Every life area's name.
        journey_list: The User's Journeys, at a high level.
        journey: The Reflect Journey being planned.
        name: Its plain name.
        step_notes: When the step may be taken: not started yet, an agreed
            time come or to come, or only if they raise it; "" for none.
        formulation: The Formulation it is about.
        step_reads: What the step reads: its knowledge fields, a lens and
            the User's memory; "" for nothing.
        gap_notes: The Journey's Gap notes, with their heading; "" for none.
        knowledge_entries: The concepts it thinks with, by number.
        moves: The Moves it may make.
        earlier: Its earlier forms for this Journey, oldest first.
        recent: The Recent Messages.
        drift: What the reply does about a Drift; only a pull-back is
            shown.
        director_reason: Why the Conversation Director picked this Journey
            now; "" for none.

    Returns:
        The time, the Understanding, the Director's reason, any pull-back
        note, the shared base, this Journey's step, goal, Exit criteria,
        earlier outcomes and Gap notes, the Formulation, what the step reads,
        the Knowledge, the Moves, the earlier forms and the recent messages.
    """
    step = next_step(journey)
    assert step is not None
    criteria = snapshot.settings.get(EXIT_CRITERIA_SETTINGS[step.step])
    knowledge_lines = "\n\n".join(
        format_knowledge_for_planner(number, entry, snapshot.tier)
        for number, entry in knowledge_entries.items()
    )
    move_lines = "\n".join(f"- {move.name}: {move.when_it_fits}" for move in moves)
    earlier_lines = "\n".join(format_earlier_stage_plan(plan) for plan in earlier)
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"The Understanding of their latest message:\n"
        f"{describe_understanding(understanding.form)}\n\n"
        f"{describe_director_reason(director_reason)}"
        f"{describe_drift_for_planner(drift)}"
        f"Their User Portrait:\n{saved.portrait or 'Not written yet.'}\n\n"
        f"Life Threads in mind:\n"
        f"{describe_reminded_threads(reminded, snapshot.user.time_zone)}\n\n"
        f"Life areas: {', '.join(life_area_names)}\n\n"
        f"Their Journeys:\n{journey_list}\n\n"
        f'This Journey: "{name}", Reflect, step {STEP_NAMES[step.step]}.\n'
        f"{step_notes}{chr(10) if step_notes else ''}"
        f"The step's goal: {STEP_GOALS[step.step]}\n"
        f"The step's Exit criteria (what is still missing until they hold):\n"
        f"{criteria}\n\n"
        f"What they said at earlier steps, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{gap_notes or 'Gap notes: none.'}\n\n"
        f"{describe_recognised_formulation(formulation)}\n\n"
        f"What this step reads:\n{step_reads or 'Nothing more.'}\n\n"
        f"{KNOWLEDGE_HEADING}\n{knowledge_lines or 'None.'}\n\n"
        f"Moves you may make:\n{move_lines or 'None.'}\n\n"
        f"Your earlier plans for this Journey, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def reflect_reply_brief(
    name: str,
    step: JourneyStepName,
    form: StagePlanForm,
    formulation: Formulation,
    moves: Sequence[Move],
    understanding: Understanding,
    re_anchor: str | None = None,
    inviting: bool = False,
) -> ReplyBrief:
    """Turn a Reflect Stage Planner form into a Reply Brief.

    Args:
        name: The Journey's plain name.
        step: The step planned for.
        form: The form.
        formulation: The Journey's Formulation.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.
        re_anchor: The re-anchor note when the reply carries on a Journey
            from an earlier Conversation; None otherwise.
        inviting: Whether the reply only invites them to start the stage,
            its Journey not started yet: then it makes no Move, so the
            invitation is its only question.

    Returns:
        A Brief with the Reflect Direction: the Journey, step and goal, the
        step aim, the possible reason they recognised, the step's own
        guidance (Origins gentle and optional, What I see now in their own
        words), any re-anchor note or invitation line, the Read, the Moves
        and the mood.
    """
    lines = [
        f'What this reply is for: the Reflect Journey on "{name}", step '
        f"{STEP_NAMES[step]}. The step's goal: {STEP_GOALS[step]}",
        f"This reply's aim: {form.step_aim}",
        f"The possible reason they recognised: {hypothesis_with_scope(formulation)}",
    ]
    if step in STEP_GUIDANCE:
        lines.append(STEP_GUIDANCE[step])
    if re_anchor is not None:
        lines.append(re_anchor)
    if inviting:
        lines.append(INVITATION_BRIEF_LINE)
    by_name = {move.name: move for move in ([] if inviting else moves)}
    return ReplyBrief(
        direction=Direction.REFLECT,
        aim="\n".join(lines),
        read=form.read,
        lead_move=by_name.get(form.lead_move) if form.lead_move else None,
        support_move=by_name.get(form.support_move) if form.support_move else None,
        tone=mood_lines(understanding),
    )


REFLECT_STAGE_PLANNER = StagePlannerSettings(
    step=ModelStep.REFLECT_STAGE_PLANNER,
    model=REFLECT_STAGE_PLANNER_MODEL,
    thinking=REFLECT_STAGE_PLANNER_THINKING,
    prompt=REFLECT_STAGE_PLANNER_PROMPT,
)


def ask_reflect_stage_planner_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Reflect Stage Planner's model call, as the reply path makes it.

    The reply path and the Eval both call this (`ask_stage_planner_model`).

    Args:
        chat_model: Plans the reply and records the tokens used.
        snapshot: The User being answered.
        description: What the planner is given.

    Returns:
        The model's answer, not yet read.
    """
    return ask_stage_planner_model(
        chat_model, snapshot, description, REFLECT_STAGE_PLANNER
    )


def reflect_moves(snapshot: UserSnapshot, moves: Sequence[Move]) -> list[Move]:
    """List the Moves the Reflect stage may make.

    Args:
        snapshot: The User being answered, for the Admin-set Move names.
        moves: Every Move, in order.

    Returns:
        The Moves named in the Reflect stage's setting, in their order.
    """
    return stage_moves(moves, snapshot.settings.get(REFLECT_STAGE_MOVES))


def open_reflect_journey(
    journeys: Sequence[Journey],
    formulations: Mapping[UUID, Formulation],
    journey_id: UUID,
) -> tuple[Journey, Formulation] | None:
    """Find a Reflect Journey still open, with its Formulation.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.
        journey_id: The Journey wanted.

    Returns:
        The Journey and its Formulation; None when the Journey is gone,
        isn't a Reflect one, has ended or has no Formulation.
    """
    journey = next((item for item in journeys if item.id == journey_id), None)
    if (
        journey is None
        or journey.stage != JourneyStage.REFLECT
        or journey.status == JourneyStatus.ENDED
        or journey.formulation_id is None
    ):
        return None
    formulation = formulations.get(journey.formulation_id)
    return (journey, formulation) if formulation is not None else None


class ReflectStagePlanner:
    """Plans each reply on a Reflect Journey, and keeps its form."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
    ) -> None:
        """Set up the planner.

        Args:
            repositories: Where Journeys, Formulations, Moves, Knowledge, Gap
                notes, the User's memory and Stage Planner forms are stored.
            chat_model: Plans the reply and records the tokens used.
            embedder: Finds the route and lens each step reads, and the
                concepts matching the Journey, by meaning.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._step_reader = ReflectStepReader(repositories, embedder)
        self._knowledge_search = StageKnowledgeSearch(repositories, embedder)
        self._journey_manager = JourneyManager(repositories, clock)

    def plan(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        saved: SavedMemory,
        journey_id: UUID,
        reminded: Sequence[RemindedThread],
        undo_log: UndoLog,
        drift: DriftAction = DriftAction.NONE,
        director_reason: str = "",
        promised_topic: str = "",
        lead: str = "",
    ) -> PlannedStage | HeldBack | None:
        """Plan and save the reply on a Reflect Journey.

        A failed or unreadable call falls back to a plain aim toward the
        step's goal, with no Moves, Knowledge or Step Check. A plan must
        move the step or give a valid "not now" (`plan_or_hold_back`); a
        held-back plan is not saved.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            journey_id: The Reflect Journey the Director picked.
            reminded: The Life Threads in mind.
            undo_log: Takes back what the plan saves if the reply is dropped.
            drift: What the reply does about a Drift: pull them back, or,
                past the limit, ask whether to go on now or another time,
                with no model call.
            director_reason: Why the Conversation Director picked this
                Journey now, shown to the planner.
            promised_topic: The note on the waiting Promised Topic, which
                the planner may hold the Journey back for; "" for none.
            lead: The note on the waiting Lead, which the planner may hold
                the Journey back for; "" for none.

        Returns:
            The saved form and the Reply Brief; a HeldBack when the planner
            held the Journey back; None when the Journey is gone, ended or
            has no Formulation or step left. For both, the Casual Planner
            plans the reply.
        """
        user_id = snapshot.user.id
        journeys = self._repositories.journeys.list_for_user(user_id)
        formulations = formulations_by_id(self._repositories, user_id)
        opened = open_reflect_journey(journeys, formulations, journey_id)
        if opened is None:
            return None
        journey, formulation = opened
        now = self._clock.now()
        journey = self._skip_links_when_alone(journey, formulations, now, undo_log)
        step = next_step(journey)
        if step is None:
            return None
        terms = step_terms_of(
            journey,
            snapshot.tier,
            now,
            self._journey_manager.cap_reached(snapshot, now),
            snapshot.user.check_ins.is_paused_at(now),
        )
        names = journey_names(journeys, formulations)
        name = names.get(journey.id, formulation.plain_name)
        if drift == DriftAction.ASK_TO_GO_ON:
            return plan_ask_to_go_on(
                self._repositories,
                understanding,
                recent,
                journey,
                name,
                now,
                undo_log,
                terms,
            )
        moves = reflect_moves(snapshot, self._repositories.moves.list_all())
        knowledge_entries = dict(
            enumerate(
                self._concepts_to_think_with(
                    snapshot, journey, journeys, formulation, recent
                ),
                start=1,
            )
        )
        earlier = self._repositories.stage_plans.list_for_journey(
            journey.id, EARLIER_PLANS_SHOWN
        )
        description = describe_for_reflect_planner(
            snapshot,
            understanding,
            saved,
            reminded,
            [details.name for details in list_life_areas(self._repositories)],
            describe_journey_list(journeys, names),
            journey,
            name,
            describe_step_notes(journey, terms, snapshot),
            formulation,
            self._step_reader.describe(snapshot, journey, step.step, formulations),
            describe_journey_gap_notes(self._repositories, user_id, journey),
            knowledge_entries,
            moves,
            earlier,
            recent,
            drift,
            director_reason,
        )
        form = plan_or_hold_back(
            lambda text: self._ask(snapshot, text, knowledge_entries, moves),
            description,
            journey.id,
            must_move_the_step(moves, journey, terms),
            understanding.form.overwhelmed,
            promised_topic,
            lead,
        )
        if isinstance(form, HeldBack):
            return form
        stage_plan = StagePlan(
            id=uuid4(),
            user_id=user_id,
            journey_id=journey.id,
            conversation_id=recent.conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            step=step.step,
            form=form or StagePlanForm(step_aim=FALLBACK_AIM),
            made_at=now,
        )
        save_stage_plan(self._repositories, stage_plan, undo_log)
        knowledge = knowledge_lookup(stage_plan.form, knowledge_entries)
        return PlannedStage(
            stage_plan=stage_plan,
            brief=reflect_reply_brief(
                name,
                step.step,
                stage_plan.form,
                formulation,
                moves,
                understanding,
                re_anchor_note(journey, earlier, recent.conversation_id),
                awaits_invitation(journey) and not stage_plan.form.starts_now,
            ),
            knowledge=knowledge,
            journey=journey,
            step_terms=terms,
        )

    def record_after_reply(
        self, snapshot: UserSnapshot, conversation_id: UUID, planned: PlannedStage
    ) -> None:
        """Keep the step the sent reply worked on, or the invitation it asked.

        On a Journey not started yet the reply asked its stage invitation:
        it is kept as an ask on the first step, and Journey judging applies
        their answer at Conversation end; when they had already said yes to
        now, the step moves to in progress too. Otherwise the step is kept
        as a Journey ask and moves to in progress, so Journey judging still
        applies a time, "no", brush-offs and Origins avoided at Conversation
        end. A step the Director could pick only because they raised it
        (paused by brush-offs, a time still to come, the weekly cap used) is
        raised by the User; one whose agreed time has come is a Follow-up woven into
        the reply, so it isn't also sent on its own.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            planned: What the planner planned for the reply.
        """
        if record_invitation_reply(
            self._journey_manager, snapshot, conversation_id, planned
        ):
            return
        terms = planned.step_terms
        if terms is None or terms.step.step != planned.stage_plan.step:
            return
        self._journey_manager.record_taken(
            snapshot,
            conversation_id,
            terms,
            raised_by_user=terms.only_if_they_raise,
        )

    def _skip_links_when_alone(
        self,
        journey: Journey,
        formulations: Mapping[UUID, Formulation],
        now: datetime,
        undo_log: UndoLog,
    ) -> Journey:
        """Skip Links, and save it, when it is next and nothing can be linked.

        Args:
            journey: The Reflect Journey.
            formulations: The User's Formulations, by ID.
            now: The current time.
            undo_log: Puts the Journey back if the reply is dropped.

        Returns:
            The Journey as it now stands.
        """
        changed = skip_links_when_alone(
            journey, has_other_recognised(journey, list(formulations.values())), now
        )
        if changed != journey:
            self._repositories.journeys.save(changed)
            undo_log.add(lambda: self._repositories.journeys.save(journey))
        return changed

    def _concepts_to_think_with(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        journeys: Sequence[Journey],
        formulation: Formulation,
        recent: RecentMessages,
    ) -> list[KnowledgeEntry]:
        """Find the concepts the planner thinks with.

        Args:
            snapshot: The User being answered.
            journey: The Reflect Journey.
            journeys: The User's Journeys, for the quotes on its path.
            formulation: Its Formulation.
            recent: The Recent Messages, ending with the Message.

        Returns:
            The concepts linked `pairs_with` to the Formulation's item, then
            up to `STAGE_EXTRAS_CAP` concepts matched to the Journey's quotes
            and their latest message; each once, all published.
        """
        knowledge_base = self._repositories.knowledge_base
        items = knowledge_base.published([formulation.knowledge_version_id])
        linked = [
            entry
            for entry in (
                knowledge_base.linked_to(items[0].slug, KnowledgeLinkKind.PAIRS_WITH)
                if items
                else []
            )
            if entry.type in REFLECT_KNOWLEDGE_TYPES
        ]
        return self._knowledge_search.candidates_for_journey(
            snapshot, linked, journey, journeys, recent, REFLECT_KNOWLEDGE_TYPES
        )

    def _ask(
        self,
        snapshot: UserSnapshot,
        description: str,
        knowledge_entries: Mapping[int, KnowledgeEntry],
        moves: Sequence[Move],
    ) -> StagePlanForm | None:
        """Ask the model to plan the reply, with the Outlook before the prompt.

        Args:
            snapshot: The User being answered.
            description: What it is given.
            knowledge_entries: The concepts it was shown, by number.
            moves: The Moves it was shown.

        Returns:
            The form; None if the call failed or the answer can't be read.
        """
        try:
            answer = ask_reflect_stage_planner_model(
                self._chat_model, snapshot, description
            )
        except Exception:
            logger.exception("The Reflect Stage Planner call failed")
            return None
        form = read_stage_plan_form(answer, knowledge_entries, moves)
        if form is None:
            logger.warning("The Reflect Stage Planner's form couldn't be read")
        return form
