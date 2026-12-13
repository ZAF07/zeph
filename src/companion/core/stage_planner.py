"""What every Stage Planner shares: the plan form, the Journey list, Moves and notes.

The Understand, Reflect and Act Stage Planners each plan one stage's replies
(ADR-0044); this module holds the parts they all use.
"""

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.casual_planner import read_knowledge_lookup
from companion.core.direction_rules import (
    STAGE_DIRECTIONS,
)
from companion.core.gap_notes import describe_gap_notes_for
from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
from companion.core.journey_manager import JourneyManager
from companion.core.journey_rules import (
    STEP_NAMES,
    OfferedStep,
    awaits_invitation,
    is_started,
    next_step,
)
from companion.core.journeys import step_notes
from companion.core.json_answer import read_json_object, read_text
from companion.core.models import (
    ChatLine,
    ChatRole,
    ChosenKnowledge,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepStatus,
    KnowledgeEntry,
    KnowledgeLookup,
    ModelStep,
    Move,
    NotNowReason,
    Setting,
    StagePlan,
    StagePlanForm,
    TheirYes,
    Understanding,
    UserSnapshot,
)
from companion.core.platform_settings import (
    INVITATION_LINES_FOLLOW_UP_TIME,
    INVITATION_LINES_START_ACT,
    INVITATION_LINES_START_REFLECT,
    PERSONA_OUTLOOK,
    thinking_to_use,
)
from companion.core.ports import Repositories
from companion.core.recent_messages import RecentMessages
from companion.core.reply_brief import ReplyBrief
from companion.core.understanding import (
    is_whole_number,
    newest_incoming_message_id,
)
from companion.core.undo_log import UndoLog
from companion.core.usage import UsageRecordingChatModel

EARLIER_PLANS_SHOWN = 10
FALLBACK_AIM = "Carry on gently toward the step's goal, answering what they said."
ASK_TO_GO_ON_AIM = (
    "They keep drifting off this, so stop pushing. Say lightly, in a line, "
    "that they seem distracted, then ask only one thing: do they want to go on "
    "with it now, or come back to it another time?"
)
ASK_TO_GO_ON_NOTE = (
    "This reply asks nothing else: no question about the topic or the step, "
    "no possible reason, no pushing on. Either answer is fine."
)
GAP_NOTES_SHOWN = 10
GAP_NOTES_HEADING = (
    "Gap notes: their words in casual chat that filled a gap in this Journey, "
    f"{WITH_CONTEXT}"
)
RE_ANCHOR_NOTE = (
    "Carrying on: this Journey was last worked on in an earlier Conversation. "
    'Open by re-anchoring in one short line, e.g. "last time we were looking '
    'at ..., shall we carry on?", in their words where you can, then go on '
    "with the step only once they are with you."
)
INVITATION_NOTE = (
    "Not started yet: this reply opens with its stage invitation. Answer what "
    "they just said in a line, then invite them to {what}, now or another "
    "day, in your own words in the spirit of:\n{lines}\nGo no further into "
    'the step, and leave "check_step_exit" and "starts_now" false. If their '
    "latest message already says yes to starting now (e.g. to the invitation "
    "in your earlier plans, or in the Check-in Zeph sent), go straight into "
    'the step and set "starts_now" true. If they say not now, ask when would '
    "suit them, a day and time, in the spirit of:\n{time_lines}"
)
ASK_ONCE_MORE_NOTE = (
    "They said no to this once before: ask once more, gently, and make it "
    "easy to say no again."
)
INVITATION_BRIEF_LINE = (
    "This reply opens with the stage invitation: answer what they said in a "
    "line, then ask whether they'd like to start, now or another day. That is "
    "its only question. Don't go into the step's work yet."
)


DIRECTOR_REASON_LINE = (
    "The Conversation Director chose this moment to bring this Journey up "
    "because: {reason}"
)
MOVE_THE_STEP_NOTE = (
    'Your plan for this reply held back: "{step_aim}", with no lead_move and '
    'no "not_now_reason". That is not allowed. Move the step (a lead_move, '
    "and a step aim that asks or says something toward the step), or give "
    'one of the valid reasons in "not_now_reason": asked_to_stop, '
    "urgent_new_topic or overwhelmed."
)
HELD_BACK_WITHOUT_VALID_REASON = "held back without a valid reason"


