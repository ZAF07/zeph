import json
import logging
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID, uuid4

from companion.core.curiosities import (
    DueCuriosities,
    NumberedCuriosity,
    describe_curiosity_treatments,
    describe_dropped_topics,
    describe_due_curiosities,
    describe_following_up,
    describe_promised_topic,
    format_curiosity_sections_for_reply,
    format_dropped_topics_for_reply,
    offered_under,
    why_none_asked,
)
from companion.core.held_journeys import describe_held_journey
from companion.core.knowledge_retrieval import format_knowledge_for_planner
from companion.core.leads import (
    LEAD_ASK_ONCE_MORE_NOTE,
    LEAD_HELD_BACK_WITHOUT_VALID_REASON,
    ChatLead,
    chat_lead,
    describe_lead_for_casual_planner,
    describe_patterns_for_casual_planner,
    format_lead_for_reply,
    held_back_without_reason,
    patterns_to_show,
    read_lead_choice,
    settle_lead,
)
from companion.core.learning_aims import (
    describe_carried_aim,
    describe_learning_aim_shape,
    format_learning_aim,
    last_held_aim,
    read_learning_aim,
)
from companion.core.life_map import list_life_areas
from companion.core.life_threads import (
    RemindedThread,
    describe_reminded_threads,
    format_threads_for_reply,
    format_threads_left_alone,
)
from companion.core.memory_retrieval import (
    SavedMemory,
    format_local_time,
    summary_line,
)
from companion.core.model_call_log import ModelCallLog
from companion.core.models import (
    BringUpWay,
    CasualPlan,
    CasualPlanForm,
    CasualPlanShape,
    ChatLine,
    ChatRole,
    CheckInKind,
    ChosenCheckIn,
    ChosenClaim,
    ChosenKnowledge,
    CuriosityToRaise,
    CuriosityTreatment,
    Direction,
    Directness,
    Feature,
    KnowledgeEntry,
    KnowledgeLookup,
    LeadChoice,
    LearningAim,
    LifeAreaDetails,
    ModelStep,
    MoodIntensity,
    Move,
    MoveOutcome,
    Need,
    OpeningCall,
    PromisedTopicChoice,
    ThreadLeftAlone,
    ThreadReaction,
    ThreadToBringUp,
    Tier,
    Understanding,
    UnderstandingForm,
    UserSnapshot,
)
from companion.core.move_outcomes import describe_move_outcome
from companion.core.openings import (
    prompt_asks_for_opening,
    read_opening_call,
    retry_note,
    settle_opening,
)
from companion.core.past_day import PastDayTool
from companion.core.platform_settings import (
    CASUAL_PLANNER_MODEL,
    CASUAL_PLANNER_PROMPT,
    CASUAL_PLANNER_THINKING,
    CURIOSITY_HELD_WHEN_ASKING_WHY,
    FOLLOW_UPS_PER_CONVERSATION,
    HOME_GOALS_MEMORY_CATEGORY,
    PERSONA_OUTLOOK,
    REPLY_ASK_WHY_NOTE,
    thinking_to_use,
)
from companion.core.ports import Clock, Repositories
from companion.core.promised_topics import (
    held_too_long_for_something_urgent,
    promised_topic_in_plan,
    read_promised_topic_choice,
)
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.reply_brief import ReplyBrief
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
    read_form_text,
    read_text_list,
)
from companion.core.undo_log import UndoLog
from companion.core.usage import UsageRecordingChatModel
from companion.core.web_search import web_search_limit_used_up
from companion.core.woven_check_ins import WovenCheckIn

logger = logging.getLogger(__name__)

ASKS_WHY_INSTEAD = "The reply asks why they feel as they do instead."
KNOWLEDGE_HEADING = (
    "Knowledge entries picked as fitting what they are going through, each in "
    "full, to think with:"
)
NO_CASUAL_PLAN = "The Casual Plan couldn't be made."
PRACTICES_EXPLAIN_ONLY = (
    "Practices: explain only. Use a practice only to explain what is going "
    "on; never offer it as something to try."
)
PRACTICES_MAY_BE_TRIED = "Practices: you may offer one as something to try."


@dataclass(frozen=True)
class PickedMoves:
    """The Moves a reply makes, once checked against what its Need allows.

    Attributes:
        lead: The Move the reply leads with; None for none.
        support: The Move that supports it; None for none.
        next: The Move the Companion means to make later in the
            Conversation; None for none.
    """

    lead: Move | None = None
    support: Move | None = None
    next: Move | None = None

    @property
    def lead_name(self) -> str | None:
        """The lead Move's name; None for none."""
        return self.lead.name if self.lead else None

    @property
    def support_name(self) -> str | None:
        """The supporting Move's name; None for none."""
        return self.support.name if self.support else None

    @property
    def next_name(self) -> str | None:
        """The next Move's name; None for none."""
        return self.next.name if self.next else None

    @property
    def asks_a_question(self) -> bool:
        """Whether the lead or supporting Move asks the User a question."""
        return any(move.asks_a_question for move in (self.lead, self.support) if move)


@dataclass(frozen=True)
class PlannedReply:
    """A Message's saved Casual Plan, and what it tells the reply.

    Attributes:
        casual_plan: The Casual Plan, as saved.
        brief: The Reply Brief made from it, before the Knowledge, the
            direct-ask section, the Woven-in Check-in and the Shared Photos
            are added once they are recalled.
        asks_a_question: Whether the reply already asks the User a question:
            through a Move that asks one, asking why or a Curiosity.
        may_send_photo: Whether the reply may send one of the User's Shared
            Photos.
        check_in: The due Check-in it chose to offer the reply; None for
            none.
        shape: Its shape as recorded in the Model Call Log; None when not
            kept.
    """

    casual_plan: CasualPlan
    brief: ReplyBrief
    asks_a_question: bool = False
    may_send_photo: bool = True
    check_in: WovenCheckIn | None = None
    shape: CasualPlanShape | None = None


def format_earlier_casual_plan(casual_plan: CasualPlan) -> str:
    """Write one earlier Casual Plan as the next Casual Planner reads it.

    Args:
        casual_plan: The earlier Casual Plan.

    Returns:
        E.g. "- Where we were: venting, just started. Read (not said): It's
        less the work than the proving. Need: Be heard; lead Move: Mirror;
        supporting Move: none; asked why: no. Let them vent. Next Move in
        mind: Plan steps, once they've let it out. Knowledge point (Should
        statements): Ask whether the rule feels like a rule. Learning aim (learning,
        from the conversation): understand what set it off. Still missing:
        who was there."
    """
    asked_why = "yes" if casual_plan.asked_why else "no"
    form = casual_plan.form
    parts = ["-"]
    if form.where_we_are:
        parts.append(f"Where we were: {form.where_we_are}.")
    if form.read:
        said = "said" if form.say_read else "not said"
        parts.append(f"Read ({said}): {form.read}")
    parts.append(
        f"Need: {casual_plan.need}; lead Move: {casual_plan.lead_move or 'none'}; "
        f"supporting Move: {casual_plan.support_move or 'none'}; "
        f"asked why: {asked_why}."
    )
    if form.guidance:
        parts.append(form.guidance)
    if casual_plan.next_move:
        why = f", {casual_plan.next_move_why}" if casual_plan.next_move_why else ""
        parts.append(f"Next Move in mind: {casual_plan.next_move}{why}.")
    if form.knowledge is not None and form.knowledge.point:
        names = ", ".join(chosen.name for chosen in form.knowledge.entries)
        parts.append(f"Knowledge point ({names}): {form.knowledge.point}")
    if form.learning_aim:
        parts.append(format_learning_aim(form.learning_aim))
    return " ".join(parts)


def allowed_moves(need: Need, moves: Sequence[Move]) -> list[Move]:
    """List the Moves a Need allows: every Move it doesn't rule out.

    Args:
        need: The Need.
        moves: Every Move, in order.

    Returns:
        The allowed Moves, in order.
    """
    return [move for move in moves if move.id not in need.ruled_out_move_ids]


def casual_moves(moves: Sequence[Move]) -> list[Move]:
    """List the Moves the Casual Planner may ever offer: all but the Journey-only ones.

    Args:
        moves: Every Move, in order.

    Returns:
        The Moves not set to Journeys only, in order.
    """
    return [move for move in moves if not move.journeys_only]


