"""What every Stage Planner shares: the plan form, the Journey list, Moves and notes.

The Understand, Reflect and Act Stage Planners each plan one stage's replies
(ADR-0044); this module holds the parts they all use.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.casual_planner import read_chosen_claims
from companion.core.direction_rules import (
    STAGE_DIRECTIONS,
)
from companion.core.gap_notes import describe_gap_notes_for
from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
from companion.core.journey_rules import (
    STEP_NAMES,
    OfferedStep,
    awaits_invitation,
    is_started,
    next_step,
)
from companion.core.journeys import JourneySteering, step_notes
from companion.core.json_answer import read_json_object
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
    Setting,
    StagePlan,
    StagePlanForm,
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
    read_form_text,
)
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
    """

    stage_plan: StagePlan
    brief: ReplyBrief
    knowledge: KnowledgeLookup | None
    journey: Journey
    summed_up: Formulation | None = None
    offered_journey: Journey | None = None
    step_terms: OfferedStep | None = None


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
        with its Read and knowledge point when it had them.
    """
    form = stage_plan.form
    read = f" Read: {form.read}" if form.read else ""
    point = f" Knowledge point: {form.knowledge_point}" if form.knowledge_point else ""
    check = "yes" if form.check_step_exit else "no"
    return (
        f"- {STEP_NAMES[stage_plan.step]}: {form.step_aim}{read}{point} "
        f"(check: {check})."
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
        The form, with unknown Knowledge numbers and Moves dropped, and the
        knowledge point and claims only when it picked Knowledge; None when
        it can't be read or has no step aim.
    """
    parsed = read_json_object(answer)
    if parsed is None:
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
    claims = read_chosen_claims(parsed.get("knowledge_claims"), dict(knowledge_entries))
    return StagePlanForm(
        step_aim=step_aim.strip(),
        read=read.strip() if isinstance(read, str) else "",
        knowledge=knowledge,
        lead_move=read_move_name(parsed.get("lead_move"), moves),
        support_move=read_move_name(parsed.get("support_move"), moves),
        check_step_exit=parsed.get("check_step_exit") is True,
        starts_now=parsed.get("starts_now") is True,
        knowledge_point=(
            read_form_text(parsed.get("knowledge_point")) if knowledge else ""
        ),
        point_names_idea=bool(knowledge) and parsed.get("point_names_idea") is True,
        knowledge_claims=tuple(
            claim for claim in claims if claim.version_id in knowledge
        ),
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
    repositories.stage_plans.add(stage_plan)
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
    steering: JourneySteering,
    snapshot: UserSnapshot,
    conversation_id: UUID,
    planned: PlannedStage,
) -> bool:
    """Keep a sent reply on a Journey waiting for its stage invitation.

    Args:
        steering: Keeps the invitation ask, and starts the step on a yes.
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
    steering.record_invitation(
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
