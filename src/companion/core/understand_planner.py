"""The Understand Stage Planner: plans a reply on one Understand Journey (ADR-0044).

When the Conversation Director picks an Understand Journey, this planner
plans the reply instead of the Casual Planner. It is shown the shared base
(User Portrait, Life Threads and life areas, the Journey list), the
Journey's step with its goal, Exit criteria and evidence, the Formulation
with what Zeph doesn't know yet (background, never the reply's job), the
knowledge it thinks with in full (the Formulation's own item, then up to 3
items of any type the Knowledge Fit Check picked for what they are going
through), the stage's Admin-set
Moves and its own earlier forms for that Journey. It never sees Curiosities
or Learning Aims. Its form becomes a Reply Brief, carrying its knowledge
point at any step unless the point draws on the possible reason's own item
before Share's yes (`may_voice_the_point`), and it may flag the
step to be judged by the Step Check once the reply is sent. Code allows no
two question-led replies in a row on the Journey (`question_rules`).
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.direction_rules import (
    DriftAction,
    describe_drift_for_planner,
)
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    counts_for,
    hypothesis_with_scope,
    ready_to_share,
)
from companion.core.journey_evidence import WITH_CONTEXT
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
    JourneySteering,
    formulations_by_id,
    journey_cap_reached,
    journey_names,
)
from companion.core.knowledge_fit_check import MOST_FITS
from companion.core.knowledge_retrieval import (
    KnowledgeRetrieval,
    format_knowledge_for_planner,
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
    Feature,
    Formulation,
    Journey,
    JourneyAskRaiser,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
    KnowledgeEntry,
    ModelStep,
    Move,
    StagePlan,
    StagePlanForm,
    Tier,
    Understanding,
    UserSnapshot,
)
from companion.core.platform_settings import (
    UNDERSTAND_STAGE_MOVES,
    UNDERSTAND_STAGE_PLANNER_MODEL,
    UNDERSTAND_STAGE_PLANNER_PROMPT,
    UNDERSTAND_STAGE_PLANNER_THINKING,
)
from companion.core.ports import Clock, Repositories
from companion.core.question_rules import (
    breaks_the_question_rule,
    hold_to_one_question,
)
from companion.core.recent_messages import (
    RecentMessages,
    conversation_start,
    describe_recent_messages,
)
from companion.core.recognition_rules import (
    describe_points_met,
    points_counted,
    points_not_yet_shown,
    summary_aim,
    summary_due_journey,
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
    stage_moves,
    with_waiting_notes,
)
from companion.core.step_check_rules import explore_reached_if_ready
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
)
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

KNOWLEDGE_HEADING = (
    "Knowledge you may think with, each in full (the possible reason's own "
    f"item first, then up to {MOST_FITS} items of any kind that fit what they "
    "are going through):"
)
POINT_STEPS = frozenset({JourneyStepName.VALIDATE, JourneyStepName.RECOGNISE})
SUMMARY_STEP_AIM = (
    "Sum up what they recognised, in their words, and say it's on their Dashboard."
)
EXPLORE_NOTE = (
    "Don't say the possible reason Zeph has in mind, or hint at it. An idea "
    "about what they just said, as the aim puts it, is fine."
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
ASK_NOTHING_NOTE = (
    "This reply asks no question at all, not even a light one at the end: "
    "the last reply on this Journey asked one. Take what they said and offer "
    "something back. If the aim above asks something, say it as a thought "
    "instead."
)
JUST_REVISED_NOTE = (
    "Part of the possible reason just didn't fit them. Start this reply by "
    "saying plainly, in one or two short lines, which part didn't fit, in their "
    "own words, even if Zeph touched on it before. Don't say, hint at or offer "
    "a new possible reason or theory, and don't ask for another example."
)


def what_did_not_fit(revised_because: str) -> str:
    """Write what didn't fit at a revise, as the planner and the reply read it.

    Args:
        revised_because: Their words saying what didn't fit.

    Returns:
        Their words, quoted, after a short lead-in.
    """
    return f'what didn\'t fit, in their words: "{revised_because}"'


def without_step_check_if_revised(
    form: StagePlanForm, revised_because: str
) -> StagePlanForm:
    """Drop the Step Check flag from the reply right after a revise.

    That reply only names what didn't fit, so no step can be done in it.

    Args:
        form: The Stage Planner's form.
        revised_because: What didn't fit, when just revised; "" otherwise.

    Returns:
        The form with "check step exit" off right after a revise; the form
        as it is otherwise.
    """
    if not revised_because:
        return form
    return replace(form, check_step_exit=False)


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
    if earlier and earlier[-1].made_at > revised_at:
        return ""
    return formulation.revised_because


def describe_formulation_for_stage(
    formulation: Formulation,
    supporting: int,
    contradicting: int,
    points_missing: Sequence[str] = (),
) -> str:
    """Write the Formulation as the Understand Stage Planner reads it.

    Its "what Zeph could ask" questions are never shown: ready-made questions
    invite pinning (ADR-0050).

    Args:
        formulation: The Formulation.
        supporting: How many Observations support it.
        contradicting: How many go against it.
        points_missing: The Recognition points not yet shown, at Validate
            and Recognise; empty otherwise.

    Returns:
        The possible reason, its reasoning, its evidence counts, then what
        Zeph doesn't know yet: the gaps in the evidence and the Recognition
        points not yet shown, as background.
    """
    not_known = "\n".join(
        [f"- {line}" for line in formulation.missing_evidence]
        + [f"- Recognition point not yet shown: {point}" for point in points_missing]
    )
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
    points_section: str,
    drift: DriftAction = DriftAction.NONE,
    revised_because: str = "",
    director_reason: str = "",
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
        points_section: The Recognition points met, at Validate and
            Recognise; "" otherwise.
        drift: What the reply does about a Drift; only a pull-back is
            shown.
        revised_because: What didn't fit, in their words, when the
            possible reason was just revised (`just_revised`); "" otherwise.
        director_reason: Why the Conversation Director picked this Journey
            now; "" for none.

    Returns:
        The time, the Understanding, the Director's reason, any pull-back
        note, any "Just revised" line, the shared base,
        this Journey's step, goal, Exit criteria and evidence, the
        Recognition points, the Formulation, the Knowledge, the Moves, the
        earlier forms and the recent messages.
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
    points_block = f"{points_section}\n\n" if points_section else ""
    revised_line = (
        f"Just revised: {what_did_not_fit(revised_because)}\n\n"
        if revised_because
        else ""
    )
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
        f'This Journey: "{name}", Understand, step {STEP_NAMES[step.step]}.\n'
        f"The step's goal: {STEP_GOALS[step.step]}\n"
        f"The step's Exit criteria:\n{criteria}\n\n"
        f"What they said at earlier steps, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{points_block}"
        f"{formulation_section}\n\n"
        f"{KNOWLEDGE_HEADING}\n{knowledge_lines or 'None.'}\n\n"
        f"Moves you may make:\n{move_lines or 'None.'}\n\n"
        f"Your earlier plans for this Journey, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def says_the_reason(step: JourneyStepName, form: StagePlanForm) -> bool:
    """Say whether a reply may say the possible reason, by code's rule.

    Share opens by asking permission: the reason reaches the reply only on
    the Share reply the planner flags for the Step Check, the one that
    shares it after their yes. From Validate on it may always be said.

    Args:
        step: The step planned for.
        form: The Stage Planner's form.

    Returns:
        False at Explore and at Share before the sharing reply; True
        otherwise.
    """
    if step == JourneyStepName.EXPLORE:
        return False
    if step == JourneyStepName.SHARE:
        return form.check_step_exit
    return True


def may_say_the_reason(
    step: JourneyStepName, form: StagePlanForm, revised_because: str
) -> bool:
    """Say whether this reply may say the possible reason and give the Read.

    Args:
        step: The step planned for.
        form: The Stage Planner's form.
        revised_because: What didn't fit when the possible reason was just
            revised; "" otherwise.

    Returns:
        False right after a revise, otherwise `says_the_reason`.
    """
    return not revised_because and says_the_reason(step, form)


def may_voice_the_point(
    step: JourneyStepName,
    form: StagePlanForm,
    revised_because: str,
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
        revised_because: What didn't fit when the possible reason was just
            revised; "" otherwise.
        own_version_id: The knowledge version the possible reason is built on.
        overwhelmed: Whether the Understanding reads them as Overwhelmed.

    Returns:
        False while Overwhelmed or right after a revise; for a plan choosing
        the possible reason's own item, `says_the_reason`; True otherwise.
    """
    if overwhelmed or revised_because:
        return False
    if own_version_id in form.knowledge:
        return says_the_reason(step, form)
    return True