def moves_that_work(moves: Sequence[Move], working: set[Feature]) -> list[Move]:
    """List the Moves the Companion can make for the User right now.

    A Move that needs a Feature is left out unless that Feature works.

    Args:
        moves: Every Move, in order.
        working: The Features that work for the User right now.

    Returns:
        The Moves it can make, in order.
    """
    return [
        move
        for move in moves
        if move.needed_feature is None or move.needed_feature in working
    ]


def moves_without_repeat_questions(
    moves: Sequence[Move], earlier: Sequence[CasualPlan]
) -> list[Move]:
    """List the Moves, leaving out a question-asking one made in the previous reply.

    A Move that asks a question is left out when the previous Casual Plan in
    the Conversation made it, as lead or supporting, so it is never made in
    two replies in a row.

    Args:
        moves: Every Move, in order.
        earlier: This Conversation's earlier Casual Plans, oldest first.

    Returns:
        The Moves still offered, in order.
    """
    if not earlier:
        return list(moves)
    previous = earlier[-1]
    made_last_time = {
        name.lower() for name in (previous.lead_move, previous.support_move) if name
    }
    return [
        move
        for move in moves
        if not (move.asks_a_question and move.name.lower() in made_last_time)
    ]


def follow_ups_made(moves: Sequence[Move], earlier: Sequence[CasualPlan]) -> int:
    """Count the replies in the Conversation that made a Move asking a question.

    These are follow-ups on what the User is telling now, e.g. the Get
    curious Move; they never use the Curiosity budget.

    Args:
        moves: Every Move, in order.
        earlier: This Conversation's earlier Casual Plans, oldest first.

    Returns:
        How many of them led with or were supported by such a Move.
    """
    asking = {move.name.lower() for move in moves if move.asks_a_question}
    return sum(
        1
        for casual_plan in earlier
        if any(
            name and name.lower() in asking
            for name in (casual_plan.lead_move, casual_plan.support_move)
        )
    )


def moves_within_follow_up_cap(
    moves: Sequence[Move], earlier: Sequence[CasualPlan], cap: int
) -> list[Move]:
    """List the Moves, leaving out those that ask a question once the cap is reached.

    Args:
        moves: Every Move, in order.
        earlier: This Conversation's earlier Casual Plans, oldest first.
        cap: The most follow-ups one Conversation may make.

    Returns:
        The Moves still offered, in order.
    """
    if follow_ups_made(moves, earlier) < cap:
        return list(moves)
    return [move for move in moves if not move.asks_a_question]


def format_allowed_moves(need: Need, moves: Sequence[Move]) -> str:
    """Write which Moves a Need allows, as the Casual Planner reads it.

    Args:
        need: The Need.
        moves: Every Move, in order.

    Returns:
        E.g. "- Be heard: Calm, Ground, Mirror", or "- Get it done: none".
    """
    names = ", ".join(move.name for move in allowed_moves(need, moves))
    return f"- {need.name}: {names or 'none'}"


def number_knowledge_entries(
    entries: Sequence[KnowledgeEntry],
) -> dict[int, KnowledgeEntry]:
    """Number the knowledge entries the Casual Planner may choose from.

    The numbers hold for one Casual Planner call only, since the entries found
    change with each message.

    Args:
        entries: The entries, best match first.

    Returns:
        The entries by number, from 1.
    """
    return dict(enumerate(entries, start=1))


def format_knowledge_entry_for_choosing(number: int, entry: KnowledgeEntry) -> str:
    """Write one knowledge entry as the Casual Planner reads it.

    Args:
        number: The number the Casual Planner chooses it by.
        entry: The published knowledge version.

    Returns:
        E.g. "[1] Perfectionism (construct): Holding yourself to standards
        so high ..."
    """
    return f"[{number}] {entry.name} ({entry.type.value}): {entry.definition}"


def describe_directness(
    directness: Directness, understanding: UnderstandingForm
) -> str:
    """Write the line telling the Casual Plan how direct the User wants it to be.

    It is left out while the User is overwhelmed, so the Casual Plan takes care
    whatever the setting.

    Args:
        directness: How direct the User wants the Companion to be with its
            Read.
        understanding: How the Companion understood the Message.

    Returns:
        The line with a blank line after it, or "" while they are overwhelmed.
    """
    if understanding.overwhelmed:
        return ""
    return f"How direct they want you to be with your Read: {directness.value}\n\n"


def describe_practice_use(tier: Tier) -> str:
    """Say how the Casual Planner may use a practice, by the User's Tier.

    Tiers limit what Zeph does, not what it knows (ADR-0050): below Act a
    practice only explains; a Tier with Act may offer one to try.

    Args:
        tier: The User's Tier.

    Returns:
        The line that tells the Planner how practices may be used.
    """
    return PRACTICES_MAY_BE_TRIED if tier.includes(Tier.ACT) else PRACTICES_EXPLAIN_ONLY


