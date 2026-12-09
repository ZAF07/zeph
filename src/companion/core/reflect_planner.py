"""The Reflect Stage Planner: plans a reply on one Reflect Journey (ADR-0044).

When the Conversation Director picks a Reflect Journey, this planner plans
the reply instead of the Casual Planner, following the Understand Stage
Planner's pattern. It is shown the shared base (User Portrait, Life Threads
and life areas, the Journey list), the Journey's step with its goal, Exit
criteria, the earlier steps' outcomes with context and the Journey's Gap
notes, the recognised Formulation, what the step reads (`reflect_steps`),
concept Knowledge only to pick from, the stage's Admin-set Moves and its own
earlier forms for that Journey. It never sees Curiosities or Learning Aims.
Its form becomes a Reply Brief, and it may flag the step to be judged by the
Step Check once the reply is sent.
"""

import logging
from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.casual_planner import format_knowledge_entry_for_choosing
from companion.core.conversation_director import journey_names
from companion.core.direction_rules import DriftAction, describe_drift_for_planner
from companion.core.gap_notes import describe_gap_notes_for
from companion.core.journey_evidence import WITH_CONTEXT
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
    OfferedStep,
    is_started,
    next_step,
    skip_links_when_alone,
    step_terms_of,
)
from companion.core.journeys import (
    JourneySteering,
    JourneySteps,
    formulations_by_id,
    journey_cap_reached,
    step_notes,
)
from companion.core.life_map import list_life_areas
from companion.core.life_threads import RemindedThread, describe_reminded_threads
from companion.core.memory_retrieval import SavedMemory, format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    Direction,
    Formulation,
    GapNote,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    KnowledgeEntry,
    KnowledgeType,
    ModelStep,
    Move,
    StagePlan,
    StagePlanForm,
    TakenJourneyStep,
    Understanding,
    UserSnapshot,
)
from companion.core.platform_settings import (
    PERSONA_OUTLOOK,
    REFLECT_STAGE_MOVES,
    REFLECT_STAGE_PLANNER_MODEL,
    REFLECT_STAGE_PLANNER_PROMPT,
    REFLECT_STAGE_PLANNER_THINKING,
    thinking_to_use,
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
from companion.core.understand_planner import (
    EARLIER_PLANS_SHOWN,
    FALLBACK_AIM,
    PlannedStage,
    describe_journey_list,
    describe_steps_so_far,
    format_earlier_stage_plan,
    knowledge_lookup,
    mood_lines,
    plan_ask_to_go_on,
    read_stage_plan_form,
    understand_moves,
)
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
)
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

