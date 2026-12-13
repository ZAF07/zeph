"""The Act Stage Planner: plans a reply on one Act Journey or a Direct ask (ADR-0044).

When the Conversation Director picks an Act Journey, this planner plans the
reply instead of the Casual Planner, following the Reflect Stage Planner's
pattern. It is shown the shared base (User Portrait, Life Threads and life
areas, the Journey list), the Journey's step with its goal, Exit criteria,
the earlier steps' outcomes with context and the Journey's Gap notes, the
Formulation if there is one, what the step reads (`act_steps`: the
practices it may offer, the Change Plan with the goal and every try shown
with the exchange it was said in), practice Knowledge only (published, never
made up), the stage's Admin-set Moves and its own earlier forms for that
Journey. It never sees Curiosities or Learning Aims. Its form becomes a
Reply Brief, and it may flag the step to be judged by the Step Check once
the reply is sent.

When the Director picks an Act Tier User's Direct ask, it makes the offer
from the Admin-edited lines and reads their choice (`act_ask`), and code
turns the choice into the next Direction once the reply is sent.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from uuid import UUID, uuid4

from companion.core.act_ask import (
    AskContext,
    DirectAsk,
    PreparedAsk,
    describe_act_ask,
    describe_earlier_act_ask,
    open_theories,
    read_act_ask,
)
from companion.core.act_steps import ActStepReader
from companion.core.direction_rules import (
    DriftAction,
    describe_drift_for_planner,
    journey_name,
)
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    hypothesis_with_scope,
)
from companion.core.journey_evidence import WITH_CONTEXT
from companion.core.journey_manager import JourneyManager
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
    OfferedStep,
    awaits_invitation,
    formulation_of,
    is_direct_ask_journey,
    next_step,
    step_terms_of,
)
from companion.core.journeys import (
    formulations_by_id,
    journey_names,
)
from companion.core.json_answer import read_json_object
from companion.core.knowledge_retrieval import format_knowledge_for_planner
from companion.core.life_map import list_life_areas
from companion.core.life_threads import RemindedThread, describe_reminded_threads
from companion.core.memory_retrieval import SavedMemory, format_local_time
from companion.core.models import (
    ActAsk,
    DirectAskRecord,
    Direction,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    KnowledgeEntry,
    KnowledgeLookup,
    KnowledgeType,
    ModelStep,
    Move,
    StagePlan,
    StagePlanForm,
    Tier,
    Understanding,
    UserSnapshot,
)
from companion.core.observations import describe_observation
from companion.core.platform_settings import (
    ACT_STAGE_MOVES,
    ACT_STAGE_PLANNER_MODEL,
    ACT_STAGE_PLANNER_PROMPT,
    ACT_STAGE_PLANNER_THINKING,
    INVITATION_LINES_ACT_NO_FORMULATION,
    INVITATION_LINES_ACT_OPEN_FORMULATIONS,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.reply_brief import ReplyBrief
from companion.core.stage_knowledge import STAGE_EXTRAS_CAP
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

ACT_KNOWLEDGE_TYPES = frozenset({KnowledgeType.PRACTICE})
JOURNEY_PRACTICES_HEADING = (
    "Practices you may use, each in full (the step's own first: those linked "
    "to the possible reason, or the one they chose; then up to "
    f"{STAGE_EXTRAS_CAP} matching what they said on this Journey and their "
    "goal). Published practices only; never one not listed:"
)
DIRECT_ASK_PRACTICES_HEADING = (
    "Practices you may use, each in full (published practices only; never one "
    "not listed):"
)
PRACTICES_NOW_SHOWN = 2
DIRECT_ASK_AIM = "What this reply is for: their Direct ask for help."
FALLBACK_DIRECT_ASK_AIM = "Answer what they asked warmly, in a line or two."
ANOTHER_TIME_NOTE = (
    "They asked for help with this before and chose to look at why another "
    'time: {about}\nTheir words, kept then: "{quote}"\nZeph comes back to it '
    "now. Ask whether they'd like to look at why now; when their latest "
    'message says yes, fill "act_ask" with "understand": "now" (the case '
    '"no_formulation", their quote as above).'
)


@dataclass(frozen=True)
class PlannedDirectAsk:
    """What the Act Stage Planner adds to a reply on a Direct ask.

    Attributes:
        form: The planner's form, its Knowledge held to the entries shown.
        act_ask: The ask as it read it: the offer or their choice; None for
            none read.
        brief: The Reply Brief, its Knowledge still to be recalled.
        knowledge: The practices it picked; None for none.
        prepared: What the reply does about the ask and keeps once sent;
            None when it read none.
        journey: The Understand Journey of "another time" it takes up; None
            for a new ask.
        step_terms: The terms that Journey's step may be taken on; None for
            none.
    """

    form: StagePlanForm
    act_ask: ActAsk | None
    brief: ReplyBrief
    knowledge: KnowledgeLookup | None
    prepared: PreparedAsk | None
    journey: Journey | None = None
    step_terms: OfferedStep | None = None


def practice_entries(
    step_practices: Sequence[KnowledgeEntry],
    knowledge_candidates: Sequence[KnowledgeEntry],
) -> dict[int, KnowledgeEntry]:
    """Number the practices the Act Stage Planner may pick from.

    Args:
        step_practices: The practices the step reads, first.
        knowledge_candidates: The published Knowledge that matches the
            Message, best first.

    Returns:
        The practices only, each once, by number from 1.
    """
    seen: set[UUID] = set()
    practices: list[KnowledgeEntry] = []
    for entry in [*step_practices, *knowledge_candidates]:
        if entry.type in ACT_KNOWLEDGE_TYPES and entry.version_id not in seen:
            seen.add(entry.version_id)
            practices.append(entry)
    return dict(enumerate(practices, start=1))


def describe_practices(
    knowledge_entries: Mapping[int, KnowledgeEntry],
    moves: Sequence[Move],
    tier: Tier,
    heading: str = JOURNEY_PRACTICES_HEADING,
) -> str:
    """Write the practices and Moves the planner may pick.

    Each practice is shown in full (`format_knowledge_for_planner`), its Act
    fields gated by the User's Tier and its "Not right when" always shown.

    Args:
        knowledge_entries: The practices, by number.
        moves: The Moves it may make.
        tier: The User's Tier.
        heading: The practices' heading: on a Journey or a Direct ask.

    Returns:
        The practices under their heading, then the Moves under theirs.
    """
    knowledge_lines = "\n\n".join(
        format_knowledge_for_planner(number, entry, tier)
        for number, entry in knowledge_entries.items()
    )
    move_lines = "\n".join(f"- {move.name}: {move.when_it_fits}" for move in moves)
    return (
        f"{heading}\n{knowledge_lines or 'None.'}\n\n"
        f"Moves you may make:\n{move_lines or 'None.'}"
    )


def describe_shared_base(
    snapshot: UserSnapshot,
    understanding: Understanding,
    saved: SavedMemory,
    reminded: Sequence[RemindedThread],
    life_area_names: Sequence[str],
    journey_list: str,
    drift: DriftAction = DriftAction.NONE,
    director_reason: str = "",
) -> str:
    """Write the shared base every Stage Planner is given.

    Args:
        snapshot: The User being answered.
        understanding: The Understanding of their latest message.
        saved: The User's saved memory, for the User Portrait.
        reminded: The Life Threads in mind.
        life_area_names: Every life area's name.
        journey_list: The User's Journeys, at a high level.
        drift: What the reply does about a Drift; only a pull-back is
            written.
        director_reason: Why the Conversation Director picked this Journey
            now; "" for none.

    Returns:
        The time, the Understanding, the Director's reason, any pull-back
        note, the User Portrait,
        the Life Threads, the life areas and the Journeys.
    """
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
        f"Their Journeys:\n{journey_list}"
    )


def describe_for_act_planner(
    snapshot: UserSnapshot,
    shared_base: str,
    journey: Journey,
    name: str,
    step_notes: str,
    formulation: Formulation | None,
    step_reads: str,
    gap_notes: str,
    choices: str,
    earlier: Sequence[StagePlan],
    recent: RecentMessages,
) -> str:
    """Write what the Act Stage Planner is given on an Act Journey.

    Args:
        snapshot: The User being answered.
        shared_base: The shared base, written out.
        journey: The Act Journey being planned.
        name: Its plain name.
        step_notes: When the step may be taken: not started yet, an agreed
            time come or to come, or only if they raise it; "" for none.
        formulation: The Formulation it is about; None for none.
        step_reads: What the step reads: its guidance, the goal, the
            practices and the Change Plan.
        gap_notes: The Journey's Gap notes, with their heading; "" for none.
        choices: The practices and Moves it may pick, written out.
        earlier: Its earlier forms for this Journey, oldest first.
        recent: The Recent Messages.

    Returns:
        The shared base, this Journey's step, goal, Exit criteria, earlier
        outcomes and Gap notes, the Formulation, what the step reads, the
        practices, the Moves, the earlier forms and the recent messages.
    """
    step = next_step(journey)
    assert step is not None
    criteria = snapshot.settings.get(EXIT_CRITERIA_SETTINGS[step.step])
    earlier_lines = "\n".join(format_earlier_stage_plan(plan) for plan in earlier)
    notes_part = f"{step_notes}\n" if step_notes else ""
    reason = (
        f"The possible reason it is about: {hypothesis_with_scope(formulation)}"
        if formulation is not None
        else "The possible reason it is about: none; they asked for practices."
    )
    return (
        f"{shared_base}\n\n"
        f'This Journey: "{name}", Act, step {STEP_NAMES[step.step]}.\n'
        f"{notes_part}"
        f"The step's goal: {STEP_GOALS[step.step]}\n"
        f"The step's Exit criteria (what is still missing until they hold):\n"
        f"{criteria}\n\n"
        f"What they said at earlier steps, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{gap_notes or 'Gap notes: none.'}\n\n"
        f"{reason}\n\n"
        f"What this step reads:\n{step_reads}\n\n"
        f"{choices}\n\n"
        f"Your earlier plans for this Journey, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def describe_for_direct_ask(
    snapshot: UserSnapshot,
    shared_base: str,
    ask_section: str,
    another_time: str,
    earlier: Sequence[DirectAskRecord],
    choices: str,
    recent: RecentMessages,
) -> str:
    """Write what the Act Stage Planner is given on a Direct ask.

    Args:
        snapshot: The User being answered.
        shared_base: The shared base, written out.
        ask_section: The cases with their example lines, the theories and
            how to fill the choice.
        another_time: The note on the "another time" Journey taken up; ""
            for a new ask.
        earlier: Its earlier Direct ask forms in this Conversation, oldest
            first.
        choices: The practices and Moves it may pick, written out.
        recent: The Recent Messages.

    Returns:
        The shared base, the Direct ask with its cases and lines, any
        "another time" Journey, the earlier Direct ask forms, the practices,
        the Moves and the recent messages.
    """
    earlier_lines = "\n".join(
        f"- {describe_earlier_act_ask(record.act_ask)}"
        if record.act_ask is not None
        else f"- {record.step_aim}"
        for record in earlier
    )
    another_section = f"{another_time}\n\n" if another_time else ""
    return (
        f"{shared_base}\n\n"
        f"This reply is on their Direct ask for help.{ask_section}\n\n"
        f"{another_section}"
        f"Your earlier plans on their Direct ask in this Conversation, oldest "
        f"first:\n{earlier_lines or 'None yet.'}\n\n"
        f"{choices}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def act_reply_brief(
    name: str,
    step: JourneyStepName,
    form: StagePlanForm,
    formulation: Formulation | None,
    moves: Sequence[Move],
    understanding: Understanding,
    re_anchor: str | None = None,
    inviting: bool = False,
) -> ReplyBrief:
    """Turn an Act Stage Planner form on a Journey into a Reply Brief.

    Args:
        name: The Journey's plain name.
        step: The step planned for.
        form: The form.
        formulation: The Journey's Formulation; None for none.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.
        re_anchor: The re-anchor note when the reply carries on a Journey
            from an earlier Conversation; None otherwise.
        inviting: Whether the reply only invites them to start the stage,
            its Journey not started yet: then it makes no Move, so the
            invitation is its only question.

    Returns:
        A Brief with the Act Direction: the Journey, step and goal, the step
        aim, the possible reason if any, any re-anchor note or invitation
        line, the Read, the Moves and the mood.
    """
    lines = [
        f'What this reply is for: the Act Journey on "{name}", step '
        f"{STEP_NAMES[step]}. The step's goal: {STEP_GOALS[step]}",
        f"This reply's aim: {form.step_aim}",
    ]
    if formulation is not None:
        lines.append(
            f"The possible reason they recognised: {hypothesis_with_scope(formulation)}"
        )
    if re_anchor is not None:
        lines.append(re_anchor)
    if inviting:
        lines.append(INVITATION_BRIEF_LINE)
    return brief_with_moves(lines, form, () if inviting else moves, understanding)


def direct_ask_brief(
    form: StagePlanForm,
    prepared: PreparedAsk | None,
    moves: Sequence[Move],
    understanding: Understanding,
) -> ReplyBrief:
    """Turn an Act Stage Planner form on a Direct ask into a Reply Brief.

    Args:
        form: The form.
        prepared: What the reply does about the ask; None for none read.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.

    Returns:
        A Brief with the Act Direction: the Direct ask, the aim and what the
        reply does about it (the offer, or their choice), the Read, the
        Moves and the mood.
    """
    lines = [DIRECT_ASK_AIM, f"This reply's aim: {form.step_aim}"]
    if prepared is not None and prepared.reply_section:
        lines.append(prepared.reply_section)
    return brief_with_moves(lines, form, moves, understanding)


def brief_with_moves(
    lines: Sequence[str],
    form: StagePlanForm,
    moves: Sequence[Move],
    understanding: Understanding,
) -> ReplyBrief:
    """Make an Act Reply Brief from its aim lines and the form's Moves.

    Args:
        lines: The aim, one line each.
        form: The form.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.

    Returns:
        The Brief.
    """
    by_name = {move.name: move for move in moves}
    return ReplyBrief(
        direction=Direction.ACT,
        aim="\n".join(lines),
        read=form.read,
        lead_move=by_name.get(form.lead_move) if form.lead_move else None,
        support_move=by_name.get(form.support_move) if form.support_move else None,
        tone=mood_lines(understanding),
    )


ACT_STAGE_PLANNER = StagePlannerSettings(
    step=ModelStep.ACT_STAGE_PLANNER,
    model=ACT_STAGE_PLANNER_MODEL,
    thinking=ACT_STAGE_PLANNER_THINKING,
    prompt=ACT_STAGE_PLANNER_PROMPT,
)


def ask_act_stage_planner_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Act Stage Planner's model call, as the reply path makes it.

    The reply path and the Eval both call this (`ask_stage_planner_model`).

    Args:
        chat_model: Plans the reply and records the tokens used.
        snapshot: The User being answered.
        description: What the planner is given.

    Returns:
        The model's answer, not yet read.
    """
    return ask_stage_planner_model(chat_model, snapshot, description, ACT_STAGE_PLANNER)