def describe_message_for_casual_planner(
    snapshot: UserSnapshot,
    understanding: UnderstandingForm,
    needs: Sequence[Need],
    moves: Sequence[Move],
    saved: SavedMemory,
    earlier: Sequence[CasualPlan],
    recent: RecentMessages,
    reminded: Sequence[RemindedThread],
    due: DueCuriosities,
    knowledge_entries: dict[int, KnowledgeEntry],
    move_outcomes: Sequence[MoveOutcome],
    check_in_kinds: Sequence[CheckInKind] = (),
    last_conversation_where: str = "",
    previous_conversation_aim: LearningAim | None = None,
    check_in_aim: LearningAim | None = None,
    life_areas: Sequence[LifeAreaDetails] = (),
    held_journey: str = "",
    lead: str = "",
    patterns: str = "",
) -> str:
    """Write what the Casual Planner model is given about the Message.

    Args:
        snapshot: The User being answered.
        understanding: How the Companion understood the Message.
        needs: Every Need, in order.
        moves: Every Move the reply may make, in order.
        saved: The User's saved memory, read for this reply.
        earlier: This Conversation's earlier Casual Plans, oldest first.
        recent: The Recent Messages: every message from the last hours,
            across Conversations, ending with the Message being answered.
        reminded: The Life Threads in mind: those the Message reminds the
            Companion of, then those that came to mind earlier in the
            Conversation.
        due: The Curiosities it may bring up.
        knowledge_entries: The knowledge entries it may choose from, by
            number.
        move_outcomes: The User's past Move Outcomes closest to the Message,
            closest first.
        check_in_kinds: The Check-in Kinds it may weave in when a Check-in
            is due; empty when none is.
        last_conversation_where: Where the previous Conversation among the
            Recent Messages was when its last Casual Plan was made; "" if
            none.
        previous_conversation_aim: The last Learning Aim of the previous
            Conversation among the Recent Messages; None for none.
        check_in_aim: The Learning Aim the Check-in they are replying to
            carried; None unless this is the Conversation's first Casual Plan.
        life_areas: Every life area's wording, for a Learning Aim's area
            and each due Curiosity's target; empty to leave them out.
        held_journey: The Held Journey note: the Journey held open, named
            only, which the reply does no work on; "" for none.
        lead: Where the chat's Lead stands
            (`describe_lead_for_casual_planner`); "" for none.
        patterns: The Patterns Zeph already knows, which a new Lead is
            checked against (`describe_patterns_for_casual_planner`); ""
            for none.

    Returns:
        The time, the Understanding, how direct the User wants it to be
        (left out while they are overwhelmed), Needs, Moves and which each
        Need allows, past Move Outcomes with their days, User Portrait, Goals,
        Memory Categories, recent Conversations, reminded Life Threads, the
        User's open Curiosities whose time has come and how each Need treats
        them, the waiting Promised Topic, the chat's Lead, the Patterns a
        new Lead is checked against, the topics they asked to drop,
        the knowledge entries found and how practices may be used,
        the due Check-in's Kinds when one is due, where the previous
        Conversation was, the Learning Aim carried over a break or by a
        Check-in, the Held Journey, earlier Casual Plans, earlier messages
        across Conversations and latest message.
    """
    fallback = fallback_need(needs)
    need_lines = "\n".join(f"- {need.name}: {need.when_it_fits}" for need in needs)
    move_lines = "\n".join(f"- {move.name}: {move.when_it_fits}" for move in moves)
    allowed_lines = "\n".join(format_allowed_moves(need, moves) for need in needs)
    outcome_lines = "\n".join(
        f"- {describe_move_outcome(outcome, snapshot.user.time_zone)}"
        for outcome in move_outcomes
    )
    goals = saved.items_in(snapshot.settings.get(HOME_GOALS_MEMORY_CATEGORY))
    goal_lines = "\n".join(f"- {item.content}" for item in goals)
    category_lines = "\n".join(
        f"- {category.name}: {category.description}" for category in saved.pickable
    )
    summary_lines = "\n".join(summary_line(summary) for summary in saved.summaries)
    earlier_lines = "\n".join(
        format_earlier_casual_plan(casual_plan) for casual_plan in earlier
    )
    knowledge_lines = "\n\n".join(
        format_knowledge_for_planner(number, entry, snapshot.tier)
        for number, entry in knowledge_entries.items()
    )
    check_in_section = (
        "\n\nA Check-in with them is due. Check-in Kinds you may weave in:\n"
        + "\n".join(f"- {kind.name}: {kind.description}" for kind in check_in_kinds)
        if check_in_kinds
        else ""
    )
    last_conversation_line = (
        f"Where the previous Conversation was when it ended: "
        f"{last_conversation_where}\n\n"
        if last_conversation_where
        else ""
    )
    held_section = f"{held_journey}\n\n" if held_journey else ""
    due_lines = describe_due_curiosities(
        due,
        snapshot.user.time_zone,
        snapshot.today,
        {details.area: details.name for details in life_areas},
    )
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"How you understood their latest message:\n"
        f"{describe_understanding(understanding)}\n\n"
        f"{describe_directness(snapshot.user.directness, understanding)}"
        f"Needs:\n{need_lines}\n"
        f"Fallback Need: {fallback.name}\n\n"
        f"Moves:\n{move_lines or 'None.'}\n\n"
        f"Moves each Need allows:\n{allowed_lines}\n\n"
        f"How Moves went for them before in moments like this, closest first:\n"
        f"{outcome_lines or 'None found.'}\n\n"
        f"Their User Portrait:\n{saved.portrait or 'Not written yet.'}\n\n"
        f"Their Goals:\n{goal_lines or 'None saved.'}\n\n"
        f"Memory Categories with something saved:\n{category_lines or 'None yet.'}"
        f"\n\nRecent days, newest first:\n{summary_lines or 'None yet.'}"
        f"\n\nLife Threads in mind: those this message reminds you of, open "
        f"ones first, then those from earlier in this Conversation:\n"
        f"{describe_reminded_threads(reminded, snapshot.user.time_zone)}"
        f"\n\nTheir open Curiosities: things you've been wondering about them, "
        f"whose time has come:\n"
        f"{due_lines}"
        f"{describe_following_up(due)}"
        f"{describe_promised_topic(due)}"
        f"{lead}"
        f"{patterns}"
        f"{describe_dropped_topics(due)}"
        f"{describe_life_areas_for_aims(life_areas)}"
        f"\n\nHow each Need treats them:\n{describe_curiosity_treatments(needs)}"
        f"\n\n{KNOWLEDGE_HEADING}\n"
        f"{knowledge_lines or 'None.'}\n"
        f"{describe_practice_use(snapshot.tier)}"
        f"{check_in_section}"
        f"\n\n{last_conversation_line}"
        f"{describe_carried_aim(previous_conversation_aim, check_in_aim)}"
        f"{held_section}"
        f"Earlier Casual Plans in this Conversation, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def describe_life_areas_for_aims(life_areas: Sequence[LifeAreaDetails]) -> str:
    """Write the life areas a Life Map Learning Aim may name, for the Casual Planner.

    Args:
        life_areas: Every life area's wording, in order.

    Returns:
        The section with a blank line before it, e.g. "- work (Work and
        career)"; "" when none is given.
    """
    if not life_areas:
        return ""
    lines = "\n".join(
        f"- {details.area.value} ({details.name})" for details in life_areas
    )
    return f"\n\nLife areas, by key, for a Life Map learning aim's area:\n{lines}"


