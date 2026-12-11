"""Leads: one strong moment Zeph goes after, to find one more Occasion of it.

A Lead is a real moment a User shared plus a sign it matters, with no
Pattern behind it yet (moment-to-journey issue 05, grill Q1, Q3, Q8, Q10).
The Casual Planner spots it and holds it as a Learning Aim with the purpose
Lead. Zeph asks for another Occasion within 2 replies, making the opening
with a gentle bridge when none comes, and never mid-story. A chat has one
Lead and one push: once it is asked, later Openings go to other aims. Not
found by the chat's end, it is carried over as a Lead Curiosity, raised
before the Due Journey in at most 2 later chats, then dropped. A brush-off
closes it. Once it has Observations from 2 separate Occasions, code makes
the Pattern from it (issue 06). These are the plain rules; no I/O.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any
from uuid import UUID

from companion.core.held_learning_aims import BRUSHED_OFF, aims_held_in
from companion.core.models import (
    BringUpWay,
    CasualPlan,
    CasualPlanForm,
    Curiosity,
    CuriosityOutcome,
    CuriosityPurpose,
    CuriosityState,
    CuriosityToRaise,
    LeadChoice,
    LearningAim,
    LearningAimPurpose,
    LearningAimSource,
    LearningAimStatus,
    Observation,
    Pattern,
    PatternStatus,
    ThreadReaction,
)

LEAD_CHATS_TO_TRY = 2
MOMENT_ARROWS = ("→", "->")
REPLIES_BEFORE_A_NEW_LEAD_MUST_BE_ASKED = 2
REPLIES_BEFORE_A_CARRIED_LEAD_MUST_BE_ASKED = 1
PUSHES = frozenset({LeadChoice.ASK, LeadChoice.REFLECT})
CHOICES_THE_MODEL_MAY_GIVE = frozenset(
    {
        LeadChoice.ASK,
        LeadChoice.REFLECT,
        LeadChoice.MID_STORY,
        LeadChoice.URGENT_NEW_TOPIC,
        LeadChoice.ASKED_TO_STOP,
        LeadChoice.OVERWHELMED,
    }
)
LEAD_CLOSING_REACTIONS = frozenset(
    {ThreadReaction.BRUSHED_OFF, ThreadReaction.ASKED_TO_DROP}
)
LEAD_GOAL = (
    "one more time this happened: another Occasion, with the same people or with others"
)
LEAD_WHY = (
    "They shared this moment and it matters to them. Zeph is looking for one "
    "more time it happened.{learned}"
)
LEAD_FIRST_REASON = (
    "A Lead comes first: Casual, so Zeph asks about it before the Due Journey."
)
LEAD_NOTE_FOR_DIRECTOR = (
    'A Lead is waiting: "{moment}". They shared this moment and Zeph is '
    "looking for one more time it happened, so it comes before the Due "
    "Journey (an Overdue one, or one whose agreed time has come, still goes "
    "first). At an Opening, pick Casual so Zeph asks about it. Stay on the "
    "current Journey only while they are mid-answer on it."
)
LEAD_NOTE_FOR_STAGE_PLANNER = (
    'A Lead is waiting: "{moment}". They shared this moment and Zeph is '
    "looking for one more time it happened, so it comes before this Journey. "
    "If their latest message is an Opening (they are not mid-answer on this "
    'step), hold this Journey back with "not_now_reason": "lead_first", and '
    "the reply asks about the Lead instead."
)
LEAD_CHOICES_FOR_CASUAL_PLANNER = (
    "Zeph goes after one more Occasion of it: another time it happened, with "
    "the same people or with others. Keep holding it as the learning aim "
    '(purpose "lead"), and say what this reply does with it in "lead":\n'
    '- "ask": the reply asks for another Occasion. Answer what they just '
    "said in a line, then ask. If their message doesn't lead there, bridge "
    'back gently, e.g. "Can I go back to something you said earlier, about '
    '...?". Zeph may first say in a line what it makes of the moment. Ask '
    'one open question about their life (e.g. "Has something like this '
    'happened with other people too?"), never a choice between two answers '
    'you prepared. Write it in "guidance".\n'
    '- "reflect": what they told already gave another Occasion (add it to '
    "learned_so_far). The reply reflects it back instead of asking, e.g. "
    "\"So it's not just your daughter and twin, your friends weren't there "
    'either."\n'
    '- "mid_story": they are in the middle of telling something unfinished, '
    "or waiting for Zeph to answer it. Zeph waits and bridges when it ends.\n"
    '- "urgent_new_topic": their latest message raises something urgent or '
    "new that matters to them and they want to talk about it now.\n"
    '- "asked_to_stop": they said in words they\'d rather not ("I don\'t '
    'want to talk about it", "drop it", "can we not"). The Lead closes and '
    "is never asked again. A vague answer, a change of subject or having to "
    "go is not this.\n"
    '- "overwhelmed": only when the Understanding says Overwhelmed.\n'
    'A light or happy mood, a short or closing reply, a late hour or "keep '
    'it light" are never reasons to wait.'
)
LEAD_OPEN_FOR_CASUAL_PLANNER = (
    "A Lead is open{origin}: {moment}.{learned}\n"
    f"{LEAD_CHOICES_FOR_CASUAL_PLANNER} {{deadline}}"
)
LEAD_FROM_EARLIER_CHAT = ", carried over from an earlier chat"
LEAD_OPENED_BY_CHECK_IN = (
    ", carried over from yesterday's chat. This chat's Check-in opened it, "
    "asking only how they feel about it today, so don't bridge back to it: "
    "go on from their answer and ask for another Occasion"
)
LEAD_MAY_STILL_WAIT = (
    "Zeph asks within 2 replies: if no Opening comes by then, it makes one "
    "with the gentle bridge."
)
LEAD_MUST_BE_ASKED_NOW = (
    'It has waited long enough: this reply asks ("ask" or "reflect"), '
    "making the opening with the gentle bridge if none came, unless one of "
    "the reasons above holds."
)
LEAD_ASKED_FOR_CASUAL_PLANNER = (
    "This chat's Lead was already asked: {moment}. One push per chat: don't "
    "bridge back to it again, and later Openings go to other aims. If they "
    "answer it, go with them, and mark its learning aim learned once they "
    'give another Occasion. If they give a vague answer ("not sure"), '
    "change the subject or have to go, keep its learning aim as it is "
    '(purpose "lead", status "learning"): Zeph comes back to it in the next '
    'chat. Only when they say in words they\'d rather not ("drop it", "I '
    'don\'t want to talk about it") is it a brush-off: then set "lead": '
    '"asked_to_stop". Set no new Lead in this chat.'
)
LEAD_CLOSED_FOR_CASUAL_PLANNER = (
    "This chat's Lead is closed: {moment}. Don't ask about it again and set "
    "no new Lead in this chat; later Openings go to other aims."
)
LEAD_WAITS_FOR_PROMISED_TOPIC = (
    "A Promised Topic takes this chat's one push, so a Lead waits: hold it "
    'as the learning aim (purpose "lead"), but don\'t ask toward it in this '
    "chat."
)
PATTERNS_FOR_CASUAL_PLANNER = (
    "Patterns Zeph already knows about them. A moment one of these covers "
    "(the same situation → response) is evidence for that Pattern, not a "
    'Lead: give its number as the learning aim\'s "covered_by_pattern" and '
    "set no Lead:"
)
LEAD_ASK_ONCE_MORE_NOTE = (
    "Your plan for this reply held the open Lead back with no listed reason "
    '("lead" was not "ask" or "reflect", nor one of "mid_story", '
    '"urgent_new_topic", "asked_to_stop" or "overwhelmed"). That is not '
    "allowed: the Lead has waited long enough. Plan the reply again: ask for "
    'another Occasion ("lead": "ask"), making the opening with the gentle '
    "bridge, or give one of the listed reasons."
)
LEAD_HELD_BACK_WITHOUT_VALID_REASON = "Lead held back without a valid reason"
LEAD_ASK_FOR_REPLY = (
    "They shared a moment that matters to them: {moment}. In this reply, "
    "find out whether it has happened at other times or with other people. "
    "Answer what they just said in a line first. If their latest message "
    "doesn't lead there, bridge back gently, e.g. \"Can I go back to "
    'something you said earlier, about ...?". You may say in a line what you '
    "make of it before you ask. Ask one open question about their life, "
    "never a choice between two answers you prepared. It is part of the "
    "plan, not an extra to leave out."
)
LEAD_REFLECT_FOR_REPLY = (
    "They shared a moment that matters to them: {moment}. What they told "
    "already gave another time it happened, so don't ask for one: reflect it "
    "back in a line, e.g. \"So it's not just your daughter and twin, your "
    "friends weren't there either.\" It is part of the plan, not an extra to "
    "leave out."
)
LEAD_CARRIED_FOR_REPLY = (
    "In an earlier chat they shared a moment that matters to them: {moment}. "
    "Raise it in this reply: answer what they just said in a line, then "
    'bridge to it gently, e.g. "Can I go back to something you said the '
    'other day, about ...?", and find out whether it has happened at other '
    "times or with other people. Ask one open question about their life, "
    "never a choice between two answers you prepared. It is part of the "
    "plan, not an extra to leave out"
)


@dataclass(frozen=True)
class ChatLead:
    """Where a chat's one Lead stands as a reply is planned.

    Attributes:
        moment: The moment, as a situation → response guess.
        learned_so_far: What its Learning Aim has learned toward it.
        carried: The Lead Curiosity it was carried over in, still waiting
            to be raised in this chat; None for a Lead set in this chat, or
            a carried one already raised.
        replies_without_asking: How many replies of the chat had it open
            and didn't ask toward it.
        asked: Whether a reply of the chat asked toward it.
        closed: Whether they brushed it off, or another Occasion was found.
        waits_for_promised_topic: Whether a Promised Topic takes the chat's
            one push: one waits to be raised, or was raised in this chat.
        opened_by_check_in: The Lead Curiosity this chat's Check-in opened
            feeling-first, so a reply asks for another Occasion; None for
            none.
    """

    moment: str
    learned_so_far: tuple[str, ...] = ()
    carried: Curiosity | None = None
    replies_without_asking: int = 0
    asked: bool = False
    closed: bool = False
    waits_for_promised_topic: bool = False
    opened_by_check_in: Curiosity | None = None

    @property
    def curiosity(self) -> Curiosity | None:
        """The Lead Curiosity this chat's Lead came from, if any.

        Returns:
            The carried-over one, or the one the Check-in opened; None for a
            Lead set in this chat.
        """
        return self.carried or self.opened_by_check_in

    @property
    def is_open(self) -> bool:
        """Whether Zeph still has to ask toward it in this chat.

        Returns:
            True until it is asked or closed.
        """
        return not (self.asked or self.closed)

    @property
    def is_waiting_to_be_asked(self) -> bool:
        """Whether it comes before the Due Journey right now.

        Returns:
            True while it is open and no Promised Topic takes the chat's
            one push.
        """
        return self.is_open and not self.waits_for_promised_topic

    @property
    def must_be_asked_now(self) -> bool:
        """Whether this reply must ask toward it or give a listed reason.

        Returns:
            True once it waited 2 replies when set in this chat, or 1 when
            carried over from an earlier chat, or opened by the Check-in.
        """
        limit = (
            REPLIES_BEFORE_A_CARRIED_LEAD_MUST_BE_ASKED
            if self.curiosity is not None
            else REPLIES_BEFORE_A_NEW_LEAD_MUST_BE_ASKED
        )
        return self.is_waiting_to_be_asked and self.replies_without_asking >= limit


def is_lead_aim(aim: LearningAim | None) -> bool:
    """Say whether a Learning Aim holds a Lead.

    Args:
        aim: The Learning Aim; None for none.

    Returns:
        True for one with the purpose Lead.
    """
    return aim is not None and aim.purpose == LearningAimPurpose.LEAD


def is_lead(curiosity: Curiosity) -> bool:
    """Say whether a Curiosity carries a Lead over from an earlier chat.

    Args:
        curiosity: The Curiosity.

    Returns:
        True for one with the purpose Lead.
    """
    return curiosity.purpose == CuriosityPurpose.LEAD


def lead_to_raise(
    waiting: Sequence[Curiosity],
    raised_here: Sequence[Curiosity],
    lead_set_here: bool,
) -> Curiosity | None:
    """Pick the carried-over Lead a chat raises, if any.

    Args:
        waiting: The User's waiting Curiosities.
        raised_here: The Curiosities already raised in this Conversation.
        lead_set_here: Whether this Conversation set a Lead of its own.

    Returns:
        The oldest waiting Lead Curiosity not yet tried in 2 chats; None
        when there is none, this Conversation set its own Lead or already
        raised one: one Lead per chat. A Lead that is also a Promised Topic
        is raised as the Promised Topic.
    """
    if lead_set_here or any(is_lead(curiosity) for curiosity in raised_here):
        return None
    leads = [
        curiosity
        for curiosity in waiting
        if is_lead(curiosity)
        and not curiosity.promised
        and curiosity.state == CuriosityState.WAITING
        and curiosity.times_raised < LEAD_CHATS_TO_TRY
    ]
    return min(leads, key=lambda curiosity: curiosity.created_at, default=None)


def lead_aim_is_closed(aim: LearningAim) -> bool:
    """Say whether a Lead's Learning Aim shows the Lead is closed.

    Args:
        aim: The Lead's Learning Aim, as it last stood.

    Returns:
        True once another Occasion was found (learned) or they brushed it
        off.
    """
    return aim.status == LearningAimStatus.LEARNED or (
        aim.status == LearningAimStatus.SET_ASIDE and aim.changed_because == BRUSHED_OFF
    )


def is_own_lead_aim(aim: LearningAim | None) -> bool:
    """Say whether a Learning Aim holds a Lead the chat set itself.

    Args:
        aim: The Learning Aim; None for none.

    Returns:
        True for a Lead's aim that points at no carried-over Lead Curiosity.
    """
    return aim is not None and is_lead_aim(aim) and aim.curiosity_id is None


def lead_was_brushed_off(casual_plans: Sequence[CasualPlan]) -> bool:
    """Say whether a plan of the chat said they brushed its Lead off.

    Args:
        casual_plans: The Conversation's Casual Plans, oldest first.

    Returns:
        True when one of them holds the choice "asked to stop".
    """
    return any(
        plan.form.lead_choice == LeadChoice.ASKED_TO_STOP for plan in casual_plans
    )


def chat_lead(
    earlier: Sequence[CasualPlan],
    carried: Curiosity | None,
    promised_topic_takes_the_push: bool,
    opened_by_check_in: Curiosity | None = None,
) -> ChatLead | None:
    """Work out where a chat's Lead stands before its next reply is planned.

    Args:
        earlier: This Conversation's earlier Casual Plans, oldest first.
        carried: The carried-over Lead this reply may raise
            (`lead_to_raise`); None for none.
        promised_topic_takes_the_push: Whether a Promised Topic waits to
            be raised, or was raised in this Conversation.
        opened_by_check_in: The Lead Curiosity this chat's Check-in opened
            (`lead_opened_by_check_in`); None for none.

    Returns:
        The Lead; None when the chat has none: no earlier plan held or
        was shown one, none was carried over and no Check-in opened one.
    """
    lead_aims = [
        plan.form.learning_aim
        for plan in earlier
        if plan.form.learning_aim is not None and is_lead_aim(plan.form.learning_aim)
    ]
    choices = [
        plan.form.lead_choice for plan in earlier if plan.form.lead_choice is not None
    ]
    if not lead_aims and not choices and carried is None and opened_by_check_in is None:
        return None
    last_aim = lead_aims[-1] if lead_aims else None
    asked = carried is None and any(choice in PUSHES for choice in choices)
    not_asking = choices if not asked else []
    raised_moments = [
        item.moment for plan in earlier for item in plan.form.curiosities if item.lead
    ]
    return ChatLead(
        moment=(last_aim.moment if last_aim else "")
        or (carried.moment if carried and carried.moment else "")
        or (opened_by_check_in.moment or "" if opened_by_check_in else "")
        or (raised_moments[-1] if raised_moments else "")
        or (last_aim.aim if last_aim else ""),
        learned_so_far=last_aim.learned_so_far if last_aim else (),
        carried=carried,
        replies_without_asking=len(not_asking),
        asked=asked,
        closed=lead_was_brushed_off(earlier)
        or (last_aim is not None and lead_aim_is_closed(last_aim)),
        waits_for_promised_topic=promised_topic_takes_the_push,
        opened_by_check_in=opened_by_check_in,
    )


def lead_opened_by_check_in(
    raised_here: Sequence[Curiosity], casual_plans: Sequence[CasualPlan]
) -> Curiosity | None:
    """Find the Lead Curiosity this chat's Check-in opened, if any.

    Args:
        raised_here: The Curiosities raised in this Conversation.
        casual_plans: Its Casual Plans, oldest first.

    Returns:
        The Lead raised in it that no reply raised (so the Check-in it
        answers did); None for none. One that is also a Promised Topic is
        followed up as the Promised Topic.
    """
    raised_by_replies = {
        item.curiosity_id for plan in casual_plans for item in plan.form.curiosities
    }
    return next(
        (
            curiosity
            for curiosity in raised_here
            if is_lead(curiosity)
            and not curiosity.promised
            and curiosity.id not in raised_by_replies
        ),
        None,
    )


def read_lead_choice(value: Any) -> LeadChoice:
    """Read what a Casual Plan says its reply does with the open Lead.

    Args:
        value: The form's "lead" value.

    Returns:
        The choice; anything but a choice the model may give reads as not
        asked, with no reason.
    """
    if isinstance(value, str):
        try:
            choice = LeadChoice(value.strip().lower())
        except ValueError:
            return LeadChoice.NOT_ASKED
        if choice in CHOICES_THE_MODEL_MAY_GIVE:
            return choice
    return LeadChoice.NOT_ASKED


def lead_in_plan(carried: Curiosity) -> CuriosityToRaise:
    """Write a carried-over Lead as the Curiosity a reply raises.

    Args:
        carried: The Lead Curiosity.

    Returns:
        It, woven in after the reply answers what they said, marked as a
        Lead with its moment.
    """
    return CuriosityToRaise(
        curiosity_id=carried.id,
        question=carried.question,
        why=carried.why,
        how=BringUpWay.WEAVE,
        goal=carried.goal,
        outcome=carried.outcome,
        lead=True,
        moment=carried.moment or carried.question,
    )


def without_lead(aim: LearningAim) -> LearningAim:
    """Turn a Lead's Learning Aim into a natural-chat one.

    Args:
        aim: The Learning Aim.

    Returns:
        It, held for natural chat with no moment, so it is never carried
        over as a Lead.
    """
    return replace(aim, purpose=LearningAimPurpose.NATURAL_CHAT, moment="")


def decide_lead_choice(
    given: LeadChoice | None,
    lead: ChatLead | None,
    overwhelmed: bool,
    promised_topic_takes_the_push: bool,
) -> LeadChoice:
    """Decide what a reply does with the chat's open Lead.

    Args:
        given: What the plan said; None reads as not asked.
        lead: Where the chat's Lead stood before this reply; None when
            this plan sets it.
        overwhelmed: Whether the Understanding reads them as Overwhelmed.
        promised_topic_takes_the_push: Whether a Promised Topic waits to be
            raised, or was raised in this Conversation.

    Returns:
        Overwhelmed while they are; a Promised Topic first while one takes
        the chat's push; otherwise the plan's choice, where Overwhelmed
        given when they aren't reads as not asked.
    """
    if overwhelmed:
        return LeadChoice.OVERWHELMED
    if promised_topic_takes_the_push or (
        lead is not None and lead.waits_for_promised_topic
    ):
        return LeadChoice.PROMISED_TOPIC_FIRST
    if given is None or given == LeadChoice.OVERWHELMED:
        return LeadChoice.NOT_ASKED
    return given


def settle_lead(
    form: CasualPlanForm,
    lead: ChatLead | None,
    overwhelmed: bool,
    promised_topic_takes_the_push: bool,
) -> CasualPlanForm:
    """Hold a Casual Plan to the Lead rules.

    Args:
        form: The form, its Curiosities and Promised Topic settled.
        lead: Where the chat's Lead stood before this reply; None for no
            Lead so far.
        overwhelmed: Whether the Understanding reads them as Overwhelmed.
        promised_topic_takes_the_push: Whether a Promised Topic waits to be
            raised, or was raised in this Conversation.

    Returns:
        The form. With no Lead open, it says nothing of one, and a new
        Lead set after the chat's Lead closed is held for natural chat:
        one Lead per chat. With one open (or set by this form), it says
        what the reply does with it (`decide_lead_choice`); a brush-off,
        also of a Lead already asked, closes it and sets the Lead's aim
        aside as brushed off; while a carried-over Lead is open, the
        Lead's aim points at its Curiosity (also one the Check-in
        opened), so the chat's end never writes a second one; a push is
        the reply's only question, so it asks no other Curiosity; and a
        push on a carried-over Lead puts its Curiosity in the plan.
    """
    aim = form.learning_aim
    sets_lead = is_lead_aim(aim)
    if lead is None and not sets_lead:
        return replace(form, lead_choice=None)
    if lead is not None and lead.closed:
        return replace(
            form,
            lead_choice=None,
            learning_aim=without_lead(aim) if aim is not None and sets_lead else aim,
        )
    brushed_off = form.lead_choice == LeadChoice.ASKED_TO_STOP and not overwhelmed
    if lead is not None and lead.asked and not brushed_off:
        return replace(form, lead_choice=None)
    choice = (
        LeadChoice.ASKED_TO_STOP
        if brushed_off
        else decide_lead_choice(
            form.lead_choice, lead, overwhelmed, promised_topic_takes_the_push
        )
    )
    if brushed_off and aim is not None and sets_lead:
        aim = replace(
            aim, status=LearningAimStatus.SET_ASIDE, changed_because=BRUSHED_OFF
        )
    carried = lead.carried if lead is not None else None
    came_from = lead.curiosity if lead is not None else None
    if came_from is not None and aim is not None and sets_lead:
        aim = replace(
            aim,
            source=LearningAimSource.CURIOSITY,
            curiosity_id=came_from.id,
            curiosity_question=came_from.question,
            moment=aim.moment or came_from.moment or "",
        )
    settled = replace(form, lead_choice=choice, learning_aim=aim)
    if choice not in PUSHES:
        return settled
    return replace(
        settled,
        curiosities=() if carried is None else (lead_in_plan(carried),),
        curiosity_not_asked_why="",
        follow_up_curiosity=False,
    )


def held_back_without_reason(form: CasualPlanForm, lead: ChatLead | None) -> bool:
    """Say whether a plan holds a Lead back when it may no longer wait.

    Args:
        form: The form, settled by `settle_lead`.
        lead: Where the chat's Lead stood before this reply; None for none.

    Returns:
        True when the Lead must be asked now and the plan neither asks nor
        gives a listed reason.
    """
    return (
        lead is not None
        and lead.must_be_asked_now
        and form.lead_choice == LeadChoice.NOT_ASKED
    )


def describe_lead_for_casual_planner(lead: ChatLead | None, overwhelmed: bool) -> str:
    """Write where the chat's Lead stands, as the Casual Planner reads it.

    Args:
        lead: Where the chat's Lead stands; None for none.
        overwhelmed: Whether the Understanding reads them as Overwhelmed:
            then nothing is said of a Lead, which is held.

    Returns:
        The note after a blank line: the open Lead with what the reply may
        do with it and whether it may still wait; that it was asked or is
        closed; or that it waits for a Promised Topic. "" for none.
    """
    if lead is None or overwhelmed:
        return ""
    if lead.closed:
        return f"\n\n{LEAD_CLOSED_FOR_CASUAL_PLANNER.format(moment=lead.moment)}"
    if lead.asked:
        return f"\n\n{LEAD_ASKED_FOR_CASUAL_PLANNER.format(moment=lead.moment)}"
    if lead.waits_for_promised_topic:
        return f"\n\n{LEAD_WAITS_FOR_PROMISED_TOPIC}"
    learned = (
        f" Learned so far: {'; '.join(lead.learned_so_far)}."
        if lead.learned_so_far
        else ""
    )
    note = LEAD_OPEN_FOR_CASUAL_PLANNER.format(
        origin=lead_origin(lead),
        moment=lead.moment,
        learned=learned,
        deadline=(
            LEAD_MUST_BE_ASKED_NOW if lead.must_be_asked_now else LEAD_MAY_STILL_WAIT
        ),
    )
    return f"\n\n{note}"


def lead_origin(lead: ChatLead) -> str:
    """Say where a chat's open Lead came from, for the Casual Planner.

    Args:
        lead: The chat's Lead.

    Returns:
        That this chat's Check-in opened it, that it was carried over from
        an earlier chat, or "" for one set in this chat.
    """
    if lead.opened_by_check_in is not None:
        return LEAD_OPENED_BY_CHECK_IN
    if lead.carried is not None:
        return LEAD_FROM_EARLIER_CHAT
    return ""


def patterns_to_show(patterns: Sequence[Pattern]) -> dict[int, Pattern]:
    """Number the Patterns the Casual Planner checks a strong moment against.

    Args:
        patterns: The User's Patterns.

    Returns:
        Those that haven't Faded, by number from 1.
    """
    return dict(
        enumerate(
            [pattern for pattern in patterns if pattern.status != PatternStatus.FADED],
            start=1,
        )
    )


def describe_patterns_for_casual_planner(patterns: dict[int, Pattern]) -> str:
    """Write the Patterns Zeph already knows, as the Casual Planner reads them.

    Args:
        patterns: The Patterns, by number.

    Returns:
        The rule and one line per Pattern, e.g. "[1] When asked for a
        favour → says yes at once", after a blank line; "" for none.
    """
    if not patterns:
        return ""
    lines = "\n".join(
        f"[{number}] {pattern.situation} → {pattern.response}"
        for number, pattern in patterns.items()
    )
    return f"\n\n{PATTERNS_FOR_CASUAL_PLANNER}\n{lines}"


def describe_lead_for_director(lead: ChatLead | None) -> str:
    """Write the waiting Lead as the Director reads it.

    Args:
        lead: Where the chat's Lead stands; None for none.

    Returns:
        The note; "" unless one waits to be asked.
    """
    if lead is None or not lead.is_waiting_to_be_asked:
        return ""
    return LEAD_NOTE_FOR_DIRECTOR.format(moment=lead.moment)


def describe_lead_for_stage_planner(lead: ChatLead | None) -> str:
    """Write the waiting Lead as a Stage Planner reads it.

    Args:
        lead: Where the chat's Lead stands; None for none.

    Returns:
        The note, with the one reason it adds to hold the Journey back;
        "" unless one waits to be asked.
    """
    if lead is None or not lead.is_waiting_to_be_asked:
        return ""
    return LEAD_NOTE_FOR_STAGE_PLANNER.format(moment=lead.moment)


def format_lead_for_reply(form: CasualPlanForm, lead: ChatLead | None) -> str:
    """Write the reply's section on a Lead set in this chat.

    A carried-over Lead goes in with the reply's Curiosities instead
    (`LEAD_CARRIED_FOR_REPLY`).

    Args:
        form: The form the reply follows.
        lead: Where the chat's Lead stood before this reply; None when
            this plan sets it.

    Returns:
        How to ask for another Occasion, or to reflect the one their story
        gave; "" when the reply does neither, or the Lead was carried
        over.
    """
    if form.lead_choice not in PUSHES or (lead is not None and lead.carried):
        return ""
    aim = form.learning_aim
    moment = (aim.moment if aim is not None and is_lead_aim(aim) else "") or (
        lead.moment if lead is not None else ""
    )
    template = (
        LEAD_ASK_FOR_REPLY
        if form.lead_choice == LeadChoice.ASK
        else LEAD_REFLECT_FOR_REPLY
    )
    return template.format(moment=moment)


def describe_lead_why(learned_so_far: Sequence[str]) -> str:
    """Write why Zeph wonders, for a Lead Curiosity.

    Args:
        learned_so_far: What the Lead's Learning Aim learned.

    Returns:
        E.g. "They shared this moment and it matters to them. Zeph is
        looking for one more time it happened. Learned so far: ...".
    """
    learned = f" Learned so far: {'; '.join(learned_so_far)}." if learned_so_far else ""
    return LEAD_WHY.format(learned=learned)


def settle_raised_lead(
    curiosity: Curiosity,
    reaction: ThreadReaction | None,
    found_too_few_occasions: bool = False,
) -> Curiosity:
    """Decide where a Lead Curiosity raised in an ended Conversation stands.

    Args:
        curiosity: The Lead Curiosity, as judged so far.
        reaction: How the User took it; None if not known.
        found_too_few_occasions: Whether the Pattern step looked at this
            Lead and code counted fewer than 2 separate Occasions. Code's
            count decides, so the keeping model's "learned" doesn't close
            it then.

    Returns:
        Closed once learned, brushed off or asked to drop, or tried in 2
        chats without another Occasion; otherwise waiting for the next
        chat, with no first day to ask. One the model called learned
        while code counted too few Occasions is never kept as learned.
    """
    closed_as_learned_too_early = (
        found_too_few_occasions and curiosity.outcome == CuriosityOutcome.LEARNED
    )
    if curiosity.state == CuriosityState.CLOSED and not closed_as_learned_too_early:
        return curiosity
    outcome = None if closed_as_learned_too_early else curiosity.outcome
    if (
        reaction in LEAD_CLOSING_REACTIONS
        or curiosity.times_raised >= LEAD_CHATS_TO_TRY
    ):
        return replace(curiosity, state=CuriosityState.CLOSED, outcome=outcome)
    return replace(
        curiosity, state=CuriosityState.WAITING, not_before=None, outcome=outcome
    )


@dataclass(frozen=True)
class OpenLead:
    """A Lead the Pattern step is shown when a Conversation ends.

    Attributes:
        moment: The moment, as a situation → response guess.
        curiosity: The Lead Curiosity that carries it; None for the Lead
            the Conversation that just ended set itself, held only as its
            Learning Aim so far.
    """

    moment: str
    curiosity: Curiosity | None = None

    @property
    def occasion_ids(self) -> tuple[UUID, ...]:
        """The Observations found for it at earlier Conversation ends.

        Returns:
            Their IDs; none for a Lead set in the Conversation that just
            ended.
        """
        return self.curiosity.occasion_ids if self.curiosity is not None else ()


@dataclass(frozen=True)
class LeadOutcome:
    """What the Pattern step found for one open Lead.

    Attributes:
        lead: The Lead.
        observations: Every Observation found for it so far, with why each
            fits, by Observation ID.
        pattern: The Pattern code made from it, once its Observations tell
            2 separate Occasions; None with fewer.
    """

    lead: OpenLead
    observations: dict[UUID, tuple[Observation, str]]
    pattern: Pattern | None = None

    @property
    def occasion_ids(self) -> tuple[UUID, ...]:
        """The Observations found for the Lead so far.

        Returns:
            Their IDs.
        """
        return tuple(self.observations)


def open_leads(
    casual_plans: Sequence[CasualPlan], curiosities: Sequence[Curiosity]
) -> list[OpenLead]:
    """List the Leads the Pattern step looks for Occasions of.

    Args:
        casual_plans: The Casual Plans of the Conversation that just
            ended, oldest first.
        curiosities: The User's waiting Curiosities and those raised in
            that Conversation.

    Returns:
        The Lead Curiosities not closed or brushed off, oldest first, then
        the Lead the Conversation set itself, unless they brushed it off.
        A Lead its aim marked learned is still listed: code counts the
        Occasions. A chat has one Lead, so once a plan of the Conversation
        held a carried-over Lead, no aim of it is a Lead of its own.
    """
    carried = [
        OpenLead(moment=curiosity.moment or curiosity.question, curiosity=curiosity)
        for curiosity in sorted(curiosities, key=lambda item: item.created_at)
        if is_lead(curiosity)
        and curiosity.state != CuriosityState.CLOSED
        and curiosity.reaction not in LEAD_CLOSING_REACTIONS
    ]
    held_a_carried_lead = any(
        is_lead_aim(plan.form.learning_aim)
        and not is_own_lead_aim(plan.form.learning_aim)
        for plan in casual_plans
    )
    if held_a_carried_lead or lead_was_brushed_off(casual_plans):
        return carried
    own = [
        OpenLead(moment=held.aim.moment or held.aim.aim)
        for held in aims_held_in(casual_plans)
        if is_own_lead_aim(held.aim) and not held.brushed_off
    ]
    return [*carried, *own[-1:]]


def moment_parts(moment: str) -> tuple[str, str]:
    """Split a Lead's moment into its situation and its response.

    Args:
        moment: The moment, e.g. "when she needed support, her daughter
            and twin weren't there → she is giving up on them".

    Returns:
        The situation and the response, split at the first "→", or with
        none at the first "->"; a moment with no arrow, or nothing on one
        side of it, is both.
    """
    for arrow in MOMENT_ARROWS:
        situation, found, response = moment.partition(arrow)
        if found and situation.strip() and response.strip():
            return situation.strip(), response.strip()
    return moment.strip(), moment.strip()


def lead_curiosity_after(outcome: LeadOutcome) -> Curiosity | None:
    """Bring a Lead Curiosity up to date with what the Pattern step found.

    Args:
        outcome: What the step found for its Lead.

    Returns:
        With a Pattern made, the Curiosity closed as learned; one that is
        also a Promised Topic stays, as a plain Promised Topic that is no
        longer a Lead, so Zeph still keeps its word. With no Pattern yet,
        the Curiosity holding the Observations found so far. None for a
        Lead with no Curiosity.
    """
    curiosity = outcome.lead.curiosity
    if curiosity is None:
        return None
    if outcome.pattern is None:
        return replace(curiosity, occasion_ids=outcome.occasion_ids)
    if curiosity.promised:
        return replace(curiosity, purpose=None, moment=None, occasion_ids=())
    return replace(
        curiosity,
        state=CuriosityState.CLOSED,
        outcome=CuriosityOutcome.LEARNED,
        occasion_ids=outcome.occasion_ids,
    )