@dataclass(frozen=True)
class HeldBack:
    """A Stage Planner's "not now": the reply goes Casual, the Journey held.

    Attributes:
        journey_id: The Journey held back.
        not_now_reason: The valid reason the planner gave; None when it held
            back without one, even after being asked once more.
    """

    journey_id: UUID
    not_now_reason: NotNowReason | None


def describe_hold_back(not_now_reason: NotNowReason | None) -> str:
    """Name why a Stage Planner held its Journey back, for logs and notes.

    Args:
        not_now_reason: The valid reason given; None for none.

    Returns:
        E.g. "not now: asked_to_stop", or "held back without a valid reason".
    """
    if not_now_reason is None:
        return HELD_BACK_WITHOUT_VALID_REASON
    return f"not now: {not_now_reason.value}"


def describe_director_reason(reason: str) -> str:
    """Write the Director's reason for picking the Journey, for its planner.

    Args:
        reason: The Director's one-line reason; "" for none.

    Returns:
        The line and a blank line; "" when there is no reason.
    """
    if not reason:
        return ""
    return f"{DIRECTOR_REASON_LINE.format(reason=reason)}\n\n"


def must_move_the_step(
    moves: Sequence[Move], journey: Journey, terms: OfferedStep | None = None
) -> bool:
    """Say whether code holds a plan to moving the step or a valid "not now".

    Args:
        moves: The Moves the planner may make; with none, no lead Move can
            be asked for.
        journey: The Journey planned for.
        terms: The terms the step may be taken on; None for none.

    Returns:
        True when Moves were offered and the step may be taken now; False
        while the Journey waits for its stage invitation (that reply goes
        no further into the step), or when the step is taken only if they
        raise it or its agreed time is still to come.
    """
    if not moves or awaits_invitation(journey):
        return False
    return terms is None or not (
        terms.only_if_they_raise or terms.upcoming_at is not None
    )


def held_back_note(held_back: HeldBack, director_reason: str) -> str:
    """Write why a Stage Planner just held its Journey back, for the Casual Planner.

    Args:
        held_back: What the planner held back, and why.
        director_reason: Why the Director picked the Journey.

    Returns:
        One line with the hold-back and the Director's reason.
    """
    return (
        f"This turn its Stage Planner held it back "
        f"({describe_hold_back(held_back.not_now_reason)}) after the Director "
        f'picked it because: "{director_reason}".'
    )


def moves_the_step(form: StagePlanForm) -> bool:
    """Say whether a plan moves the step, by code's rule.

    Args:
        form: The Stage Planner's form.

    Returns:
        True when it leads with a Move it may make.
    """
    return form.lead_move is not None


def valid_not_now_reason(
    form: StagePlanForm,
    overwhelmed: bool,
    promised_topic_waits: bool = False,
    lead_waits: bool = False,
) -> NotNowReason | None:
    """Keep a plan's "not now" reason only when code agrees it holds.

    Overwhelmed holds only while the Understanding reads them as Overwhelmed,
    "a Promised Topic comes first" only while one waits, and "a Lead comes
    first" only while one waits; otherwise each counts as no reason.

    Args:
        form: The Stage Planner's form.
        overwhelmed: Whether the Understanding reads them as Overwhelmed.
        promised_topic_waits: Whether a Promised Topic waits to be raised.
        lead_waits: Whether a Lead waits to be asked.

    Returns:
        The reason; None for none, for Overwhelmed when they aren't, or for
        a Promised Topic or a Lead first when none waits.
    """
    holds = {
        NotNowReason.OVERWHELMED: overwhelmed,
        NotNowReason.PROMISED_TOPIC_FIRST: promised_topic_waits,
        NotNowReason.LEAD_FIRST: lead_waits,
    }
    if form.not_now_reason is None or not holds.get(form.not_now_reason, True):
        return None
    return form.not_now_reason