def read_number(value: Any) -> int | None:
    """Read a number the form uses to name something from a numbered list.

    Args:
        value: The number, as the model wrote it.

    Returns:
        The number; None if the value isn't a whole number, e.g. a title,
        a number written as text, or true/false.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def read_bring_up_way(value: Any) -> BringUpWay:
    """Read how to bring something up, where an odd value reads as weaving it in.

    Args:
        value: The `how` field's value.

    Returns:
        The way.
    """
    return (
        BringUpWay(value)
        if value in {way.value for way in BringUpWay}
        else BringUpWay.WEAVE
    )


def read_thread(
    value: Any, by_number: dict[int, RemindedThread]
) -> RemindedThread | None:
    """Find the reminded Thread a number in the form names.

    Args:
        value: The number, as the model wrote it.
        by_number: The reminded Threads, by number.

    Returns:
        The Thread; None if the value isn't one of their numbers.
    """
    number = read_number(value)
    return None if number is None else by_number.get(number)


def read_threads_touched(
    value: Any, by_number: dict[int, RemindedThread]
) -> tuple[str, ...]:
    """Read the Threads the form says the Message touches.

    Args:
        value: The field's value: a list of Thread numbers.
        by_number: The reminded Threads, by number.

    Returns:
        Their titles, each once; unknown numbers are skipped.
    """
    if not isinstance(value, list):
        return ()
    found = (read_thread(number, by_number) for number in value)
    return tuple(dict.fromkeys(item.thread.title for item in found if item))


def read_bring_up(
    value: Any, by_number: dict[int, RemindedThread]
) -> tuple[ThreadToBringUp, ...]:
    """Read the Threads the form says to bring up, how and why.

    Args:
        value: The field's value: a list of {"thread", "how", "why"} entries.
        by_number: The reminded Threads, by number.

    Returns:
        The Threads, each once; an unknown number is skipped and an odd
        "how" reads as weaving it in.
    """
    if not isinstance(value, list):
        return ()
    chosen: dict[UUID, ThreadToBringUp] = {}
    for entry in value:
        if not isinstance(entry, dict):
            continue
        item = read_thread(entry.get("thread"), by_number)
        if item is None or item.thread.id in chosen:
            continue
        chosen[item.thread.id] = ThreadToBringUp(
            thread_id=item.thread.id,
            title=item.thread.title,
            how=read_bring_up_way(entry.get("how")),
            why=read_form_text(entry.get("why")),
        )
    return tuple(chosen.values())


def read_left_alone(
    value: Any, by_number: dict[int, RemindedThread]
) -> tuple[ThreadLeftAlone, ...]:
    """Read the Threads the form says to leave alone, and why.

    Args:
        value: The field's value: a list of {"thread", "reason"} entries.
        by_number: The reminded Threads, by number.

    Returns:
        The Threads, each once; an unknown number is skipped.
    """
    if not isinstance(value, list):
        return ()
    chosen: dict[UUID, ThreadLeftAlone] = {}
    for entry in value:
        if not isinstance(entry, dict):
            continue
        item = read_thread(entry.get("thread"), by_number)
        if item is None or item.thread.id in chosen:
            continue
        chosen[item.thread.id] = ThreadLeftAlone(
            thread_id=item.thread.id,
            title=item.thread.title,
            reason=read_form_text(entry.get("reason")),
        )
    return tuple(chosen.values())


def read_curiosities_to_raise(
    value: Any, due: DueCuriosities
) -> tuple[CuriosityToRaise, ...]:
    """Read the Curiosities the form says to bring up, and how.

    Args:
        value: The `bring_up` field's value: a list of entries, those for a
            Curiosity written as {"curiosity", "how"}.
        due: The Curiosities the model was shown, numbered, and how many
            more the Conversation may raise.

    Returns:
        The Curiosities, each once, in the order they were listed, no more
        than one reply may ask and no more than the Conversation may still
        raise, so a cut keeps those listed first; an unknown number is
        skipped and an odd "how" reads as weaving it in.
    """
    if not isinstance(value, list):
        return ()
    by_number: dict[int, NumberedCuriosity] = {
        item.number: item for item in due.offered
    }
    chosen: dict[int, CuriosityToRaise] = {}
    for entry in value:
        if not isinstance(entry, dict):
            continue
        number = read_number(entry.get("curiosity"))
        if number is None:
            continue
        item = by_number.get(number)
        if item is None or item.number in chosen:
            continue
        chosen[item.number] = CuriosityToRaise(
            curiosity_id=item.curiosity.id,
            question=item.curiosity.question,
            why=item.curiosity.why,
            how=read_bring_up_way(entry.get("how")),
            guess=item.curiosity.guess,
            how_sure=item.curiosity.how_sure,
            goal=item.curiosity.goal,
            guess_kind=item.curiosity.guess_kind,
            outcome=item.curiosity.outcome,
        )
    in_listed_order = [chosen[number] for number in sorted(chosen)]
    return tuple(in_listed_order)[: due.left_for_this_reply]


def keep_held_back_threads_alone(
    form: CasualPlanForm, reminded: Sequence[RemindedThread]
) -> CasualPlanForm:
    """Make sure the form brings up no Thread that must be left alone.

    A held-back Thread the form chose to bring up is left alone instead,
    with the reason it is held back. One the form chose both to bring up and
    to leave alone is left alone.

    Args:
        form: The form, as read.
        reminded: The reminded Threads, with why any is held back.

    Returns:
        The form, bringing up only Threads that may be.
    """
    held_back = {item.thread.id: item.hold_back for item in reminded if item.hold_back}
    left_alone_ids = {item.thread_id for item in form.left_alone}
    newly_left_alone = tuple(
        ThreadLeftAlone(item.thread_id, item.title, held_back[item.thread_id])
        for item in form.bring_up
        if item.thread_id in held_back and item.thread_id not in left_alone_ids
    )
    return replace(
        form,
        bring_up=tuple(
            item
            for item in form.bring_up
            if item.thread_id not in held_back and item.thread_id not in left_alone_ids
        ),
        left_alone=form.left_alone + newly_left_alone,
    )


def read_curiosity_taken(value: Any, due: DueCuriosities) -> ThreadReaction | None:
    """Read how the form says the User has taken the Curiosity followed up.

    Args:
        value: The `curiosity_taken` field's value, e.g. "changed_subject".
        due: The Curiosities the model was shown, with the one Zeph is
            following up.

    Returns:
        The reaction; None when Zeph follows none up, or the value names
        none.
    """
    if due.following_up is None:
        return None
    if value in {reaction.value for reaction in ThreadReaction}:
        return ThreadReaction(value)
    return None


def read_chosen_claims(
    value: Any, by_number: dict[int, KnowledgeEntry]
) -> tuple[ChosenClaim, ...]:
    """Read the form's `knowledge_claims` field: the claims to state.

    Args:
        value: The field's value, e.g. ["1.2"]: entry 1's second claim.
        by_number: The knowledge entries the model was shown, by number.

    Returns:
        Each claim of a listed entry once; none for an odd value.
    """
    if not isinstance(value, list):
        return ()
    chosen: list[ChosenClaim] = []
    for listed in value:
        entry_part, _, claim_part = str(listed).strip().partition(".")
        if not entry_part.isdigit() or not claim_part.isdigit():
            continue
        entry = by_number.get(int(entry_part))
        claim_number = int(claim_part)
        if entry is not None and 1 <= claim_number <= len(entry.claims):
            chosen.append(ChosenClaim(version_id=entry.version_id, number=claim_number))
    return tuple(dict.fromkeys(chosen))


def read_knowledge_lookup(
    parsed: dict[str, Any], by_number: dict[int, KnowledgeEntry]
) -> KnowledgeLookup | None:
    """Read the form's knowledge fields: the entries chosen and the point.

    Args:
        parsed: The form, e.g. {"knowledge": [1], "knowledge_point": "Ask
            whether ...", "point_names_idea": false, "knowledge_claims":
            ["1.2"]}.
        by_number: The knowledge entries the model was shown, by number.

    Returns:
        The lookup, each entry once, with the point and the claims of the
        chosen entries; None if it names no listed number, so no knowledge
        goes into the reply.
    """
    value = parsed.get("knowledge")
    if not isinstance(value, list):
        return None
    chosen: dict[UUID, ChosenKnowledge] = {}
    for listed in value:
        number = read_number(listed)
        entry = None if number is None else by_number.get(number)
        if entry is not None:
            chosen[entry.version_id] = ChosenKnowledge(
                version_id=entry.version_id, name=entry.name
            )
    if not chosen:
        return None
    return KnowledgeLookup(
        entries=tuple(chosen.values()),
        point=read_form_text(parsed.get("knowledge_point")),
        names_idea=parsed.get("point_names_idea") is True,
        claims=tuple(
            claim
            for claim in read_chosen_claims(parsed.get("knowledge_claims"), by_number)
            if claim.version_id in chosen
        ),
    )


def read_check_in_choice(
    value: Any, kinds: Sequence[CheckInKind]
) -> ChosenCheckIn | None:
    """Read the form's `check_in` field: the Kind to weave in and a note.

    Args:
        value: The field's value, e.g. {"kind": "A follow-up", "note": "Ask
            how the board presentation went."}.
        kinds: The Check-in Kinds the model was offered.

    Returns:
        The choice, with the Kind's name as Admins wrote it; None when it
        names no offered Kind, in any case, or gives no note.
    """
    if not isinstance(value, dict):
        return None
    kind_name, note = value.get("kind"), read_form_text(value.get("note"))
    if not isinstance(kind_name, str) or not note:
        return None
    kinds_by_name = {kind.name.lower(): kind for kind in kinds}
    kind = kinds_by_name.get(kind_name.strip().lower())
    return ChosenCheckIn(kind=kind.name, note=note) if kind else None


def read_casual_plan_form(
    answer: str,
    reminded: Sequence[RemindedThread],
    due: DueCuriosities,
    knowledge_entries: dict[int, KnowledgeEntry],
    check_in_kinds: Sequence[CheckInKind] = (),
    pattern_numbers: Collection[int] = (),
) -> CasualPlanForm | None:
    """Read the Casual Planner model's JSON form.

    Text around the JSON object, such as a code fence, is ignored. Life
    Threads are named by their numbers in the reminded list; no held-back
    Thread is ever brought up. Curiosities are named by their numbers in the
    due list; no more are brought up than one reply may ask, and no more
    than the Conversation may still raise. Knowledge entries are named by their
    numbers in the knowledge list. A missing or odd "send_photo" reads as
    allowed, and a missing or odd "ask_why" as not said. The Read is said
    only when there is one and "say_read" is true. A Check-in is chosen only
    from the Kinds offered. A missing or odd Learning Aim reads as none.
    A missing "opening" reads as not said; one outside the listed values as
    held back without a valid reason.

    Args:
        answer: The model's answer.
        reminded: The Life Threads the model was shown, numbered.
        due: The Curiosities the model was shown, numbered.
        knowledge_entries: The knowledge entries the model was shown, by
            number.
        check_in_kinds: The Check-in Kinds it was offered; empty when no
            Check-in was due.
        pattern_numbers: The numbers of the Patterns it was shown, which a
            Lead may name as covering its moment.

    Returns:
        The form, or None if it has no JSON object naming a Need. What it
        says of a Lead is read as written; `settle_lead` holds it to the
        rules.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    need = read_form_text(parsed.get("need"))
    if not need:
        return None
    ask_why = parsed.get("ask_why")
    read = read_form_text(parsed.get("read"))
    say_read = bool(read) and parsed.get("say_read") is True
    by_number = {item.number: item for item in reminded}
    form = CasualPlanForm(
        need=need,
        guidance=read_form_text(parsed.get("guidance")),
        lead_move=read_form_text(parsed.get("lead_move")),
        lead_move_why=read_form_text(parsed.get("lead_move_why")),
        support_move=read_form_text(parsed.get("support_move")),
        support_move_why=read_form_text(parsed.get("support_move_why")),
        next_move=read_form_text(parsed.get("next_move")),
        next_move_why=read_form_text(parsed.get("next_move_why")),
        memory_categories=read_text_list(parsed.get("memory_categories")),
        threads_touched=read_threads_touched(parsed.get("threads_touched"), by_number),
        bring_up=read_bring_up(parsed.get("bring_up"), by_number),
        left_alone=read_left_alone(parsed.get("left_alone"), by_number),
        curiosities=read_curiosities_to_raise(parsed.get("bring_up"), due),
        knowledge=read_knowledge_lookup(parsed, knowledge_entries),
        photo_fits=parsed.get("send_photo") is not False,
        ask_why=ask_why if isinstance(ask_why, bool) else None,
        where_we_are=read_form_text(parsed.get("where_we_are")),
        read=read,
        say_read=say_read,
        check_in=read_check_in_choice(parsed.get("check_in"), check_in_kinds),
        curiosity_not_asked_why=read_form_text(parsed.get("no_curiosity_why")),
        curiosity_taken=read_curiosity_taken(parsed.get("curiosity_taken"), due),
        follow_up_curiosity=(
            due.following_up is not None and parsed.get("follow_up_curiosity") is True
        ),
        learning_aim=read_learning_aim(
            parsed.get("learning_aim"),
            {item.number: item for item in due.offered},
            by_number,
            pattern_numbers,
        ),
        promised_topic=read_promised_topic_choice(
            parsed.get("promised_topic"), due.promised
        ),
        opening=read_opening_call(parsed),
        lead_choice=read_lead_choice(parsed.get("lead")),
    )
    return keep_held_back_threads_alone(form, reminded)


