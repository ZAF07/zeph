"""The Understand Stage Planner: plans a reply on one Understand Journey (ADR-0051).

When the Conversation Director picks an Understand Journey, the Journey
check runs first and moves its state (Get context, Share, Explore it
together, Aware); this planner then plans the reply from the new state,
instead of the Casual Planner. It is shown the shared base (User Portrait,
Life Threads and life areas, the Journey list), the Journey's state with
its goal, Exit criteria and evidence, the Formulation with what Zeph
doesn't know yet (background, never the reply's job), the knowledge it
thinks with in full (the Formulation's own item, then up to 3 items of any
type the Knowledge Fit Check picked for what they are going through), its
state's Moves and its own earlier forms for that Journey. It
never sees Curiosities or Learning Aims. Its form becomes a Reply Brief,
carrying its knowledge point in any state unless the point draws on the
possible reason's own item before Share's yes (`may_voice_the_point`).
Each state offers the planner only its own Admin-set Moves
(`state_moves`). Once Aware is reached the reply sums it up, written by
code and led by the Aware state's Move. The Step Check never runs on an
Understand reply. Code holds a plan whose Move explains to a knowledge item
(`knowledge_rule`).

It also reads the "Journey so far" block (Journey memory): the Formulation
and its Scope, the User's words that fit or don't, the Journey questions
asked, answered and queued, and the knowledge offered. The question it
plans is kept queued and marked asked only once the reply was sent; the
knowledge the reply offered is logged then too. A Journey the check judged
Inconclusive gets a reply, written by code, that says so plainly, and rests
once that reply was sent.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.direction_rules import (
    DriftAction,
    describe_drift_for_planner,
    drift_taken_back,
)
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    counts_for,
    hypothesis_with_scope,
)
from companion.core.journey_check import JourneyChecker
from companion.core.journey_evidence import WITH_CONTEXT, evidence_context_for
from companion.core.journey_manager import JourneyManager
from companion.core.journey_memory import JourneyMemoryKeeper
from companion.core.journey_memory_rules import describe_journey_so_far
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
    ask_for,
    awaits_invitation,
    limits_from,
    may_start_another,
    next_step,
    start_step,
)
from companion.core.journeys import (
    formulations_by_id,
    journey_names,
)
from companion.core.knowledge_fit_check import MOST_FITS
from companion.core.knowledge_retrieval import (
    KnowledgeRetrieval,
    format_knowledge_for_understand_planner,
)
from companion.core.knowledge_rule import (
    first_usable_result,
    hold_to_knowledge,
)
from companion.core.life_map import list_life_areas
from companion.core.life_threads import (
    RemindedThread,
    describe_reminded_threads,
)
from companion.core.memory_retrieval import SavedMemory, format_local_time
from companion.core.model_call_log import ModelCallLog
from companion.core.models import (
    Direction,
    EvidenceContext,
    Feature,
    Formulation,
    GapKind,
    GapNote,
    Journey,
    JourneyAskRaiser,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
    KnowledgeEntry,
    KnowledgeRuleOutcome,
    MessageDirection,
    ModelStep,
    Move,
    PlatformSettings,
    Setting,
    StagePlan,
    StagePlanForm,
    StagePlanShape,
    TheirYes,
    Tier,
    Understanding,
    UserSnapshot,
    WebSearchResult,
)
from companion.core.platform_settings import (
    JOURNEY_EVIDENCE_CONTEXT_MESSAGES,
    UNDERSTAND_AWARE_MOVES,
    UNDERSTAND_EXPLORE_TOGETHER_MOVES,
    UNDERSTAND_GET_CONTEXT_MOVES,
    UNDERSTAND_SHARE_MOVES,
    UNDERSTAND_STAGE_PLANNER_MODEL,
    UNDERSTAND_STAGE_PLANNER_PROMPT,
    UNDERSTAND_STAGE_PLANNER_THINKING,
    WEB_SEARCH_DAILY_LIMIT,
)
from companion.core.ports import Clock, Repositories, WebSearch
from companion.core.recent_messages import (
    RecentMessages,
    conversation_start,
    describe_recent_messages,
)
from companion.core.reply_brief import ReplyBrief
from companion.core.stage_planner import (
    EARLIER_PLANS_SHOWN,
    FALLBACK_AIM,
    HeldBack,
    PlannedStage,
    StagePlannerSettings,
    ask_stage_planner_model,
    describe_director_reason,
    describe_journey_list,
    describe_steps_so_far,
    format_earlier_stage_plan,
    knowledge_lookup,
    mood_lines,
    must_move_the_step,
    plan_ask_to_go_on,
    plan_or_hold_back,
    read_stage_plan_form,
    save_stage_plan,
    stage_moves,
    with_waiting_notes,
)
from companion.core.understand_states import (
    inconclusive,
    shared,
    summary_aim,
    summary_due_journey,
)
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
)
from companion.core.undo_log import UndoLog
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

STATE_MOVES: Mapping[JourneyStepName, Setting[list[str]]] = {
    JourneyStepName.GET_CONTEXT: UNDERSTAND_GET_CONTEXT_MOVES,
    JourneyStepName.SHARE: UNDERSTAND_SHARE_MOVES,
    JourneyStepName.EXPLORE_TOGETHER: UNDERSTAND_EXPLORE_TOGETHER_MOVES,
    JourneyStepName.AWARE: UNDERSTAND_AWARE_MOVES,
}

KNOWLEDGE_HEADING = (
    "Knowledge you may think with, each in full (the possible reason's own "
    f"item first, then up to {MOST_FITS} items of any kind that fit what they "
    "are going through):"
)
SUMMARY_STEP_AIM = (
    "Sum up what they recognised, in their words, and say it's on their Dashboard."
)
GET_CONTEXT_NOTE = (
    "Don't say the possible reason Zeph has in mind, or hint at it. An idea "
    "about what they just said, as the aim puts it, is fine."
)
INCONCLUSIVE_STEP_AIM = (
    "Say plainly that this is still an open question for them, and leave it here."
)
INCONCLUSIVE_AIM = (
    "They explored this possible reason with Zeph and are still unsure, and "
    "the talk has stopped moving. If their latest message says something new, "
    "answer that first in a line. Then say plainly and warmly, in a line or "
    'two, that this is still a "depends" for them, that this is fine, and '
    "that Zeph will leave it here. Don't argue for the possible reason, don't "
    "ask a question about it and don't offer a next step. It can come back if "
    "something new about it comes up."
)
ASK_TO_SHARE_NOTE = (
    "Don't say the possible reason Zeph has in mind yet, or hint at it: ask "
    "whether they want to hear Zeph's theory, and accept a no or a not now "
    "warmly."
)
NOT_KNOWN_YET_HEADING = (
    "What Zeph doesn't know yet (background only: it never sets this reply's "
    "job; it may shape one open question about their life, never about the "
    "possible reason):"
)
MISSING_KNOWLEDGE_NOTE = (
    "This reply needed to explain something and no knowledge item fit."
)
EXPLAINS_NOTHING_NOTE = (
    "Don't say the possible reason Zeph has in mind in this reply, or hint at it."
)
JUST_REVISED_NOTE = (
    "Part of the possible reason just didn't fit them, and Zeph reworked it. "
    "Start this reply by saying plainly, in one or two short lines, which part "
    "didn't fit, in their own words. Then carry on from the reworked possible "
    "reason below, as a possibility; don't go back to asking for examples."
)


def what_did_not_fit(revised_because: str) -> str:
    """Write what didn't fit at a revise, as the planner and the reply read it.

    Args:
        revised_because: Their words saying what didn't fit.

    Returns:
        Their words, quoted, after a short lead-in.
    """
    return f'what didn\'t fit, in their words: "{revised_because}"'


def just_revised(
    formulation: Formulation, earlier: Sequence[StagePlan], recent: RecentMessages
) -> str:
    """Say what didn't fit, for the first reply on a Journey after a revise.

    Args:
        formulation: The Journey's Formulation.
        earlier: The planner's earlier forms for this Journey, oldest first.
        recent: The Recent Messages, for the Conversation being replied in.

    Returns:
        Their words saying what didn't fit, when the Formulation was revised
        in this Conversation and no reply on this Journey was planned since;
        "" otherwise.
    """
    revised_at = formulation.revised_at
    if revised_at is None or not formulation.revised_because:
        return ""
    started_at = conversation_start(recent)
    if started_at is None or revised_at < started_at:
        return ""
    if earlier and earlier[-1].made_at >= revised_at:
        return ""
    return formulation.revised_because


def describe_formulation_for_stage(
    formulation: Formulation, supporting: int, contradicting: int
) -> str:
    """Write the Formulation as the Understand Stage Planner reads it.

    Its "what Zeph could ask" questions are never shown: ready-made questions
    invite pinning (ADR-0050).

    Args:
        formulation: The Formulation.
        supporting: How many Observations support it.
        contradicting: How many go against it.

    Returns:
        The possible reason, its reasoning, its evidence counts, then what
        Zeph doesn't know yet (the gaps in the evidence), as background.
    """
    not_known = "\n".join(f"- {line}" for line in formulation.missing_evidence)
    return (
        f"The possible reason: {hypothesis_with_scope(formulation)}\n"
        f"How the evidence leads there: {formulation.reasoning}\n"
        f"Observations from their own words: {supporting} support it, "
        f"{contradicting} go against it.\n\n"
        f"{NOT_KNOWN_YET_HEADING}\n"
        f"{not_known or '- Nothing listed.'}"
    )


def describe_for_understand_planner(
    snapshot: UserSnapshot,
    understanding: Understanding,
    saved: SavedMemory,
    reminded: Sequence[RemindedThread],
    life_area_names: Sequence[str],
    journey_list: str,
    journey: Journey,
    name: str,
    formulation_section: str,
    knowledge_entries: Mapping[int, KnowledgeEntry],
    moves: Sequence[Move],
    earlier: Sequence[StagePlan],
    recent: RecentMessages,
    drift: DriftAction = DriftAction.NONE,
    revised_because: str = "",
    director_reason: str = "",
    journey_so_far: str = "",
) -> str:
    """Write what the Understand Stage Planner is given.

    Args:
        snapshot: The User being answered.
        understanding: The Understanding of their latest message.
        saved: The User's saved memory, for the User Portrait.
        reminded: The Life Threads in mind.
        life_area_names: Every life area's name.
        journey_list: The User's Journeys, at a high level.
        journey: The Understand Journey being planned.
        name: Its plain name.
        formulation_section: The Formulation, as written for a Stage
            Planner.
        knowledge_entries: The knowledge it thinks with, by number.
        moves: The Moves it may make.
        earlier: Its earlier forms for this Journey, oldest first.
        recent: The Recent Messages.
        drift: What the reply does about a Drift; only a pull-back is
            shown.
        revised_because: What didn't fit, in their words, when the
            possible reason was just revised (`just_revised`); "" otherwise.
        director_reason: Why the Conversation Director picked this Journey
            now; "" for none.
        journey_so_far: The "Journey so far" block (Journey memory); "" for
            none.

    Returns:
        The time, the Understanding, the Director's reason, any pull-back
        note, any "Just revised" line, the shared base, this Journey's
        state, its goal, Exit criteria and evidence, the Formulation, the
        "Journey so far" block, the Knowledge, the Moves, the earlier forms
        and the recent messages.
    """
    step = next_step(journey)
    assert step is not None
    criteria = snapshot.settings.get(EXIT_CRITERIA_SETTINGS[step.step])
    knowledge_lines = "\n\n".join(
        format_knowledge_for_understand_planner(number, entry, snapshot.tier)
        for number, entry in knowledge_entries.items()
    )
    move_lines = "\n".join(f"- {move.name}: {move.when_it_fits}" for move in moves)
    earlier_lines = "\n".join(format_earlier_stage_plan(plan) for plan in earlier)
    revised_line = (
        f"Just revised: {what_did_not_fit(revised_because)}\n\n"
        if revised_because
        else ""
    )
    so_far = f"{journey_so_far}\n\n" if journey_so_far else ""
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"The Understanding of their latest message:\n"
        f"{describe_understanding(understanding.form)}\n\n"
        f"{describe_director_reason(director_reason)}"
        f"{describe_drift_for_planner(drift)}"
        f"{revised_line}"
        f"Their User Portrait:\n{saved.portrait or 'Not written yet.'}\n\n"
        f"Life Threads in mind:\n"
        f"{describe_reminded_threads(reminded, snapshot.user.time_zone)}\n\n"
        f"Life areas: {', '.join(life_area_names)}\n\n"
        f"Their Journeys:\n{journey_list}\n\n"
        f'This Journey: "{name}", Understand, state {STEP_NAMES[step.step]}.\n'
        f"The state's goal: {STEP_GOALS[step.step]}\n"
        f"The state's Exit criteria:\n{criteria}\n\n"
        f"What they said at earlier states, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{formulation_section}\n\n"
        f"{so_far}"
        f"{KNOWLEDGE_HEADING}\n{knowledge_lines or 'None.'}\n\n"
        f"Moves you may make:\n{move_lines or 'None.'}\n\n"
        f"Your earlier plans for this Journey, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def says_the_reason(step: JourneyStepName, form: StagePlanForm) -> bool:
    """Say whether a reply may say the possible reason, by code's rule.

    Share opens by asking permission: the reason reaches the reply only on
    the Share reply after their yes (`shares_reason`, set from the Journey
    check). From Explore it together on it may always be said.

    Args:
        step: The state planned for.
        form: The form, with `shares_reason` set by code.

    Returns:
        False at Get context and at Share before their yes; True otherwise.
    """
    if step == JourneyStepName.GET_CONTEXT:
        return False
    if step == JourneyStepName.SHARE:
        return form.shares_reason
    return True


def may_voice_the_point(
    step: JourneyStepName,
    form: StagePlanForm,
    own_version_id: UUID,
    overwhelmed: bool,
) -> bool:
    """Say whether the planner's knowledge point may reach the reply.

    An idea applied to their situation may be said at any step (ADR-0050).
    Only a point drawn from the possible reason's own item waits with the
    possible reason itself, even when another item is chosen with it.
    The Overwhelmed check is a second guard: the Director already goes
    Casual with no call while they are Overwhelmed.

    Args:
        step: The step planned for.
        form: The Stage Planner's form, with the items it chose.
        own_version_id: The knowledge version the possible reason is built on.
        overwhelmed: Whether the Understanding reads them as Overwhelmed.

    Returns:
        False while Overwhelmed; for a plan choosing the possible reason's
        own item, `says_the_reason`; True otherwise.
    """
    if overwhelmed:
        return False
    if own_version_id in form.knowledge:
        return says_the_reason(step, form)
    return True


def state_moves(
    moves: Sequence[Move], settings: PlatformSettings, state: JourneyStepName
) -> list[Move]:
    """List the Moves an Understand state may make.

    Args:
        moves: Every Move, in order.
        settings: The Platform Settings, for each state's Admin-set Move names.
        state: The Journey's state.

    Returns:
        The Moves named in that state's setting, in their order.
    """
    return stage_moves(moves, settings.get(STATE_MOVES[state]))


def understand_reply_brief(
    name: str,
    step: JourneyStepName,
    form: StagePlanForm,
    formulation: Formulation,
    moves: Sequence[Move],
    understanding: Understanding,
    revised_because: str = "",
) -> ReplyBrief:
    """Turn an Understand Stage Planner form into a Reply Brief.

    Args:
        name: The Journey's plain name.
        step: The state planned for.
        form: The form, with `shares_reason` set by code.
        formulation: The Journey's Formulation.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.
        revised_because: What didn't fit, in their words, when the
            possible reason was just revised; "" otherwise.

    Returns:
        A Brief with the Understand Direction: the Journey, state and goal,
        the aim, right after a revise what didn't fit with a note to name it
        first, then the possible reason to offer only as a possibility when
        this reply may say it (at Get context, a note never to say or hint
        at it; at Share before their yes, a note to ask first; on a plan
        rewritten to explain nothing, a note not to say it); the question
        the plan asks now; the Read when it may be said, the Moves and the
        mood.
    """
    lines = [
        f'What this reply is for: the Understand Journey on "{name}", state '
        f"{STEP_NAMES[step]}. The state's goal: {STEP_GOALS[step]}",
        f"This reply's aim: {form.step_aim}",
    ]
    explains_nothing = form.knowledge_rule == KnowledgeRuleOutcome.FALLBACK
    says_it = not explains_nothing and says_the_reason(step, form)
    if revised_because:
        lines.append(
            f"{JUST_REVISED_NOTE} Just revised: {what_did_not_fit(revised_because)}"
        )
    if step == JourneyStepName.GET_CONTEXT:
        lines.append(GET_CONTEXT_NOTE)
    elif explains_nothing:
        lines.append(EXPLAINS_NOTHING_NOTE)
    elif not says_it:
        lines.append(ASK_TO_SHARE_NOTE)
    else:
        lines.append(
            "The possible reason, to offer only as a possibility, never as a fact "
            f"or a diagnosis: {hypothesis_with_scope(formulation)}"
        )
    if form.question and form.question_now:
        lines.append(f"The question this reply asks, in its own words: {form.question}")
    by_name = {move.name: move for move in moves}
    return ReplyBrief(
        direction=Direction.UNDERSTAND,
        aim="\n".join(lines),
        read=form.read if says_it else "",
        lead_move=by_name.get(form.lead_move) if form.lead_move else None,
        support_move=by_name.get(form.support_move) if form.support_move else None,
        tone=mood_lines(understanding),
    )


def open_understand_journey(
    journeys: Sequence[Journey],
    formulations: Mapping[UUID, Formulation],
    journey_id: UUID,
) -> tuple[Journey, Formulation] | None:
    """Find an Understand Journey still open, with its Formulation.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.
        journey_id: The Journey wanted.

    Returns:
        The Journey and its Formulation; None when the Journey is gone,
        isn't an Understand one, has ended or has no Formulation.
    """
    journey = next((item for item in journeys if item.id == journey_id), None)
    if (
        journey is None
        or journey.stage != JourneyStage.UNDERSTAND
        or journey.status == JourneyStatus.ENDED
        or journey.formulation_id is None
    ):
        return None
    formulation = formulations.get(journey.formulation_id)
    return (journey, formulation) if formulation is not None else None


UNDERSTAND_STAGE_PLANNER = StagePlannerSettings(
    step=ModelStep.UNDERSTAND_STAGE_PLANNER,
    model=UNDERSTAND_STAGE_PLANNER_MODEL,
    thinking=UNDERSTAND_STAGE_PLANNER_THINKING,
    prompt=UNDERSTAND_STAGE_PLANNER_PROMPT,
)


def ask_understand_stage_planner_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Understand Stage Planner's model call, as the reply path makes it.

    The reply path and the Eval both call this (`ask_stage_planner_model`).

    Args:
        chat_model: Plans the reply and records the tokens used.
        snapshot: The User being answered.
        description: What the planner is given.

    Returns:
        The model's answer, not yet read.
    """
    return ask_stage_planner_model(
        chat_model, snapshot, description, UNDERSTAND_STAGE_PLANNER
    )


