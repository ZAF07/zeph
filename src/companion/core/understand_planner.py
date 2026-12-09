"""The Understand Stage Planner: plans a reply on one Understand Journey (ADR-0044).

When the Conversation Director picks an Understand Journey, this planner
plans the reply instead of the Casual Planner. It is shown the shared base
(User Portrait, Life Threads and life areas, the Journey list), the
Journey's step with its goal, Exit criteria and evidence, the Formulation
with what is still missing, construct and mechanism Knowledge only, the
stage's Admin-set Moves and its own earlier forms for that Journey. It never
sees Curiosities or Learning Aims. Its form becomes a Reply Brief, and it
may flag the step to be judged by the Step Check once the reply is sent.
"""

import json
import logging
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from companion.core.casual_planner import format_knowledge_entry_for_choosing
from companion.core.conversation_director import journey_names
from companion.core.direction_rules import (
    STAGE_DIRECTIONS,
    DriftAction,
    describe_drift_for_planner,
)
from companion.core.formulation_read import is_whole_number
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    counts_for,
    ready_to_share,
)
from companion.core.formulation_rules import (
    limits_from as formulation_limits_from,
)
from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
    OfferedStep,
    next_step,
    start_step,
)
from companion.core.journeys import formulations_by_id
from companion.core.life_map import list_life_areas
from companion.core.life_threads import RemindedThread, describe_reminded_threads
from companion.core.memory_retrieval import SavedMemory, format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    ChosenKnowledge,
    Curiosity,
    CuriosityState,
    Direction,
    Formulation,
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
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
from companion.core.platform_settings import (
    PERSONA_OUTLOOK,
    UNDERSTAND_STAGE_MOVES,
    UNDERSTAND_STAGE_PLANNER_MODEL,
    UNDERSTAND_STAGE_PLANNER_PROMPT,
    UNDERSTAND_STAGE_PLANNER_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Repositories
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.recognition_rules import (
    describe_points,
    points_counted,
    summary_aim,
    summary_due_journey,
)
from companion.core.reply_brief import ReplyBrief
from companion.core.step_check_rules import explore_reached_if_ready
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
)
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

UNDERSTAND_KNOWLEDGE_TYPES = frozenset(
    {KnowledgeType.CONSTRUCT, KnowledgeType.MECHANISM}
)
EARLIER_PLANS_SHOWN = 10
ASKED_STEPS = frozenset({JourneyStepName.SHARE, JourneyStepName.VALIDATE})
POINT_STEPS = frozenset({JourneyStepName.VALIDATE, JourneyStepName.RECOGNISE})
SUMMARY_STEP_AIM = (
    "Sum up what they recognised, in their words, and say it's on their Dashboard."
)
FALLBACK_AIM = "Carry on gently toward the step's goal, answering what they said."
EXPLORE_NOTE = (
    "Don't say the possible reason Zeph has in mind, or hint at it: only ask "
    "about their life."
)
ASK_TO_GO_ON_AIM = (
    "They keep drifting off this, so stop pushing. Say lightly, in a line, "
    "that they seem distracted, then ask only one thing: do they want to go on "
    "with it now, or come back to it another time?"
)
ASK_TO_GO_ON_NOTE = (
    "This reply asks nothing else: no question about the topic or the step, "
    "no possible reason, no pushing on. Either answer is fine."
)
ASK_TO_SHARE_NOTE = (
    "Don't say the possible reason Zeph has in mind yet: only ask whether they "
    "want to hear Zeph's theory, and accept a no or a not now warmly."
)