def take_the_opening(
    ask_planner: Callable[[str], CasualPlanForm | None],
    description: str,
    needs: Sequence[Need],
    due: DueCuriosities,
    overwhelmed: bool,
    opening_asked_for: bool,
) -> CasualPlanForm | None:
    """Ask the Casual Planner for a plan that takes an Opening or validly holds back.

    A plan that holds back at an Opening without a listed reason, or takes
    it but passes over a Life Map Curiosity that waited long enough
    (`retry_note`), is asked for once more, with a note. The second plan is
    used whatever it says; one that still holds back without a valid reason
    keeps that as its Opening call, for the log. When the second call fails
    or can't be read, the first plan is used.

    Args:
        ask_planner: Makes the planner's call with a description and reads
            its form; None when the call failed or can't be read.
        description: What the planner is given.
        needs: Every Need, in order.
        due: The Curiosities it may bring up.
        overwhelmed: Whether the Understanding reads them as Overwhelmed,
            which makes Overwhelmed a valid reason.
        opening_asked_for: Whether the prompt in use asks the plan for its
            Opening call; when it does, a plan that leaves it out counts
            as holding back without a valid reason.

    Returns:
        The form to use, its Opening call settled (`settle_opening`); None
        when the first call failed or can't be read.
    """
    first = ask_planner(description)
    if first is None:
        return None
    form = with_settled_opening(first, overwhelmed, opening_asked_for)
    offered = offered_under(find_need(needs, form.need), due).offered
    note = retry_note(form, offered, due.promised is not None)
    if note is None:
        return form
    retried = ask_planner(f"{description}\n\n{note}")
    if retried is None:
        return form
    return with_settled_opening(retried, overwhelmed, opening_asked_for)


def with_settled_opening(
    form: CasualPlanForm, overwhelmed: bool, opening_asked_for: bool
) -> CasualPlanForm:
    """Give a Casual Plan form the Opening call code agrees with.

    Args:
        form: The form, as read.
        overwhelmed: Whether the Understanding reads them as Overwhelmed.
        opening_asked_for: Whether the prompt in use asks for the call.

    Returns:
        The form with its Opening call settled (`settle_opening`).
    """
    return replace(
        form,
        opening=settle_opening(form.opening, overwhelmed, opening_asked_for),
    )


def settle_curiosities(
    form: CasualPlanForm,
    need: Need,
    due: DueCuriosities,
    held_back_why: str,
) -> CasualPlanForm:
    """Hold the form's Curiosities to what the picked Need and the reply allow.

    When Admins hold Curiosities back from a reply that asks why, such a
    reply asks none. Under a Need that asks Curiosities by default, a reply that
    asks none of those offered keeps the reason. Following up the Curiosity
    asked earlier in the Conversation is held by the same rules, never
    happens under a Need that never asks one, and gives way to asking a new
    one. Under a Need that never asks one, the Learning Aim points at no
    Curiosity either, so its Conversation's end never treats it as one.

    Args:
        form: The form, as read.
        need: The Need the reply follows.
        due: The Curiosities the reply may ask under that Need.
        held_back_why: Why the reply holds Curiosities back: it asks why
            they feel as they do while Admins hold Curiosities back from
            such a reply; "" when it doesn't.

    Returns:
        The form, asking a Curiosity only when one was offered under the
        Need and the reply doesn't hold them back, with why none is asked
        when the Need asks by default, following one up only when it may,
        and a Learning Aim pointing at a Curiosity only when the Need may
        ask one.
    """
    chosen = form.curiosities if due.offered and not held_back_why else ()
    reason = held_back_why or form.curiosity_not_asked_why
    follows_up = (
        form.follow_up_curiosity
        and due.following_up is not None
        and due.may_follow_up
        and need.curiosities != CuriosityTreatment.NEVER
        and not held_back_why
        and not chosen
    )
    aim = form.learning_aim
    never_asks = need.curiosities == CuriosityTreatment.NEVER
    return replace(
        form,
        curiosities=chosen,
        curiosity_not_asked_why=why_none_asked(need, due, chosen, reason),
        follow_up_curiosity=follows_up,
        learning_aim=(
            replace(aim, curiosity_id=None, curiosity_question="")
            if aim is not None and never_asks
            else aim
        ),
    )


def put_promised_topic_in_plan(
    form: CasualPlanForm, due: DueCuriosities, earlier: Sequence[CasualPlan]
) -> CasualPlanForm:
    """Make the reply raise the waiting Promised Topic, whatever the form chose.

    Code does this, so the model can't drop it: the Need's way with
    Curiosities, backing off and a reply that asks why don't hold it back.

    Args:
        form: The form, its Curiosities settled.
        due: The Curiosities read for this reply, with the Promised Topic.
        earlier: This Conversation's earlier Casual Plans, oldest first.

    Returns:
        The form asking only the Promised Topic, following no other
        Curiosity up; unchanged when none waits, or the form says they
        raised it themselves, said not today, or have something urgent.
        Something urgent holds it for two replies in a row at most: then
        the form raises it.
    """
    if due.promised is None:
        return form
    waited_enough = held_too_long_for_something_urgent(
        [plan.form.promised_topic for plan in earlier]
    )
    if form.promised_topic == PromisedTopicChoice.URGENT_NEW_TOPIC and waited_enough:
        form = replace(form, promised_topic=PromisedTopicChoice.RAISE)
    if form.promised_topic != PromisedTopicChoice.RAISE:
        return form
    return replace(
        form,
        curiosities=(promised_topic_in_plan(due.promised),),
        curiosity_not_asked_why="",
        follow_up_curiosity=False,
    )


@dataclass(frozen=True)
class SettledPlan:
    """A Casual Plan form once code has held it to the rules.

    Attributes:
        form: The form the reply follows.
        need: The Need the reply follows.
        asked_why: Whether the reply asks why they feel as they do.
        due_under_need: The Curiosities the reply could ask under the Need.
        is_fallback: Whether the model gave no readable form, so the
            fallback was used.
    """

    form: CasualPlanForm
    need: Need
    asked_why: bool
    due_under_need: DueCuriosities
    is_fallback: bool


