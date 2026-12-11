import json
import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid4

from companion.core.curiosity_pace import BRUSH_OFFS, may_offer_curiosity
from companion.core.curiosity_purpose import keep_only_purposeful
from companion.core.formulation_reactions import (
    FormulationFollowUp,
    describe_formulations_brought_up,
    formulations_brought_up,
    read_formulation_reactions,
)
from companion.core.held_learning_aims import (
    AimAsItLastStood,
    aims_held_in,
    describe_progress,
    learned_curiosity_ids,
)
from companion.core.leads import (
    LEAD_CARRIED_FOR_REPLY,
    LEAD_GOAL,
    ChatLead,
    LeadOutcome,
    chat_lead,
    describe_lead_why,
    is_lead,
    is_lead_aim,
    is_own_lead_aim,
    lead_opened_by_check_in,
    lead_to_raise,
    lead_was_brushed_off,
    settle_raised_lead,
)
from companion.core.life_map import list_life_areas, read_life_area, whole_life_map
from companion.core.life_threads import (
    MOST_THREADS_AT_CONVERSATION_END,
    REACTION_WORDS,
    describe_thread,
    find_threads_in,
    incoming_messages,
    incoming_texts,
    read_text,
)
from companion.core.memory_retrieval import format_moment
from companion.core.model_call_log import ModelCallLog
from companion.core.models import (
    BringUpWay,
    CasualPlan,
    ChatLine,
    ChatRole,
    ConversationMessage,
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityKeepingShape,
    CuriosityOutcome,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    CuriosityToRaise,
    CuriosityTreatment,
    Directness,
    Feature,
    GuessKind,
    GuessResult,
    HowSure,
    LeadChoice,
    LearningAim,
    LearningAimPurpose,
    LearningAimSource,
    LearningAimStatus,
    LifeArea,
    LifeAreaDetails,
    LifeMapArea,
    LifeThread,
    MemoryItem,
    ModelStep,
    Need,
    PromisedTopicChoice,
    Setting,
    ThreadReaction,
    UserSnapshot,
)
from companion.core.platform_settings import (
    CHECK_IN_MODEL,
    CURIOSITIES_PER_CONVERSATION,
    CURIOSITIES_PER_REPLY,
    CURIOSITIES_WAITING_LIMIT,
    CURIOSITY_ASK_BY,
    CURIOSITY_BRUSH_OFFS_TO_BACK_OFF,
    CURIOSITY_KEEPING_MODEL,
    CURIOSITY_KEEPING_PROMPT,
    CURIOSITY_KEEPING_THINKING,
    CURIOSITY_WAIT_AGAIN,
    CURIOSITY_WAIT_AGAIN_DIRECT,
    CURIOSITY_WAIT_AGAIN_GENTLE,
    LIFE_MAP_CHATS_TO_WAIT,
    thinking_for_model,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.promised_topics import (
    ONE_DAY,
    PROMISED_TOPIC_FOR_CASUAL_PLANNER,
    PROMISED_TOPIC_FOR_REPLY,
    keep_promise,
    promised_topic_to_raise,
    settle_raised_promise,
    wall_clock,
)
from companion.core.transcripts import to_transcript_lines
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

RECENTLY_RAISED_TO_SHOW = 10
RAISED_FOR_BACKING_OFF = 20
CURIOSITY_WAIT_AGAIN_BY_DIRECTNESS: Mapping[Directness, Setting[timedelta]] = {
    Directness.GENTLE: CURIOSITY_WAIT_AGAIN_GENTLE,
    Directness.BALANCED: CURIOSITY_WAIT_AGAIN,
    Directness.DIRECT: CURIOSITY_WAIT_AGAIN_DIRECT,
}
HOW_TO_RAISE_WORDS = {
    BringUpWay.LEAD: "Open with it.",
    BringUpWay.WEAVE: (
        "Ask it in this reply, after answering what they said, tied to it "
        "where you can."
    ),
}
AIMS_NEVER_ASKED_IN_A_CHECK_IN = frozenset(
    {CuriosityAim.LIFE_MAP, CuriosityAim.FILL_A_GAP}
)
AIMS_THE_KEEPING_MODEL_NEVER_GIVES = frozenset(
    {
        CuriosityAim.LEARNING_AIM,
        CuriosityAim.FILL_A_GAP,
        CuriosityAim.LIFE_MAP,
        CuriosityAim.JOURNEY_INVITATION,
    }
)
AIMS_LAST_IN_THEIR_GROUP = frozenset({CuriosityAim.LIFE_MAP, CuriosityAim.FILL_A_GAP})
LIFE_AREAS_HEADER = (
    "Life areas, each with what Zeph is still missing about it. A Life Map "
    'Curiosity names one as its "area":'
)
AIM_WORDS = {
    CuriosityAim.COMMITMENT: "how a commitment went",
    CuriosityAim.LOOK_BACK: "how something went, or looks to them now",
    CuriosityAim.GUESS: "whether a guess is right",
    CuriosityAim.NEXT_MOVE: "where they've got to on help never given",
    CuriosityAim.FILL_A_GAP: (
        "a part of their life Zeph knows little about. Ask it only when their "
        "own latest message opens this topic; never jump to it"
    ),
    CuriosityAim.LIFE_MAP: (
        "a part of their life where Zeph is missing things a close friend "
        "would know. Ask it when their own latest message opens this topic, "
        "or at a calm, natural pause in the chat; never mid-story, and never "
        "when they are upset, busy or leaving"
    ),
    CuriosityAim.LEARNING_AIM: (
        "what Zeph was trying to understand in an earlier Conversation and "
        "didn't finish"
    ),
}
TREATMENT_WORDS = {
    CuriosityTreatment.ASK_BY_DEFAULT: (
        "ask by default: ask one in this reply, or say why not"
    ),
    CuriosityTreatment.TEST_THE_WATER: (
        "test the water: ask lightly, in passing, as something they can let go"
    ),
    CuriosityTreatment.ONLY_IF_IT_FITS: "only if it fits the moment",
    CuriosityTreatment.NEVER: "never: ask none",
}
NO_REASON_GIVEN = "No reason given."
ASK_WHY_FIRST_NOTE = (
    "This reply also asks why they feel as they do. Ask that first, then this "
    "after it, so the two read as one easy turn, not a list of questions."
)
DROPPED_TOPICS_HEADER = (
    "They asked you to drop these. Never ask about them or bring them up, not "
    "in a question of your own or a Move that asks one either, unless they "
    "bring one up themselves in their latest message:"
)
DROPPED_TOPICS_FOR_REPLY = (
    "They asked you to drop these topics. Don't ask about them or bring them "
    "up unless they do:"
)
PURPOSE_OF_CURIOSITY_FROM_AIM: Mapping[LearningAimPurpose | None, CuriosityPurpose] = {
    LearningAimPurpose.LIFE_MAP: CuriosityPurpose.LIFE_MAP,
    LearningAimPurpose.LEAD: CuriosityPurpose.LEAD,
}
ASKED_CHECK_PROMPT = (
    "You check whether a reply asked what it was meant to ask. You are given "
    "what the reply was meant to ask, sometimes what Zeph wants to learn by "
    "asking it, and the reply as it was sent. Answer yes if the reply asks "
    "it, or asks about the same thing in other words, or asks toward what "
    "Zeph wants to learn from another angle, even briefly. Answer no if the "
    "reply leaves it out, or only mentions the topic without asking about "
    "it. Answer with only yes or no."
)
GUESS_KIND_WORDS = {
    GuessKind.FACT: "a fact guess, about their life",
    GuessKind.OPEN: "a guess about how they act",
}
ASKED_BEFORE_WORDS = {
    CuriosityOutcome.PARTLY: (
        " Asked before and only partly learned: come at what Zeph wants to "
        "learn from a different angle; don't repeat the question."
    ),
    CuriosityOutcome.NOT_LEARNED: (
        " Asked before and nothing learned: come at what Zeph wants to learn "
        "from a different angle; don't repeat the question."
    ),
}
FOLLOW_UP_HEADER = (
    "A Curiosity Zeph asked earlier in this Conversation, which it is following up"
)
FOLLOW_UP_RULES = (
    "If Zeph's messages did ask it, say how they've taken it so far in "
    "curiosity_taken; if they never asked it, leave it null. Until you've "
    "learned what you want to learn, follow up (follow_up_curiosity: true) "
    'when there\'s room. A short or vague answer ("dunno", "it was ok", '
    '"it just stuck") isn\'t them letting it go, even when you are testing '
    "the water: follow up once, gently, building on what they just said, and "
    "make it easy to answer (a thought of your own (never your guess about "
    "them), or two options to pick from). If they changed the subject, go "
    "with them and circle back when "
    "there's an opening (a pause, the chat winding down, or while it stays "
    "light). Once you've learned it, or they brushed it off (kept going short "
    "after you followed up, or said they'd rather not), let it go."
)
NOT_NOW_RULES = (
    "If Zeph's messages did ask it, say how they've taken it so far in "
    "curiosity_taken; if they never asked it, leave it null. Don't follow it "
    "up in this reply (follow_up_curiosity: false)."
)
FOLLOW_UP_FOR_REPLY = (
    "Follow up on what you asked them earlier in this Conversation. Build on "
    "what they just said, naturally, the way a curious friend would: one "
    "gentle question or thought, easy to answer (a thought of your own (never "
    "your guess about them), or two options to pick from), never a run of "
    "questions. If they moved on "
    "to something else, answer that first and come back to it lightly. It is "
    "part of the plan, not an extra to leave out:"
)
MORE_THAN_ONE_QUESTION_NOTE = (
    "This reply asks more than one question, which is fine this time, even if "
    "you usually ask at most one. Keep each short."
)


@dataclass(frozen=True)
class NumberedCuriosity:
    """A Curiosity, numbered for the model that is shown it.

    Attributes:
        number: Its number in the list the model is shown, from 1.
        curiosity: The Curiosity.
        chats_waited: For a Life Map one that has waited long enough to get
            the first free Opening, how many Conversations it waited through;
            None otherwise.
    """

    number: int
    curiosity: Curiosity
    chats_waited: int | None = None


@dataclass(frozen=True)
class DueCuriosities:
    """The Curiosities the Casual Planner may bring up in a reply.

    Attributes:
        offered: The waiting Curiosities whose day has come, numbered; none
            once the Conversation has raised as many as it may.
        raised_here: How many were already raised in this Conversation.
        per_conversation: The most that may be raised in one Conversation.
        per_reply: The most one reply may ask.
        following_up: The newest Curiosity raised in this Conversation,
            which Zeph keeps following up until it learns its goal; None if
            there is none, or they brushed it off or asked to drop it.
        asked_to_drop: Every Curiosity the User asked Zeph to drop, however
            long ago, newest raised first.
        may_follow_up: Whether this reply may follow it up; False while
            they are overwhelmed, when how they took it is still read.
        promised: The Promised Topic code puts in this reply's plan; None
            when none waits whose time has come, while they are
            overwhelmed, or once this Conversation raised one.
        lead: The Lead carried over from an earlier chat that this reply
            may raise; None when none waits, while they are overwhelmed,
            or once this Conversation set its own Lead or raised one.
        promised_topic_takes_the_push: Whether a Promised Topic waits to
            be raised or was raised in this Conversation, so a Lead waits
            for the next chat: one push per chat.
        lead_opened_by_check_in: The Lead Curiosity the Check-in this
            Conversation answers opened feeling-first, so a reply asks for
            another Occasion; None for none, or while they are overwhelmed.
    """

    offered: tuple[NumberedCuriosity, ...]
    raised_here: int
    per_conversation: int
    per_reply: int
    following_up: Curiosity | None = None
    asked_to_drop: tuple[Curiosity, ...] = ()
    may_follow_up: bool = True
    promised: Curiosity | None = None
    lead: Curiosity | None = None
    promised_topic_takes_the_push: bool = False
    lead_opened_by_check_in: Curiosity | None = None

    @property
    def left(self) -> int:
        """How many more may be raised in this Conversation.

        Returns:
            The number; never below 0.
        """
        return max(self.per_conversation - self.raised_here, 0)

    @property
    def left_for_this_reply(self) -> int:
        """How many this reply may ask: no more than one reply may, or than are left.

        Returns:
            The number; never below 0.
        """
        return min(self.left, self.per_reply)


NO_DUE_CURIOSITIES = DueCuriosities(
    offered=(), raised_here=0, per_conversation=0, per_reply=0
)


def wait_before_asking_again(snapshot: UserSnapshot) -> timedelta:
    """How long a User waits before a Curiosity is asked again, by their directness.

    Args:
        snapshot: The User and the platform settings.

    Returns:
        The wait.
    """
    return snapshot.settings.get(
        CURIOSITY_WAIT_AGAIN_BY_DIRECTNESS[snapshot.user.directness]
    )


def format_date(day: date) -> str:
    """Write a day like "13 Nov 2026".

    Args:
        day: The day.

    Returns:
        The day.
    """
    return f"{day.day} {day:%b %Y}"


def due_curiosities(
    waiting: Sequence[Curiosity],
    snapshot: UserSnapshot,
    for_check_in: bool = False,
) -> list[Curiosity]:
    """Keep the waiting Curiosities whose day has come, most to weigh first.

    Args:
        waiting: A User's waiting Curiosities.
        snapshot: The User.
        for_check_in: Whether a Check-in would ask it, which never asks
            a Life Map one (or a Fill a gap one saved before the Life
            Map): that is asked only in a reply, when the User's own
            message opens the topic or, for a Life Map one, at a calm pause.

    Returns:
        Those with no "not before" day or whose day has come, and whose
        last day, if any, hasn't passed, in the
        order `due_curiosity_sort_key` gives. A Promised Topic is never
        among them: code puts it in a reply's plan
        (`promised_topic_to_raise`). Nor is a Lead (`lead_to_raise`),
        which no Check-in asks either.
    """
    due = [
        curiosity
        for curiosity in waiting
        if (curiosity.not_before is None or curiosity.not_before <= snapshot.today)
        and (curiosity.not_after is None or snapshot.today <= curiosity.not_after)
        and not (for_check_in and curiosity.aim in AIMS_NEVER_ASKED_IN_A_CHECK_IN)
        and not curiosity.promised
        and not is_lead(curiosity)
    ]
    return sorted(
        due, key=lambda curiosity: due_curiosity_sort_key(curiosity, snapshot.today)
    )


def waiting_since(curiosity: Curiosity) -> datetime:
    """Say since when a waiting Curiosity has been waiting to be asked.

    Args:
        curiosity: The Curiosity.

    Returns:
        When it was last asked, or when it was saved if it never was.
    """
    return curiosity.raised_at or curiosity.created_at


def due_curiosity_sort_key(
    curiosity: Curiosity, today: date
) -> tuple[int, bool, datetime]:
    """Give where a due Curiosity goes in the list, most to weigh first.

    Args:
        curiosity: The Curiosity.
        today: Today, in the User's time zone.

    Returns:
        Its group, then whether it is a Life Map one (those go last in the
        group, since they wait for an opening or a calm pause), then when it was
        saved, so the oldest goes first. The groups are: last day to ask
        today, then tomorrow, then guesses, then the rest.
    """
    if curiosity.not_after is not None and curiosity.not_after <= today + ONE_DAY:
        group = (curiosity.not_after - today).days
    elif curiosity.guess:
        group = 2
    else:
        group = 3
    return (
        group,
        curiosity.aim in AIMS_LAST_IN_THEIR_GROUP,
        curiosity.created_at,
    )


def how_sure_word(how_sure: HowSure | None) -> str:
    """Write how sure the Companion is of a guess.

    Args:
        how_sure: How sure it is; None reads as low.

    Returns:
        "low", "medium" or "high".
    """
    return (how_sure or HowSure.LOW).value


def describe_guess(
    guess: str | None, how_sure: HowSure | None, kind: GuessKind | None = None
) -> str:
    """Write a Curiosity's guess as a model that may raise it reads it.

    Args:
        guess: The guess; None for a plain Curiosity.
        how_sure: How sure the Companion is of it.
        kind: What the guess is about; None for one saved before kinds.

    Returns:
        E.g. " Zeph's guess, not known: their mum lives in Singapore (a fact
        guess, about their life; how sure: low). Steer toward checking it
        gently; never say it out loud or state it as fact."; "" without a
        guess.
    """
    if not guess:
        return ""
    kind_words = f"{GUESS_KIND_WORDS[kind]}; " if kind in GUESS_KIND_WORDS else ""
    return (
        f" Zeph's guess, not known: {guess} ({kind_words}how sure: "
        f"{how_sure_word(how_sure)}). Steer toward checking it gently; never "
        "say it out loud or state it as fact."
    )


def describe_asked_before(outcome: CuriosityOutcome | None) -> str:
    """Say that a Curiosity was asked before without learning all of it.

    Args:
        outcome: What came of asking it the last time; None if never judged.

    Returns:
        A note to ask it from a different angle after "partly" or "not
        learned"; "" otherwise.
    """
    return ASKED_BEFORE_WORDS.get(outcome, "") if outcome else ""


def describe_guess_of(curiosity: Curiosity) -> str:
    """Write a saved Curiosity's guess as a model that may raise it reads it.

    Args:
        curiosity: The Curiosity.

    Returns:
        Its guess, with its kind and how sure, as `describe_guess` writes it;
        "" without a guess.
    """
    return describe_guess(curiosity.guess, curiosity.how_sure, curiosity.guess_kind)


def describe_goal(goal: str | None) -> str:
    """Write what Zeph wants to learn by asking a Curiosity.

    Args:
        goal: Its goal; None for one without.

    Returns:
        E.g. " What Zeph wants to learn: whether the board took it well.";
        "" without a goal.
    """
    return f" What Zeph wants to learn: {goal.rstrip('.')}." if goal else ""


def describe_what_was_asked(curiosity: Curiosity) -> str:
    """Write a Curiosity asked earlier with what Zeph wants to learn and its guess.

    Args:
        curiosity: The Curiosity.

    Returns:
        Its question, then its goal, or its why when it has no goal, and its
        guess, if any.
    """
    goal_or_why = (
        describe_goal(curiosity.goal) if curiosity.goal else f" Why: {curiosity.why}"
    )
    return f"{curiosity.question}{goal_or_why}{describe_guess_of(curiosity)}"


def describe_following_up(due: DueCuriosities) -> str:
    """Write the Curiosity Zeph is following up, as the Casual Planner reads it.

    Args:
        due: The Curiosities read for this reply, with the one followed up.

    Returns:
        The Curiosity with its goal, guess and how they've taken it so far,
        then the rules for following up, after a blank line; while it may
        not be followed up, only the ask to say how they've taken it; "" if
        Zeph is following none up.
    """
    curiosity = due.following_up
    if curiosity is None:
        return ""
    taken = (
        REACTION_WORDS[curiosity.reaction] if curiosity.reaction else "not known yet"
    )
    rules = FOLLOW_UP_RULES if due.may_follow_up else NOT_NOW_RULES
    return (
        f"\n\n{FOLLOW_UP_HEADER}: {describe_what_was_asked(curiosity)}"
        f" How they've taken it so far: {taken}. {rules}"
    )


def format_follow_up_for_reply(curiosity: Curiosity | None) -> str:
    """Write the reply's section on following up a Curiosity asked earlier.

    Args:
        curiosity: The Curiosity the reply follows up; None when it follows
            none up.

    Returns:
        The section, with what Zeph wants to learn and its guess, if any;
        "" without one.
    """
    if curiosity is None:
        return ""
    return (
        f"{FOLLOW_UP_FOR_REPLY}\n- What you asked: {describe_what_was_asked(curiosity)}"
    )


def format_curiosity_sections_for_reply(
    chosen: Sequence[CuriosityToRaise],
    need: Need,
    also_asks_why: bool,
    followed_up: Curiosity | None,
) -> str:
    """Write the reply's sections on the Curiosity to ask and the one to follow up.

    Args:
        chosen: The Curiosities the Casual Planner chose to ask.
        need: The Need the reply follows.
        also_asks_why: Whether the reply also asks why they feel as they do.
        followed_up: The Curiosity the reply follows up; None for none.

    Returns:
        The sections that apply, a blank line apart; "" if neither does.
    """
    sections = [
        format_curiosities_for_reply(chosen, need, also_asks_why),
        format_follow_up_for_reply(followed_up),
    ]
    return "\n\n".join(section for section in sections if section)


def describe_last_day(not_after: date | None, today: date) -> str:
    """Say when the last day to ask a Curiosity is.

    Args:
        not_after: Its last day to ask; None for none.
        today: Today, in the User's time zone.

    Returns:
        E.g. " Last day to ask: today.", "tomorrow" or "in 4 days"; "" when
        it has no last day.
    """
    if not_after is None:
        return ""
    days_left = (not_after - today).days
    when = {0: "today", 1: "tomorrow"}.get(days_left, f"in {days_left} days")
    return f" Last day to ask: {when}."


def describe_weight(curiosity: Curiosity, today: date) -> str:
    """Write what the Casual Planner weighs a due Curiosity by.

    Args:
        curiosity: The Curiosity.
        today: Today, in the User's time zone.

    Returns:
        Its last day to ask, if any, and how many times it was tried, e.g.
        " Last day to ask: today. Tried 1 time."
    """
    times = "time" if curiosity.times_raised == 1 else "times"
    return (
        f"{describe_last_day(curiosity.not_after, today)} "
        f"Tried {curiosity.times_raised} {times}."
    )


def describe_purpose_and_target(
    curiosity: Curiosity, area_names: Mapping[LifeArea, str]
) -> str:
    """Say why a due Curiosity is asked and what it targets, for the Casual Planner.

    Args:
        curiosity: The Curiosity.
        area_names: Each life area's name.

    Returns:
        E.g. " Purpose: Life Map (work: Work and career)."; "" for any
        other.
    """
    if curiosity.purpose == CuriosityPurpose.LIFE_MAP and curiosity.life_area:
        area = curiosity.life_area
        return f" Purpose: Life Map ({area.value}: {area_names.get(area, area.value)})."
    return ""


def describe_long_wait(chats_waited: int | None) -> str:
    """Tell the Casual Planner a Life Map Curiosity has waited long enough.

    Args:
        chats_waited: How many Conversations it waited through; None when
            it hasn't waited long enough.

    Returns:
        E.g. " Has waited 3 chats: ask it at the first free Opening."; ""
        when it hasn't.
    """
    if chats_waited is None:
        return ""
    return f" Has waited {chats_waited} chats: ask it at the first free Opening."


def waited_long_first(
    due: Sequence[Curiosity], chats_waited: Mapping[UUID, int]
) -> list[NumberedCuriosity]:
    """Number the due Curiosities, those that waited long enough first.

    Args:
        due: The due Curiosities, most to weigh first.
        chats_waited: How many Conversations each Life Map Curiosity that
            waited long enough waited through, by its ID.

    Returns:
        The Curiosities numbered from 1: first those that waited long
        enough, then the rest, each group in the order given.
    """
    waited_long = [curiosity for curiosity in due if curiosity.id in chats_waited]
    the_rest = [curiosity for curiosity in due if curiosity.id not in chats_waited]
    ordered = [*waited_long, *the_rest]
    return [
        NumberedCuriosity(number, curiosity, chats_waited.get(curiosity.id))
        for number, curiosity in enumerate(ordered, start=1)
    ]


def describe_due_curiosities(
    due: DueCuriosities,
    time_zone: str | None,
    today: date,
    area_names: Mapping[LifeArea, str] | None = None,
) -> str:
    """Write the due Curiosities as the Casual Planner model reads them.

    Args:
        due: The Curiosities it may bring up, and how many it still may.
        time_zone: The User's IANA time zone, for when each was saved.
        today: Today, in the User's time zone, for each one's last day.
        area_names: Each life area's name; None to name each by its key.

    Returns:
        One line per Curiosity, with what Zeph wants to learn, its purpose
        and target and its guess if it has them, its last day to ask and
        tries, and the day and time it was saved; "None." if none is
        offered. How many may be asked is left out: code caps it quietly.
    """
    names = area_names or {}
    lines = [
        f"[{item.number}] {item.curiosity.question} Why: {item.curiosity.why}"
        f"{describe_goal(item.curiosity.goal)}"
        f"{describe_asked_before(item.curiosity.outcome)} "
        f"Aim: {AIM_WORDS[item.curiosity.aim]}. "
        f"Sensitivity: {item.curiosity.sensitivity.value}."
        f"{describe_guess_of(item.curiosity)}"
        f"{describe_purpose_and_target(item.curiosity, names)}"
        f"{describe_weight(item.curiosity, today)} "
        f"Saved {format_moment(item.curiosity.created_at, time_zone)}."
        f"{describe_long_wait(item.chats_waited)}"
        for item in due.offered
    ]
    return "\n".join(lines) or "None."


def list_dropped_topics(asked_to_drop: Sequence[Curiosity]) -> str:
    """List the topics a User asked Zeph to drop, one per line.

    Args:
        asked_to_drop: The Curiosities they asked Zeph to drop.

    Returns:
        E.g. "- How did the big presentation go?"; "" if there are none.
    """
    return "\n".join(f"- {curiosity.question}" for curiosity in asked_to_drop)


def describe_dropped_topics(due: DueCuriosities) -> str:
    """Write the topics the User asked to drop as the Casual Planner model reads them.

    Args:
        due: The Curiosities read for this reply, with those they asked to
            drop.

    Returns:
        The rule and the topics, after a blank line; "" if they dropped none.
    """
    if not due.asked_to_drop:
        return ""
    return f"\n\n{DROPPED_TOPICS_HEADER}\n{list_dropped_topics(due.asked_to_drop)}"


def describe_promised_topic(due: DueCuriosities) -> str:
    """Write the waiting Promised Topic as the Casual Planner model reads it.

    Args:
        due: The Curiosities read for this reply, with the Promised Topic
            code puts in the plan.

    Returns:
        The topic with its why and goal, and the only things the plan may
        do with it, after a blank line; "" when none waits.
    """
    promised = due.promised
    if promised is None:
        return ""
    topic = f"{promised.question} Why: {promised.why}{describe_goal(promised.goal)}"
    return f"\n\n{PROMISED_TOPIC_FOR_CASUAL_PLANNER.format(topic=topic)}"


def format_dropped_topics_for_reply(due: DueCuriosities) -> str:
    """Write the reply's section on the topics the User asked to drop.

    Args:
        due: The Curiosities read for this reply, with those they asked to
            drop.

    Returns:
        The section, one of the User's boundaries; "" if they dropped none.
    """
    if not due.asked_to_drop:
        return ""
    return f"{DROPPED_TOPICS_FOR_REPLY}\n{list_dropped_topics(due.asked_to_drop)}"


def describe_reply_for_asked_check(
    question: str, reply_parts: Sequence[str], goal: str | None = None
) -> str:
    """Write what the asked check is given: the question, its goal and the reply.

    Args:
        question: What the reply was meant to ask.
        reply_parts: The reply's texts, in order.
        goal: What Zeph wants to learn by asking it; None for one without.

    Returns:
        The question, what Zeph wants to learn if there is a goal, then the
        reply.
    """
    reply = "\n".join(reply_parts)
    goal_line = f"\nWhat Zeph wants to learn by asking it: {goal}" if goal else ""
    return (
        f"What the reply was meant to ask: {question}{goal_line}\n\nThe reply:\n{reply}"
    )


def read_asked_answer(answer: str) -> bool:
    """Read the asked check's yes or no.

    Args:
        answer: The model's answer.

    Returns:
        False only for an answer whose first word is "no", in any case; any
        other answer counts as asked, like a failed check, so a User is
        never asked the same thing twice because an answer couldn't be read.
    """
    words = re.findall(r"[a-z]+", answer.lower())
    return not words or words[0] != "no"


def describe_curiosity_treatments(needs: Sequence[Need]) -> str:
    """Write how each Need treats Curiosities, as the Casual Planner model reads it.

    Args:
        needs: Every Need, in order.

    Returns:
        One line per Need, e.g. "- Be heard: never: ask none".
    """
    return "\n".join(
        f"- {need.name}: {TREATMENT_WORDS[need.curiosities]}" for need in needs
    )


def offered_under(need: Need, due: DueCuriosities) -> DueCuriosities:
    """Keep the due Curiosities the picked Need lets the reply ask.

    Args:
        need: The Need the reply follows.
        due: The Curiosities whose day has come.

    Returns:
        The same Curiosities; none when the Need never asks one. A Need that
        tests the water keeps them all, however many this Conversation
        already raised: it only sets how lightly one is asked.
    """
    if need.curiosities == CuriosityTreatment.NEVER:
        return replace(due, offered=())
    return due


def why_none_asked(
    need: Need,
    due: DueCuriosities,
    chosen: Sequence[CuriosityToRaise],
    reason: str,
) -> str:
    """Work out the reason to save when a reply asks no Curiosity.

    Args:
        need: The Need the reply follows.
        due: The Curiosities it could ask under that Need.
        chosen: The Curiosities it asks.
        reason: The reason the Casual Plan gave; "" if it gave none.

    Returns:
        The reason, when the Need asks by default, one was offered and none
        is asked; "" otherwise.
    """
    owes_a_reason = (
        need.curiosities == CuriosityTreatment.ASK_BY_DEFAULT
        and bool(due.offered)
        and not chosen
    )
    if not owes_a_reason:
        return ""
    return reason or NO_REASON_GIVEN


def format_curiosities_for_reply(
    chosen: Sequence[CuriosityToRaise], need: Need, also_asks_why: bool
) -> str:
    """Write the reply's section on the Curiosity it is to ask.

    Args:
        chosen: The Curiosities the Casual Planner chose, and how.
        need: The Need the reply follows; one that tests the water asks it
            lightly, as something they can let pass.
        also_asks_why: Whether the reply also asks why they feel as they do;
            then it is told to ask that first and this after it.

    Returns:
        The section, with what Zeph wants to learn and each one's guess to
        check if it has them, and a note that more than one question is
        fine when the reply asks more than one; "" if none was chosen. A
        Promised Topic, or a Lead carried over from an earlier chat, is
        raised with a gentle bridge back to it.
    """
    if not chosen:
        return ""
    lines = [
        f"- {item.question} {HOW_TO_RAISE_WORDS[item.how]} Why you wonder: "
        f"{item.why}{describe_goal(item.goal)}"
        f"{describe_asked_before(item.outcome)}"
        f"{describe_guess(item.guess, item.how_sure, item.guess_kind)}"
        for item in chosen
    ]
    carried_lead = next((item for item in chosen if item.lead), None)
    if any(item.promised for item in chosen):
        section = f"{PROMISED_TOPIC_FOR_REPLY}:\n" + "\n".join(lines)
    elif carried_lead is not None:
        header = LEAD_CARRIED_FOR_REPLY.format(moment=carried_lead.moment)
        section = f"{header}:\n" + "\n".join(lines)
    else:
        how_to_ask = (
            "Ask them this lightly, in passing, as something they can let go"
            if need.curiosities == CuriosityTreatment.TEST_THE_WATER
            else "Ask them this in this reply, the way a friend would"
        )
        section = (
            f"{how_to_ask}. It is part of the plan, not an extra to leave out:\n"
            + "\n".join(lines)
        )
    notes = [
        *([ASK_WHY_FIRST_NOTE] if also_asks_why else []),
        *([MORE_THAN_ONE_QUESTION_NOTE] if len(chosen) + also_asks_why > 1 else []),
    ]
    return "\n".join([section, *notes])


class CuriosityRaiser:
    """Offers the Casual Plan the Curiosities whose day has come.

    It lists the User's waiting Curiosities whose "not before" day has come
    in their time zone, until the Conversation has raised as many as Admins
    allow, never while they are overwhelmed or after brush-offs in a row in
    the Conversation, with no fixed gap between them,
    with every topic they asked Zeph to drop. Once a reply is sent, a small
    model call checks whether it really asked each Curiosity the Casual Plan
    picked, and only those are marked raised. It also saves how the User
    took the last one, as the Casual Planner read it.
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
    ) -> None:
        """Set up the raiser.

        Args:
            repositories: Where Curiosities are stored.
            chat_model: Makes the asked check and records the tokens used.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock

    def due(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        overwhelmed: bool,
    ) -> DueCuriosities:
        """List the Curiosities the Casual Planner may bring up now.

        Args:
            snapshot: The User being answered.
            conversation_id: The Conversation the Message is in.
            overwhelmed: Whether the Understanding found them overwhelmed.

        Returns:
            The due Curiosities, most to weigh first (`due_curiosity_sort_key`); none
            when Curiosities doesn't work for the User, they are overwhelmed,
            the Conversation raised as many as it may, or Zeph backed off
            for the rest of it after brush-offs in a row. A Life Map one
            that waited the Admin-set number of Conversations goes first. A
            Curiosity a Learning Aim of this Conversation marked learned is
            never among them, nor followed up. The one
            Zeph is following up in this Conversation, if any, and the
            topics they asked to drop are always there; while they are
            overwhelmed it may not be followed up. A Promised Topic whose
            time has come is there unless they are overwhelmed or this
            Conversation already raised one: it skips backing off and the
            per-Conversation limit. So does a Lead carried over from an
            earlier chat (`lead_to_raise`).
        """
        store = self._repositories.curiosities
        asked_to_drop = tuple(store.list_asked_to_drop(snapshot.user.id))
        if not snapshot.works(Feature.CURIOSITIES):
            return replace(NO_DUE_CURIOSITIES, asked_to_drop=asked_to_drop)
        per_conversation = snapshot.settings.get(CURIOSITIES_PER_CONVERSATION)
        raised_here = store.list_raised_in(conversation_id)
        casual_plans = self._repositories.casual_plans.list_for_conversation(
            conversation_id
        )
        learned_here = learned_curiosity_ids(casual_plans)
        newest_here = raised_here[-1] if raised_here else None
        all_waiting = store.list_waiting(snapshot.user.id)
        promised = (
            None
            if overwhelmed
            else promised_topic_to_raise(all_waiting, raised_here, snapshot.local_now)
        )
        lead_set_here = any(
            is_own_lead_aim(casual_plan.form.learning_aim)
            for casual_plan in casual_plans
        )
        due_here = DueCuriosities(
            offered=(),
            raised_here=len(raised_here),
            per_conversation=per_conversation,
            per_reply=snapshot.settings.get(CURIOSITIES_PER_REPLY),
            following_up=(
                newest_here
                if newest_here is not None
                and newest_here.reaction not in BRUSH_OFFS
                and newest_here.id not in learned_here
                else None
            ),
            asked_to_drop=asked_to_drop,
            may_follow_up=not overwhelmed,
            promised=promised,
            lead=(
                None
                if overwhelmed
                else lead_to_raise(all_waiting, raised_here, lead_set_here)
            ),
            promised_topic_takes_the_push=promised is not None
            or any(curiosity.promised for curiosity in raised_here),
            lead_opened_by_check_in=(
                None
                if overwhelmed
                else lead_opened_by_check_in(raised_here, casual_plans)
            ),
        )
        if (
            overwhelmed
            or len(raised_here) >= per_conversation
            or not self._may_offer(snapshot, conversation_id)
        ):
            return due_here
        waiting = [
            curiosity
            for curiosity in due_curiosities(all_waiting, snapshot)
            if curiosity.id not in learned_here
        ]
        chats_waited = self._chats_waited_long(snapshot, conversation_id, waiting)
        return replace(
            due_here, offered=tuple(waited_long_first(waiting, chats_waited))
        )

    def _may_offer(self, snapshot: UserSnapshot, conversation_id: UUID) -> bool:
        """Check that Zeph hasn't backed off for the rest of this Conversation.

        Args:
            snapshot: The User being answered.
            conversation_id: The Conversation the Message is in.

        Returns:
            False when the Admin-set number of Curiosities were brushed off
            in a row, the last of them in this Conversation.
        """
        recently_raised = self._repositories.curiosities.list_recently_raised(
            snapshot.user.id, RAISED_FOR_BACKING_OFF
        )
        return may_offer_curiosity(
            recently_raised,
            conversation_id,
            snapshot.settings.get(CURIOSITY_BRUSH_OFFS_TO_BACK_OFF),
        )

    def _chats_waited_long(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        waiting: Sequence[Curiosity],
    ) -> dict[UUID, int]:
        """Find the Life Map Curiosities that waited long enough to go first.

        One count query per waiting Life Map Curiosity: code keeps one per
        User, plus any a Life Map Learning Aim left behind. Every
        Conversation started since counts, also one where it couldn't be
        asked.

        Args:
            snapshot: The User being answered.
            conversation_id: The Conversation the Message is in, which
                doesn't count as waited through.
            waiting: The User's due Curiosities.

        Returns:
            How many Conversations each one waited through, for those that
            reached the Admin-set number; the others are left out.
        """
        chats_to_wait = snapshot.settings.get(LIFE_MAP_CHATS_TO_WAIT)
        waited = {
            curiosity.id: self._repositories.conversations.count_started_since(
                snapshot.user.id, waiting_since(curiosity), conversation_id
            )
            for curiosity in waiting
            if curiosity.purpose == CuriosityPurpose.LIFE_MAP
        }
        return {
            curiosity_id: chats
            for curiosity_id, chats in waited.items()
            if chats >= chats_to_wait
        }

    def record_reaction(
        self, due: DueCuriosities, reaction: ThreadReaction | None
    ) -> None:
        """Save how the User has taken the Curiosity Zeph is following up.

        Each Casual Planner reads it again, so a later reply can find a brush-off
        after Zeph followed up. The Conversation-end step judges it again
        from the whole Conversation.

        Args:
            due: The Curiosities offered to this reply, with the one followed
                up.
            reaction: How the Casual Planner read they have taken it; None if it
                couldn't tell.
        """
        if due.following_up is None or reaction is None:
            return
        self._repositories.curiosities.save_changes(
            CuriosityChanges(
                added=[], updated=[], reactions={due.following_up.id: reaction}
            )
        )

    def mark_asked(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        picked: Sequence[CuriosityToRaise],
        reply_parts: Sequence[str],
    ) -> list[CuriosityToRaise]:
        """Mark raised the picked Curiosities the reply just sent really asked.

        One the reply left out stays waiting, so it can be offered again
        and is never read as brushed off.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation the reply was sent in.
            picked: The Curiosities the Casual Planner chose to bring up.
            reply_parts: The reply's texts, in order.

        Returns:
            The Curiosities the reply asked.
        """
        asked = [
            item
            for item in picked
            if self._was_asked(snapshot, item.question, reply_parts, item.goal)
        ]
        now = self._clock.now()
        asked_ids = [item.curiosity_id for item in asked]
        self._repositories.curiosities.mark_raised(asked_ids, conversation_id, now)
        return asked

    def settle_promised_topic(
        self,
        due: DueCuriosities,
        choice: PromisedTopicChoice | None,
        conversation_id: UUID,
    ) -> None:
        """Keep what a sent reply's plan said of the waiting Promised Topic.

        One the reply raised is marked by `mark_asked`, and one held for
        something urgent stays waiting for the next calm moment.

        Args:
            due: The Curiosities offered to the reply, with the Promised
                Topic.
            choice: What the plan did with it; None when none waited.
            conversation_id: The Conversation the reply was sent in.
        """
        promised = due.promised
        if promised is None or choice not in {
            PromisedTopicChoice.THEY_RAISED_IT,
            PromisedTopicChoice.NOT_TODAY,
        }:
            return
        store = self._repositories.curiosities
        store.mark_raised([promised.id], conversation_id, self._clock.now())
        if choice == PromisedTopicChoice.NOT_TODAY:
            store.save_changes(
                CuriosityChanges(
                    added=[],
                    updated=[],
                    reactions={promised.id: ThreadReaction.BRUSHED_OFF},
                )
            )

    def lead_of_chat(
        self, due: DueCuriosities, conversation_id: UUID
    ) -> ChatLead | None:
        """Work out where a Conversation's Lead stands right now.

        Args:
            due: The Curiosities read for this reply, with the carried-over
                Lead it may raise.
            conversation_id: The Conversation the Message is in.

        Returns:
            The chat's Lead (`chat_lead`); None when it has none.
        """
        return chat_lead(
            self._repositories.casual_plans.list_for_conversation(conversation_id),
            due.lead,
            due.promised_topic_takes_the_push,
            due.lead_opened_by_check_in,
        )

    def settle_lead(
        self,
        due: DueCuriosities,
        choice: LeadChoice | None,
        conversation_id: UUID,
    ) -> None:
        """Keep a brush-off of the carried-over Lead a sent reply was shown.

        One the reply raised is marked by `mark_asked`, and one that waits
        for a listed reason stays waiting.

        Args:
            due: The Curiosities offered to the reply, with the carried-over
                Lead.
            choice: What the plan did with the Lead; None when none was
                open.
            conversation_id: The Conversation the reply was sent in.
        """
        if due.lead is None or choice != LeadChoice.ASKED_TO_STOP:
            return
        store = self._repositories.curiosities
        store.mark_raised([due.lead.id], conversation_id, self._clock.now())
        store.save_changes(
            CuriosityChanges(
                added=[],
                updated=[],
                reactions={due.lead.id: ThreadReaction.BRUSHED_OFF},
            )
        )

    def _was_asked(
        self,
        snapshot: UserSnapshot,
        question: str,
        reply_parts: Sequence[str],
        goal: str | None = None,
    ) -> bool:
        """Ask a small model call whether the reply asked a picked Curiosity.

        It uses the Check-in model, without thinking unless that model
        always thinks. It never raises: a failed call, or an answer that
        can't be read, counts as asked, so a User is never asked the same
        thing twice because a check failed.

        Args:
            snapshot: The User the reply went to.
            question: What the reply was meant to ask.
            reply_parts: The reply's texts, in order.
            goal: What Zeph wants to learn by asking it; a reply that asks
                toward it from another angle counts as asking it.

        Returns:
            True if the reply asked it.
        """
        model = snapshot.settings.get(CHECK_IN_MODEL)
        try:
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.CURIOSITY_ASKED_CHECK,
                model=model,
                thinking=thinking_for_model(snapshot.settings, model, wanted=False),
                instructions=ASKED_CHECK_PROMPT,
                history=[
                    ChatLine(
                        role=ChatRole.USER,
                        text=describe_reply_for_asked_check(
                            question, reply_parts, goal
                        ),
                    )
                ],
            )
        except Exception:
            logger.exception("The asked check failed; counting the Curiosity as asked")
            return True
        return read_asked_answer(answer)