def act_moves(snapshot: UserSnapshot, moves: Sequence[Move]) -> list[Move]:
    """List the Moves the Act stage may make.

    Args:
        snapshot: The User being answered, for the Admin-set Move names.
        moves: Every Move, in order.

    Returns:
        The Moves named in the Act stage's setting, in their order.
    """
    return stage_moves(moves, snapshot.settings.get(ACT_STAGE_MOVES))


def open_act_journey(journeys: Sequence[Journey], journey_id: UUID) -> Journey | None:
    """Find an Act Journey still open.

    Args:
        journeys: The User's Journeys.
        journey_id: The Journey wanted.

    Returns:
        The Journey; None when it is gone, isn't an Act one or has ended.
    """
    journey = next((item for item in journeys if item.id == journey_id), None)
    if (
        journey is None
        or journey.stage != JourneyStage.ACT
        or journey.status == JourneyStatus.ENDED
    ):
        return None
    return journey


def read_act_ask_field(
    answer: str, theories: Mapping[int, Formulation]
) -> ActAsk | None:
    """Read the `act_ask` field of the planner's answer on a Direct ask.

    Args:
        answer: The model's answer: JSON, maybe with prose or ```json marks
            around it.
        theories: The theories it was shown, by number.

    Returns:
        The ask; None when there is none or it can't be read.
    """
    parsed = read_json_object(answer)
    if parsed is None:
        return None
    return read_act_ask(parsed.get("act_ask"), theories)