def understand_reply_brief(
    name: str,
    step: JourneyStepName,
    form: StagePlanForm,
    formulation: Formulation,
    moves: Sequence[Move],
    understanding: Understanding,
    revised_because: str = "",
    ask_nothing: bool = False,
) -> ReplyBrief:
    """Turn an Understand Stage Planner form into a Reply Brief.

    Args:
        name: The Journey's plain name.
        step: The step planned for.
        form: The form.
        formulation: The Journey's Formulation.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.
        revised_because: What didn't fit, in their words, when the
            possible reason was just revised; "" otherwise.
        ask_nothing: Whether the reply must ask no question, because the
            last reply on the Journey asked one and the planner still did.

    Returns:
        A Brief with the Understand Direction: the Journey, step and goal,
        the step aim, then either (right after a revise) what didn't fit
        with a note to name it and say or ask nothing new, or the possible
        reason to offer only as a possibility when this reply may say it
        (at Explore, a note never to say or hint at it; at Share before the
        reply that shares it, a note to ask first); the note to ask nothing, when
        told; the Read when it may be said, the Moves (leaving out those
        that ask a question when the reply asks nothing) and the mood.
    """
    lines = [
        f'What this reply is for: the Understand Journey on "{name}", step '
        f"{STEP_NAMES[step]}. The step's goal: {STEP_GOALS[step]}",
        f"This reply's aim: {form.step_aim}",
    ]
    says_it = may_say_the_reason(step, form, revised_because)
    if revised_because:
        lines.append(
            f"{JUST_REVISED_NOTE} Just revised: {what_did_not_fit(revised_because)}"
        )
    elif step == JourneyStepName.EXPLORE:
        lines.append(EXPLORE_NOTE)
    elif not says_it:
        lines.append(ASK_TO_SHARE_NOTE)
    else:
        lines.append(
            "The possible reason, to offer only as a possibility, never as a fact "
            f"or a diagnosis: {hypothesis_with_scope(formulation)}"
        )
    if ask_nothing:
        lines.append(ASK_NOTHING_NOTE)
    by_name = {
        move.name: move for move in moves if not (ask_nothing and move.asks_a_question)
    }
    return ReplyBrief(
        direction=Direction.UNDERSTAND,
        aim="\n".join(lines),
        read=form.read if says_it else "",
        lead_move=by_name.get(form.lead_move) if form.lead_move else None,
        support_move=by_name.get(form.support_move) if form.support_move else None,
        tone=mood_lines(understanding),
    )