@dataclass(frozen=True)
class CuriosityKeepingContext:
    """What the Curiosities the keeping model wrote are checked against.

    Attributes:
        user_id: The User they are about.
        now: When the changes are made.
        today: The day it is for the User, in their time zone.
        ask_by_days: How long after the later of today and its "not before"
            day a Curiosity may be asked when the model gives no "ask by" day.
        wait_again: How long a Curiosity partly or not learned waits before
            it is due again, for the User's directness.
        known: The waiting Curiosities and those raised in this
            Conversation, by the number the model was shown.
        raised_here: The IDs of those raised in this Conversation.
        items: The User's Memory Items, by number.
        threads: The Life Threads the model was shown, by number.
        aims: The Learning Aims held in the Conversation, each as it last
            stood, by the number the model was shown; "engaging" ones are
            left out.
        said_at: When the User last wrote in the Conversation, as their
            clock read; a Promised Topic's "tomorrow" counts from it. None
            counts from midday today.
    """

    user_id: UUID
    now: datetime
    today: date
    ask_by_days: timedelta
    wait_again: timedelta
    known: dict[int, Curiosity]
    raised_here: set[UUID]
    items: dict[int, MemoryItem]
    threads: dict[int, LifeThread]
    aims: Mapping[int, AimAsItLastStood] = field(default_factory=dict)
    said_at: datetime | None = None
    lead_outcomes: Sequence[LeadOutcome] = ()

    @property
    def own_lead_outcome(self) -> LeadOutcome | None:
        """What the Pattern step found for the Lead this Conversation set.

        Returns:
            The outcome of the Lead held only as a Learning Aim; None when
            the Conversation set none, or the Pattern step didn't look.
        """
        return next(
            (item for item in self.lead_outcomes if item.lead.curiosity is None),
            None,
        )

    @property
    def leads_with_too_few_occasions(self) -> frozenset[UUID]:
        """The Lead Curiosities the Pattern step looked at and made no Pattern from.

        Returns:
            Their IDs: code counted fewer than 2 separate Occasions.
        """
        return frozenset(
            item.lead.curiosity.id
            for item in self.lead_outcomes
            if item.lead.curiosity is not None and item.pattern is None
        )

    @property
    def promise_said_at(self) -> datetime:
        """When a promise made in the Conversation counts from.

        Returns:
            When the User last wrote, as their clock read; midday today
            when that isn't known.
        """
        return self.said_at or datetime.combine(self.today, time(hour=12))