def settle_casual_plan(
    model_form: CasualPlanForm | None,
    needs: Sequence[Need],
    understanding: UnderstandingForm,
    earlier: Sequence[CasualPlan],
    due: DueCuriosities,
    lead: ChatLead | None,
    curiosities_held_when_asking_why: bool,
) -> SettledPlan:
    """Hold the model's form to what the Need, the reply and the rules allow.

    Args:
        model_form: The form the model wrote; None when the call failed or
            couldn't be read.
        needs: Every Need.
        understanding: How the Companion understood the Message.
        earlier: This Conversation's earlier Casual Plans, oldest first.
        due: The Curiosities read for this reply.
        lead: Where the chat's Lead stood before this reply; None for none.
        curiosities_held_when_asking_why: Whether Admins hold Curiosities
            back from a reply that asks why.

    Returns:
        The form with its Curiosities settled (`settle_curiosities`), the
        Promised Topic put in (`put_promised_topic_in_plan`) and the Lead
        rules applied (`settle_lead`), with the Need it follows; the
        fallback form and Need when the model gave none.
    """
    if model_form is None:
        need = fallback_need(needs)
        form = fallback_form(need)
    else:
        form = model_form
        need = find_need(needs, form.need)
    asked_why = should_ask_why(understanding, form, earlier)
    due_under_need = offered_under(need, due)
    held_by_asking_why = asked_why and curiosities_held_when_asking_why
    with_curiosities = settle_curiosities(
        form, need, due_under_need, ASKS_WHY_INSTEAD if held_by_asking_why else ""
    )
    with_promised_topic = put_promised_topic_in_plan(with_curiosities, due, earlier)
    return SettledPlan(
        form=settle_lead(
            with_promised_topic,
            lead,
            understanding.overwhelmed,
            due.promised_topic_takes_the_push,
        ),
        need=need,
        asked_why=asked_why,
        due_under_need=due_under_need,
        is_fallback=model_form is None,
    )


def may_send_photo(understanding: UnderstandingForm, plan: CasualPlanForm) -> bool:
    """Decide whether the reply may send the User one of their Shared Photos.

    The Casual Planner may rule a photo out. Whatever it says, an Overwhelmed User
    is never sent a photo back unless they asked for one: a photo can sting,
    or read as "cheer up" instead of listening.

    Args:
        understanding: How the Companion understood the Message.
        plan: What the Casual Planner decided.

    Returns:
        True if the plan allows it, unless the User is overwhelmed and didn't
        ask for a photo.
    """
    return plan.photo_fits and (
        not understanding.overwhelmed or understanding.asked_for_photo
    )


def woven_check_in_from_plan(
    snapshot: UserSnapshot, form: CasualPlanForm, kinds: Sequence[CheckInKind]
) -> WovenCheckIn | None:
    """Make the Woven-in Check-in the Casual Planner chose, ready to save.

    Args:
        snapshot: The User being answered, as read for the reply.
        form: This Message's Casual Plan form.
        kinds: The Check-in Kinds it was offered.

    Returns:
        The Check-in, for the User's Due Time and any Check in Now waiting;
        None when the plan chose none, its Kind is no longer offered or the
        User has no Due Time.
    """
    settings = snapshot.user.check_ins
    if form.check_in is None or settings.next_due_at is None:
        return None
    kind = next((kind for kind in kinds if kind.name == form.check_in.kind), None)
    if kind is None:
        return None
    return WovenCheckIn(
        kind=kind,
        note=form.check_in.note,
        due_at=settings.next_due_at,
        check_in_now=settings.check_in_now,
    )


def fallback_form(fallback: Need) -> CasualPlanForm:
    """Make the form used when the Casual Planner call fails or can't be read.

    Args:
        fallback: The fallback Need.

    Returns:
        A form with the fallback Need, no Moves, no Memory Categories, and
        no asking why, as the old combined call's fallback never asked. It
        says why it asks no Curiosity, kept only when the Need owes a reason.
    """
    return CasualPlanForm(
        need=fallback.name, ask_why=False, curiosity_not_asked_why=NO_CASUAL_PLAN
    )


def fallback_need(needs: Sequence[Need]) -> Need:
    """Find the fallback Need, used when it isn't clear what the User needs.

    Args:
        needs: Every Need; exactly one is the fallback.

    Returns:
        The fallback Need.
    """
    return next(need for need in needs if need.is_fallback)


def find_need(needs: Sequence[Need], name: str) -> Need:
    """Find the Need the form named, or the fallback Need if there is none.

    Args:
        needs: Every Need.
        name: The name the form gave, in any case.

    Returns:
        The Need.
    """
    for need in needs:
        if need.name.lower() == name.lower():
            return need
    return fallback_need(needs)


def pick_moves(
    need: Need, needs: Sequence[Need], moves: Sequence[Move], form: CasualPlanForm
) -> PickedMoves:
    """Find the Moves the form named, keeping only those that may be made.

    The lead and supporting Moves must be ones the Need allows. The next
    Move must be one some Need allows, since the User may need something
    else by then. An unknown Move, or one ruled out, is dropped rather than
    failing the Casual Planner. A supporting Move the same as the lead is
    dropped too, and one left without a lead becomes the lead.

    Args:
        need: The Need the reply follows.
        needs: Every Need.
        moves: Every Move that can be made for the User.
        form: This Message's form.

    Returns:
        The lead, supporting and next Moves.
    """
    allowed = {move.name.lower(): move for move in allowed_moves(need, moves)}
    allowed_by_any_need = {
        move.name.lower(): move
        for some_need in needs
        for move in allowed_moves(some_need, moves)
    }
    lead = allowed.get(form.lead_move.lower())
    support = allowed.get(form.support_move.lower())
    next_move = allowed_by_any_need.get(form.next_move.lower())
    if lead is None:
        return PickedMoves(lead=support, next=next_move)
    return PickedMoves(
        lead=lead, support=None if support == lead else support, next=next_move
    )


def should_ask_why(
    understanding: UnderstandingForm,
    plan: CasualPlanForm,
    earlier: Sequence[CasualPlan],
) -> bool:
    """Say whether the reply should gently ask why the User feels as they do.

    The Casual Planner decides; when it doesn't say, the reply asks when their
    mood stands out (high intensity). Either way it never asks when the
    Companion knows why, or when the previous reply in the Conversation
    already asked.

    Args:
        understanding: How the Companion understood the Message.
        plan: This Message's Casual Plan form.
        earlier: This Conversation's earlier Casual Plans, oldest first.

    Returns:
        True if the reply should ask.
    """
    asked_last_time = bool(earlier) and earlier[-1].asked_why
    if understanding.cause_known or asked_last_time:
        return False
    if plan.ask_why is None:
        return understanding.intensity == MoodIntensity.HIGH
    return plan.ask_why


def drop_moves_that_ask(picked: PickedMoves) -> PickedMoves:
    """Drop the lead and supporting Moves that ask the User a question.

    Used when the reply already asks another question, which wins. A
    dropped lead Move leaves no lead: the supporting Move doesn't move up.

    Args:
        picked: The Moves the reply was to make.

    Returns:
        The Moves it makes; the next Move stays.
    """
    return PickedMoves(
        lead=None if picked.lead and picked.lead.asks_a_question else picked.lead,
        support=(
            None
            if picked.support and picked.support.asks_a_question
            else picked.support
        ),
        next=picked.next,
    )


def casual_reply_brief(
    need: Need,
    picked: PickedMoves,
    plan: CasualPlanForm,
    understanding: UnderstandingForm,
    ask_why_note: str,
    threads_section: str,
    left_alone_section: str,
    curiosities_section: str,
    past_days: Sequence[str] = (),
    dropped_topics_section: str = "",
) -> ReplyBrief:
    """Turn a Casual Plan form into a Reply Brief.

    Args:
        need: The Need the reply follows.
        picked: The Moves the reply makes.
        plan: This Message's Casual Plan form.
        understanding: How the Companion understood the Message, for the
            mood.
        ask_why_note: The "ask why" note; "" when the reply shouldn't ask.
        threads_section: The Life Threads that matter and those to bring up;
            "" if none matter.
        left_alone_section: The Life Threads to leave alone; "" if none.
        curiosities_section: The Curiosity to ask; "" if none.
        past_days: What each call of the past-day tool read, in order.
        dropped_topics_section: The topics they asked Zeph to drop; "" if
            none.

    Returns:
        A Casual Reply Brief: the Need and how to reply as its aim, the Read
        when the plan says to give it now, the lead and supporting Moves,
        the guidance and mood as its tone, and the Casual extras.
    """
    mood = (
        f"How they seem: {understanding.mood} ({understanding.intensity.value})."
        if understanding.mood
        else ""
    )
    return ReplyBrief(
        direction=Direction.CASUAL,
        aim=f"What they need from you right now: {need.name}.\n{need.how_to_reply}",
        read=plan.read if plan.say_read else "",
        lead_move=picked.lead,
        support_move=picked.support,
        tone=tuple(line for line in (plan.guidance, mood) if line),
        ask_why_note=ask_why_note,
        threads=threads_section,
        curiosities=curiosities_section,
        boundaries=tuple(
            section
            for section in (left_alone_section, dropped_topics_section)
            if section
        ),
        past_days=tuple(past_days),
    )