def reflect_journey_to_offer(
    journeys: Sequence[Journey],
    formulation: Formulation,
    tier: Tier,
    active_at_once: int,
    cap_reached: bool,
) -> Journey | None:
    """Find the Reflect Journey a recognition summary offers, if any.

    Args:
        journeys: The User's Journeys.
        formulation: The recognised Formulation.
        tier: Their Tier.
        active_at_once: The Admin-set limit on started, active Journeys.
        cap_reached: Whether Zeph used up its weekly Journey starts.

    Returns:
        The Formulation's Reflect Journey, active and waiting for its
        invitation, while their Tier includes Reflect, they have room for
        another active Journey and the weekly cap isn't reached; None
        otherwise.
    """
    if (
        not tier.includes(Tier.REFLECT)
        or cap_reached
        or not may_start_another(journeys, active_at_once)
    ):
        return None
    return next(
        (
            journey
            for journey in journeys
            if journey.formulation_id == formulation.id
            and journey.stage == JourneyStage.REFLECT
            and journey.status == JourneyStatus.ACTIVE
            and awaits_invitation(journey)
        ),
        None,
    )


def own_item_then_picked(
    own: Sequence[KnowledgeEntry], picked: Sequence[KnowledgeEntry]
) -> list[KnowledgeEntry]:
    """Order the Understand planner's knowledge: its own item, then the picks.

    Args:
        own: The Formulation's own item at its current version, if any.
        picked: The items the Knowledge Fit Check picked, best first.

    Returns:
        Each item once, the Formulation's own first.
    """
    by_version = {entry.version_id: entry for entry in [*own, *picked]}
    return list(by_version.values())


