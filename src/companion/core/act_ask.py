"""An Act Tier User asking for help directly (ADR-0042, ADR-0044, GRILL D2, Q10).

When the Conversation Director picks an Act Tier User's Direct ask, the Act
Stage Planner is shown which case applies (no possible reason on the topic,
or open ones none Supported yet) with that moment's example lines, and says
what they chose: look at why now or another time, practices now, or hear
Zeph's theory. Once the reply is sent, code turns their choice into the
next Direction: Understand on the Formulation made at once or the theory
told, Act on the practices Journey, or Casual for another time.

Looking at why now makes a Formulation at once: their words are kept as an
Observation right then, one model call writes a possible reason grounded in
one construct or mechanism entry (or says none fits), and the reply tells
it. Another time makes an Understand Journey, whose Follow-up comes at the
time they pick. Practices now starts an Act Journey at "pick a practice".
Nothing is saved until the reply is sent.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from companion.core.change_plan_rules import new_change_plan
from companion.core.formulation_read import is_whole_number
from companion.core.formulation_rules import (
    EvidenceCounts,
    counts_for,
    is_held_back,
    is_open,
    mark_shared,
    strength_of,
)
from companion.core.formulations import (
    FORMULATION_KNOWLEDGE_TYPES,
    FormulationAnswer,
    describe_frameworks,
    describe_lines,
    read_formulation_answer,
    read_text_list,
)
from companion.core.journey_evidence import evidence_context_for
from companion.core.journey_rules import (
    OPEN_STEP_STATUSES,
    next_step,
    plain_name_from,
    practices_now_journey,
    reach_step,
    step_of,
    understand_journey,
    understand_journey_for,
)
from companion.core.knowledge_retrieval import format_knowledge_entry, fuse_rankings
from companion.core.life_threads import read_text
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ActAsk,
    ActAskCase,
    ActAskUnderstand,
    ChatLine,
    ChatRole,
    ConversationMessage,
    Direction,
    EvidenceContext,
    EvidenceStance,
    Formulation,
    FormulationChanges,
    FormulationEvidence,
    FormulationStatus,
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    KnowledgeEntry,
    MessageDirection,
    MessageKind,
    ModelStep,
    Observation,
    ObservationToSave,
    ObservationType,
    Tier,
    UserSnapshot,
)
from companion.core.observations import OBSERVATION_TYPES, describe_observation
from companion.core.patterns import read_number
from companion.core.platform_settings import (
    FORMULATION_AT_ONCE_MODEL,
    FORMULATION_AT_ONCE_PROMPT,
    FORMULATION_AT_ONCE_THINKING,
    FORMULATION_KNOWLEDGE_ENTRIES,
    INVITATION_LINES_ACT_NO_FORMULATION,
    INVITATION_LINES_ACT_OPEN_FORMULATIONS,
    INVITATION_LINES_FOLLOW_UP_TIME,
    JOURNEY_EVIDENCE_CONTEXT_MESSAGES,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

BEFORE_PLAN = frozenset(
    {JourneyStepName.CHOOSE_A_CHANGE, JourneyStepName.PICK_A_PRACTICE}
)

ACT_ASK_HEADER = (
    'If they ask you for help with something themselves ("what can I do about '
    'this?", "how do I stop…?"), fill "act_ask". First time they ask, choose '
    "nothing yet: the reply offers them the choice. Which case fits their "
    "topic:"
)
NO_FORMULATION_CASE = (
    '- "no_formulation": you have no possible reason on this topic. Say you can '
    "suggest practices now, and ask whether they'd also like to look at why it "
    "happens first. Example lines, never word for word, in your own voice:"
)
OPEN_FORMULATIONS_CASE = (
    '- "open_formulations": one of your theories below is on this topic. Say '
    "you've noticed something and have your own theories, and ask whether they "
    "want to hear them or get practices now; never say the theory yet. Example "
    "lines, never word for word, in your own voice:"
)
THEORIES_HEADER = (
    "Your theories on them, none they've recognised yet, strongest first, by "
    'number (for "theory" when they ask to hear one: the strongest on their '
    "topic):"
)
CHOICES_NOTE = (
    "When your earlier plans in this Conversation offered them the choice "
    'and their latest message answers it, always fill "act_ask" again with '
    "their choice: that is the only way a possible reason is made, a time is "
    'kept or practices are started. "understand": "now" to look at why now (a '
    'possible reason is made at once from their words), "another_time" to look '
    'at it another day (then ask when); "practices_now": true for practices now '
    '(also with "understand" when they want both); "theory": the number of the '
    "theory they asked to hear. "
    '"quote" is their exact words describing what they '
    "want help with, copied character for character from one of their own "
    'texts; "about" says it in one plain sentence about them; '
    '"observation_type" is one of experience, behaviour, emotion, belief, '
    "value, preference, intention."
)
OFFER_NO_FORMULATION = (
    "They asked you for help with this: {about} Say you can suggest practices "
    "now, and ask whether they'd also like to look at why it happens first, now "
    "or another day. Give no practice yet and no reason why; just offer the "
    "choice, warmly, in your own voice, in the spirit of:\n{lines}"
)
OFFER_OPEN_FORMULATIONS = (
    "They asked you for help with this: {about} Say you've noticed something "
    "and have your own theories, and ask whether they want to hear them or get "
    "practices now. Never say the theory yet; just offer the choice, warmly, in "
    "your own voice, in the spirit of:\n{lines}"
)
SHARE_MADE_AT_ONCE = (
    "They asked to look at why. Tell them this possible reason now, in plain "
    "words, as a possibility you have, never a fact or a diagnosis, then ask "
    "how it sits with them. It is part of the plan, not an extra to leave out: "
    "{hypothesis}{knowledge}"
)
NONE_FITS = (
    "They asked to look at why, but no idea you know fits what they described. "
    "Say so honestly, in a sentence, and never make up a reason or guess at "
    "one. Offer them practices instead. It is part of the plan, not an extra "
    "to leave out."
)
COULD_NOT_MAKE = (
    "They asked to look at why, but you couldn't put a possible reason together "
    "just now. Say you'd like to think about it a bit more, and offer them "
    "practices meanwhile; never make up a reason."
)
ANOTHER_TIME = (
    "They'd like to look at why another time. If they haven't said when, ask "
    "what day and time would suit them, in the spirit of:\n{lines}\nIf they "
    "have, agree it warmly and ask nothing more about it now."
)
PRACTICES_NOW = (
    "They want practices now. Suggest one or two that fit what they described, "
    'only from the practices in the knowledge given, each as "want to try…?", '
    'with how to do it, and let them choose. Check each one\'s "not when" '
    "first and leave out any that doesn't suit them. If none is given or none "
    "fits, say so honestly; never make one up."
)
SHARE_THEORY = (
    "They asked to hear your theory. Tell it now, in plain words, as a "
    "possibility you have, never a fact or a diagnosis, then ask how it sits "
    "with them. It is part of the plan, not an extra to leave out: {hypothesis}"
)


@dataclass(frozen=True)
class AtOnceCall:
    """What a Formulation-made-at-once call is shown, and is checked against.

    Attributes:
        knowledge_by_number: The construct and mechanism entries shown, by
            number. Only these may be linked.
        observation: The Observation it rests on, saved or still to save.
    """

    knowledge_by_number: Mapping[int, KnowledgeEntry]
    observation: Observation


@dataclass(frozen=True)
class PreparedAsk:
    """What a reply does about a direct ask, worked out before it is written.

    Attributes:
        act_ask: The ask, as the Casual Planner read it.
        reply_section: What the reply is told to do about it.
        new_observation: The Observation to keep once the reply is sent;
            None for none.
        formulation: The Formulation made at once, to save once the reply
            is sent; None for none.
        understand_journey: The Understand Journey whose step the reply
            took, to reach once the reply is sent: they looked at why (a
            Formulation made, or none fits); None for none.
        theory: The theory to mark shared once the reply is sent; None for
            none.
        practices_formulation_id: The Formulation an Act Journey started for
            practices now is about; None for none.
        goal_context: The exchange around their words and a note on what
            they show, kept with the goal of the practices Journey; None
            when their words aren't in their texts.
        their_yes: Their words asking to hear the theory, kept as Share's
            outcome; None for none.
        their_yes_context: The exchange around their yes; None for none.
    """

    act_ask: ActAsk
    reply_section: str
    new_observation: Observation | None = None
    formulation: Formulation | None = None
    understand_journey: Journey | None = None
    theory: Formulation | None = None
    practices_formulation_id: UUID | None = None
    goal_context: EvidenceContext | None = None
    their_yes: str | None = None
    their_yes_context: EvidenceContext | None = None


@dataclass(frozen=True)
class NextDirection:
    """The Direction a Direct ask choice leads the next reply to.

    Attributes:
        direction: What the next reply is for.
        journey_id: The Journey it works on; None for Casual.
    """

    direction: Direction
    journey_id: UUID | None = None


CASUAL_NEXT = NextDirection(Direction.CASUAL)
THEIR_YES_NOTE = "They asked to hear Zeph's theory."


@dataclass(frozen=True)
class AtOnceResult:
    """What looking at why, now or another time, gives the reply and keeps.

    Attributes:
        reply_section: What the reply is told; "" for nothing.
        formulation: The Formulation made at once; None for none.
        new_observation: The Observation to keep once the reply is sent;
            None for none.
        settled: Whether the ask to look at why now was answered: a
            Formulation made, or none fits. Only then does an Understand
            Journey end.
    """

    reply_section: str = ""
    formulation: Formulation | None = None
    new_observation: Observation | None = None
    settled: bool = False


NOT_MADE = AtOnceResult()


@dataclass(frozen=True)
class AskContext:
    """What the reply knows that a direct ask draws on.

    Attributes:
        recent: The Recent Messages, where their quote must be found.
        theories: The theories the Casual Planner was shown, by number.
        taken_step_id: The Journey Step the reply takes; None for none.
    """

    recent: RecentMessages
    theories: Mapping[int, Formulation] = field(default_factory=dict)
    taken_step_id: UUID | None = None


def open_theories(
    formulations: Sequence[Formulation], counts_by_id: Mapping[UUID, EvidenceCounts]
) -> dict[int, Formulation]:
    """Number the User's theories that could be shared when they ask to hear one.

    Args:
        formulations: All of the User's Formulations, the first written first.
        counts_by_id: Their evidence, added up, by Formulation ID.

    Returns:
        The open ones not Supported and relevant yet, and not held back by
        brush-offs, by number from 1: the strongest first, the oldest on a
        tie.
    """
    theories = [
        formulation
        for formulation in formulations
        if is_open(formulation)
        and formulation.status != FormulationStatus.SUPPORTED_AND_RELEVANT
        and not is_held_back(formulation, counts_for(formulation, counts_by_id))
    ]
    strongest_first = sorted(
        theories,
        key=lambda formulation: (
            -strength_of(counts_for(formulation, counts_by_id)),
            formulation.created_at,
        ),
    )
    return dict(enumerate(strongest_first, start=1))


def bullet_lines(lines: Sequence[str]) -> str:
    """Write example lines as bullets.

    Args:
        lines: The lines.

    Returns:
        One "- " line each.
    """
    return "\n".join(f"- {line}" for line in lines)


def describe_act_ask(
    theories: Mapping[int, Formulation],
    no_formulation_lines: Sequence[str],
    open_formulations_lines: Sequence[str],
) -> str:
    """Write the direct-ask section of the Casual Plan's input.

    Args:
        theories: The User's theories that could be shared, by number.
        no_formulation_lines: The example lines for the "no Formulation"
            case.
        open_formulations_lines: The example lines for the "open
            Formulations" case.

    Returns:
        The section with a blank line before it: the cases with their lines
        (the "open Formulations" one only with theories), the theories and
        how to fill the choice.
    """
    parts = [
        ACT_ASK_HEADER,
        f"{NO_FORMULATION_CASE}\n{bullet_lines(no_formulation_lines)}",
    ]
    if theories:
        parts.append(
            f"{OPEN_FORMULATIONS_CASE}\n{bullet_lines(open_formulations_lines)}"
        )
        parts.append(
            THEORIES_HEADER
            + "\n"
            + "\n".join(
                f"[{number}] {formulation.hypothesis}"
                for number, formulation in theories.items()
            )
        )
    parts.append(CHOICES_NOTE)
    return "\n\n" + "\n".join(parts)


def describe_earlier_act_ask(act_ask: ActAsk) -> str:
    """Write a direct ask an earlier Casual Planner read, for the next one.

    Args:
        act_ask: The ask.

    Returns:
        E.g. "Direct ask for help (no_formulation) about: They say yes to
        everyone. Offered them the choice; nothing chosen yet."
    """
    chosen = [
        f"look at why {act_ask.understand.value.replace('_', ' ')}"
        if act_ask.understand
        else "",
        "practices now" if act_ask.practices_now else "",
        "hear a theory" if act_ask.theory_id else "",
    ]
    choice = ", ".join(item for item in chosen if item)
    outcome = (
        f"They chose: {choice}."
        if choice
        else ("Offered them the choice; nothing chosen yet.")
    )
    return (
        f"Direct ask for help ({act_ask.case.value}) about: {act_ask.about} {outcome}"
    )


def read_act_ask(value: Any, theories: Mapping[int, Formulation]) -> ActAsk | None:
    """Read the form's `act_ask` field.

    Args:
        value: The field, as the model wrote it.
        theories: The theories it was shown, by number.

    Returns:
        The ask; None for none, an unknown case, the "open Formulations"
        case with no theories, or no "about". An unknown choice or theory
        reads as not chosen, and an unknown kind of Observation as a
        behaviour.
    """
    if not isinstance(value, dict):
        return None
    case = value.get("case")
    about = read_text(value, "about")
    if case not in {item.value for item in ActAskCase} or about is None:
        return None
    if case == ActAskCase.OPEN_FORMULATIONS and not theories:
        return None
    understand = value.get("understand")
    theory_number = value.get("theory")
    theory = theories.get(theory_number) if is_whole_number(theory_number) else None
    observation_type = value.get("observation_type")
    return ActAsk(
        case=ActAskCase(case),
        about=about,
        quote=read_text(value, "quote") or "",
        observation_type=(
            ObservationType(observation_type)
            if observation_type in OBSERVATION_TYPES
            else ObservationType.BEHAVIOUR
        ),
        understand=(
            ActAskUnderstand(understand)
            if understand in {item.value for item in ActAskUnderstand}
            else None
        ),
        practices_now=value.get("practices_now") is True,
        theory_id=theory.id if theory is not None else None,
    )


def find_quoted_message(
    quote: str, messages: Sequence[ConversationMessage]
) -> ConversationMessage | None:
    """Find the User's own text a quote comes from, word for word.

    Args:
        quote: Their words, as the Casual Plan copied them.
        messages: The messages to look in, oldest first.

    Returns:
        The newest of their texts holding the quote character for
        character; None when the quote is empty or in none of them.
    """
    if not quote:
        return None
    return next(
        (
            message
            for message in reversed(messages)
            if message.direction == MessageDirection.INCOMING
            and message.kind == MessageKind.TEXT
            and quote in message.content
        ),
        None,
    )


def new_observation(
    act_ask: ActAsk, message: ConversationMessage, user_id: UUID, now: datetime
) -> Observation:
    """Make the Observation of what a User asked help with, from their own words.

    Args:
        act_ask: The ask, with their quote and what it is about.
        message: Their text the quote is in.
        user_id: The User.
        now: When it is made.

    Returns:
        The Observation, kept from that text.
    """
    return Observation(
        id=uuid4(),
        user_id=user_id,
        message_id=message.id,
        type=act_ask.observation_type,
        description=act_ask.about,
        source_excerpt=act_ask.quote,
        occurred_at=message.sent_at,
        created_at=now,
    )


def plan_formulation_at_once(
    entry: dict[str, Any], call: AtOnceCall, now: datetime
) -> Formulation | None:
    """Turn the Formulation the model wrote into one safe to save.

    Args:
        entry: The Formulation, as the model wrote it.
        call: What the model was shown.
        now: When it is made.

    Returns:
        A Formulation with no Pattern, tied to the Observation, Exploring
        and shared now, since the User asked, named by the model or else by
        code from its hypothesis; None when it links no entry
        or one it wasn't shown, or has no hypothesis or reasoning.
    """
    knowledge = call.knowledge_by_number.get(read_number(entry, "knowledge") or 0)
    hypothesis = read_text(entry, "hypothesis")
    reasoning = read_text(entry, "reasoning")
    if knowledge is None or hypothesis is None or reasoning is None:
        if entry.get("knowledge") is not None and knowledge is None:
            logger.warning("Refused a Formulation linking knowledge it wasn't shown")
        return None
    return Formulation(
        id=uuid4(),
        user_id=call.observation.user_id,
        pattern_id=None,
        observation_id=call.observation.id,
        knowledge_version_id=knowledge.version_id,
        hypothesis=hypothesis,
        reasoning=reasoning,
        missing_evidence=read_text_list(entry, "missing_evidence"),
        exploration_questions=read_text_list(entry, "exploration_questions"),
        status=FormulationStatus.EXPLORING,
        created_at=now,
        updated_at=now,
        shared_at=now,
        plain_name=read_text(entry, "plain_name") or plain_name_from(hypothesis),
    )


def supporting_evidence(
    formulation_id: UUID, observation_id: UUID, now: datetime
) -> FormulationEvidence:
    """Link a Formulation made at once to the Observation it rests on.

    Args:
        formulation_id: The Formulation.
        observation_id: The Observation it is tied to.
        now: When it is made.

    Returns:
        The Observation as supporting evidence.
    """
    return FormulationEvidence(
        id=uuid4(),
        formulation_id=formulation_id,
        observation_id=observation_id,
        stance=EvidenceStance.SUPPORTS,
        reasoning="They asked for help with this, in their own words.",
        created_at=now,
    )


def describe_at_once_call(
    call: AtOnceCall,
    snapshot: UserSnapshot,
    recent: RecentMessages,
    memory_lines: Sequence[str],
) -> str:
    """Write what the Formulation-made-at-once model is given.

    The knowledge entries carry only the base fields: a Formulation is the
    Understand stage.

    Args:
        call: The Observation and the knowledge entries shown.
        snapshot: The User.
        recent: The Recent Messages.
        memory_lines: What Zeph remembers about them, one line each.

    Returns:
        The time, what they asked help with and their words, the knowledge
        entries that may be linked, the frameworks they come from, what Zeph
        remembers and the recent messages.
    """
    knowledge = "\n\n".join(
        f"[{number}] "
        f"{format_knowledge_entry(entry, snapshot.tier, step_reads=Tier.UNDERSTAND)}"
        for number, entry in call.knowledge_by_number.items()
    )
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"What they asked help with: {describe_observation(call.observation)}\n"
        f'Their words: "{call.observation.source_excerpt}"\n\n'
        f"Knowledge entries you may link (only these):\n{knowledge or 'None.'}\n\n"
        f"The frameworks these entries come from:\n"
        f"{describe_frameworks(list(call.knowledge_by_number.values()))}\n\n"
        f"What Zeph remembers about them:\n{describe_lines(memory_lines)}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def format_offer(act_ask: ActAsk, snapshot: UserSnapshot) -> str:
    """Write the reply's part when it offers the choice.

    Args:
        act_ask: The ask, nothing chosen yet.
        snapshot: The User, for the example lines.

    Returns:
        What to say, with that case's example lines.
    """
    if act_ask.case == ActAskCase.OPEN_FORMULATIONS:
        lines = snapshot.settings.get(INVITATION_LINES_ACT_OPEN_FORMULATIONS)
        return OFFER_OPEN_FORMULATIONS.format(
            about=act_ask.about, lines=bullet_lines(lines)
        )
    lines = snapshot.settings.get(INVITATION_LINES_ACT_NO_FORMULATION)
    return OFFER_NO_FORMULATION.format(about=act_ask.about, lines=bullet_lines(lines))


def format_made_at_once(
    formulation: Formulation | None, knowledge: KnowledgeEntry | None
) -> str:
    """Write the reply's part when they asked to look at why now.

    Args:
        formulation: The Formulation made; None when none fits.
        knowledge: The entry it rests on; None for none.

    Returns:
        Share it; or say honestly none fits and offer practices.
    """
    if formulation is not None:
        rests_on = (
            f"\nThe idea it rests on: {knowledge.name}: {knowledge.definition}"
            if knowledge is not None
            else ""
        )
        return SHARE_MADE_AT_ONCE.format(
            hypothesis=formulation.hypothesis, knowledge=rests_on
        )
    return NONE_FITS


def made_at_once_in(
    formulations: Sequence[Formulation], since: datetime | None
) -> bool:
    """Say whether a Formulation was made at once since a time.

    Args:
        formulations: The User's Formulations.
        since: When the Conversation started; None for no start known.

    Returns:
        True when one tied to an Observation was made since then, so a
        repeat ask doesn't make a second.
    """
    return since is not None and any(
        formulation.observation_id is not None and formulation.created_at >= since
        for formulation in formulations
    )


def conversation_start(recent: RecentMessages) -> datetime | None:
    """Find when the Conversation being replied in started.

    Args:
        recent: The Recent Messages.

    Returns:
        When its first message among them was sent; None for none.
    """
    return next(
        (
            message.sent_at
            for message in recent.messages
            if message.conversation_id == recent.conversation_id
        ),
        None,
    )


def open_practices_journey(
    journeys: Sequence[Journey], formulation_id: UUID | None
) -> Journey | None:
    """Find a User's Act Journey still open at "pick a practice", if any.

    Args:
        journeys: The User's Journeys.
        formulation_id: The Formulation it would be about; None for none.

    Returns:
        The active Act Journey about the same Formulation (or none) that has
        not got past "pick a practice"; None when there is none.
    """
    return next(
        (
            journey
            for journey in journeys
            if journey.stage == JourneyStage.ACT
            and journey.status == JourneyStatus.ACTIVE
            and journey.formulation_id == formulation_id
            and (step := next_step(journey)) is not None
            and step.step in BEFORE_PLAN
        ),
        None,
    )


def theory_told(
    journey: Journey,
    now: datetime,
    their_yes: str | None = None,
    their_yes_context: EvidenceContext | None = None,
) -> Journey:
    """Move a theory's Understand Journey on once the reply told it.

    They asked to hear it, so Explore and Share are done: Validate is next.
    Share keeps their yes in their words, with its context.

    Args:
        journey: The theory's Understand Journey.
        now: When it was told.
        their_yes: Their words asking to hear it; None for none found.
        their_yes_context: The exchange around their yes and a note; None
            for none.

    Returns:
        The Journey with Explore and Share reached where still open.
    """
    explore = step_of(journey, JourneyStepName.EXPLORE)
    if explore.status in OPEN_STEP_STATUSES:
        journey = reach_step(journey, explore.id, now, None)
    share = step_of(journey, JourneyStepName.SHARE)
    if share.status in OPEN_STEP_STATUSES:
        journey = reach_step(journey, share.id, now, their_yes, their_yes_context)
    return journey


def latest_text_of_theirs(messages: Sequence[ConversationMessage]) -> str | None:
    """Find the User's latest text.

    Args:
        messages: The messages, oldest first.

    Returns:
        Its words; None when they sent none.
    """
    return next(
        (
            message.content
            for message in reversed(messages)
            if message.direction == MessageDirection.INCOMING
            and message.kind == MessageKind.TEXT
        ),
        None,
    )


def next_direction_of(
    understand_journey_id: UUID | None,
    practices_journey_id: UUID | None,
) -> NextDirection:
    """Say which Direction a Direct ask choice leads the next reply to.

    Args:
        understand_journey_id: The Understand Journey of the Formulation
            made at once or the theory told; None for none.
        practices_journey_id: The Act Journey of practices now; None for
            none.

    Returns:
        Understand on a Formulation made or told, else Act at Pick a
        practice, else Casual (another time, or none fits).
    """
    if understand_journey_id is not None:
        return NextDirection(Direction.UNDERSTAND, understand_journey_id)
    if practices_journey_id is not None:
        return NextDirection(Direction.ACT, practices_journey_id)
    return CASUAL_NEXT


def made_since(journeys: Sequence[Journey], since: datetime | None) -> bool:
    """Say whether an Understand Journey was made since a time.

    Args:
        journeys: The User's Journeys.
        since: When the Conversation started; None for no start known.

    Returns:
        True when one was made since then, so "another time" said again in
        the same Conversation doesn't make a second.
    """
    return since is not None and any(
        journey.stage == JourneyStage.UNDERSTAND and journey.created_at >= since
        for journey in journeys
    )


class DirectAsk:
    """Works out and keeps what a reply does when an Act Tier User asks for help."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
    ) -> None:
        """Set up the direct ask.

        Args:
            repositories: Where Observations, Formulations, Journeys and
                knowledge are stored.
            chat_model: Writes a Formulation made at once and records the
                tokens used.
            embedder: Embeds the Observation, and its words to search
                knowledge with.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._embedder = embedder
        self._clock = clock

    def prepare(
        self, snapshot: UserSnapshot, act_ask: ActAsk | None, context: AskContext
    ) -> PreparedAsk | None:
        """Work out what the reply does about a direct ask, before it is written.

        Looking at why now makes the Formulation here (one model call), from
        the Understand Journey's Observation when the reply takes its step,
        else from their quote, found word for word in their own texts.
        Nothing is saved yet.

        Args:
            snapshot: The User being answered.
            act_ask: The ask the Casual Planner read; None for none.
            context: The Recent Messages, theories and step taken.

        Returns:
            What to tell the reply and what to keep once it is sent; None
            when they didn't ask.
        """
        if act_ask is None:
            return None
        if not act_ask.chose:
            return PreparedAsk(
                act_ask=act_ask, reply_section=format_offer(act_ask, snapshot)
            )
        journey = self._understand_journey_taken(
            snapshot.user.id, context.taken_step_id
        )
        theory = next(
            (
                formulation
                for formulation in context.theories.values()
                if formulation.id == act_ask.theory_id
            ),
            None,
        )
        made = NOT_MADE
        if act_ask.understand == ActAskUnderstand.NOW:
            made = self._make_at_once(snapshot, act_ask, context, journey)
        elif act_ask.understand == ActAskUnderstand.ANOTHER_TIME:
            made = self._keep_for_another_time(snapshot, act_ask, context, journey)
        sections = [
            SHARE_THEORY.format(hypothesis=theory.hypothesis) if theory else "",
            made.reply_section,
            PRACTICES_NOW if act_ask.practices_now else "",
        ]
        about_id = made.formulation.id if made.formulation else None
        if about_id is None and theory is not None:
            about_id = theory.id
        size = snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES)
        goal_context = (
            evidence_context_for(
                context.recent.messages, act_ask.quote, act_ask.about, size
            )
            if act_ask.practices_now
            else None
        )
        their_yes = latest_text_of_theirs(context.recent.messages) if theory else None
        return PreparedAsk(
            act_ask=act_ask,
            reply_section="\n\n".join(section for section in sections if section),
            new_observation=made.new_observation,
            formulation=made.formulation,
            understand_journey=journey if made.settled else None,
            theory=theory,
            practices_formulation_id=about_id,
            goal_context=goal_context,
            their_yes=their_yes,
            their_yes_context=evidence_context_for(
                context.recent.messages, their_yes, THEIR_YES_NOTE, size
            ),
        )

    def record(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        prepared: PreparedAsk | None,
    ) -> NextDirection | None:
        """Keep what a sent reply did about a direct ask.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            prepared: What the reply did; None for no ask.

        Returns:
            The Direction their choice leads the next reply to; None when
            they chose nothing yet.
        """
        if prepared is None or not prepared.act_ask.chose:
            return None
        now = self._clock.now()
        understand_journey_id: UUID | None = None
        if prepared.new_observation is not None:
            self._keep_observation(prepared.new_observation)
        if prepared.formulation is not None:
            understand_journey_id = self._keep_formulation(prepared.formulation, now)
        if prepared.understand_journey is not None:
            self._end_understand_journey(prepared.understand_journey.id, snapshot, now)
        elif (
            prepared.act_ask.understand == ActAskUnderstand.ANOTHER_TIME
            and prepared.new_observation is not None
        ):
            self._start_understand_journey(
                snapshot, conversation_id, prepared.new_observation, prepared, now
            )
        shared = mark_shared(prepared.theory, now) if prepared.theory else None
        if shared is not None:
            self._repositories.formulations.update_statuses([shared])
        if prepared.theory is not None and understand_journey_id is None:
            understand_journey_id = self._tell_theory(snapshot, prepared, now)
        practices_journey_id = (
            self._start_practices_journey(
                snapshot,
                prepared.practices_formulation_id,
                prepared.act_ask.quote or prepared.act_ask.about,
                prepared.goal_context,
                now,
            )
            if prepared.act_ask.practices_now
            else None
        )
        return next_direction_of(understand_journey_id, practices_journey_id)

    def _tell_theory(
        self, snapshot: UserSnapshot, prepared: PreparedAsk, now: datetime
    ) -> UUID | None:
        """Move the told theory's Understand Journey on to Validate.

        A theory with no Understand Journey open gets one, at Validate.

        Args:
            snapshot: The User.
            prepared: What the reply did, with the theory it told and their
                yes.
            now: When it was told.

        Returns:
            Its Understand Journey's ID; None when none could be made.
        """
        theory = prepared.theory
        if theory is None:
            return None
        store = self._repositories.journeys
        journey = next(
            (
                item
                for item in store.list_for_user(snapshot.user.id)
                if item.stage == JourneyStage.UNDERSTAND
                and item.formulation_id == theory.id
                and item.status != JourneyStatus.ENDED
            ),
            None,
        )
        if journey is None:
            journey = understand_journey_for(theory, now)
            if journey is None:
                return None
        store.save(
            theory_told(journey, now, prepared.their_yes, prepared.their_yes_context)
        )
        return journey.id

    def _keep_observation(self, observation: Observation) -> None:
        """Save the Observation of what they asked help with, embedded.

        Args:
            observation: The Observation.
        """
        [embedding] = self._embedder.embed_passages([describe_observation(observation)])
        self._repositories.observations.add_many(
            [ObservationToSave(observation=observation, embedding=embedding)]
        )

    def _keep_formulation(self, formulation: Formulation, now: datetime) -> UUID | None:
        """Save a Formulation made at once, its Observation as its evidence.

        It was told in the reply, so its Understand Journey starts at
        Validate.

        Args:
            formulation: The Formulation, tied to its Observation.
            now: When it is saved.

        Returns:
            Its Understand Journey's ID; None when none was made.
        """
        evidence = (
            (supporting_evidence(formulation.id, formulation.observation_id, now),)
            if formulation.observation_id is not None
            else ()
        )
        self._repositories.formulations.save_changes(
            FormulationChanges(added=(formulation,), evidence=evidence)
        )
        journey = understand_journey_for(formulation, now)
        if journey is None:
            return None
        self._repositories.journeys.save(journey)
        return journey.id

    def _end_understand_journey(
        self, journey_id: UUID, snapshot: UserSnapshot, now: datetime
    ) -> None:
        """Reach Explore once they looked at why: the Journey ends.

        The Journey is read again, so what the reply's step taking saved
        just before is kept.

        Args:
            journey_id: The Understand Journey.
            snapshot: The User.
            now: When it was reached.
        """
        store = self._repositories.journeys
        journey = next(
            (
                item
                for item in store.list_for_user(snapshot.user.id)
                if item.id == journey_id
            ),
            None,
        )
        if journey is not None:
            explore = step_of(journey, JourneyStepName.EXPLORE)
            store.save(reach_step(journey, explore.id, now, None))

    def _start_understand_journey(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        observation: Observation,
        prepared: PreparedAsk,
        now: datetime,
    ) -> None:
        """Make the Understand Journey of "another time", with its step raised.

        The step raised by the User in this Conversation is judged at its
        end, so the time they give is kept and its Follow-up comes then.

        Args:
            snapshot: The User.
            conversation_id: The Conversation.
            observation: The Observation it starts from.
            prepared: What the reply did.
            now: When they chose.
        """
        journey = understand_journey(
            snapshot.user.id, observation.id, prepared.act_ask.about, now
        )
        store = self._repositories.journeys
        store.save(journey)
        store.record_ask(
            snapshot.user.id,
            JourneyAsk(
                journey_step_id=journey.steps[0].id,
                conversation_id=conversation_id,
                asked_at=now,
                raised_by=JourneyAskRaiser.USER,
            ),
        )

    def _start_practices_journey(
        self,
        snapshot: UserSnapshot,
        formulation_id: UUID | None,
        goal: str,
        goal_context: EvidenceContext | None,
        now: datetime,
    ) -> UUID:
        """Start the Act Journey of "practices now", unless one is open already.

        It is saved with its Change Plan in one transaction, so Pick a
        practice can find practices from the goal when there is no
        Formulation.

        Args:
            snapshot: The User.
            formulation_id: The Formulation it is about; None for none.
            goal: What they want help with, in their words.
            goal_context: The exchange around their words and a note on
                what they show; None for none.
            now: When they chose.

        Returns:
            The Act Journey's ID: the one open already, or the new one.
        """
        user_id = snapshot.user.id
        open_already = open_practices_journey(
            self._repositories.journeys.list_for_user(user_id), formulation_id
        )
        if open_already is not None:
            return open_already.id
        journey = practices_now_journey(user_id, formulation_id, now)
        with self._repositories.transaction() as transaction:
            transaction.repositories.journeys.save(journey)
            transaction.repositories.change_plans.save(
                new_change_plan(user_id, journey.id, goal, now, goal_context)
            )
        return journey.id

    def _understand_journey_taken(
        self, user_id: UUID, taken_step_id: UUID | None
    ) -> Journey | None:
        """Find the Understand Journey whose step the reply takes, if any.

        Args:
            user_id: The User.
            taken_step_id: The Journey Step the reply takes; None for none.

        Returns:
            The active Understand Journey with an Observation that holds that
            step; None otherwise.
        """
        if taken_step_id is None:
            return None
        return next(
            (
                journey
                for journey in self._repositories.journeys.list_for_user(user_id)
                if journey.stage == JourneyStage.UNDERSTAND
                and journey.status == JourneyStatus.ACTIVE
                and journey.observation_id is not None
                and any(step.id == taken_step_id for step in journey.steps)
            ),
            None,
        )

    def _keep_for_another_time(
        self,
        snapshot: UserSnapshot,
        act_ask: ActAsk,
        context: AskContext,
        journey: Journey | None,
    ) -> AtOnceResult:
        """Work out what "another time" keeps: their words, for an Understand Journey.

        Args:
            snapshot: The User being answered.
            act_ask: The ask.
            context: The Recent Messages.
            journey: The Understand Journey whose step the reply takes; None
                for none.

        Returns:
            The reply told to ask when, with the Observation to keep; none
            when an Understand Journey is taken or was made in this
            Conversation, or their quote isn't in their texts.
        """
        section = ANOTHER_TIME.format(
            lines=bullet_lines(snapshot.settings.get(INVITATION_LINES_FOLLOW_UP_TIME))
        )
        journeys = self._repositories.journeys.list_for_user(snapshot.user.id)
        if journey is not None or made_since(
            journeys, conversation_start(context.recent)
        ):
            return AtOnceResult(reply_section=section)
        message = find_quoted_message(act_ask.quote, context.recent.messages)
        if message is None:
            logger.warning("A direct ask for another time had no quote in their texts")
            return AtOnceResult(reply_section=section)
        return AtOnceResult(
            reply_section=section,
            new_observation=new_observation(
                act_ask, message, snapshot.user.id, self._clock.now()
            ),
        )

    def _make_at_once(
        self,
        snapshot: UserSnapshot,
        act_ask: ActAsk,
        context: AskContext,
        journey: Journey | None,
    ) -> AtOnceResult:
        """Make a Formulation at once, before the reply is written.

        Args:
            snapshot: The User being answered.
            act_ask: The ask.
            context: The Recent Messages.
            journey: The Understand Journey whose step the reply takes; None
                for none.

        Returns:
            The Formulation, the Observation to keep and what to tell the
            reply; settled once the model answered (a Formulation or none
            fits). Nothing when one was already made at once in this
            Conversation.
        """
        user_id = snapshot.user.id
        now = self._clock.now()
        if made_at_once_in(
            self._repositories.formulations.list_for_user(user_id),
            conversation_start(context.recent),
        ):
            return NOT_MADE
        new: Observation | None = None
        if journey is not None and journey.observation_id is not None:
            observation = self._repositories.observations.get(journey.observation_id)
        else:
            message = find_quoted_message(act_ask.quote, context.recent.messages)
            if message is not None:
                observation = new = new_observation(act_ask, message, user_id, now)
            else:
                observation = None
        if observation is None:
            logger.warning("A direct ask to look at why had no quote in their texts")
            return AtOnceResult(reply_section=COULD_NOT_MAKE)
        call = AtOnceCall(
            knowledge_by_number=dict(
                enumerate(self._find_knowledge(snapshot, observation), start=1)
            ),
            observation=observation,
        )
        try:
            answer = self._ask(snapshot, call, context.recent)
        except Exception:
            logger.exception("The Formulation made at once failed")
            return AtOnceResult(reply_section=COULD_NOT_MAKE)
        if answer is None:
            logger.warning("The Formulation made at once gave no readable answer")
            return AtOnceResult(reply_section=COULD_NOT_MAKE)
        formulation = (
            plan_formulation_at_once(answer.formulation, call, now)
            if answer.formulation is not None
            else None
        )
        knowledge = next(
            (
                shown
                for shown in call.knowledge_by_number.values()
                if formulation is not None
                and shown.version_id == formulation.knowledge_version_id
            ),
            None,
        )
        return AtOnceResult(
            reply_section=format_made_at_once(formulation, knowledge),
            formulation=formulation,
            new_observation=new,
            settled=True,
        )

    def _find_knowledge(
        self, snapshot: UserSnapshot, observation: Observation
    ) -> list[KnowledgeEntry]:
        """Find the construct and mechanism entries a Formulation made at once may link.

        Args:
            snapshot: The User.
            observation: What they asked help with.

        Returns:
            At most the Admin-set number, by meaning and shared words, best
            match first.
        """
        knowledge_base = self._repositories.knowledge_base
        search_text = f"{observation.description} {observation.source_excerpt}"
        limit = snapshot.settings.get(FORMULATION_KNOWLEDGE_ENTRIES)
        return fuse_rankings(
            [
                knowledge_base.closest_in_meaning(
                    self._embedder.embed_query(search_text),
                    min_closeness=0.0,
                    limit=limit,
                    types=FORMULATION_KNOWLEDGE_TYPES,
                ),
                knowledge_base.matching_words(
                    search_text, limit=limit, types=FORMULATION_KNOWLEDGE_TYPES
                ),
            ],
            limit,
        )

    def _ask(
        self, snapshot: UserSnapshot, call: AtOnceCall, recent: RecentMessages
    ) -> FormulationAnswer | None:
        """Ask the model for the Formulation, once more if it can't be read.

        Args:
            snapshot: The User.
            call: What the model is shown.
            recent: The Recent Messages.

        Returns:
            Its answer, whose Formulation is None when none fits; None if
            both answers were unreadable.
        """
        settings = snapshot.settings
        description = describe_at_once_call(
            call,
            snapshot,
            recent,
            [
                item.content
                for item in self._repositories.user_memory.list_items(snapshot.user.id)
            ],
        )
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.FORMULATION_AT_ONCE,
                model=settings.get(FORMULATION_AT_ONCE_MODEL),
                thinking=thinking_to_use(
                    settings, FORMULATION_AT_ONCE_MODEL, FORMULATION_AT_ONCE_THINKING
                ),
                instructions=settings.get(FORMULATION_AT_ONCE_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
            read = read_formulation_answer(answer)
            if read is not None:
                return read
        return None