@dataclass(frozen=True)
class PlannedStage:
    """What the Understand Stage Planner adds to a reply.

    Attributes:
        stage_plan: The saved form.
        brief: The Reply Brief, its Knowledge still to be recalled.
        knowledge: The Knowledge entries it picked; None for none.
        journey: The Journey it planned for, as it stands now.
        summed_up: The recognised Formulation the reply sums up; None for a
            reply on a step.
        invitation: The waiting Reflect invitation the summary offers; None
            for none.
        step_terms: The terms its step may be taken on (an agreed time
            come or to come, or only if they raise it); None when the
            planner keeps no such terms.
        asks_to_go_on: Whether the reply asks whether they want to go on
            now or come back another time, after drifting past the limit.
    """

    stage_plan: StagePlan
    brief: ReplyBrief
    knowledge: KnowledgeLookup | None
    journey: Journey
    summed_up: Formulation | None = None
    invitation: Curiosity | None = None
    step_terms: OfferedStep | None = None
    asks_to_go_on: bool = False


def understand_moves(
    moves: Sequence[Move], allowed_names: Collection[str]
) -> list[Move]:
    """List the Moves the Understand stage may make.

    Args:
        moves: Every Move, in order.
        allowed_names: The Admin-set Move names for the stage.

    Returns:
        The Moves named, in their order; names are matched ignoring case.
    """
    allowed = {name.strip().lower() for name in allowed_names}
    return [move for move in moves if move.name.lower() in allowed]


def describe_journey_list(
    journeys: Sequence[Journey], names: Mapping[UUID, str]
) -> str:
    """Write the User's open Journeys at a high level, for the shared base.

    Args:
        journeys: Their Journeys.
        names: Each named Journey's plain name, by ID.

    Returns:
        One line per Journey not ended: its name, stage, next step and
        status; "None." when there is none.
    """
    lines = [
        f"- {names.get(journey.id, 'Unnamed')}: {journey.stage.value.title()}, "
        f"step {STEP_NAMES[step.step]}, {journey.status.value}."
        for journey in journeys
        if journey.status != JourneyStatus.ENDED
        and (step := next_step(journey)) is not None
    ]
    return "\n".join(lines) or "None."


def describe_steps_so_far(journey: Journey) -> str:
    """Write the evidence the Journey's reached steps kept.

    Args:
        journey: The Journey.

    Returns:
        Each reached step with a quote, with its context; "None yet." when
        none kept one.
    """
    lines = [
        describe_evidence(STEP_NAMES[step.step], step.outcome, step.outcome_context)
        for step in journey.steps
        if step.status == JourneyStepStatus.REACHED and step.outcome
    ]
    return "\n".join(lines) or "None yet."


def describe_formulation_for_stage(
    formulation: Formulation, supporting: int, contradicting: int
) -> str:
    """Write the Formulation as a Stage Planner reads it.

    Args:
        formulation: The Formulation.
        supporting: How many Observations support it.
        contradicting: How many go against it.

    Returns:
        The possible reason, its reasoning, its evidence counts, what is
        still missing and what Zeph could ask.
    """
    missing = "\n".join(f"- {line}" for line in formulation.missing_evidence)
    questions = "\n".join(f"- {line}" for line in formulation.exploration_questions)
    return (
        f"The possible reason: {formulation.hypothesis}\n"
        f"How the evidence leads there: {formulation.reasoning}\n"
        f"Observations from their own words: {supporting} support it, "
        f"{contradicting} go against it.\n"
        f"Still missing:\n{missing or '- Nothing listed.'}\n"
        f"What Zeph could ask:\n{questions or '- Nothing listed.'}"
    )