class UnderstandStagePlanner:
    """Plans each reply on an Understand Journey, and keeps its form."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        knowledge_retrieval: KnowledgeRetrieval,
        clock: Clock,
        model_call_log: ModelCallLog,
        journey_checker: JourneyChecker,
        web_search: WebSearch,
    ) -> None:
        """Set up the planner.

        Args:
            repositories: Where Journeys, Formulations, Moves, Knowledge and
                Stage Planner forms are stored.
            chat_model: Plans the reply and records the tokens used.
            knowledge_retrieval: Finds the items that fit what the User is
                going through, through the Knowledge Fit Check.
            clock: Tells the current time.
            journey_checker: Moves the Journey's state before planning.
            model_call_log: Records whether each plan asked a question,
                whether the planner was asked again and how the plan met the
                knowledge rule.
            web_search: Searches the web once when a reply must explain and
                no knowledge item fits.
        """
        self._web_search = web_search
        self._repositories = repositories
        self._journey_checker = journey_checker
        self._chat_model = chat_model
        self._model_call_log = model_call_log
        self._clock = clock
        self._knowledge_retrieval = knowledge_retrieval
        self._journey_manager = JourneyManager(repositories, clock)
        self._memory = JourneyMemoryKeeper(repositories, clock)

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
        """Plan and save the reply on an Understand Journey.

        The Journey check runs first and may move the state, so the plan is
        made from the new state on the same turn: a Journey that just became
        Aware (or was owed it) gets the summary reply, written by code with
        no model call; after a revise into a new Formulation the plan is on
        its Journey; after a rejection there is nothing to plan; a Journey
        just left Inconclusive gets a reply, written by code, that says so
        plainly and leaves it. A yes at Share makes this reply say the
        possible reason. The planner reads the "Journey so far" block, and
        the question it plans is kept queued (held when code tells the
        reply to ask nothing) until the reply was sent. A failed or
        unreadable call falls back to a plain aim toward the state's goal,
        with no Moves or Knowledge. A plan must move the step or give a valid
        "not now" (`plan_or_hold_back`); a held-back plan is not saved. A
        plan that would make two question-led replies in a row on the
        Journey is asked for once more; if it still asks, the Brief tells
        the reply to ask nothing (`hold_to_one_question`). A plan whose Move
        explains with no knowledge item is asked for once more (except on
        the reply that shares the possible reason after their yes, which is
        built on the Formulation's own item); still with
        none, a Gap note is kept and the web searched once, and the plan is
        built on that source or, with nothing usable, explains nothing
        (`hold_to_knowledge`). The Model Call Log keeps whether it asked,
        whether it was asked again and how it met the knowledge rule.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            journey_id: The Understand Journey the Director picked.
            reminded: The Life Threads in mind.
            undo_log: Takes back what the plan saves if the reply is dropped.
            drift: What the reply does about a Drift: pull them back, or,
                past the limit, ask whether to go on now or another time,
                with no model call. None when the Journey check kept their
                words or an answer from the message: it spoke to the
                Journey, so the Drift is taken back.
            director_reason: Why the Conversation Director picked this
                Journey now, shown to the planner.
            promised_topic: The note on the waiting Promised Topic, which
                the planner may hold the Journey back for; "" for none.
            lead: The note on the waiting Lead, which the planner may hold
                the Journey back for; "" for none.

        Returns:
            The saved form and the Reply Brief, with the knowledge point when
            `may_voice_the_point` allows it; a HeldBack when the
            planner held the Journey back; None when the Journey is gone,
            ended or has no Formulation. For both, the Casual Planner plans
            the reply.
        """
        user_id = snapshot.user.id
        journeys = self._repositories.journeys.list_for_user(user_id)
        formulations = formulations_by_id(self._repositories, user_id)
        now = self._clock.now()
        their_yes = None
        opened = open_understand_journey(journeys, formulations, journey_id)
        if opened is not None and not self._summary_owed(
            journeys, formulations, journey_id
        ):
            outcome = self._journey_checker.check(snapshot, recent, *opened, undo_log)
            journey_id = outcome.journey_id
            if outcome.spoke_to_it and drift != DriftAction.NONE:
                drift = DriftAction.NONE
                self._take_back_drift(recent.conversation_id)
            their_yes = outcome.their_yes
            journeys = self._repositories.journeys.list_for_user(user_id)
            formulations = formulations_by_id(self._repositories, user_id)
            judged = open_understand_journey(journeys, formulations, journey_id)
            if outcome.left_inconclusive and judged is not None:
                return self._plan_inconclusive(
                    understanding,
                    recent,
                    *judged,
                    journey_names(journeys, formulations),
                    outcome.unsure_words,
                    now,
                    undo_log,
                )
        owed = summary_due_journey(
            [journey for journey in journeys if journey.id == journey_id],
            formulations,
        )
        if owed is not None and owed.formulation_id is not None:
            return self._plan_summary(
                snapshot,
                understanding,
                recent,
                owed,
                formulations[owed.formulation_id],
                journeys,
                journey_names(journeys, formulations),
                now,
                undo_log,
            )
        opened = open_understand_journey(journeys, formulations, journey_id)
        if opened is None:
            return None
        journey, formulation = opened
        step = next_step(journey)
        if step is None:
            return None
        names = journey_names(journeys, formulations)
        name = names.get(journey.id, formulation.plain_name)
        if drift == DriftAction.ASK_TO_GO_ON:
            return plan_ask_to_go_on(
                self._repositories, understanding, recent, journey, name, now, undo_log
            )
        moves = state_moves(
            self._repositories.moves.list_all(), snapshot.settings, step.step
        )
        knowledge_entries = dict(
            enumerate(
                self._knowledge_to_think_with(
                    snapshot, formulation, understanding, recent
                ),
                start=1,
            )
        )
        earlier = self._repositories.stage_plans.list_for_journey(
            journey.id, EARLIER_PLANS_SHOWN
        )
        revised_because = just_revised(formulation, earlier, recent)
        numbered = self._memory.read(journey.id)
        counts = counts_for(
            formulation,
            count_evidence_by_formulation(
                self._repositories.formulations.list_assessed(user_id)
            ),
        )
        description = describe_for_understand_planner(
            snapshot,
            understanding,
            saved,
            reminded,
            [details.name for details in list_life_areas(self._repositories)],
            describe_journey_list(journeys, names),
            journey,
            name,
            describe_formulation_for_stage(
                formulation, counts.supporting, counts.contradicting
            ),
            knowledge_entries,
            moves,
            earlier,
            recent,
            drift,
            revised_because,
            director_reason,
            describe_journey_so_far(formulation, numbered),
        )
        must_move = must_move_the_step(moves, journey)

        def ask_planner(text: str) -> StagePlanForm | None:
            """Ask the planner with this input, shown this reply's Knowledge and Moves.

            Args:
                text: What the planner is given.

            Returns:
                The form; None if the call failed or can't be read.
            """
            return self._ask(snapshot, text, knowledge_entries, moves)

        form = plan_or_hold_back(
            ask_planner,
            description,
            journey.id,
            must_move,
            understanding.form.overwhelmed,
            promised_topic,
            lead,
        )
        if isinstance(form, HeldBack):
            return form
        shares_reason = their_yes is not None and step.step == JourneyStepName.SHARE
        if form is not None:
            if not shares_reason:
                form = hold_to_knowledge(
                    ask_planner,
                    with_waiting_notes(description, promised_topic, lead),
                    form,
                    moves,
                    must_move,
                    understanding.form.means,
                    lambda topic: self._log_gap_and_search_web(
                        snapshot, recent, journey, step.id, topic
                    ),
                )
            self._model_call_log.record_stage_plan_shape(
                snapshot,
                StagePlanShape(
                    asked_a_question=form.asks_question,
                    asked_again=False,
                    told_to_ask_nothing=False,
                    knowledge_rule=form.knowledge_rule,
                ),
            )
        planned_form = form or StagePlanForm(step_aim=FALLBACK_AIM)
        queued = numbered.questions.get(planned_form.queued_question or 0)
        if queued is not None:
            planned_form = replace(planned_form, question=queued.question)
        question_id = self._memory.keep_planned_question(
            snapshot, journey.id, step.step, planned_form, numbered, undo_log
        )
        stage_plan = StagePlan(
            id=uuid4(),
            user_id=user_id,
            journey_id=journey.id,
            conversation_id=recent.conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            step=step.step,
            form=replace(
                planned_form,
                check_step_exit=False,
                shares_reason=shares_reason,
                queued_question=None,
                question_id=question_id,
            ),
            made_at=now,
        )
        save_stage_plan(self._repositories, stage_plan, undo_log)
        knowledge = (
            knowledge_lookup(stage_plan.form, knowledge_entries)
            if may_voice_the_point(
                step.step,
                stage_plan.form,
                formulation.knowledge_version_id,
                understanding.form.overwhelmed,
            )
            else None
        )
        return PlannedStage(
            stage_plan=stage_plan,
            brief=understand_reply_brief(
                name,
                step.step,
                stage_plan.form,
                formulation,
                moves,
                understanding,
                revised_because,
            ),
            knowledge=knowledge,
            journey=journey,
            their_yes=their_yes if shares_reason else None,
        )

    def _take_back_drift(self, conversation_id: UUID) -> None:
        """Take back the Drift counted on this reply's Direction record.

        Args:
            conversation_id: The Conversation being replied in; its newest
                Direction record is this reply's.
        """
        records = self._repositories.directions.list_for_conversation(conversation_id)
        if records:
            self._repositories.directions.replace(drift_taken_back(records[-1]))

    def record_after_reply(
        self, snapshot: UserSnapshot, conversation_id: UUID, planned: PlannedStage
    ) -> None:
        """Keep the state the sent reply worked on, or the summary it gave.

        A summary marks the Formulation summed up and keeps the Reflect
        invitation it offered as an ask on that Journey's first step, so
        Conversation-end Journey judging applies their answer as for any
        stage invitation. A reply that said the possible reason after their
        yes reaches Share and marks the Formulation shared, only now that it
        was sent. Otherwise the state is marked in progress. Every state is
        also kept as a Journey ask raised by Zeph, so Journey judging reads
        the User's answer at Conversation end: at Share and Explore it
        together "not now", a time, "no" and brush-offs, as for a stage
        invitation; at Get context, which is quiet, only a clear "I don't
        want to talk about this", as a "no". The ask that starts the Journey
        counts toward the weekly cap. The question the reply asked is marked
        asked and the knowledge it offered is logged (Journey memory). A
        reply that said the Journey is Inconclusive rests it, only now that
        it was sent.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            planned: What the planner planned for the reply.
        """
        now = self._clock.now()
        if planned.summed_up is not None:
            self._record_summary(snapshot, conversation_id, planned, now)
            return
        if planned.left_inconclusive:
            self._repositories.journeys.save(inconclusive(planned.journey, now))
            return
        journey = planned.journey
        self._memory.record_sent(
            snapshot, journey.id, planned.stage_plan.form, planned.knowledge, now
        )
        step = next(
            (item for item in journey.steps if item.step == planned.stage_plan.step),
            None,
        )
        if step is None:
            return
        self._repositories.journeys.record_ask(
            snapshot.user.id,
            ask_for(journey, step, conversation_id, now, JourneyAskRaiser.ZEPH),
        )
        if step.status == JourneyStepStatus.PENDING:
            journey = start_step(journey, step.id, now)
            self._repositories.journeys.save(journey)
        if planned.their_yes is not None:
            self._record_shared(snapshot, journey, planned.their_yes, now)

    def _record_shared(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        their_yes: TheirYes,
        now: datetime,
    ) -> None:
        """Reach Share and mark the Formulation shared, once the reply was sent.

        Args:
            snapshot: The User the reply went to.
            journey: The Understand Journey at Share.
            their_yes: Their yes to hearing it, with its context.
            now: When the reply was sent.
        """
        formulation = (
            formulations_by_id(self._repositories, snapshot.user.id).get(
                journey.formulation_id
            )
            if journey.formulation_id is not None
            else None
        )
        if formulation is None:
            return
        reached, marked = shared(
            journey, formulation, their_yes.quote, their_yes.context, now
        )
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            repositories.journeys.save(reached)
            repositories.formulations.update_statuses([marked])

    def _summary_owed(
        self,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        journey_id: UUID,
    ) -> bool:
        """Say whether a Journey's Aware is still owed its summary reply.

        Args:
            journeys: The User's Journeys.
            formulations: Their Formulations, by ID.
            journey_id: The Journey.

        Returns:
            True when that Journey reached Aware and is not summed up yet.
        """
        own = [journey for journey in journeys if journey.id == journey_id]
        return summary_due_journey(own, formulations) is not None

    def _plan_summary(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        journey: Journey,
        formulation: Formulation,
        journeys: Sequence[Journey],
        names: Mapping[UUID, str],
        now: datetime,
        undo_log: UndoLog,
    ) -> PlannedStage:
        """Plan the reply that sums up what they became aware of, by code alone.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding, for the mood.
            recent: The Recent Messages, ending with the Message.
            journey: The Understand Journey with Aware reached.
            formulation: The recognised Formulation.
            journeys: The User's Journeys.
            names: Each named Journey's plain name, by ID.
            now: The current time.
            undo_log: Takes the form back if the reply is dropped.

        Returns:
            The saved form, at Aware, and a Brief to sum it up in their
            words, say it is on their Dashboard and offer its Reflect
            Journey, if one waits for its invitation. Both lead with the
            first of the Aware state's Moves, when it names one.
        """
        aware_lead_move = next(
            iter(
                state_moves(
                    self._repositories.moves.list_all(),
                    snapshot.settings,
                    JourneyStepName.AWARE,
                )
            ),
            None,
        )
        offered = reflect_journey_to_offer(
            journeys,
            formulation,
            snapshot.tier,
            limits_from(snapshot.settings).active_at_once,
            self._journey_manager.cap_reached(snapshot, now),
        )
        stage_plan = StagePlan(
            id=uuid4(),
            user_id=snapshot.user.id,
            journey_id=journey.id,
            conversation_id=recent.conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            step=JourneyStepName.AWARE,
            form=StagePlanForm(
                step_aim=SUMMARY_STEP_AIM,
                lead_move=aware_lead_move.name if aware_lead_move else None,
            ),
            made_at=now,
        )
        save_stage_plan(self._repositories, stage_plan, undo_log)
        name = names.get(journey.id, formulation.plain_name)
        brief = ReplyBrief(
            direction=Direction.UNDERSTAND,
            aim=(
                f'What this reply is for: the Understand Journey on "{name}": '
                f"they are aware of it.\n"
                f"{summary_aim(journey, formulation, offered is not None)}"
            ),
            lead_move=aware_lead_move,
            tone=mood_lines(understanding),
        )
        return PlannedStage(
            stage_plan=stage_plan,
            brief=brief,
            knowledge=None,
            journey=journey,
            summed_up=formulation,
            offered_journey=offered,
        )

    def _plan_inconclusive(
        self,
        understanding: Understanding,
        recent: RecentMessages,
        journey: Journey,
        formulation: Formulation,
        names: Mapping[UUID, str],
        unsure_words: str,
        now: datetime,
        undo_log: UndoLog,
    ) -> PlannedStage:
        """Plan the reply that leaves a Journey Inconclusive, by code alone.

        Args:
            understanding: The Understanding, for the mood.
            recent: The Recent Messages, ending with the Message.
            journey: The Understand Journey the check judged Inconclusive.
            formulation: Its Formulation.
            names: Each named Journey's plain name, by ID.
            unsure_words: Their words showing they are still unsure; "" for
                none kept.
            now: The current time.
            undo_log: Takes the form back if the reply is dropped.

        Returns:
            The saved form, at Explore it together, and a Brief to say
            plainly that it is still open for them and leave it there.
        """
        stage_plan = StagePlan(
            id=uuid4(),
            user_id=journey.user_id,
            journey_id=journey.id,
            conversation_id=recent.conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            step=JourneyStepName.EXPLORE_TOGETHER,
            form=StagePlanForm(step_aim=INCONCLUSIVE_STEP_AIM),
            made_at=now,
        )
        save_stage_plan(self._repositories, stage_plan, undo_log)
        name = names.get(journey.id, formulation.plain_name)
        lines = [
            f'What this reply is for: the Understand Journey on "{name}": it '
            "is left open for now.",
            INCONCLUSIVE_AIM,
            f"The possible reason it is about: {hypothesis_with_scope(formulation)}",
        ]
        if unsure_words:
            lines.append(f'Their words: "{unsure_words}"')
        return PlannedStage(
            stage_plan=stage_plan,
            brief=ReplyBrief(
                direction=Direction.UNDERSTAND,
                aim="\n".join(lines),
                tone=mood_lines(understanding),
            ),
            knowledge=None,
            journey=journey,
            left_inconclusive=True,
        )

    def _record_summary(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        planned: PlannedStage,
        now: datetime,
    ) -> None:
        """Keep that a recognition was summed up, and the invitation it offered.

        Args:
            snapshot: The User the summary went to.
            conversation_id: The Conversation the summary was sent in.
            planned: The summary planned.
            now: The current time.
        """
        assert planned.summed_up is not None
        self._repositories.formulations.update_statuses(
            [replace(planned.summed_up, recognition_summed_up_at=now, updated_at=now)]
        )
        if planned.offered_journey is not None:
            self._journey_manager.record_invitation(
                snapshot, conversation_id, planned.offered_journey, starts_now=False
            )

    def _log_gap_and_search_web(
        self,
        snapshot: UserSnapshot,
        recent: RecentMessages,
        journey: Journey,
        step_id: UUID,
        topic: str,
    ) -> WebSearchResult | None:
        """Log that no knowledge item fit, then search the web once for the topic.

        The search counts toward the User's daily Web Search Limit, as a
        search in a Casual reply does.

        Args:
            snapshot: The User being answered.
            recent: The Recent Messages, ending with the Message.
            journey: The Understand Journey planned for.
            step_id: Its current step.
            topic: What the missing knowledge is about.

        Returns:
            The first usable result; None when the topic is blank, Web
            Search doesn't work for them, their limit is used up, the search
            failed or nothing usable came back.
        """
        self._log_missing_knowledge(snapshot, recent, journey, step_id, topic)
        if not topic.strip() or not snapshot.works(Feature.WEB_SEARCH):
            return None
        claimed = self._repositories.usage.claim_web_search(
            snapshot.user.id,
            snapshot.today,
            snapshot.settings.get(WEB_SEARCH_DAILY_LIMIT),
        )
        if not claimed:
            return None
        try:
            return first_usable_result(self._web_search.search(topic))
        except Exception:
            logger.exception("The web search for missing knowledge failed")
            return None

    def _log_missing_knowledge(
        self,
        snapshot: UserSnapshot,
        recent: RecentMessages,
        journey: Journey,
        step_id: UUID,
        topic: str,
    ) -> None:
        """Keep a Gap note saying a reply needed knowledge and no item fit.

        Args:
            snapshot: The User being answered.
            recent: The Recent Messages, ending with the Message.
            journey: The Understand Journey planned for.
            step_id: Its current step.
            topic: What the missing knowledge is about.
        """
        said = next(
            message.content
            for message in reversed(recent.messages)
            if message.direction == MessageDirection.INCOMING
        )
        context = evidence_context_for(
            recent.messages,
            said,
            MISSING_KNOWLEDGE_NOTE,
            snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES),
        )
        self._repositories.gap_notes.add(
            GapNote(
                id=uuid4(),
                user_id=snapshot.user.id,
                journey_id=journey.id,
                journey_step_id=step_id,
                conversation_id=recent.conversation_id,
                direction_id=None,
                kind=GapKind.MISSING_KNOWLEDGE,
                gap=topic,
                quote=said,
                context=context or EvidenceContext((), MISSING_KNOWLEDGE_NOTE),
                made_at=self._clock.now(),
            )
        )

    def _knowledge_to_think_with(
        self,
        snapshot: UserSnapshot,
        formulation: Formulation,
        understanding: Understanding,
        recent: RecentMessages,
    ) -> list[KnowledgeEntry]:
        """Find the knowledge the planner thinks with.

        Args:
            snapshot: The User being answered.
            formulation: The Journey's Formulation.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.

        Returns:
            The Formulation's own item at its current published version
            (even once the version it pins is retired), then the items of
            any type the Knowledge Fit Check picked; each once.
        """
        if not snapshot.works(Feature.KNOWLEDGE):
            return []
        own = self._repositories.knowledge_base.current_versions_of(
            [formulation.knowledge_version_id]
        )
        picked = self._knowledge_retrieval.candidates(
            snapshot, recent.conversation_id, understanding.form.means
        )
        return own_item_then_picked(own, picked)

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
            knowledge_entries: The Knowledge it was shown, by number.
            moves: The Moves it was shown.

        Returns:
            The form; None if the call failed or the answer can't be read.
        """
        try:
            answer = ask_understand_stage_planner_model(
                self._chat_model, snapshot, description
            )
        except Exception:
            logger.exception("The Understand Stage Planner call failed")
            return None
        form = read_stage_plan_form(answer, knowledge_entries, moves)
        if form is None:
            logger.warning("The Understand Stage Planner's form couldn't be read")
        return form