def with_waiting_notes(description: str, promised_topic: str, lead: str) -> str:
    """Add the notes on a waiting Promised Topic and Lead to a planner's input.

    Args:
        description: What the planner is given.
        promised_topic: The note on the waiting Promised Topic; "" for none.
        lead: The note on the waiting Lead; "" for none.

    Returns:
        The input, with each note after it.
    """
    for note in (promised_topic, lead):
        if note:
            description = f"{description}\n\n{note}"
    return description


def plan_or_hold_back(
    ask_planner: Callable[[str], StagePlanForm | None],
    description: str,
    journey_id: UUID,
    must_move: bool,
    overwhelmed: bool,
    promised_topic: str = "",
    lead: str = "",
) -> StagePlanForm | HeldBack | None:
    """Ask a Stage Planner for a plan that moves the step or validly holds back.

    A plan with no valid "not now" reason (`valid_not_now_reason`) that
    doesn't move the step is asked for once more, with a note; if it still
    doesn't, the Journey is held back without a valid reason. A plan that is
    used never carries a "not now" reason. While a Promised Topic or a Lead
    waits, the planner is told so and may hold back for it.

    Args:
        ask_planner: Makes the planner's call with a description and reads
            its form; None when the call failed or can't be read.
        description: What the planner is given.
        journey_id: The Journey planned for.
        must_move: Whether code holds the plan to moving the step
            (`must_move_the_step`).
        overwhelmed: Whether the Understanding reads them as Overwhelmed,
            which makes Overwhelmed a valid reason.
        promised_topic: The note on the waiting Promised Topic
            (`describe_promised_topic_for_stage_planner`); "" for none.
        lead: The note on the waiting Lead
            (`describe_lead_for_stage_planner`); "" for none.

    Returns:
        The plan to use; a HeldBack for a valid "not now" or a plan held
        back twice; None when the first call failed or can't be read.
    """
    description = with_waiting_notes(description, promised_topic, lead)
    form = ask_planner(description)
    if form is None:
        return None
    reason = valid_not_now_reason(form, overwhelmed, bool(promised_topic), bool(lead))
    if reason is not None:
        return HeldBack(journey_id, reason)
    if not must_move or moves_the_step(form):
        return replace(form, not_now_reason=None)
    retried = ask_planner(
        f"{description}\n\n{MOVE_THE_STEP_NOTE.format(step_aim=form.step_aim)}"
    )
    if retried is None:
        return HeldBack(journey_id, None)
    retried_reason = valid_not_now_reason(
        retried, overwhelmed, bool(promised_topic), bool(lead)
    )
    if retried_reason is not None:
        return HeldBack(journey_id, retried_reason)
    if moves_the_step(retried):
        return replace(retried, not_now_reason=None)
    return HeldBack(journey_id, None)


def is_usable_when_asked_again(retried: StagePlanForm | None, must_move: bool) -> bool:
    """Say whether a plan asked for once more, after a code rule, may be used.

    Args:
        retried: The second plan; None when the call failed or can't be read.
        must_move: Whether code holds the plan to moving the step.

    Returns:
        False when there is none, it holds the Journey back, or it doesn't
        move the step when it must.
    """
    return (
        retried is not None
        and retried.not_now_reason is None
        and (not must_move or moves_the_step(retried))
    )


def read_not_now_reason(value: object) -> NotNowReason | None:
    """Read a Stage Planner's "not now" reason, keeping only a valid one.

    Args:
        value: The reason given.

    Returns:
        The reason; None for none, or one not in the fixed list.
    """
    if not isinstance(value, str):
        return None
    try:
        return NotNowReason(value.strip().lower())
    except ValueError:
        return None


@dataclass(frozen=True)
class StageInvitation:
    """What a stage's invitation asks them to do, and its Admin-set lines.

    Attributes:
        what: What they are invited to do, e.g. look at what the possible
            reason means for their life.
        lines: The Admin-edited example lines Zeph words it from.
    """

    what: str
    lines: Setting[list[str]]