def describe_casual_plan_shape(
    need: Need,
    picked: PickedMoves,
    form: CasualPlanForm,
    reminded: Sequence[RemindedThread],
    check_in_kinds_offered: int = 0,
    curiosities_offered: int = 0,
) -> CasualPlanShape:
    """Describe the shape of a Casual Plan for the Model Call Log.

    Args:
        need: The Need the reply follows.
        picked: The Moves the reply makes.
        form: The form the reply follows.
        reminded: The Life Threads the Message reminded the Companion of.
        check_in_kinds_offered: How many Check-in Kinds it could weave in.
        curiosities_offered: How many Curiosities it could ask under the
            Need.

    Returns:
        The Need, the lead, supporting and next Moves' names, how many Life
        Threads were reminded, brought up, left alone and held back,
        whether a Read was formed and said, how many Check-in Kinds were
        offered and which it chose, how many Curiosities were offered and
        whether one is asked, the Learning Aim's shape, whether it took
        an Opening or why not, and what the reply does with the chat's
        Lead and the waiting Promised Topic; never any words.
    """
    ways = [item.how for item in form.bring_up]
    held_back = [item for item in reminded if item.hold_back]
    return CasualPlanShape(
        need=need.name,
        threads_reminded=len(reminded),
        threads_led_with=ways.count(BringUpWay.LEAD),
        threads_woven_in=ways.count(BringUpWay.WEAVE),
        threads_left_alone=len(form.left_alone),
        threads_held_back=len(held_back),
        lead_move=picked.lead_name,
        support_move=picked.support_name,
        next_move=picked.next_name,
        read_formed=bool(form.read),
        read_said=form.say_read,
        check_in_kinds_offered=check_in_kinds_offered,
        check_in_kind=form.check_in.kind if form.check_in else None,
        curiosities_offered=curiosities_offered,
        curiosity_asked=bool(form.curiosities),
        learning_aim=(
            describe_learning_aim_shape(form.learning_aim)
            if form.learning_aim
            else None
        ),
        opening=form.opening,
        lead=form.lead_choice.value if form.lead_choice else None,
        lead_held_back_without_reason=form.lead_held_back_without_reason,
        promised_topic=form.promised_topic.value if form.promised_topic else None,
    )