def formulation_ready_to_share(
    repositories: Repositories, snapshot: UserSnapshot, formulation: Formulation
) -> bool:
    """Say whether a Formulation is ready to share, by code's rule.

    Args:
        repositories: Where Formulations and Knowledge are stored.
        snapshot: Its User.
        formulation: The Formulation.

    Returns:
        True when `ready_to_share` holds for it.
    """
    store = repositories.formulations
    counts_by_id = count_evidence_by_formulation(store.list_assessed(snapshot.user.id))
    published = {
        entry.version_id
        for entry in repositories.knowledge_base.published(
            [formulation.knowledge_version_id]
        )
    }
    return ready_to_share(formulation, counts_for(formulation, counts_by_id), published)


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


def reach_explore_if_ready(
    repositories: Repositories,
    snapshot: UserSnapshot,
    journey: Journey,
    formulation: Formulation,
    now: datetime,
) -> Journey:
    """Reach Explore, and save it, once the Formulation is ready to share.

    Args:
        repositories: Where Journeys, Formulations and Knowledge are stored.
        snapshot: The Journey's User.
        journey: The Understand Journey.
        formulation: Its Formulation.
        now: The current time.

    Returns:
        The Journey as it now stands.
    """
    step = next_step(journey)
    if step is None or step.step != JourneyStepName.EXPLORE:
        return journey
    ready = formulation_ready_to_share(repositories, snapshot, formulation)
    reached = explore_reached_if_ready(journey, ready, now)
    if reached != journey:
        repositories.journeys.save(reached)
    return reached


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
        own: The Formulation's own item, while published.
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
    ) -> None:
        """Set up the planner.

        Args:
            repositories: Where Journeys, Formulations, Moves, Knowledge and
                Stage Planner forms are stored.
            chat_model: Plans the reply and records the tokens used.
            knowledge_retrieval: Finds the items that fit what the User is
                going through, through the Knowledge Fit Check.
            clock: Tells the current time.
            model_call_log: Records whether each plan asked a question and
                whether the planner was asked again.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._model_call_log = model_call_log
        self._clock = clock
        self._knowledge_retrieval = knowledge_retrieval
        self._steering = JourneySteering(repositories, clock)

    def plan(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        saved: SavedMemory,
        journey_id: UUID,
        reminded: Sequence[RemindedThread],
        drift: DriftAction = DriftAction.NONE,
        director_reason: str = "",
        promised_topic: str = "",
        lead: str = "",
    ) -> PlannedStage | HeldBack | None:
        """Plan and save the reply on an Understand Journey.

        Explore is reached first, by code's "ready to share" rule, so a
        ready Formulation is planned at Share. A Journey whose Formulation
        was just recognised gets the summary reply, written by code with no
        model call. A failed or unreadable call
        falls back to a plain aim toward the step's goal, with no Moves,
        Knowledge or Step Check. A plan must move the step or give a valid
        "not now" (`plan_or_hold_back`); a held-back plan is not saved. A
        plan that would make two question-led replies in a row on the
        Journey is asked for once more; if it still asks, the Brief tells
        the reply to ask nothing (`hold_to_one_question`). The Model Call
        Log keeps whether it asked and whether it was asked again.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            journey_id: The Understand Journey the Director picked.
            reminded: The Life Threads in mind.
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
            )
        opened = open_understand_journey(journeys, formulations, journey_id)
        if opened is None:
            return None
        journey, formulation = opened
        journey = reach_explore_if_ready(
            self._repositories, snapshot, journey, formulation, now
        )
        step = next_step(journey)
        if step is None:
            return None
        names = journey_names(journeys, formulations)
        name = names.get(journey.id, formulation.plain_name)
        if drift == DriftAction.ASK_TO_GO_ON:
            return plan_ask_to_go_on(
                self._repositories, understanding, recent, journey, name, now
            )
        moves = stage_moves(
            self._repositories.moves.list_all(),
            snapshot.settings.get(UNDERSTAND_STAGE_MOVES),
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
        counts = counts_for(
            formulation,
            count_evidence_by_formulation(
                self._repositories.formulations.list_assessed(user_id)
            ),
        )
        points = (
            self._repositories.recognition_points.list_for_formulation(formulation.id)
            if step.step in POINT_STEPS
            else None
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
                formulation,
                counts.supporting,
                counts.contradicting,
                points_not_yet_shown(points, formulation) if points is not None else (),
            ),
            knowledge_entries,
            moves,
            earlier,
            recent,
            describe_points_met(points, formulation) if points is not None else "",
            drift,
            revised_because,
            director_reason,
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
        ask_nothing = False
        if form is not None:
            checked = hold_to_one_question(
                ask_planner,
                with_waiting_notes(description, promised_topic, lead),
                form,
                lambda planned: breaks_the_question_rule(
                    earlier,
                    journey.id,
                    recent.conversation_id,
                    step.step,
                    planned,
                ),
                must_move,
            )
            form = checked.form
            ask_nothing = checked.shape.told_to_ask_nothing
            self._model_call_log.record_stage_plan_shape(snapshot, checked.shape)
        stage_plan = StagePlan(
            id=uuid4(),
            user_id=user_id,
            journey_id=journey.id,
            conversation_id=recent.conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            step=step.step,
            form=without_step_check_if_revised(
                form or StagePlanForm(step_aim=FALLBACK_AIM), revised_because
            ),
            made_at=now,
        )
        self._repositories.stage_plans.add(stage_plan)
        knowledge = (
            knowledge_lookup(stage_plan.form, knowledge_entries)
            if may_voice_the_point(
                step.step,
                stage_plan.form,
                revised_because,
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
                ask_nothing,
            ),
            knowledge=knowledge,
            journey=journey,
        )

    def record_after_reply(
        self, snapshot: UserSnapshot, conversation_id: UUID, planned: PlannedStage
    ) -> None:
        """Keep the step the sent reply worked on, or the summary it gave.

        A summary marks the Formulation summed up and keeps the Reflect
        invitation it offered as an ask on that Journey's first step, so
        Conversation-end Journey judging applies their answer as for any
        stage invitation. Otherwise the step is marked in progress. Every
        step is also kept as a Journey ask raised by Zeph, so Journey
        judging reads the User's answer at Conversation end: at Share and
        Validate "not now", a time, "no" and brush-offs, as for a stage
        invitation; at Explore, which is quiet, only a clear "I don't want
        to talk about this", as a "no". The ask that starts the Journey
        counts toward the weekly cap.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            planned: What the planner planned for the reply.
        """
        now = self._clock.now()
        if planned.summed_up is not None:
            self._record_summary(snapshot, conversation_id, planned, now)
            return
        journey = planned.journey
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
            self._repositories.journeys.save(start_step(journey, step.id, now))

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
    ) -> PlannedStage:
        """Plan the reply that sums up a recognition, by code alone.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding, for the mood.
            recent: The Recent Messages, ending with the Message.
            journey: The recognised Formulation's Understand Journey.
            formulation: The recognised Formulation.
            journeys: The User's Journeys.
            names: Each named Journey's plain name, by ID.
            now: The current time.

        Returns:
            The saved form, at Recognise, and a Brief to sum it up in their
            words, say it is on their Dashboard and offer its Reflect
            Journey, if one waits for its invitation.
        """
        points = points_counted(
            self._repositories.recognition_points.list_for_formulation(formulation.id),
            formulation.shared_at,
        )
        offered = reflect_journey_to_offer(
            journeys,
            formulation,
            snapshot.tier,
            limits_from(snapshot.settings).active_at_once,
            journey_cap_reached(self._repositories, snapshot, now),
        )
        stage_plan = StagePlan(
            id=uuid4(),
            user_id=snapshot.user.id,
            journey_id=journey.id,
            conversation_id=recent.conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            step=JourneyStepName.RECOGNISE,
            form=StagePlanForm(step_aim=SUMMARY_STEP_AIM),
            made_at=now,
        )
        self._repositories.stage_plans.add(stage_plan)
        name = names.get(journey.id, formulation.plain_name)
        brief = ReplyBrief(
            direction=Direction.UNDERSTAND,
            aim=(
                f'What this reply is for: the Understand Journey on "{name}": '
                f"they recognised it.\n"
                f"{summary_aim(formulation, points, offered is not None)}"
            ),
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
            self._steering.record_invitation(
                snapshot, conversation_id, planned.offered_journey, starts_now=False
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
            The Formulation's own item while published, then the items of
            any type the Knowledge Fit Check picked; each once.
        """
        if not snapshot.works(Feature.KNOWLEDGE):
            return []
        own = self._repositories.knowledge_base.published(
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