def ask_topic(earlier: Sequence[DirectAskRecord], understanding: Understanding) -> str:
    """Say what a Direct ask is about, to search practices with.

    Args:
        earlier: The Conversation's earlier Direct ask records, oldest first.
        understanding: The Understanding of their latest message.

    Returns:
        The latest earlier ask's sentence and their words; else what the
        Understanding says they mean.
    """
    asked = [record.act_ask for record in earlier if record.act_ask is not None]
    if asked:
        return f"{asked[-1].about} {asked[-1].quote}"
    return understanding.form.means


def with_practices_for_practices_now(
    form: StagePlanForm,
    act_ask: ActAsk | None,
    topic_practices: Sequence[KnowledgeEntry],
) -> StagePlanForm:
    """Give a "practices now" reply the practices found for their topic.

    When they chose practices now and the planner picked none, the reply
    gets the two best practices found for what they asked help with (the
    first ones listed to it), so it never has to make one up; with none
    found it is told to say so.

    Args:
        form: The planner's form.
        act_ask: The ask as it read it; None for none.
        topic_practices: The practices found for their topic, best first.

    Returns:
        The form, its Knowledge filled when it was empty on practices now.
    """
    if act_ask is None or not act_ask.practices_now or form.knowledge:
        return form
    return replace(
        form,
        knowledge=tuple(
            entry.version_id for entry in topic_practices[:PRACTICES_NOW_SHOWN]
        ),
    )