STAGE_INVITATIONS: Mapping[JourneyStage, StageInvitation] = {
    JourneyStage.REFLECT: StageInvitation(
        "look at what this possible reason means for their life",
        INVITATION_LINES_START_REFLECT,
    ),
    JourneyStage.ACT: StageInvitation(
        "turn what they now see into one change they'd like to try",
        INVITATION_LINES_START_ACT,
    ),
}


@dataclass(frozen=True)
class StagePlannerSettings:
    """Which model call a Stage Planner makes, and the settings it reads.

    Attributes:
        step: Its step in the Model Call Log.
        model: The Admin-set model.
        thinking: Whether it thinks, when its model may.
        prompt: The Admin-edited prompt.
    """

    step: ModelStep
    model: Setting[str]
    thinking: Setting[bool]
    prompt: Setting[str]


@dataclass(frozen=True)
class PlannedStage:
    """What a Stage Planner adds to a reply.

    Attributes:
        stage_plan: The saved form.
        brief: The Reply Brief, its Knowledge still to be recalled.
        knowledge: The Knowledge entries it picked; None for none.
        journey: The Journey it planned for, as it stands now.
        summed_up: The recognised Formulation the reply sums up; None for a
            reply on a step.
        offered_journey: The Reflect Journey, waiting for its invitation,
            that the summary offers; None for none.
        step_terms: The terms its step may be taken on (an agreed time
            come or to come, or only if they raise it); None when the
            planner keeps no such terms.
        their_yes: At Understand's Share, their yes to hearing the
            possible reason, which the reply says; Share is reached once it
            was sent. None otherwise.
        left_inconclusive: Whether the reply says an Understand Journey is
            left Inconclusive, so no state is kept as raised once sent.
    """

    stage_plan: StagePlan
    brief: ReplyBrief
    knowledge: KnowledgeLookup | None
    journey: Journey
    summed_up: Formulation | None = None
    offered_journey: Journey | None = None
    step_terms: OfferedStep | None = None
    their_yes: TheirYes | None = None
    left_inconclusive: bool = False


def re_anchor_note(
    journey: Journey, earlier: Sequence[StagePlan], conversation_id: UUID
) -> str | None:
    """Say whether a reply carrying on a Journey re-anchors it first.

    Args:
        journey: The Journey the reply works on.
        earlier: Its earlier Stage Planner forms, across Conversations.
        conversation_id: The Conversation being replied in.

    Returns:
        The re-anchor note for a started Journey with no plan yet in this
        Conversation; None otherwise.
    """
    if not is_started(journey) or any(
        stage_plan.conversation_id == conversation_id for stage_plan in earlier
    ):
        return None
    return RE_ANCHOR_NOTE