def format_earlier_stage_plan(stage_plan: StagePlan) -> str:
    """Write one earlier Stage Planner form for the next call.

    Args:
        stage_plan: The form.

    Returns:
        E.g. "- Share: Ask whether they want to hear the theory (check: no)."
    """
    form = stage_plan.form
    read = f" Read: {form.read}" if form.read else ""
    check = "yes" if form.check_step_exit else "no"
    return f"- {STEP_NAMES[stage_plan.step]}: {form.step_aim}{read} (check: {check})."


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
        knowledge_entries: The Knowledge it may pick, by number.
        moves: The Moves it may make.
        earlier: Its earlier forms for this Journey, oldest first.
        recent: The Recent Messages.
        points_section: The Recognition points met and missing, at Validate
            and Recognise; "" otherwise.
        drift: What the reply does about a Drift; only a pull-back is
            shown.

    Returns:
        The time, the Understanding, any pull-back note, the shared base,
        this Journey's step, goal, Exit criteria and evidence, the
        Recognition points, the Formulation, the Knowledge, the Moves, the
        earlier forms and the recent messages.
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
    points_block = f"{points_section}\n\n" if points_section else ""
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
        f'This Journey: "{name}", Understand, step {STEP_NAMES[step.step]}.\n'
        f"The step's goal: {STEP_GOALS[step.step]}\n"
        f"The step's Exit criteria:\n{criteria}\n\n"
        f"What they said at earlier steps, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{points_block}"
        f"{formulation_section}\n\n"
        f"Knowledge entries you may use (constructs and mechanisms):\n"
        f"{knowledge_lines or 'None.'}\n\n"
        f"Moves you may make:\n{move_lines or 'None.'}\n\n"
        f"Your earlier plans for this Journey, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def read_move_name(value: object, moves: Sequence[Move]) -> str | None:
    """Read a Move's name, keeping it only when it may be made.

    Args:
        value: The name given.
        moves: The Moves it may make.

    Returns:
        The Move's name as stored; None for none, or one it may not make.
    """
    if not isinstance(value, str):
        return None
    return next(
        (move.name for move in moves if move.name.lower() == value.strip().lower()),
        None,
    )