def describe_another_time(about: str, quote: str) -> str:
    """Write the note on the "another time" Journey taken up.

    Args:
        about: What they asked help with, as its Observation says it.
        quote: Their words, kept then.

    Returns:
        The note: what they asked, their words and how to fill the ask.
    """
    return ANOTHER_TIME_NOTE.format(about=about, quote=quote)


class ActStagePlanner:
    """Plans each reply on an Act Journey or a Direct ask, and keeps its form."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
        direct_ask: DirectAsk,
    ) -> None:
        """Set up the planner.

        Args:
            repositories: Where Journeys, Formulations, Moves, Knowledge, Gap
                notes, Change Plans, Stage Planner forms and Direct ask
                forms are stored.
            chat_model: Plans the reply and records the tokens used.
            embedder: Finds the practices a step may offer, by meaning.
            clock: Tells the current time.
            direct_ask: Works out and keeps what a Direct ask choice does.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._direct_ask = direct_ask
        self._step_reader = ActStepReader(repositories, embedder)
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
        """Plan and save the reply on an Act Journey.

        A failed or unreadable call falls back to a plain aim toward the
        step's goal, with no Moves, Knowledge or Step Check. A plan must
        move the step or give a valid "not now" (`plan_or_hold_back`); a
        held-back plan is not saved.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            journey_id: The Act Journey the Director picked.
            reminded: The Life Threads in mind.
            undo_log: Takes back what the plan saves if the reply is dropped.
            drift: What the reply does about a Drift: pull them back, or,
                past the limit, ask whether to go on now or another time
                (with no model call).
            director_reason: Why the Conversation Director picked this
                Journey now, shown to the planner.
            promised_topic: The note on the waiting Promised Topic, which
                the planner may hold the Journey back for; "" for none.
            lead: The note on the waiting Lead, which the planner may hold
                the Journey back for; "" for none.

        Returns:
            The saved form and the Reply Brief; a HeldBack when the planner
            held the Journey back; None when the Journey is gone, ended or
            has no step left. For both, the Casual Planner plans the reply.
        """
        user_id = snapshot.user.id
        journeys = self._repositories.journeys.list_for_user(user_id)
        journey = open_act_journey(journeys, journey_id)
        if journey is None:
            return None
        step = next_step(journey)
        if step is None:
            return None
        now = self._clock.now()
        formulations = formulations_by_id(self._repositories, user_id)
        formulation = formulation_of(journey, formulations)
        terms = step_terms_of(
            journey,
            snapshot.tier,
            now,
            self._journey_manager.cap_reached(snapshot, now),
            snapshot.user.check_ins.is_paused_at(now),
        )
        names = journey_names(journeys, formulations)
        name = journey_name(JourneyStage.ACT, names.get(journey.id))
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
        moves = act_moves(snapshot, self._repositories.moves.list_all())
        practices = self._step_reader.practices_for(
            snapshot, journey, step.step, formulations
        )
        knowledge_entries = dict(enumerate(practices, start=1))
        earlier = self._repositories.stage_plans.list_for_journey(
            journey.id, EARLIER_PLANS_SHOWN
        )
        description = describe_for_act_planner(
            snapshot,
            self._shared_base(
                snapshot,
                understanding,
                saved,
                reminded,
                journeys,
                drift,
                director_reason,
            ),
            journey,
            name,
            describe_step_notes(journey, terms, snapshot),
            formulation,
            self._step_reader.describe(
                snapshot, journey, step.step, formulations, practices
            ),
            describe_journey_gap_notes(self._repositories, user_id, journey),
            describe_practices(knowledge_entries, moves, snapshot.tier),
            earlier,
            recent,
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
        return PlannedStage(
            stage_plan=stage_plan,
            brief=act_reply_brief(
                name,
                step.step,
                stage_plan.form,
                formulation,
                moves,
                understanding,
                re_anchor_note(journey, earlier, recent.conversation_id),
                awaits_invitation(journey) and not stage_plan.form.starts_now,
            ),
            knowledge=knowledge_lookup(stage_plan.form, knowledge_entries),
            journey=journey,
            step_terms=terms,
        )

    def record_after_reply(
        self, snapshot: UserSnapshot, conversation_id: UUID, planned: PlannedStage
    ) -> None:
        """Keep the step the sent reply worked on, or the invitation it asked.

        As the Reflect Stage Planner does: on a Journey not started yet the
        stage invitation is kept as an ask on the first step (and the step
        starts when they had already said yes to now); otherwise the step is
        kept as a Journey ask and moves to in progress, so Journey judging
        still applies a time, "no" and brush-offs at Conversation end.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            planned: What the planner planned for the reply.
        """
        if record_invitation_reply(
            self._journey_manager, snapshot, conversation_id, planned
        ):
            return
        self._record_step(
            snapshot, conversation_id, planned.step_terms, planned.stage_plan.step
        )

    def plan_direct_ask(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        saved: SavedMemory,
        journey_id: UUID | None,
        reminded: Sequence[RemindedThread],
        knowledge_candidates: Sequence[KnowledgeEntry],
    ) -> PlannedDirectAsk:
        """Plan the reply on an Act Tier User's Direct ask.

        The planner makes the offer or reads their choice; code then works
        out what the choice does (`DirectAsk.prepare`), e.g. a Formulation
        made at once, before the reply is written. Nothing is kept yet.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            journey_id: The Understand Journey of "another time" taken up;
                None for a new ask.
            reminded: The Life Threads in mind.
            knowledge_candidates: The published Knowledge that matches the
                Message, best first.

        Returns:
            The form, the ask, what the reply does about it and the Reply
            Brief.
        """
        user_id = snapshot.user.id
        now = self._clock.now()
        journeys = self._repositories.journeys.list_for_user(user_id)
        journey = next(
            (
                item
                for item in journeys
                if item.id == journey_id
                and is_direct_ask_journey(item)
                and item.status != JourneyStatus.ENDED
            ),
            None,
        )
        step = next_step(journey) if journey is not None else None
        terms = (
            step_terms_of(
                journey,
                snapshot.tier,
                now,
                self._journey_manager.cap_reached(snapshot, now),
                snapshot.user.check_ins.is_paused_at(now),
            )
            if journey is not None
            else None
        )
        store = self._repositories.formulations
        theories = open_theories(
            store.list_for_user(user_id),
            count_evidence_by_formulation(store.list_assessed(user_id)),
        )
        moves = act_moves(snapshot, self._repositories.moves.list_all())
        earlier = self._repositories.direct_asks.list_for_conversation(
            recent.conversation_id
        )
        topic_practices = self._step_reader.practices_about(
            ask_topic(earlier, understanding)
        )
        knowledge_entries = practice_entries(topic_practices, knowledge_candidates)
        description = describe_for_direct_ask(
            snapshot,
            self._shared_base(snapshot, understanding, saved, reminded, journeys),
            describe_act_ask(
                theories,
                snapshot.settings.get(INVITATION_LINES_ACT_NO_FORMULATION),
                snapshot.settings.get(INVITATION_LINES_ACT_OPEN_FORMULATIONS),
            ),
            self._another_time(journey),
            earlier,
            describe_practices(
                knowledge_entries,
                moves,
                snapshot.tier,
                DIRECT_ASK_PRACTICES_HEADING,
            ),
            recent,
        )
        answer = self._call(snapshot, description)
        form = (
            read_stage_plan_form(answer, knowledge_entries, moves)
            if answer is not None
            else None
        )
        act_ask = read_act_ask_field(answer, theories) if answer is not None else None
        if answer is not None and form is None:
            logger.warning("The Act Stage Planner's Direct ask form couldn't be read")
        form = with_practices_for_practices_now(
            form or StagePlanForm(step_aim=FALLBACK_DIRECT_ASK_AIM),
            act_ask,
            topic_practices,
        )
        prepared = self._direct_ask.prepare(
            snapshot,
            act_ask,
            AskContext(
                recent=recent,
                theories=theories,
                taken_step_id=step.id if step is not None else None,
            ),
        )
        return PlannedDirectAsk(
            form=form,
            act_ask=act_ask,
            brief=direct_ask_brief(form, prepared, moves, understanding),
            knowledge=knowledge_lookup(form, knowledge_entries),
            prepared=prepared,
            journey=journey,
            step_terms=terms,
        )

    def record_direct_ask(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        message_id: UUID,
        planned: PlannedDirectAsk,
    ) -> None:
        """Keep what a sent Direct ask reply did, and the Direction it leads to.

        The "another time" Journey taken up keeps its step as an ask, so a
        new time they give is kept at Conversation end.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            message_id: The Message's newest text.
            planned: What the planner planned for the reply.
        """
        if planned.journey is not None:
            step = next_step(planned.journey)
            if step is not None:
                self._record_step(
                    snapshot, conversation_id, planned.step_terms, step.step
                )
        next_direction = self._direct_ask.record(
            snapshot, conversation_id, planned.prepared
        )
        self._repositories.direct_asks.add(
            DirectAskRecord(
                id=uuid4(),
                user_id=snapshot.user.id,
                conversation_id=conversation_id,
                message_id=message_id,
                act_ask=planned.act_ask,
                step_aim=planned.form.step_aim,
                next_direction=(
                    next_direction.direction if next_direction is not None else None
                ),
                next_journey_id=(
                    next_direction.journey_id if next_direction is not None else None
                ),
                made_at=self._clock.now(),
            )
        )

    def _record_step(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        terms: OfferedStep | None,
        step: JourneyStepName,
    ) -> None:
        """Keep a step the sent reply worked on as a Journey ask.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            terms: The terms its step may be taken on; None for none.
            step: The step the reply worked on.
        """
        if terms is None or terms.step.step != step:
            return
        self._journey_manager.record_taken(
            snapshot,
            conversation_id,
            terms,
            raised_by_user=terms.only_if_they_raise,
        )

    def _shared_base(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        saved: SavedMemory,
        reminded: Sequence[RemindedThread],
        journeys: Sequence[Journey],
        drift: DriftAction = DriftAction.NONE,
        director_reason: str = "",
    ) -> str:
        """Write the shared base for the planner.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            saved: The User's saved memory.
            reminded: The Life Threads in mind.
            journeys: Their Journeys.
            drift: What the reply does about a Drift.
            director_reason: Why the Conversation Director picked the
                Journey now; "" for none.

        Returns:
            The shared base, written out.
        """
        formulations = formulations_by_id(self._repositories, snapshot.user.id)
        return describe_shared_base(
            snapshot,
            understanding,
            saved,
            reminded,
            [details.name for details in list_life_areas(self._repositories)],
            describe_journey_list(journeys, journey_names(journeys, formulations)),
            drift,
            director_reason,
        )

    def _another_time(self, journey: Journey | None) -> str:
        """Write the note on the "another time" Journey taken up, if any.

        Args:
            journey: The Understand Journey of a Direct ask; None for none.

        Returns:
            The note; "" for none or when its Observation is gone.
        """
        if journey is None or journey.observation_id is None:
            return ""
        observation = self._repositories.observations.get(journey.observation_id)
        if observation is None:
            return ""
        return describe_another_time(
            describe_observation(observation), observation.source_excerpt
        )

    def _call(self, snapshot: UserSnapshot, description: str) -> str | None:
        """Make the planner's model call, logging a failure.

        Args:
            snapshot: The User being answered.
            description: What it is given.

        Returns:
            The answer; None if the call failed.
        """
        try:
            return ask_act_stage_planner_model(self._chat_model, snapshot, description)
        except Exception:
            logger.exception("The Act Stage Planner call failed")
            return None

    def _ask(
        self,
        snapshot: UserSnapshot,
        description: str,
        knowledge_entries: Mapping[int, KnowledgeEntry],
        moves: Sequence[Move],
    ) -> StagePlanForm | None:
        """Ask the model to plan the reply on a Journey.

        Args:
            snapshot: The User being answered.
            description: What it is given.
            knowledge_entries: The practices it was shown, by number.
            moves: The Moves it was shown.

        Returns:
            The form; None if the call failed or the answer can't be read.
        """
        answer = self._call(snapshot, description)
        if answer is None:
            return None
        form = read_stage_plan_form(answer, knowledge_entries, moves)
        if form is None:
            logger.warning("The Act Stage Planner's form couldn't be read")
        return form