def stage_moves(moves: Sequence[Move], allowed_names: Collection[str]) -> list[Move]:
    """List the Moves a stage may make.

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


def format_earlier_stage_plan(stage_plan: StagePlan) -> str:
    """Write one earlier Stage Planner form for the next call.

    Args:
        stage_plan: The form.

    Returns:
        E.g. "- Share: Ask whether they want to hear the theory (check: no).",
        with its Read and knowledge point when it had them, and "asked a
        question" when its reply asked one.
    """
    form = stage_plan.form
    read = f" Read: {form.read}" if form.read else ""
    point = f" Knowledge point: {form.knowledge_point}" if form.knowledge_point else ""
    check = "yes" if form.check_step_exit else "no"
    asked = ", asked a question" if form.asks_question else ""
    asked += ", shared the possible reason" if form.shares_reason else ""
    return (
        f"- {STEP_NAMES[stage_plan.step]}: {form.step_aim}{read}{point} "
        f"(check: {check}{asked})."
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
    """Read a Stage Planner's answer.

    Args:
        answer: The model's answer: JSON, maybe with prose or ```json marks
            around it.
        knowledge_entries: The Knowledge it was shown, by number.
        moves: The Moves it was shown.

    Returns:
        The form, with unknown Knowledge numbers, Moves and "not now"
        reasons dropped, the knowledge point and claims only when it
        picked Knowledge, and any Journey question it plans ("question":
        {"text", "when": "now" or "later", "why", "queued"}); None when it
        can't be read or has no step aim.
    """
    parsed = read_json_object(answer)
    if parsed is None:
        return None
    step_aim = parsed.get("step_aim")
    if not isinstance(step_aim, str) or not step_aim.strip():
        return None
    read = parsed.get("read")
    topic = parsed.get("topic")
    numbers = parsed.get("knowledge")
    knowledge = tuple(
        dict.fromkeys(
            knowledge_entries[number].version_id
            for number in (numbers if isinstance(numbers, list) else [])
            if is_whole_number(number) and number in knowledge_entries
        )
    )
    lookup = read_knowledge_lookup(parsed, dict(knowledge_entries))
    question = parsed.get("question")
    asked = question if isinstance(question, dict) else {}
    queued = asked.get("queued")
    return StagePlanForm(
        step_aim=step_aim.strip(),
        read=read.strip() if isinstance(read, str) else "",
        knowledge=knowledge,
        lead_move=read_move_name(parsed.get("lead_move"), moves),
        support_move=read_move_name(parsed.get("support_move"), moves),
        check_step_exit=parsed.get("check_step_exit") is True,
        starts_now=parsed.get("starts_now") is True,
        knowledge_point=lookup.point if lookup else "",
        point_names_idea=lookup.names_idea if lookup else False,
        knowledge_claims=lookup.claims if lookup else (),
        not_now_reason=read_not_now_reason(parsed.get("not_now_reason")),
        asks_question=parsed.get("asks_question") is True,
        interprets=parsed.get("interprets") is True,
        topic=topic.strip() if isinstance(topic, str) else "",
        question=read_text(asked.get("text")) or "",
        question_now=asked.get("when") == "now",
        question_why=read_text(asked.get("why")) or "",
        queued_question=queued if is_whole_number(queued) else None,
    )


def knowledge_lookup(
    form: StagePlanForm, knowledge_entries: Mapping[int, KnowledgeEntry]
) -> KnowledgeLookup | None:
    """List the Knowledge a Stage Planner's form picked, for recall.

    Args:
        form: The form, its Knowledge already held to the entries shown.
        knowledge_entries: The entries it was shown, by number.

    Returns:
        The picked entries by version and name, in order, with the form's
        knowledge point and claims; None for none.
    """
    if not form.knowledge:
        return None
    names = {entry.version_id: entry.name for entry in knowledge_entries.values()}
    return KnowledgeLookup(
        entries=tuple(
            ChosenKnowledge(version_id=version_id, name=names[version_id])
            for version_id in form.knowledge
        ),
        point=form.knowledge_point,
        names_idea=form.point_names_idea,
        claims=form.knowledge_claims,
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


def save_stage_plan(
    repositories: Repositories, stage_plan: StagePlan, undo_log: UndoLog
) -> None:
    """Save a Stage Planner's form, to be taken back if its reply is dropped.

    Args:
        repositories: Where Stage Planner forms are stored.
        stage_plan: The form to save.
        undo_log: Takes the form back if the reply is dropped.
    """
    repositories.stage_plans.add(stage_plan)
    undo_log.add(lambda: repositories.stage_plans.delete(stage_plan.id))


def plan_ask_to_go_on(
    repositories: Repositories,
    understanding: Understanding,
    recent: RecentMessages,
    journey: Journey,
    name: str,
    now: datetime,
    undo_log: UndoLog,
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
        undo_log: Takes the form back if the reply is dropped.
        step_terms: The terms its step may be taken on, for a Reflect
            Journey; None otherwise.

    Returns:
        The saved form and the Reply Brief; None when the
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
    save_stage_plan(repositories, stage_plan, undo_log)
    return PlannedStage(
        stage_plan=stage_plan,
        brief=ask_to_go_on_brief(journey, name, understanding),
        knowledge=None,
        journey=journey,
        step_terms=step_terms,
    )


def describe_invitation(journey: Journey, snapshot: UserSnapshot) -> str:
    """Write how the reply opens with a Journey's stage invitation.

    Args:
        journey: The Reflect or Act Journey, not started yet.
        snapshot: The User being answered, for the Admin-set lines.

    Returns:
        The invitation note with the Admin-set lines for starting the stage
        and for picking a time, and, after a first "no", to ask once more
        gently.
    """
    settings = snapshot.settings
    invitation = STAGE_INVITATIONS[journey.stage]
    note = INVITATION_NOTE.format(
        what=invitation.what,
        lines=bullet_lines(settings.get(invitation.lines)),
        time_lines=bullet_lines(settings.get(INVITATION_LINES_FOLLOW_UP_TIME)),
    )
    return f"{note}\n{ASK_ONCE_MORE_NOTE}" if journey.no_count else note


def bullet_lines(lines: Sequence[str]) -> str:
    """Write example lines as a bulleted list.

    Args:
        lines: The lines.

    Returns:
        One "- " line each.
    """
    return "\n".join(f"- {line}" for line in lines)


def describe_step_notes(
    journey: Journey, terms: OfferedStep | None, snapshot: UserSnapshot
) -> str:
    """Write when the planner may take the Journey's step.

    Args:
        journey: The Reflect or Act Journey.
        terms: The terms its step may be taken on; None for none.
        snapshot: The User being answered, for the Admin-set lines and
            their time zone.

    Returns:
        How the reply opens with its stage invitation while it isn't
        started, or the notes on its agreed time and on taking it only if
        they raise it; "" for none.
    """
    if awaits_invitation(journey):
        return describe_invitation(journey, snapshot)
    return " ".join(step_notes(terms, snapshot.user.time_zone)) if terms else ""


def record_invitation_reply(
    journey_manager: JourneyManager,
    snapshot: UserSnapshot,
    conversation_id: UUID,
    planned: PlannedStage,
) -> bool:
    """Keep a sent reply on a Journey waiting for its stage invitation.

    Args:
        journey_manager: Keeps the invitation ask, and starts the step on a yes.
        snapshot: The User the reply went to.
        conversation_id: The Conversation it was sent in.
        planned: What the Reflect or Act Stage Planner planned.

    Returns:
        True when its Journey waits for its invitation, so the reply was
        kept as the invitation (and the first step started when their
        latest message already said yes to now); False otherwise, and
        nothing was kept.
    """
    if not awaits_invitation(planned.journey):
        return False
    journey_manager.record_invitation(
        snapshot, conversation_id, planned.journey, planned.stage_plan.form.starts_now
    )
    return True


def ask_stage_planner_model(
    chat_model: UsageRecordingChatModel,
    snapshot: UserSnapshot,
    description: str,
    planner: StagePlannerSettings,
) -> str:
    """Make a Stage Planner's model call, as the reply path makes it.

    The Outlook comes before the planner's prompt, with its model and
    thinking. The reply path and the Eval both call this.

    Args:
        chat_model: Plans the reply and records the tokens used.
        snapshot: The User being answered.
        description: What the planner is given.
        planner: The planner's step and settings.

    Returns:
        The model's answer, not yet read.
    """
    settings = snapshot.settings
    return chat_model.generate(
        snapshot=snapshot,
        step=planner.step,
        model=settings.get(planner.model),
        thinking=thinking_to_use(settings, planner.model, planner.thinking),
        instructions=(
            f"{settings.get(PERSONA_OUTLOOK)}\n\n{settings.get(planner.prompt)}"
        ),
        history=[ChatLine(role=ChatRole.USER, text=description)],
    )


def describe_journey_gap_notes(
    repositories: Repositories, user_id: UUID, journey: Journey
) -> str:
    """Write a Journey's latest Gap notes for its Stage Planner.

    Args:
        repositories: Where Gap notes and their messages are stored.
        user_id: The User.
        journey: The Journey.

    Returns:
        The latest notes with their heading and context; "" for none.
    """
    notes = repositories.gap_notes.list_for_journeys([journey.id])
    return describe_gap_notes_for(
        repositories, user_id, GAP_NOTES_HEADING, notes[-GAP_NOTES_SHOWN:]
    )