def read_stage_plan_form(
    answer: str,
    knowledge_entries: Mapping[int, KnowledgeEntry],
    moves: Sequence[Move],
) -> StagePlanForm | None:
    """Read the Understand Stage Planner's answer.

    Args:
        answer: The model's answer, as JSON.
        knowledge_entries: The Knowledge it was shown, by number.
        moves: The Moves it was shown.

    Returns:
        The form, with unknown Knowledge numbers and Moves dropped; None
        when it can't be read or has no step aim.
    """
    try:
        parsed: Any = json.loads(answer)
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    step_aim = parsed.get("step_aim")
    if not isinstance(step_aim, str) or not step_aim.strip():
        return None
    read = parsed.get("read")
    numbers = parsed.get("knowledge")
    knowledge = tuple(
        dict.fromkeys(
            knowledge_entries[number].version_id
            for number in (numbers if isinstance(numbers, list) else [])
            if is_whole_number(number) and number in knowledge_entries
        )
    )
    return StagePlanForm(
        step_aim=step_aim.strip(),
        read=read.strip() if isinstance(read, str) else "",
        knowledge=knowledge,
        lead_move=read_move_name(parsed.get("lead_move"), moves),
        support_move=read_move_name(parsed.get("support_move"), moves),
        check_step_exit=parsed.get("check_step_exit") is True,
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


def understand_reply_brief(
    name: str,
    step: JourneyStepName,
    form: StagePlanForm,
    formulation: Formulation,
    moves: Sequence[Move],
    understanding: Understanding,
) -> ReplyBrief:
    """Turn an Understand Stage Planner form into a Reply Brief.

    Args:
        name: The Journey's plain name.
        step: The step planned for.
        form: The form.
        formulation: The Journey's Formulation.
        moves: The Moves it may make.
        understanding: The Understanding, for the mood.

    Returns:
        A Brief with the Understand Direction: the Journey, step and goal,
        the step aim, the possible reason to offer only as a possibility
        when this reply may say it (at Explore, a note never to say it; at
        Share before the reply that shares it, a note to only ask), the
        Read when it may be said, the Moves and the mood.
    """
    lines = [
        f'What this reply is for: the Understand Journey on "{name}", step '
        f"{STEP_NAMES[step]}. The step's goal: {STEP_GOALS[step]}",
        f"This reply's aim: {form.step_aim}",
    ]
    says_it = says_the_reason(step, form)
    if step == JourneyStepName.EXPLORE:
        lines.append(EXPLORE_NOTE)
    elif not says_it:
        lines.append(ASK_TO_SHARE_NOTE)
    else:
        lines.append(
            "The possible reason, to offer only as a possibility, never as a fact "
            f"or a diagnosis: {formulation.hypothesis}"
        )
    by_name = {move.name: move for move in moves}
    return ReplyBrief(
        direction=Direction.UNDERSTAND,
        aim="\n".join(lines),
        read=form.read if says_it else "",
        lead_move=by_name.get(form.lead_move) if form.lead_move else None,
        support_move=by_name.get(form.support_move) if form.support_move else None,
        tone=mood_lines(understanding),
    )


def knowledge_lookup(
    form: StagePlanForm, knowledge_entries: Mapping[int, KnowledgeEntry]
) -> KnowledgeLookup | None:
    """List the Knowledge a Stage Planner's form picked, for recall.

    Args:
        form: The form, its Knowledge already held to the entries shown.
        knowledge_entries: The entries it was shown, by number.

    Returns:
        The picked entries by version and name, in order; None for none.
    """
    if not form.knowledge:
        return None
    names = {entry.version_id: entry.name for entry in knowledge_entries.values()}
    return KnowledgeLookup(
        entries=tuple(
            ChosenKnowledge(version_id=version_id, name=names[version_id])
            for version_id in form.knowledge
        )
    )


def mood_lines(understanding: Understanding) -> tuple[str, ...]:
    """Write how the User seems, for the Reply Brief's tone.

    Args:
        understanding: The Understanding of their latest message.

    Returns:
        One line with their mood and its intensity; none when no mood was
        read.
    """
    form = understanding.form
    if not form.mood:
        return ()
    return (f"How they seem: {form.mood} ({form.intensity.value}).",)


def formulation_ready_to_share(
    repositories: Repositories,
    snapshot: UserSnapshot,
    formulation: Formulation,
    now: datetime,
) -> bool:
    """Say whether a Formulation is ready to share, by code's rule.

    Args:
        repositories: Where Formulations and Knowledge are stored.
        snapshot: Its User.
        formulation: The Formulation.
        now: The current time.

    Returns:
        True when `ready_to_share` holds for it now.
    """
    store = repositories.formulations
    users_formulations = store.list_for_user(snapshot.user.id)
    counts_by_id = count_evidence_by_formulation(store.list_assessed(snapshot.user.id))
    published = {
        entry.version_id
        for entry in repositories.knowledge_base.published(
            [formulation.knowledge_version_id]
        )
    }
    return ready_to_share(
        formulation,
        counts_for(formulation, counts_by_id),
        users_formulations,
        published,
        formulation_limits_from(snapshot.settings),
        now,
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
    ready = formulation_ready_to_share(repositories, snapshot, formulation, now)
    reached = explore_reached_if_ready(journey, ready, now)
    if reached != journey:
        repositories.journeys.save(reached)
    return reached


def ask_to_go_on_brief(
    journey: Journey, name: str, understanding: Understanding
) -> ReplyBrief:
    """Write the Reply Brief that asks whether to go on, after drifting.

    Args:
        journey: The Journey they drifted off.
        name: Its plain name.
        understanding: The Understanding, for the mood.

    Returns:
        A Brief on the Journey's stage whose aim only asks whether they want
        to go on with it now or come back another time.
    """
    return ReplyBrief(
        direction=STAGE_DIRECTIONS[journey.stage],
        aim=(
            f"What this reply is for: the {journey.stage.value.capitalize()} "
            f'Journey on "{name}".\n'
            f"This reply's aim: {ASK_TO_GO_ON_AIM}\n{ASK_TO_GO_ON_NOTE}"
        ),
        tone=mood_lines(understanding),
    )


def plan_ask_to_go_on(
    repositories: Repositories,
    understanding: Understanding,
    recent: RecentMessages,
    journey: Journey,
    name: str,
    now: datetime,
    step_terms: OfferedStep | None = None,
) -> PlannedStage | None:
    """Plan the reply that asks whether to go on, with no model call.

    Its form is saved like any Stage Planner form, with no Step Check.

    Args:
        repositories: Where Stage Planner forms are stored.
        understanding: The Understanding of their latest message.
        recent: The Recent Messages, ending with the Message.
        journey: The Journey they drifted off.
        name: Its plain name.
        now: The current time.
        step_terms: The terms its step may be taken on, for a Reflect
            Journey; None otherwise.

    Returns:
        The saved form and the Reply Brief, marked as asking; None when the
        Journey has no step left.
    """
    step = next_step(journey)
    if step is None:
        return None
    stage_plan = StagePlan(
        id=uuid4(),
        user_id=journey.user_id,
        journey_id=journey.id,
        conversation_id=recent.conversation_id,
        message_id=newest_incoming_message_id(recent.messages),
        step=step.step,
        form=StagePlanForm(step_aim=ASK_TO_GO_ON_AIM),
        made_at=now,
    )
    repositories.stage_plans.add(stage_plan)
    return PlannedStage(
        stage_plan=stage_plan,
        brief=ask_to_go_on_brief(journey, name, understanding),
        knowledge=None,
        journey=journey,
        step_terms=step_terms,
        asks_to_go_on=True,
    )


class UnderstandStagePlanner:
    """Plans each reply on an Understand Journey, and keeps its form."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
    ) -> None:
        """Set up the planner.

        Args:
            repositories: Where Journeys, Formulations, Moves, Knowledge and
                Stage Planner forms are stored.
            chat_model: Plans the reply and records the tokens used.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock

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
        """Plan and save the reply on an Understand Journey.

        Explore is reached first, by code's "ready to share" rule, so a
        ready Formulation is planned at Share. A Journey whose Formulation
        was just recognised gets the summary reply, written by code with no
        model call. A failed or unreadable call
        falls back to a plain aim toward the step's goal, with no Moves,
        Knowledge or Step Check.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            journey_id: The Understand Journey the Director picked.
            reminded: The Life Threads in mind.
            knowledge_candidates: The published Knowledge that matches the
                Message, best first.
            drift: What the reply does about a Drift: pull them back, or,
                past the limit, ask whether to go on now or another time,
                with no model call.

        Returns:
            The saved form and the Reply Brief; None when the Journey is
            gone, ended or has no Formulation, so the Casual Planner plans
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
        moves = understand_moves(
            self._repositories.moves.list_all(),
            snapshot.settings.get(UNDERSTAND_STAGE_MOVES),
        )
        knowledge_entries = dict(
            enumerate(self._knowledge(formulation, knowledge_candidates), start=1)
        )
        earlier = self._repositories.stage_plans.list_for_journey(
            journey.id, EARLIER_PLANS_SHOWN
        )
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
            (
                describe_points(
                    self._repositories.recognition_points.list_for_formulation(
                        formulation.id
                    ),
                    formulation,
                )
                if step.step in POINT_STEPS
                else ""
            ),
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
            brief=understand_reply_brief(
                name, step.step, stage_plan.form, formulation, moves, understanding
            ),
            knowledge=knowledge,
            journey=journey,
        )

    def record_after_reply(
        self, snapshot: UserSnapshot, conversation_id: UUID, planned: PlannedStage
    ) -> None:
        """Keep the step the sent reply worked on, or the summary it gave.

        A summary marks the Formulation summed up and the Reflect invitation
        it offered raised in the Conversation, so Conversation-end Journey
        judging applies their answer as for any invitation. Otherwise the
        step is marked in progress. A Share or Validate step is also
        kept as a Journey ask raised by Zeph, so it counts toward the weekly
        cap and Journey judging applies "not now", a time, "no" and
        brush-offs at Conversation end, as for a stage invitation. Explore
        is quiet evidence-gathering and is not kept as an ask.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            planned: What the planner planned for the reply.
        """
        now = self._clock.now()
        if planned.summed_up is not None:
            self._record_summary(conversation_id, planned, now)
            return
        journey = planned.journey
        step = next(
            (item for item in journey.steps if item.step == planned.stage_plan.step),
            None,
        )
        if step is None:
            return
        if step.step in ASKED_STEPS or planned.asks_to_go_on:
            self._repositories.journeys.record_ask(
                snapshot.user.id,
                JourneyAsk(
                    journey_step_id=step.id,
                    conversation_id=conversation_id,
                    asked_at=now,
                    raised_by=JourneyAskRaiser.ZEPH,
                ),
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
            names: Each named Journey's plain name, by ID.
            now: The current time.

        Returns:
            The saved form, at Recognise, and a Brief to sum it up in their
            words, say it is on their Dashboard and offer the waiting
            Reflect invitation, if any.
        """
        points = points_counted(
            self._repositories.recognition_points.list_for_formulation(formulation.id),
            formulation.shared_at,
        )
        invitation = self._waiting_invitation(snapshot, formulation)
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
                f"{summary_aim(formulation, points, invitation is not None)}"
            ),
            tone=mood_lines(understanding),
        )
        return PlannedStage(
            stage_plan=stage_plan,
            brief=brief,
            knowledge=None,
            journey=journey,
            summed_up=formulation,
            invitation=invitation,
        )

    def _waiting_invitation(
        self, snapshot: UserSnapshot, formulation: Formulation
    ) -> Curiosity | None:
        """Find the waiting Reflect invitation on a recognised Formulation.

        Args:
            snapshot: Its User.
            formulation: The Formulation.

        Returns:
            The invitation while it waits and their Tier includes Reflect;
            None otherwise.
        """
        if not snapshot.tier.includes(Tier.REFLECT):
            return None
        invitations = self._repositories.curiosities.list_journey_invitations(
            snapshot.user.id
        )
        return next(
            (
                curiosity
                for curiosity in invitations
                if curiosity.formulation_id == formulation.id
                and curiosity.state == CuriosityState.WAITING
            ),
            None,
        )

    def _record_summary(
        self, conversation_id: UUID, planned: PlannedStage, now: datetime
    ) -> None:
        """Keep that a recognition was summed up, and the invitation it offered.

        Args:
            conversation_id: The Conversation the summary was sent in.
            planned: The summary planned.
            now: The current time.
        """
        assert planned.summed_up is not None
        self._repositories.formulations.update_statuses(
            [replace(planned.summed_up, recognition_summed_up_at=now, updated_at=now)]
        )
        if planned.invitation is not None:
            self._repositories.curiosities.mark_raised(
                [planned.invitation.id], conversation_id, now
            )

    def _knowledge(
        self, formulation: Formulation, candidates: Sequence[KnowledgeEntry]
    ) -> list[KnowledgeEntry]:
        """List the Knowledge it may pick: constructs and mechanisms only.

        Args:
            formulation: The Journey's Formulation.
            candidates: The published Knowledge that matches the Message.

        Returns:
            The Formulation's own entry while published, then the matching
            constructs and mechanisms, each once.
        """
        own = self._repositories.knowledge_base.published(
            [formulation.knowledge_version_id]
        )
        found = [
            entry for entry in candidates if entry.type in UNDERSTAND_KNOWLEDGE_TYPES
        ]
        return list({entry.version_id: entry for entry in [*own, *found]}.values())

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
        settings = snapshot.settings
        try:
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.UNDERSTAND_STAGE_PLANNER,
                model=settings.get(UNDERSTAND_STAGE_PLANNER_MODEL),
                thinking=thinking_to_use(
                    settings,
                    UNDERSTAND_STAGE_PLANNER_MODEL,
                    UNDERSTAND_STAGE_PLANNER_THINKING,
                ),
                instructions=(
                    f"{settings.get(PERSONA_OUTLOOK)}\n\n"
                    f"{settings.get(UNDERSTAND_STAGE_PLANNER_PROMPT)}"
                ),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
        except Exception:
            logger.exception("The Understand Stage Planner call failed")
            return None
        form = read_stage_plan_form(answer, knowledge_entries, moves)
        if form is None:
            logger.warning("The Understand Stage Planner's form couldn't be read")
        return form