class CasualPlanner:
    """Makes the Casual Plan of each Message, after the Understanding.

    One model call, given the Persona's Outlook in front of its prompt,
    decides what the reply does: where the Conversation is now, Zeph's Read
    of what is really going on and whether to say it now, which Need fits,
    which Moves the reply makes from those the Need allows (leaving out any
    whose needed Feature doesn't work for the User right now, and any that
    asks a question and was made in the previous reply), which Move it means
    to make next and why, which Memory Categories and Knowledge matter,
    which Life Threads to bring up or leave alone, which Curiosity to ask
    (as the picked Need treats them), whether a
    Shared Photo may be sent, whether to ask why and, when a Check-in is
    due, whether one of its Kinds fits this reply. It also says whether
    the reply takes an Opening to ask toward its Learning Aim, or why not;
    a plan that holds back without a listed reason is asked for once more.
    It sees this
    Conversation's earlier Casual Plans with where the Conversation was, the
    Reads formed and their Moves, so it knows whether it already asked why,
    gave a Read and which Move it had in mind next. It sees the Recent Messages
    (every message from the last hours, across Conversations) and where the
    previous Conversation in it was when it ended, and may call the past-day
    tool to read an older day's messages word for word.
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        model_call_log: ModelCallLog,
        clock: Clock,
        past_day: PastDayTool,
    ) -> None:
        """Set up the service.

        Args:
            repositories: Where Needs, Moves, Conversations and Casual Plans
                are stored.
            chat_model: Fills in the form and records the tokens used.
            model_call_log: Records the shape of each Casual Plan.
            clock: Tells the current time.
            past_day: Lets the model read a past day's messages.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._model_call_log = model_call_log
        self._clock = clock
        self._past_day = past_day

    def plan(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        saved: SavedMemory,
        reminded: Sequence[RemindedThread],
        due: DueCuriosities,
        move_outcomes: Sequence[MoveOutcome],
        undo_log: UndoLog,
        check_in_kinds: Sequence[CheckInKind] = (),
        knowledge_candidates: Sequence[KnowledgeEntry] = (),
        held_journey_id: UUID | None = None,
        held_because: str = "",
    ) -> PlannedReply:
        """Make and save the Casual Plan of the Conversation's newest Message.

        Its shape goes into the Model Call Log, for every User. An unknown
        Need falls back to the fallback Need; an unknown Move, one the Need
        rules out (for the next Move, one every Need rules out), one whose
        needed Feature doesn't work for the User (Research once Web Search
        is off or its daily limit is used up), or one that asks a question
        and was made in the previous reply, is dropped, with the next
        Move's why. A lead or supporting Move that asks a question is dropped
        too, and not saved as made, when the reply asks why or raises a
        Curiosity. No Curiosity is raised under a Need that never asks one,
        or, while Admins hold Curiosities back then, in a reply that asks why;
        under a Need that asks by default, why none was asked is saved
        with the form. A waiting Promised Topic is put in the plan by code
        (`put_promised_topic_in_plan`). A plan that holds back at an Opening
        without a listed reason, or passes over a Life Map Curiosity that waited long
        enough, is asked for once more (`take_the_opening`); one that still
        holds back is logged as held back without a valid reason. The
        chat's Lead is held to its rules (`settle_lead`): a plan that
        holds it back with no listed reason once it may no longer wait
        is asked for once more, and if it still does, the plan is kept
        and logged as held back without a valid reason. An
        unreadable form or a
        failed call falls back to the fallback Need with no Moves and no
        Memory Categories, so the reply still goes, with no Life Thread,
        no Curiosity brought up and no Check-in.

        Args:
            snapshot: The User being answered.
            understanding: The Message's Understanding, just made.
            recent: The Recent Messages, ending with the Message.
            saved: The User's saved memory, read for this reply.
            reminded: The Life Threads in mind: those the Message reminds the
                Companion of, then those that came to mind earlier in the
                Conversation.
            due: The Curiosities it may bring up.
            move_outcomes: The User's past Move Outcomes closest to the
                Message, closest first.
            undo_log: Takes the Casual Plan back if the reply is dropped.
            check_in_kinds: The Check-in Kinds it may weave in, when code
                allows a due Check-in; empty when none is.
            knowledge_candidates: The published knowledge entries that match
                the Message, best first, for it to choose from.
            held_journey_id: The Journey the reply's Direction holds while
                they are upset, or that its Stage Planner just held back; it
                is told only the Journey's name, never its state or asks.
                None for none.
            held_because: Why its Stage Planner held it back this turn,
                with the Director's reason; "" otherwise.

        Returns:
            The saved Casual Plan, what it adds to the reply and the Check-in
            it chose.
        """
        conversation_id = recent.conversation_id
        needs = self._repositories.needs.list_all()
        earlier = self._repositories.casual_plans.list_for_conversation(conversation_id)
        all_moves = casual_moves(self._repositories.moves.list_all())
        moves = moves_within_follow_up_cap(
            moves_without_repeat_questions(
                moves_that_work(all_moves, self._working_features(snapshot)),
                earlier,
            ),
            earlier,
            snapshot.settings.get(FOLLOW_UPS_PER_CONVERSATION),
        )
        knowledge_entries = number_knowledge_entries(knowledge_candidates)
        previous_plans = self._previous_conversation_plans(recent)
        previous_where = previous_plans[-1].form.where_we_are if previous_plans else ""
        previous_aim = last_held_aim(previous_plans)
        check_in_aim = (
            None if earlier else self._aim_carried_by_check_in(conversation_id)
        )
        past_days: list[str] = []
        overwhelmed = understanding.form.overwhelmed
        opening_asked_for = prompt_asks_for_opening(
            snapshot.settings.get(CASUAL_PLANNER_PROMPT)
        )
        lead = chat_lead(
            earlier,
            due.lead,
            due.promised_topic_takes_the_push,
            due.lead_opened_by_check_in,
        )
        patterns = (
            patterns_to_show(
                self._repositories.patterns.list_for_user(snapshot.user.id)
            )
            if lead is None and not overwhelmed
            else {}
        )
        description = describe_message_for_casual_planner(
            snapshot,
            understanding.form,
            needs,
            moves,
            saved,
            earlier,
            recent,
            reminded,
            due,
            knowledge_entries,
            move_outcomes,
            check_in_kinds,
            previous_where,
            previous_aim.aim if previous_aim is not None else None,
            check_in_aim,
            life_areas=list_life_areas(self._repositories),
            held_journey=describe_held_journey(
                self._repositories,
                snapshot.user.id,
                held_journey_id,
                held_because,
            ),
            lead=describe_lead_for_casual_planner(lead, overwhelmed),
            patterns=describe_patterns_for_casual_planner(patterns),
        )

        def settle(described: str) -> SettledPlan:
            """Ask the model for a form on a description and settle it.

            Args:
                described: What the model is given about the Message.

            Returns:
                The settled plan; the fallback when the model gave no
                readable form.
            """
            return settle_casual_plan(
                take_the_opening(
                    lambda text: self._ask(
                        snapshot,
                        text,
                        reminded,
                        due,
                        knowledge_entries,
                        check_in_kinds,
                        past_days.append,
                        patterns.keys(),
                    ),
                    described,
                    needs,
                    due,
                    overwhelmed,
                    opening_asked_for,
                ),
                needs,
                understanding.form,
                earlier,
                due,
                lead,
                snapshot.settings.get(CURIOSITY_HELD_WHEN_ASKING_WHY),
            )

        settled = settle(description)
        if held_back_without_reason(settled.form, lead):
            retried = settle(f"{description}\n\n{LEAD_ASK_ONCE_MORE_NOTE}")
            settled = settled if retried.is_fallback else retried
        if held_back_without_reason(settled.form, lead):
            logger.warning(
                "%s, even after the Casual Planner was asked once more",
                LEAD_HELD_BACK_WITHOUT_VALID_REASON,
            )
            settled = replace(
                settled,
                form=replace(settled.form, lead_held_back_without_reason=True),
            )
        if settled.is_fallback:
            logger.warning("No Casual Plan could be made; using the fallback Need")
        if settled.form.opening == OpeningCall.HELD_BACK_WITHOUT_VALID_REASON:
            logger.warning(
                "The Casual Planner held back at an Opening without a valid reason"
            )
        form, need, asked_why = settled.form, settled.need, settled.asked_why
        due_under_need = settled.due_under_need
        asks_another_question = (
            asked_why
            or bool(form.curiosities)
            or form.follow_up_curiosity
            or form.lead_choice == LeadChoice.ASK
        )
        picked = pick_moves(need, needs, moves, form)
        if asks_another_question:
            picked = drop_moves_that_ask(picked)
        casual_plan = CasualPlan(
            id=uuid4(),
            user_id=snapshot.user.id,
            conversation_id=conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            form=form,
            need=need.name,
            asked_why=asked_why,
            made_at=self._clock.now(),
            lead_move=picked.lead_name,
            support_move=picked.support_name,
            next_move=picked.next_name,
            next_move_why=(form.next_move_why or None) if picked.next else None,
            is_fallback=settled.is_fallback,
        )
        self._repositories.casual_plans.add(casual_plan)
        undo_log.add(lambda: self._repositories.casual_plans.delete(casual_plan.id))
        shape = describe_casual_plan_shape(
            need,
            picked,
            form,
            reminded,
            len(check_in_kinds),
            len(due_under_need.offered),
        )
        self._model_call_log.record_casual_plan_shape(snapshot, shape)
        ask_why_note = snapshot.settings.get(REPLY_ASK_WHY_NOTE) if asked_why else ""
        model_form = None if settled.is_fallback else form
        curiosity_sections = (
            format_curiosity_sections_for_reply(
                form.curiosities,
                need,
                asked_why,
                due.following_up if form.follow_up_curiosity else None,
            ),
            format_lead_for_reply(form, lead),
        )
        return PlannedReply(
            casual_plan=casual_plan,
            brief=casual_reply_brief(
                need,
                picked,
                form,
                understanding.form,
                ask_why_note,
                format_threads_for_reply(reminded, model_form, snapshot.user.time_zone),
                format_threads_left_alone(model_form),
                "\n\n".join(section for section in curiosity_sections if section),
                past_days,
                format_dropped_topics_for_reply(due),
            ),
            asks_a_question=asks_another_question or picked.asks_a_question,
            may_send_photo=may_send_photo(understanding.form, form),
            check_in=woven_check_in_from_plan(snapshot, form, check_in_kinds),
            shape=shape,
        )

    def _previous_conversation_plans(self, recent: RecentMessages) -> list[CasualPlan]:
        """List the Casual Plans of the previous Conversation among the Recent Messages.

        Args:
            recent: The Recent Messages.

        Returns:
            Its Casual Plans, oldest first; none if no earlier Conversation is
            among them.
        """
        earlier_conversation_ids = [
            message.conversation_id
            for message in recent.messages
            if message.conversation_id != recent.conversation_id
        ]
        if not earlier_conversation_ids:
            return []
        return self._repositories.casual_plans.list_for_conversation(
            earlier_conversation_ids[-1]
        )

    def _aim_carried_by_check_in(self, conversation_id: UUID) -> LearningAim | None:
        """Find the Learning Aim a Check-in carried into the Conversation answering it.

        Args:
            conversation_id: The Conversation.

        Returns:
            The aim; None if the Conversation answers no Check-in, or its
            Check-in carried none.
        """
        check_in = self._repositories.check_ins.find_replied_in(conversation_id)
        if check_in is None or check_in.learning_aim_casual_plan_id is None:
            return None
        casual_plan = self._repositories.casual_plans.get(
            check_in.learning_aim_casual_plan_id
        )
        return casual_plan.form.learning_aim if casual_plan is not None else None

    def _working_features(self, snapshot: UserSnapshot) -> set[Feature]:
        """List the Features that work for the User right now.

        Web Search counts as not working once its daily limit is used up.

        Args:
            snapshot: The User being answered.

        Returns:
            The Features.
        """
        working = {feature for feature in Feature if snapshot.works(feature)}
        if Feature.WEB_SEARCH in working and web_search_limit_used_up(
            self._repositories, snapshot
        ):
            working.discard(Feature.WEB_SEARCH)
        return working

    def _ask(
        self,
        snapshot: UserSnapshot,
        description: str,
        reminded: Sequence[RemindedThread],
        due: DueCuriosities,
        knowledge_entries: dict[int, KnowledgeEntry],
        check_in_kinds: Sequence[CheckInKind],
        on_past_day_read: Callable[[str], None],
        pattern_numbers: Collection[int] = (),
    ) -> CasualPlanForm | None:
        """Ask the model to fill in the form, with the Outlook before the prompt.

        The model may call the past-day tool before it answers.

        Args:
            snapshot: The User being answered.
            description: What the model is given about the Message.
            reminded: The Life Threads it was shown, numbered.
            due: The Curiosities it was shown, numbered.
            knowledge_entries: The knowledge entries it was shown, by
                number.
            check_in_kinds: The Check-in Kinds it was offered.
            on_past_day_read: Called with what each call of the past-day
                tool read.
            pattern_numbers: The numbers of the Patterns it was shown.

        Returns:
            The form; None if the call failed or the answer can't be read.
        """
        settings = snapshot.settings
        try:
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.CASUAL_PLANNER,
                model=settings.get(CASUAL_PLANNER_MODEL),
                thinking=thinking_to_use(
                    settings, CASUAL_PLANNER_MODEL, CASUAL_PLANNER_THINKING
                ),
                instructions=(
                    f"{settings.get(PERSONA_OUTLOOK)}\n\n"
                    f"{settings.get(CASUAL_PLANNER_PROMPT)}"
                ),
                history=[ChatLine(role=ChatRole.USER, text=description)],
                tools=[self._past_day.tool_for(snapshot, on_past_day_read)],
            )
        except Exception:
            logger.exception("The Casual Planner call failed")
            return None
        form = read_casual_plan_form(
            answer,
            reminded,
            due,
            knowledge_entries,
            check_in_kinds,
            pattern_numbers,
        )
        if form is None:
            logger.warning("The Casual Plan form couldn't be read")
        return form