def read_curiosity_keeping_answer(answer: str) -> list[Any] | None:
    """Read the Curiosities the keeping model wrote from its JSON answer.

    Text around the JSON object, such as a code fence, is ignored.

    Args:
        answer: The model's answer.

    Returns:
        The Curiosities, as the model wrote them; None if it can't be read.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict) or not isinstance(parsed.get("curiosities"), list):
        return None
    entries: list[Any] = parsed["curiosities"]
    return entries


def read_day(value: Any) -> date | None:
    """Read a day the model wrote as YYYY-MM-DD.

    Args:
        value: The value, e.g. "2026-11-13".

    Returns:
        The day; None if it isn't one.
    """
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def read_sensitivity(value: Any, default: CuriositySensitivity) -> CuriositySensitivity:
    """Read how sensitive the model said a Curiosity is.

    Args:
        value: The value, e.g. "high".
        default: What an odd or missing value reads as.

    Returns:
        The sensitivity.
    """
    if value in {level.value for level in CuriositySensitivity}:
        return CuriositySensitivity(value)
    return default


def read_how_sure(value: Any) -> HowSure:
    """Read how sure the model said it is of a guess.

    Args:
        value: The value, e.g. "medium".

    Returns:
        How sure; an odd or missing value reads as low.
    """
    if value in {level.value for level in HowSure}:
        return HowSure(value)
    return HowSure.LOW


def read_guess_kind(entry: dict[str, Any], guess: str | None) -> GuessKind:
    """Read the kind of guess the model gave a new Curiosity.

    Args:
        entry: The Curiosity, as the model wrote it.
        guess: Its guess; None for one without.

    Returns:
        "none" without a guess; "open" for a guess about how they act,
        including the old "pattern" kind; otherwise "fact", also for a
        missing or odd value.
    """
    if guess is None:
        return GuessKind.NONE
    if entry.get("guess_kind") in {GuessKind.OPEN.value, "pattern"}:
        return GuessKind.OPEN
    return GuessKind.FACT


def read_outcome(value: Any) -> CuriosityOutcome | None:
    """Read what the model said came of asking a Curiosity.

    Args:
        value: The value, e.g. "partly".

    Returns:
        The outcome; None if it names none.
    """
    if value in {outcome.value for outcome in CuriosityOutcome}:
        return CuriosityOutcome(value)
    return None


def read_guess_result(value: Any) -> GuessResult | None:
    """Read whether the model said a Curiosity's guess held.

    Args:
        value: The value, e.g. "confirmed".

    Returns:
        The result; None if it names none.
    """
    if value in {result.value for result in GuessResult}:
        return GuessResult(value)
    return None


def read_aim(entry: dict[str, Any]) -> CuriosityAim | None:
    """Read the aim the model gave a new Curiosity.

    One that holds a guess aims at checking it, whatever the model wrote.
    The aims only code writes, and the Learning Aim one, are never the
    model's to give.

    Args:
        entry: The Curiosity, as the model wrote it.

    Returns:
        The aim; None if it names none of the model's aims, or says "guess"
        with no guess.
    """
    if read_text(entry, "guess"):
        return CuriosityAim.GUESS
    value = entry.get("aim")
    aims_without_a_guess = [
        aim.value
        for aim in CuriosityAim
        if aim != CuriosityAim.GUESS and aim not in AIMS_THE_KEEPING_MODEL_NEVER_GIVES
    ]
    return CuriosityAim(value) if value in aims_without_a_guess else None


def read_number(entry: dict[str, Any], key: str) -> int | None:
    """Read a number the model wrote for something it was shown.

    Args:
        entry: The Curiosity, as the model wrote it.
        key: The field's name, e.g. "memory_item".

    Returns:
        The number; None if it isn't a whole number.
    """
    value = entry.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def plan_ask_by(
    given: Any, not_before: date | None, today: date, ask_by_days: timedelta
) -> date:
    """Work out the last day a Curiosity may be asked.

    Args:
        given: The "ask by" day the model wrote, as YYYY-MM-DD; None if it
            wrote none.
        not_before: The first day it may be asked; None for any day.
        today: The day it is saved or changed, in the User's time zone.
        ask_by_days: How long it may be asked when the model gives no day.

    Returns:
        The model's day when it can be read and is no earlier than the later
        of today and "not before"; otherwise that later day plus the days
        given.
    """
    earliest = max(today, not_before) if not_before else today
    model_day = read_day(given)
    if model_day is not None and model_day >= earliest:
        return model_day
    return earliest + ask_by_days


def plan_new_curiosity(
    entry: dict[str, Any], context: CuriosityKeepingContext
) -> Curiosity | None:
    """Turn a new Curiosity the model wrote into one to save.

    Args:
        entry: The Curiosity, as the model wrote it.
        context: What it is checked against.

    Returns:
        The Curiosity, with its goal, purpose Life Map and the life area it
        names; a guess also with its kind, how sure the model is and the
        missing point it fills. It has an "ask by" day: the model's, or the default
        when it gave none or one that can't be used. None if it has no
        question, no aim or a "not before" day that can't be read. An
        unknown Memory Item, Thread or life area is left out, so a
        Curiosity missing its goal or target is checked out later
        (`keep_only_purposeful`). One the model marks promised is a
        Promised Topic (`keep_promise`), looking back when it names no
        aim.
    """
    question = read_text(entry, "ask")
    promised = entry.get("promised") is True
    aim = read_aim(entry) or (CuriosityAim.LOOK_BACK if promised else None)
    not_before_given = entry.get("not_before")
    not_before = read_day(not_before_given)
    if (
        question is None
        or aim is None
        or (not_before_given is not None and not_before is None)
    ):
        return None
    item = context.items.get(read_number(entry, "memory_item") or 0)
    thread = context.threads.get(read_number(entry, "thread") or 0)
    guess = read_text(entry, "guess")
    new = Curiosity(
        id=uuid4(),
        user_id=context.user_id,
        question=question,
        why=read_text(entry, "why") or "",
        not_before=not_before,
        not_after=plan_ask_by(
            entry.get("not_after"), not_before, context.today, context.ask_by_days
        ),
        sensitivity=read_sensitivity(
            entry.get("sensitivity"), CuriositySensitivity.LOW
        ),
        state=CuriosityState.WAITING,
        created_at=context.now,
        aim=aim,
        source_memory_item_id=item.id if item else None,
        source_life_thread_id=thread.id if thread else None,
        guess=guess,
        how_sure=read_how_sure(entry.get("how_sure")) if guess else None,
        goal=read_text(entry, "goal"),
        guess_kind=read_guess_kind(entry, guess),
        purpose=CuriosityPurpose.LIFE_MAP,
        life_area=read_life_area(entry.get("area")),
        missing_point=read_text(entry, "missing_point") if guess else None,
    )
    return keep_promise(new, entry, context.promise_said_at)


def plan_judged_curiosity(
    entry: dict[str, Any],
    existing: Curiosity,
    reaction: ThreadReaction | None,
    context: CuriosityKeepingContext,
) -> Curiosity | None:
    """Apply the outcome the model judged for a Curiosity raised in the Conversation.

    Args:
        entry: What it wrote, e.g. {"curiosity": 1, "outcome": "partly"}.
        existing: The raised Curiosity.
        reaction: How the User took it: what the model wrote, else what the
            Casual Plan saved; None if neither is known.
        context: Today, the default number of days it may be asked and the
            wait before it is due again.

    Returns:
        It with its outcome and guess result, and where it now stands: still
        raised after a brush-off or an ask to drop; closed once learned;
        waiting and due again at once after a change of subject; otherwise
        waiting and due again after the wait. None when the model judged no
        outcome.
    """
    outcome = read_outcome(entry.get("outcome"))
    if outcome is None:
        return None
    judged = replace(
        existing,
        outcome=outcome,
        guess_result=read_guess_result(entry.get("guess_result"))
        if existing.guess
        else None,
    )
    if reaction in BRUSH_OFFS:
        return judged
    if outcome == CuriosityOutcome.LEARNED:
        return replace(judged, state=CuriosityState.CLOSED)
    not_before = (
        None
        if reaction == ThreadReaction.CHANGED_SUBJECT
        else context.today + context.wait_again
    )
    return replace(
        judged,
        state=CuriosityState.WAITING,
        not_before=not_before,
        not_after=plan_ask_by(None, not_before, context.today, context.ask_by_days),
    )


def plan_waiting_change(
    entry: dict[str, Any], existing: Curiosity, context: CuriosityKeepingContext
) -> Curiosity:
    """Apply what the model wrote about a waiting Curiosity.

    Args:
        entry: What it wrote, e.g. {"curiosity": 2, "close": true}.
        existing: The waiting Curiosity.
        context: Today and the default number of days it may be asked.

    Returns:
        It closed, or with its new details; a "not before" day that can't be
        read keeps the old one. Its "ask by" day is worked out again when
        the model gives a readable one or moves "not before"; otherwise it
        is kept. One the model marks promised becomes a Promised Topic
        (`keep_promise`).
    """
    if entry.get("close") is True:
        return replace(existing, state=CuriosityState.CLOSED)
    not_before = existing.not_before
    if "not_before" in entry:
        given = entry["not_before"]
        not_before = None if given is None else read_day(given) or not_before
    not_after = existing.not_after
    if (
        read_day(entry.get("not_after")) is not None
        or not_before != existing.not_before
    ):
        not_after = plan_ask_by(
            entry.get("not_after"), not_before, context.today, context.ask_by_days
        )
    changed = replace(
        existing,
        question=read_text(entry, "ask") or existing.question,
        why=read_text(entry, "why") or existing.why,
        not_before=not_before,
        not_after=not_after,
        sensitivity=read_sensitivity(entry.get("sensitivity"), existing.sensitivity),
    )
    return keep_promise(changed, entry, context.promise_said_at)


def plan_curiosity_changes(
    entries: list[Any], context: CuriosityKeepingContext
) -> CuriosityChanges:
    """Turn the Curiosities the model wrote into changes that are safe to save.

    An entry without a number is a new Curiosity. One with the number of a
    waiting Curiosity changes or closes it, and one with the number of a
    Curiosity raised in this Conversation records how the User took it and
    what came of asking it; a Promised Topic raised in it is settled even
    when the model wrote nothing for it (`settle_promise_raised_here`). One
    about a Formulation is a reaction, read by
    `read_formulation_reactions`, and skipped here. An unknown number, or a
    number already used, is skipped. One with a Learning Aim's number only
    words the Curiosity code writes from that aim; then the aims are applied
    (`plan_curiosities_from_aims`, `apply_learning_aims`).

    Args:
        entries: The Curiosities, as the model wrote them.
        context: What they are checked against.

    Returns:
        The new and changed Curiosities, the reactions and the raised ones
        judged.
    """
    added: list[Curiosity] = []
    updated: list[Curiosity] = []
    judged: list[Curiosity] = []
    reactions: dict[UUID, ThreadReaction] = {}
    used_numbers: set[int] = set()
    for entry in entries:
        if not isinstance(entry, dict) or "learning_aim" in entry:
            continue
        if "formulation" in entry:
            continue
        if "curiosity" not in entry:
            new = plan_new_curiosity(entry, context)
            if new is not None:
                added.append(new)
            continue
        number = read_number(entry, "curiosity")
        existing = context.known.get(number or 0)
        if number is None or existing is None or number in used_numbers:
            continue
        used_numbers.add(number)
        if existing.id in context.raised_here:
            reaction = entry.get("reaction")
            if reaction in {value.value for value in ThreadReaction}:
                reactions[existing.id] = ThreadReaction(reaction)
            taken = reactions.get(existing.id, existing.reaction)
            outcome = plan_judged_curiosity(entry, existing, taken, context)
            settled = settle_promise_raised_here(
                outcome or existing, entry, taken, context
            )
            if outcome is not None or settled != existing or is_lead(existing):
                judged.append(settled)
            continue
        changed = plan_waiting_change(entry, existing, context)
        if changed != existing:
            updated.append(changed)
    judged.extend(
        settle_promise_raised_here(existing, {}, existing.reaction, context)
        for number, existing in context.known.items()
        if existing.id in context.raised_here
        and existing.promised
        and number not in used_numbers
    )
    judged.extend(
        existing
        for number, existing in context.known.items()
        if existing.id in context.raised_here
        and is_lead(existing)
        and not existing.promised
        and number not in used_numbers
    )
    changes = apply_learning_aims(
        CuriosityChanges(
            added=[*added, *plan_curiosities_from_aims(entries, context)],
            updated=updated,
            reactions=reactions,
            judged=judged,
        ),
        context,
    )
    return replace(
        changes,
        judged=[
            settle_lead_raised_here(
                curiosity, changes.reactions, context.leads_with_too_few_occasions
            )
            for curiosity in changes.judged
        ],
    )


def settle_lead_raised_here(
    curiosity: Curiosity,
    reactions: Mapping[UUID, ThreadReaction],
    leads_with_too_few_occasions: frozenset[UUID] = frozenset(),
) -> Curiosity:
    """Apply the Lead rules to a Curiosity raised in the Conversation.

    Args:
        curiosity: The raised Curiosity, as judged so far.
        reactions: How the User took the Curiosities raised in it, as the
            keeping model judged, by Curiosity ID.
        leads_with_too_few_occasions: The Lead Curiosities the Pattern
            step made no Pattern from, by ID.

    Returns:
        A Lead settled by `settle_raised_lead`, on the keeping model's
        reaction or else the one the Casual Plan saved; a Lead that is
        still a Promised Topic, and any other Curiosity, unchanged.
    """
    if not is_lead(curiosity) or curiosity.promised:
        return curiosity
    return settle_raised_lead(
        curiosity,
        reactions.get(curiosity.id, curiosity.reaction),
        curiosity.id in leads_with_too_few_occasions,
    )


def settle_promise_raised_here(
    curiosity: Curiosity,
    entry: dict[str, Any],
    reaction: ThreadReaction | None,
    context: CuriosityKeepingContext,
) -> Curiosity:
    """Apply the Promised Topic rules to a Curiosity raised in the Conversation.

    Args:
        curiosity: The raised Curiosity, as judged so far.
        entry: What the keeping model wrote for it; empty for nothing.
        reaction: How the User took it; None if not known.
        context: Today, the wait before an ordinary Curiosity is asked
            again and when the User last wrote.

    Returns:
        A Promised Topic again when the model marks it promised (they
        asked to come back to it, maybe at a new time); a Promised Topic
        that was raised settled by `settle_raised_promise`; any other
        Curiosity unchanged.
    """
    if entry.get("promised") is True:
        return keep_promise(curiosity, entry, context.promise_said_at)
    if not curiosity.promised:
        return curiosity
    return settle_raised_promise(
        curiosity, reaction, context.today + context.wait_again
    )


def describe_aim_why(aim: LearningAim) -> str:
    """Write why Zeph wonders, for a Curiosity written from a Learning Aim.

    Args:
        aim: The Learning Aim it was written from.

    Returns:
        E.g. "Zeph was trying to understand this when the Conversation
        ended. Learned so far: about 3 months of savings."
    """
    learned = (
        f" Learned so far: {'; '.join(aim.learned_so_far)}."
        if aim.learned_so_far
        else ""
    )
    return f"Zeph was trying to understand this when the Conversation ended.{learned}"


def plan_curiosity_from_aim(
    held: AimAsItLastStood, entry: dict[str, Any], context: CuriosityKeepingContext
) -> Curiosity | None:
    """Write one Curiosity from a Learning Aim that wasn't learned.

    Args:
        held: The aim, as it last stood in the Conversation.
        entry: What the keeping model wrote for it, e.g. {"learning_aim": 1,
            "ask": "...", "why": "..."}; empty when it wrote nothing.
        context: Who it is for, today and the default number of days it may
            be asked.

    Returns:
        A waiting Curiosity, due any day, whose goal is what is still
        missing (the aim itself when nothing is listed), linked to the Life
        Thread the aim came from, with purpose Life Map and the aim's life
        area. None for an aim from a Curiosity or for keeping it engaging,
        one learned, one they brushed off, or one held for natural chat,
        unless the model marks it promised: then it is always written, as
        a Promised Topic (`keep_promise`). One held before purposes has
        none, so it is checked out later (`keep_only_purposeful`). A Lead
        not found becomes a Lead Curiosity, with its moment and the goal
        of one more Occasion, due at the next chat. Code's count of its
        Occasions decides (`own_lead_outcome`): a Lead the Pattern step
        made a Pattern from writes no Lead Curiosity (a promised one is
        written as a plain Promised Topic), and one it counted fewer than
        2 Occasions for is written with the Observations found, even when
        the aim was marked learned.
    """
    aim = held.aim
    promised = entry.get("promised") is True
    lead = is_lead_aim(aim)
    outcome = context.own_lead_outcome if lead else None
    became_pattern = outcome is not None and outcome.pattern is not None
    found_too_few = outcome is not None and outcome.pattern is None
    left_out = (
        (aim.status == LearningAimStatus.LEARNED and not found_too_few)
        or held.brushed_off
        or aim.purpose == LearningAimPurpose.NATURAL_CHAT
        or became_pattern
    )
    if aim.source not in {
        LearningAimSource.CONVERSATION,
        LearningAimSource.THREAD,
    } or (left_out and not promised):
        return None
    stays_a_lead = lead and not became_pattern
    purpose = None if became_pattern else PURPOSE_OF_CURIOSITY_FROM_AIM.get(aim.purpose)
    new = Curiosity(
        id=uuid4(),
        user_id=context.user_id,
        question=read_text(entry, "ask") or aim.aim,
        why=read_text(entry, "why")
        or (
            describe_lead_why(aim.learned_so_far)
            if stays_a_lead
            else describe_aim_why(aim)
        ),
        not_before=None,
        not_after=plan_ask_by(None, None, context.today, context.ask_by_days),
        sensitivity=read_sensitivity(
            entry.get("sensitivity"), CuriositySensitivity.LOW
        ),
        state=CuriosityState.WAITING,
        created_at=context.now,
        aim=CuriosityAim.LEARNING_AIM,
        source_life_thread_id=aim.thread_id,
        goal=LEAD_GOAL if stays_a_lead else "; ".join(aim.still_missing) or aim.aim,
        purpose=purpose,
        life_area=aim.life_area if purpose == CuriosityPurpose.LIFE_MAP else None,
        moment=(aim.moment or aim.aim) if stays_a_lead else None,
        occasion_ids=(
            outcome.occasion_ids if stays_a_lead and outcome is not None else ()
        ),
        lead_chat_day=context.promise_said_at.date() if stays_a_lead else None,
    )
    return keep_promise(new, entry, context.promise_said_at)


def plan_curiosities_from_aims(
    entries: list[Any], context: CuriosityKeepingContext
) -> list[Curiosity]:
    """Write a Curiosity for each unlearned aim from the conversation or a Thread.

    Args:
        entries: Everything the keeping model wrote; those with a Learning
            Aim's number give the Curiosity's words.
        context: The aims, by number, and what the Curiosities are checked
            against.

    Returns:
        The new Curiosities, one per aim at most.
    """
    entry_by_aim_number: dict[int, dict[str, Any]] = {}
    for entry in entries:
        number = read_number(entry, "learning_aim") if isinstance(entry, dict) else None
        if number is not None and number not in entry_by_aim_number:
            entry_by_aim_number[number] = entry
    planned = [
        plan_curiosity_from_aim(held, entry_by_aim_number.get(number, {}), context)
        for number, held in context.aims.items()
    ]
    return [curiosity for curiosity in planned if curiosity is not None]


def apply_learning_aims(
    changes: CuriosityChanges, context: CuriosityKeepingContext
) -> CuriosityChanges:
    """Apply what the Learning Aims learned to the Curiosities they came from.

    A waiting Curiosity an aim learned is closed. One an aim didn't fully
    learn has its goal narrowed to what is still missing, so the next try
    asks only what's left; one asked in this Conversation only when the
    keeping model judged it partly or not learned. Nothing changes for one
    they brushed off.

    Args:
        changes: The changes the keeping model asked for.
        context: The aims and the Curiosities they may point at.

    Returns:
        The changes, with the aims applied.
    """
    known_by_id = {curiosity.id: curiosity for curiosity in context.known.values()}
    updated = {curiosity.id: curiosity for curiosity in changes.updated}
    judged = {curiosity.id: curiosity for curiosity in changes.judged}
    for held in context.aims.values():
        aim = held.aim
        existing = known_by_id.get(aim.curiosity_id) if aim.curiosity_id else None
        if existing is None or held.brushed_off:
            continue
        still_missing = "; ".join(aim.still_missing)
        if existing.id in context.raised_here:
            outcome = judged.get(existing.id)
            if (
                outcome is not None
                and outcome.state == CuriosityState.WAITING
                and still_missing
            ):
                judged[existing.id] = replace(outcome, goal=still_missing)
            continue
        current = updated.get(existing.id, existing)
        if current.state != CuriosityState.WAITING:
            continue
        if aim.status == LearningAimStatus.LEARNED:
            updated[existing.id] = replace(current, state=CuriosityState.CLOSED)
        elif still_missing:
            updated[existing.id] = replace(current, goal=still_missing)
    return replace(
        changes, updated=list(updated.values()), judged=list(judged.values())
    )


def describe_curiosity_keeping_shape(
    changes: CuriosityChanges, context: CuriosityKeepingContext
) -> CuriosityKeepingShape:
    """Count what a Conversation end's Curiosity keeping did with the aims.

    Args:
        changes: The changes to be saved.
        context: The Learning Aims Zeph held in the Conversation.

    Returns:
        How many new Curiosities were written from Learning Aims, and how
        many aims not learned were skipped because the User brushed them
        off.
    """
    return CuriosityKeepingShape(
        written_from_aims=sum(
            1
            for curiosity in changes.added
            if curiosity.aim == CuriosityAim.LEARNING_AIM
        ),
        skipped_as_brushed_off=sum(
            1
            for held in context.aims.values()
            if held.brushed_off and held.aim.status != LearningAimStatus.LEARNED
        ),
    )


def close_oldest_over_limit(
    changes: CuriosityChanges, waiting: Sequence[Curiosity], limit: int
) -> CuriosityChanges:
    """Close the oldest waiting Curiosities so no more than the limit wait.

    Args:
        changes: The changes the model asked for.
        waiting: The User's waiting Curiosities before them, oldest first.
        limit: The most that may wait at once.

    Returns:
        The changes, closing the oldest still waiting; if the new ones alone
        are over the limit, only the newest of them are added. A waiting
        Promised Topic is never closed for room.
    """
    updated = {curiosity.id: curiosity for curiosity in changes.updated}
    still_waiting = [
        updated.get(curiosity.id, curiosity)
        for curiosity in waiting
        if updated.get(curiosity.id, curiosity).state == CuriosityState.WAITING
    ]
    over = len(still_waiting) + len(changes.added) - limit
    if over <= 0:
        return changes
    may_close = [
        curiosity
        for curiosity in still_waiting
        if not curiosity.promised and not is_lead(curiosity)
    ]
    for curiosity in may_close[:over]:
        updated[curiosity.id] = replace(curiosity, state=CuriosityState.CLOSED)
    added_over = max(over - len(still_waiting), 0)
    return replace(
        changes, added=changes.added[added_over:], updated=list(updated.values())
    )


def describe_curiosity(curiosity: Curiosity, raised_here: set[UUID]) -> str:
    """Write one Curiosity as the keeping model reads it.

    Args:
        curiosity: The Curiosity.
        raised_here: The IDs of those raised in this Conversation.

    Returns:
        E.g. "(waiting; not before 13 Nov 2026; ask by 20 Nov 2026;
        sensitivity low) How did the presentation go? Why: They were
        nervous.", then "Goal: ..." and "Guess (fact; how sure: low): ..."
        if it has them.
    """
    promise = f"{describe_promise(curiosity)}{describe_lead(curiosity)}"
    if curiosity.id in raised_here:
        state = f"brought up in this Conversation{promise}"
    elif curiosity.promised or is_lead(curiosity):
        state = f"waiting{promise}; sensitivity {curiosity.sensitivity.value}"
    else:
        day = (
            f"not before {format_date(curiosity.not_before)}"
            if curiosity.not_before
            else "any day"
        )
        ask_by = (
            f"; ask by {format_date(curiosity.not_after)}"
            if curiosity.not_after
            else ""
        )
        state = f"waiting; {day}{ask_by}; sensitivity {curiosity.sensitivity.value}"
    goal = f" Goal: {curiosity.goal}" if curiosity.goal else ""
    kind = (
        f"{curiosity.guess_kind.value}; "
        if curiosity.guess_kind not in (None, GuessKind.NONE)
        else ""
    )
    guess = (
        f" Guess ({kind}how sure: {how_sure_word(curiosity.how_sure)}): "
        f"{curiosity.guess}"
        if curiosity.guess
        else ""
    )
    return f"({state}) {curiosity.question} Why: {curiosity.why}{goal}{guess}"


def describe_promise(curiosity: Curiosity) -> str:
    """Say that a Curiosity is a Promised Topic, for the keeping model.

    Args:
        curiosity: The Curiosity.

    Returns:
        E.g. "; a Promised Topic, to raise from 12 Dec 2026 09:00" or "; a
        Promised Topic, to raise at the next chat"; "" for any other.
    """
    if not curiosity.promised:
        return ""
    when = (
        f"from {format_date(curiosity.raise_from.date())} {curiosity.raise_from:%H:%M}"
        if curiosity.raise_from
        else "at the next chat"
    )
    return f"; a Promised Topic, to raise {when}"


def with_lead_brush_off(
    held_aims: Sequence[AimAsItLastStood], lead_brushed_off: bool
) -> list[AimAsItLastStood]:
    """Mark a chat's Lead aims brushed off when a plan said they brushed it off.

    A plan may say so in its "lead" choice alone, on a reply that holds
    another aim.

    Args:
        held_aims: The Learning Aims held in the Conversation.
        lead_brushed_off: Whether a plan said they brushed the Lead off
            (`lead_was_brushed_off`).

    Returns:
        The aims, each Lead's marked brushed off when they did, so no
        Curiosity is written for it.
    """
    return [
        replace(held, brushed_off=True)
        if lead_brushed_off and is_lead_aim(held.aim)
        else held
        for held in held_aims
    ]


def describe_lead(curiosity: Curiosity) -> str:
    """Say that a Curiosity is a Lead, for the keeping model.

    Args:
        curiosity: The Curiosity.

    Returns:
        E.g. "; a Lead (Zeph looks for one more time this happened: when
        she needed support, they weren't there → she gives up on them)";
        "" for any other.
    """
    if not is_lead(curiosity):
        return ""
    return (
        "; a Lead (Zeph looks for one more time this happened: "
        f"{curiosity.moment or curiosity.question})"
    )


def describe_unmade_next_move(casual_plans: Sequence[CasualPlan]) -> str:
    """Write the next Move the Companion still had in mind when it ended.

    Only the newest Casual Plan's next Move counts: an earlier one was either
    made or dropped by a later Casual Plan. A fallback Casual Plan neither
    makes nor drops one, so it is skipped.

    Args:
        casual_plans: The Conversation's Casual Plans, oldest first.

    Returns:
        E.g. "Plan steps, once they've picked a host."; "None." if the newest
        Casual Plan that wasn't the fallback held no next Move.
    """
    made_by_the_model = [
        casual_plan for casual_plan in casual_plans if not casual_plan.is_fallback
    ]
    newest = made_by_the_model[-1] if made_by_the_model else None
    if newest is None or not newest.next_move:
        return "None."
    why = f", {newest.next_move_why}" if newest.next_move_why else ""
    return f"{newest.next_move}{why}."


def describe_held_aim(
    held: AimAsItLastStood, curiosity_numbers: Mapping[UUID, int]
) -> str:
    """Write one Learning Aim as the keeping model reads it.

    Args:
        held: The aim, as it last stood in the Conversation.
        curiosity_numbers: The number each Curiosity the model is shown
            has, by ID.

    Returns:
        E.g. "(from the conversation; set aside, brushed off) understand
        their money situation. Learned so far: about 3 months of savings.
        Still missing: any debts."; an aim from a Curiosity the model is
        shown says "about Curiosity [2]", and a Lead says "a Lead" with its
        moment.
    """
    aim = held.aim
    if aim.curiosity_id is not None and aim.curiosity_id in curiosity_numbers:
        source = f"about Curiosity [{curiosity_numbers[aim.curiosity_id]}]"
    elif aim.thread_title:
        source = f'from the Life Thread "{aim.thread_title}"'
    elif aim.source == LearningAimSource.CURIOSITY:
        source = "from a Curiosity"
    else:
        source = "from the conversation"
    status = aim.status.value.replace("_", " ")
    brushed_off = ", brushed off" if held.brushed_off else ""
    lead = f"; a Lead: {aim.moment}" if is_lead_aim(aim) else ""
    progress = describe_progress(aim)
    return f"({source}; {status}{brushed_off}{lead}) {aim.aim}." + (
        f" {progress}" if progress else ""
    )


def describe_life_areas_to_target(
    areas: Sequence[LifeAreaDetails], life_map: Sequence[LifeMapArea]
) -> str:
    """Write the life areas a Life Map Curiosity may target, for the keeping model.

    Args:
        areas: Every life area's wording, in order.
        life_map: The User's Life Map with every life area on it
            (`whole_life_map`).

    Returns:
        The header, then one line per area, e.g. "- work (Work and career).
        Missing: How they feel about it; What they want from their career".
    """
    missing_by_area = {entry.area: entry.missing for entry in life_map}
    lines = "\n".join(
        f"- {details.area.value} ({details.name}). Missing: "
        f"{'; '.join(missing_by_area.get(details.area, ())) or 'nothing'}"
        for details in areas
    )
    return f"{LIFE_AREAS_HEADER}\n{lines}"


def describe_curiosities_to_keep(
    context: CuriosityKeepingContext,
    category_names: dict[UUID, str],
    recently_raised: Sequence[Curiosity],
    unmade_next_move: str,
    messages: list[ConversationMessage],
    snapshot: UserSnapshot,
    asked_to_drop: Sequence[Curiosity] = (),
    formulations_brought_up: str = "",
    targets: str = "",
) -> str:
    """Write what the Curiosity keeping model is given.

    Args:
        context: The Curiosities, Memory Items and Threads it may name.
        category_names: Every Memory Category's name, by ID.
        recently_raised: Curiosities raised in earlier Conversations, newest
            first.
        unmade_next_move: The next Move the Companion had in mind but never
            made, with why, or "None.".
        messages: The Conversation's messages, oldest first.
        snapshot: The User whose Conversation it was.
        asked_to_drop: Every Curiosity they asked Zeph to drop, however long
            ago.
        formulations_brought_up: The Formulations Zeph brought up in the
            Conversation, for their reactions to be judged; "" for none.
        targets: The life areas a new Curiosity may target
            (`describe_life_areas_to_target`); "" for none.

    Returns:
        Today's date, the Memory Items, Threads and Curiosities, those asked
        recently, those they asked to drop, the unmade next Move, the
        Learning Aims, the Formulations brought up, the targets, and the
        Conversation.
    """
    time_zone = snapshot.user.time_zone
    item_lines = "\n".join(
        f"[{number}] ({category_names.get(item.category_id, 'Other')}) {item.content}"
        for number, item in context.items.items()
    )
    thread_lines = "\n".join(
        f"[{number}] {describe_thread(thread, time_zone)}"
        for number, thread in context.threads.items()
    )
    curiosity_lines = "\n".join(
        f"[{number}] {describe_curiosity(curiosity, context.raised_here)}"
        for number, curiosity in context.known.items()
    )
    recent_lines = "\n".join(
        f"- {curiosity.question} ("
        + (
            REACTION_WORDS[curiosity.reaction]
            if curiosity.reaction
            else "not known how they took it"
        )
        + ")"
        for curiosity in recently_raised
    )
    dropped_lines = "\n".join(f"- {curiosity.question}" for curiosity in asked_to_drop)
    curiosity_numbers = {
        curiosity.id: number for number, curiosity in context.known.items()
    }
    aim_lines = "\n".join(
        f"[{number}] {describe_held_aim(held, curiosity_numbers)}"
        for number, held in context.aims.items()
    )
    targets_section = f"{targets}\n\n" if targets else ""
    return (
        f"Today: {snapshot.today:%A} {format_date(snapshot.today)}\n\n"
        f"What Zeph remembers about them:\n{item_lines or 'Nothing yet.'}\n\n"
        f"Life Threads this Conversation touches:\n{thread_lines or 'None.'}\n\n"
        f"Curiosities waiting or brought up in this Conversation:\n"
        f"{curiosity_lines or 'None yet.'}\n\n"
        f"Asked recently, don't ask again:\n{recent_lines or 'Nothing yet.'}\n\n"
        f"They asked Zeph to drop these; never ask about them again unless they "
        f"bring it up:\n{dropped_lines or 'None.'}\n\n"
        f"A next Move Zeph had in mind but never made:\n{unmade_next_move}\n\n"
        f"The learning aims Zeph held in this Conversation, each as it last "
        f"stood:\n{aim_lines or 'None.'}"
        f"{formulations_brought_up}\n\n"
        f"{targets_section}"
        f"The Conversation:\n{to_transcript_lines(messages, time_zone)}"
    )


def life_map_question(details: LifeAreaDetails) -> str:
    """Write the question of a Life Map Curiosity for a life area.

    Args:
        details: The life area's wording.

    Returns:
        E.g. "What would they tell you about this part of their life: Work
        and career?".
    """
    return f"What would they tell you about this part of their life: {details.name}?"


def life_map_goal(entry: LifeMapArea) -> str:
    """Write what a Life Map Curiosity wants to learn: the missing points.

    Args:
        entry: The User's Life Map entry for the area.

    Returns:
        The area's missing checklist points, e.g. "How they feel about it;
        What they want from their career".
    """
    return "; ".join(entry.missing)


def area_with_most_missing(
    life_map: Sequence[LifeMapArea], asked_to_drop: Sequence[Curiosity]
) -> LifeMapArea | None:
    """Pick the life area a new Life Map Curiosity asks about.

    Args:
        life_map: The User's Life Map with every life area on it
            (`whole_life_map`), so an area they never talked about counts
            with its whole checklist missing.
        asked_to_drop: The Curiosities they asked Zeph to drop.

    Returns:
        The entry with the most missing checklist points, the first in the
        fixed order of life areas on a tie; None when nothing is missing,
        or they asked to drop every area that misses something.
    """
    dropped = {curiosity.life_area for curiosity in asked_to_drop}
    order = list(LifeArea)
    candidates = [
        entry for entry in life_map if entry.missing and entry.area not in dropped
    ]
    if not candidates:
        return None
    return min(
        candidates, key=lambda entry: (-len(entry.missing), order.index(entry.area))
    )


def life_map_curiosity(
    entry: LifeMapArea, details: LifeAreaDetails, now: datetime
) -> Curiosity:
    """Write a Life Map Curiosity about a life area with missing points.

    It is due any day with no last day, since it waits for the User to open
    the topic themselves, or for a calm pause.

    Args:
        entry: The User's Life Map entry for the area.
        details: The area's wording.
        now: When it is written.

    Returns:
        The waiting Curiosity, with aim and purpose Life Map, its life area
        as its target and the missing points as what Zeph wants to learn.
    """
    return Curiosity(
        id=uuid4(),
        user_id=entry.user_id,
        question=life_map_question(details),
        why=(
            "Zeph is missing things a close friend would know about this part "
            f"of their life: {details.name}."
        ),
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.WAITING,
        created_at=now,
        aim=CuriosityAim.LIFE_MAP,
        goal=life_map_goal(entry),
        guess_kind=GuessKind.NONE,
        life_area=entry.area,
        purpose=CuriosityPurpose.LIFE_MAP,
    )


def plan_life_map_curiosity(
    life_map: Sequence[LifeMapArea],
    areas: Sequence[LifeAreaDetails],
    waiting: Sequence[Curiosity],
    asked_to_drop: Sequence[Curiosity],
    now: datetime,
) -> CuriosityChanges:
    """Plan the User's one waiting Life Map Curiosity from their Life Map.

    Args:
        life_map: The User's Life Map with every life area on it
            (`whole_life_map`).
        areas: Every life area's wording.
        waiting: The User's waiting Curiosities.
        asked_to_drop: The Curiosities they asked Zeph to drop.
        now: When it is planned.

    Returns:
        With none waiting, a new one for the area with the most missing
        points (`area_with_most_missing`). With one waiting, its goal set
        to what its area misses now, or it is closed once the area misses
        nothing. No change otherwise.
    """
    no_change = CuriosityChanges(added=[], updated=[], reactions={})
    entries = {entry.area: entry for entry in life_map}
    waiting_one = next(
        (curiosity for curiosity in waiting if curiosity.aim == CuriosityAim.LIFE_MAP),
        None,
    )
    if waiting_one is None:
        entry = area_with_most_missing(life_map, asked_to_drop)
        if entry is None:
            return no_change
        details = {details.area: details for details in areas}[entry.area]
        return replace(no_change, added=[life_map_curiosity(entry, details, now)])
    current = entries.get(waiting_one.life_area) if waiting_one.life_area else None
    if current is None or not current.missing:
        return replace(
            no_change, updated=[replace(waiting_one, state=CuriosityState.CLOSED)]
        )
    if life_map_goal(current) == waiting_one.goal:
        return no_change
    return replace(
        no_change, updated=[replace(waiting_one, goal=life_map_goal(current))]
    )


def ask_curiosity_keeping_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> list[Any] | None:
    """Make the Curiosity keeping call, once more if its answer can't be read.

    It uses the keeping step's prompt, model and thinking.

    Args:
        chat_model: Makes the call and records the tokens used.
        snapshot: The User whose Conversation it was, with the Platform
            Settings.
        description: What the keeping model is given.

    Returns:
        The Curiosities it wrote, or None if both answers were unreadable.
    """
    settings = snapshot.settings
    for _ in range(2):
        answer = chat_model.generate(
            snapshot=snapshot,
            step=ModelStep.CURIOSITIES,
            model=settings.get(CURIOSITY_KEEPING_MODEL),
            thinking=thinking_to_use(
                settings, CURIOSITY_KEEPING_MODEL, CURIOSITY_KEEPING_THINKING
            ),
            instructions=settings.get(CURIOSITY_KEEPING_PROMPT),
            history=[ChatLine(role=ChatRole.USER, text=description)],
        )
        entries = read_curiosity_keeping_answer(answer)
        if entries is not None:
            return entries
    return None


class CuriosityKeeper:
    """Writes, updates and closes a User's Curiosities when a Conversation ends.

    It also records how the User took each Curiosity raised in the
    Conversation. No more than the Admin-set number wait at once: the oldest
    waiting ones are closed. Then, when no Life Map Curiosity is waiting,
    code writes one for the life area with the most missing points; an area
    the User never talked about misses its whole checklist.
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
        model_call_log: ModelCallLog,
    ) -> None:
        """Set up the keeper.

        Args:
            repositories: Where Curiosities, Memory Items and Life Threads are
                stored.
            chat_model: Writes the Curiosities and records the tokens used.
            embedder: Embeds the Conversation to find the Threads it touches.
            clock: Tells the current time.
            model_call_log: Records what the keeping did with the Learning
                Aims, as counts, on its call.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._embedder = embedder
        self._clock = clock
        self._model_call_log = model_call_log
        self._formulation_follow_up = FormulationFollowUp(repositories, clock)

    def keep_from(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        messages: list[ConversationMessage],
        lead_outcomes: Sequence[LeadOutcome] = (),
    ) -> None:
        """Update the User's Curiosities from an ended Conversation.

        The model sees the User's Memory Items, the Threads the Conversation
        touches, their waiting Curiosities and those raised in it, the
        Formulations shared in it, to judge how they were taken, those
        raised recently, the next Move the Companion had in mind but never
        made, and the Learning Aims Zeph held in it.
        An unreadable answer is asked again once; if it is still unreadable
        only what code writes from the Learning Aims changes. How many
        Curiosities came from the aims, and how many aims were skipped as
        brushed off, are recorded on the keeping call. Then the reactions
        to the Formulations are recorded (`FormulationFollowUp`).
        Last, the one waiting Life Map Curiosity is written or brought up to
        date (`plan_life_map_curiosity`).

        Args:
            snapshot: The User whose Conversation it was; User Memory and
                Curiosities work for them.
            conversation_id: The ended Conversation.
            messages: Its messages, oldest first.
            lead_outcomes: What the Pattern step found for each open Lead,
                so code's count of Occasions decides whether a Lead is
                kept; empty when that step didn't look.
        """
        texts = incoming_texts(messages)
        if not texts:
            return
        store = self._repositories.curiosities
        user_id = snapshot.user.id
        waiting = store.list_waiting(user_id)
        raised_here = store.list_raised_in(conversation_id)
        casual_plans = self._repositories.casual_plans.list_for_conversation(
            conversation_id
        )
        threads = {
            thread.id: thread
            for thread in [
                *self._repositories.life_threads.list_raised_in(conversation_id),
                *find_threads_in(
                    self._repositories,
                    self._embedder,
                    snapshot,
                    texts,
                    MOST_THREADS_AT_CONVERSATION_END,
                ),
            ]
        }
        users_formulations = self._formulation_follow_up.load(user_id)
        now = self._clock.now()
        last_incoming = incoming_messages(messages)[-1]
        context = CuriosityKeepingContext(
            user_id=user_id,
            now=now,
            today=snapshot.today,
            ask_by_days=snapshot.settings.get(CURIOSITY_ASK_BY),
            wait_again=wait_before_asking_again(snapshot),
            known=dict(
                enumerate(
                    [
                        *raised_here,
                        *waiting,
                    ],
                    start=1,
                )
            ),
            raised_here={curiosity.id for curiosity in raised_here},
            items=dict(
                enumerate(self._repositories.user_memory.list_items(user_id), start=1)
            ),
            threads=dict(enumerate(threads.values(), start=1)),
            aims=dict(
                enumerate(
                    [
                        held
                        for held in with_lead_brush_off(
                            aims_held_in(casual_plans),
                            lead_was_brushed_off(casual_plans),
                        )
                        if held.aim.source != LearningAimSource.ENGAGING
                    ],
                    start=1,
                )
            ),
            said_at=wall_clock(last_incoming.sent_at, snapshot.user.time_zone),
            lead_outcomes=lead_outcomes,
        )
        recently_raised = [
            curiosity
            for curiosity in store.list_recently_raised(
                user_id, RECENTLY_RAISED_TO_SHOW
            )
            if curiosity.raised_conversation_id != conversation_id
            and curiosity.state != CuriosityState.WAITING
        ]
        categories = self._repositories.memory_categories.list_all()
        category_names = {category.id: category.name for category in categories}
        unmade_next_move = describe_unmade_next_move(casual_plans)
        asked_to_drop = store.list_asked_to_drop(user_id)
        started_at = messages[0].sent_at if messages else None
        brought_up = formulations_brought_up(
            users_formulations.formulations, started_at
        )
        entries = self._ask(
            snapshot,
            describe_curiosities_to_keep(
                context,
                category_names,
                recently_raised,
                unmade_next_move,
                messages,
                snapshot,
                asked_to_drop,
                describe_formulations_brought_up(brought_up, started_at),
                self._describe_targets(user_id, now),
            ),
        )
        if entries is None:
            logger.warning(
                "Curiosity keeping gave no readable answer; keeping only the "
                "learning aims"
            )
            entries = []
        changes = close_oldest_over_limit(
            keep_only_purposeful(plan_curiosity_changes(entries, context)),
            waiting,
            snapshot.settings.get(CURIOSITIES_WAITING_LIMIT),
        )
        store.save_changes(changes)
        self._model_call_log.record_curiosity_keeping_shape(
            snapshot, describe_curiosity_keeping_shape(changes, context)
        )
        self._formulation_follow_up.follow_up(
            snapshot,
            users_formulations,
            read_formulation_reactions(entries, brought_up),
        )
        self._keep_life_map_curiosity(user_id, context.now)

    def _describe_targets(self, user_id: UUID, now: datetime) -> str:
        """Write the life areas a new Curiosity may target.

        Args:
            user_id: The User whose Conversation ended.
            now: The current time.

        Returns:
            The life areas with what each misses.
        """
        life_map = whole_life_map(
            self._repositories.life_map.list_for_user(user_id), user_id, now
        )
        return describe_life_areas_to_target(
            list_life_areas(self._repositories), life_map
        )

    def _keep_life_map_curiosity(self, user_id: UUID, now: datetime) -> None:
        """Write the User's waiting Life Map Curiosity, or bring it up to date.

        The Curiosities they asked to drop are read again here, so an area
        they asked to drop in the Conversation that just ended is skipped.

        Args:
            user_id: The User whose Conversation ended.
            now: When it is written.
        """
        store = self._repositories.curiosities
        store.save_changes(
            keep_only_purposeful(
                plan_life_map_curiosity(
                    whole_life_map(
                        self._repositories.life_map.list_for_user(user_id),
                        user_id,
                        now,
                    ),
                    list_life_areas(self._repositories),
                    store.list_waiting(user_id),
                    store.list_asked_to_drop(user_id),
                    now,
                )
            )
        )

    def _ask(self, snapshot: UserSnapshot, description: str) -> list[Any] | None:
        """Ask the model about the Curiosities, once more if it can't be read.

        Args:
            snapshot: The User whose Conversation it was.
            description: What it is given.

        Returns:
            The Curiosities it wrote, or None if both answers were unreadable.
        """
        return ask_curiosity_keeping_model(self._chat_model, snapshot, description)