REFLECT_KNOWLEDGE_TYPES = frozenset({KnowledgeType.CONCEPT})
GAP_NOTES_SHOWN = 10
GAP_NOTES_HEADING = (
    "Gap notes: their words in casual chat that filled a gap in this Journey, "
    f"{WITH_CONTEXT}"
)
NOT_STARTED_NOTE = (
    "Not started yet: Zeph invited them to it. Unless their latest messages "
    "say yes to looking at it now, only ask whether they'd like to, now or "
    "another day, and leave check_step_exit false."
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
        f"The possible reason they recognised: {formulation.hypothesis}\n"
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
        knowledge_entries: The concepts it may pick, by number.
        moves: The Moves it may make.
        earlier: Its earlier forms for this Journey, oldest first.
        recent: The Recent Messages.
        drift: What the reply does about a Drift; only a pull-back is
            shown.

    Returns:
        The time, the Understanding, any pull-back note, the shared base,
        this Journey's step, goal, Exit criteria, earlier outcomes and Gap
        notes, the Formulation,
        what the step reads, the Knowledge, the Moves, the earlier forms and
        the recent messages.
    """
    step = next_step(journey)
    assert step is not None
    criteria = snapshot.settings.get(EXIT_CRITERIA_SETTINGS[step.step])
    knowledge_lines = "\n".join(
        format_knowledge_entry_for_choosing(number, entry)
        for number, entry in knowledge_entries.items()
    )
    move_lines = "\n".join(f"- {move.name}: {move.when_it_fits}" for move in moves)
    earlier_lines = "\n".join(format_earlier_stage_plan(plan) for plan in earlier)
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"The Understanding of their latest message:\n"
        f"{describe_understanding(understanding.form)}\n\n"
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
        f"Knowledge entries you may use (concepts only):\n"
        f"{knowledge_lines or 'None.'}\n\n"
        f"Moves you may make:\n{move_lines or 'None.'}\n\n"
        f"Your earlier plans for this Journey, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def describe_step_notes(
    journey: Journey, terms: OfferedStep | None, time_zone: str | None
) -> str:
    """Write when the planner may take the Journey's step.

    Args:
        journey: The Reflect Journey.
        terms: The terms its step may be taken on; None for none.
        time_zone: The User's IANA time zone, for an agreed time.

    Returns:
        The note that it isn't started yet, or the notes on its agreed time
        and on taking it only if they raise it; "" for none.
    """
    if not is_started(journey) and (terms is None or not terms.only_if_they_raise):
        return NOT_STARTED_NOTE
    return " ".join(step_notes(terms, time_zone)) if terms else ""


def reflect_reply_brief(
    name: str,
    step: JourneyStepName,
    form: StagePlanForm,
    formulation: Formulation,
    moves: Sequence[Move],
    understanding: Understanding,
) -> ReplyBrief:
    """Turn a Reflect Stage Planner form into a Reply Brief.

    Args:
        name: The Journey's plain name.
        step: The step planned for.
        form: The form.
        formulation: The Journey's Formulation.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.

    Returns:
        A Brief with the Reflect Direction: the Journey, step and goal, the
        step aim, the possible reason they recognised, the step's own
        guidance (Origins gentle and optional, What I see now in their own
        words), the Read, the Moves and the mood.
    """
    lines = [
        f'What this reply is for: the Reflect Journey on "{name}", step '
        f"{STEP_NAMES[step]}. The step's goal: {STEP_GOALS[step]}",
        f"This reply's aim: {form.step_aim}",
        f"The possible reason they recognised: {formulation.hypothesis}",
    ]
    if step in STEP_GUIDANCE:
        lines.append(STEP_GUIDANCE[step])
    by_name = {move.name: move for move in moves}
    return ReplyBrief(
        direction=Direction.REFLECT,
        aim="\n".join(lines),
        read=form.read,
        lead_move=by_name.get(form.lead_move) if form.lead_move else None,
        support_move=by_name.get(form.support_move) if form.support_move else None,
        tone=mood_lines(understanding),
    )


def ask_reflect_stage_planner_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Reflect Stage Planner's model call, as the reply path makes it.

    The Outlook comes before the planner's prompt, with its model and
    thinking. The reply path and the Eval both call this.

    Args:
        chat_model: Plans the reply and records the tokens used.
        snapshot: The User being answered.
        description: What the planner is given.

    Returns:
        The model's answer, not yet read.
    """
    settings = snapshot.settings
    return chat_model.generate(
        snapshot=snapshot,
        step=ModelStep.REFLECT_STAGE_PLANNER,
        model=settings.get(REFLECT_STAGE_PLANNER_MODEL),
        thinking=thinking_to_use(
            settings, REFLECT_STAGE_PLANNER_MODEL, REFLECT_STAGE_PLANNER_THINKING
        ),
        instructions=(
            f"{settings.get(PERSONA_OUTLOOK)}\n\n"
            f"{settings.get(REFLECT_STAGE_PLANNER_PROMPT)}"
        ),
        history=[ChatLine(role=ChatRole.USER, text=description)],
    )


def reflect_moves(snapshot: UserSnapshot, moves: Sequence[Move]) -> list[Move]:
    """List the Moves the Reflect stage may make.

    Args:
        snapshot: The User being answered, for the Admin-set Move names.
        moves: Every Move, in order.

    Returns:
        The Moves named in the Reflect stage's setting, in their order.
    """
    return understand_moves(moves, snapshot.settings.get(REFLECT_STAGE_MOVES))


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
            embedder: Finds the route and lens each step reads, by meaning.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._step_reader = ReflectStepReader(repositories, embedder)
        self._steering = JourneySteering(repositories, embedder, clock)

    def plan(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        saved: SavedMemory,
        journey_id: UUID,
        reminded: Sequence[RemindedThread],
        knowledge_candidates: Sequence[KnowledgeEntry],
        drift: DriftAction = DriftAction.NONE,
    ) -> PlannedStage | None:
        """Plan and save the reply on a Reflect Journey.

        A failed or unreadable call falls back to a plain aim toward the
        step's goal, with no Moves, Knowledge or Step Check.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            journey_id: The Reflect Journey the Director picked.
            reminded: The Life Threads in mind.
            knowledge_candidates: The published Knowledge that matches the
                Message, best first.
            drift: What the reply does about a Drift: pull them back, or,
                past the limit, ask whether to go on now or another time,
                with no model call.

        Returns:
            The saved form and the Reply Brief; None when the Journey is
            gone, ended or has no Formulation or step left, so the Casual
            Planner plans the reply.
        """
        user_id = snapshot.user.id
        journeys = self._repositories.journeys.list_for_user(user_id)
        formulations = formulations_by_id(self._repositories, user_id)
        opened = open_reflect_journey(journeys, formulations, journey_id)
        if opened is None:
            return None
        journey, formulation = opened
        now = self._clock.now()
        journey = self._skip_links_when_alone(journey, formulations, now)
        step = next_step(journey)
        if step is None:
            return None
        terms = step_terms_of(
            journey,
            snapshot.tier,
            now,
            journey_cap_reached(self._repositories, snapshot, now),
            snapshot.user.check_ins.is_paused_at(now),
        )
        names = journey_names(journeys, formulations)
        name = names.get(journey.id, formulation.plain_name)
        if drift == DriftAction.ASK_TO_GO_ON:
            return plan_ask_to_go_on(
                self._repositories, understanding, recent, journey, name, now, terms
            )
        moves = reflect_moves(snapshot, self._repositories.moves.list_all())
        knowledge_entries = dict(
            enumerate(
                [
                    entry
                    for entry in knowledge_candidates
                    if entry.type in REFLECT_KNOWLEDGE_TYPES
                ],
                start=1,
            )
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
            describe_step_notes(journey, terms, snapshot.user.time_zone),
            formulation,
            self._step_reader.describe(snapshot, journey, step.step, formulations),
            self._gap_notes(user_id, journey),
            knowledge_entries,
            moves,
            self._repositories.stage_plans.list_for_journey(
                journey.id, EARLIER_PLANS_SHOWN
            ),
            recent,
            drift,
        )
        form = self._ask(snapshot, description, knowledge_entries, moves)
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
        self._repositories.stage_plans.add(stage_plan)
        knowledge = knowledge_lookup(stage_plan.form, knowledge_entries)
        return PlannedStage(
            stage_plan=stage_plan,
            brief=reflect_reply_brief(
                name, step.step, stage_plan.form, formulation, moves, understanding
            ),
            knowledge=knowledge,
            journey=journey,
            step_terms=terms,
        )

    def record_after_reply(
        self, snapshot: UserSnapshot, conversation_id: UUID, planned: PlannedStage
    ) -> None:
        """Keep the step the sent reply worked on, as a step the Casual Planner took.

        Nothing is kept on a Journey not started yet: its invitation is what
        was asked, and Journey judging starts it at Conversation end on
        their yes. Otherwise the step is kept as a Journey ask and moves to
        in progress, so Journey judging still applies a time, "no",
        brush-offs and Origins avoided at Conversation end. A step the
        Director could pick only because they raised it (paused by
        brush-offs, a time still to come, the weekly cap used) is raised by
        the User; one whose agreed time has come is a Follow-up woven into
        the reply, so it isn't also sent on its own.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            planned: What the planner planned for the reply.
        """
        terms = planned.step_terms
        if terms is None or terms.step.step != planned.stage_plan.step:
            return
        self._steering.record_taken(
            snapshot,
            conversation_id,
            TakenJourneyStep(
                journey_step_id=terms.step.id,
                raised_by_user=terms.only_if_they_raise,
            ),
            JourneySteps(offered={1: terms}),
        )

    def _skip_links_when_alone(
        self,
        journey: Journey,
        formulations: Mapping[UUID, Formulation],
        now: datetime,
    ) -> Journey:
        """Skip Links, and save it, when it is next and nothing can be linked.

        Args:
            journey: The Reflect Journey.
            formulations: The User's Formulations, by ID.
            now: The current time.

        Returns:
            The Journey as it now stands.
        """
        changed = skip_links_when_alone(
            journey, has_other_recognised(journey, list(formulations.values())), now
        )
        if changed != journey:
            self._repositories.journeys.save(changed)
        return changed

    def _gap_notes(self, user_id: UUID, journey: Journey) -> str:
        """Write the Journey's latest Gap notes for the planner.

        Args:
            user_id: The User.
            journey: The Journey.

        Returns:
            The latest notes with their heading and context; "" for none.
        """
        notes: list[GapNote] = self._repositories.gap_notes.list_for_journeys(
            [journey.id]
        )
        return describe_gap_notes_for(
            self._repositories, user_id, GAP_NOTES_HEADING, notes[-GAP_NOTES_SHOWN:]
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
