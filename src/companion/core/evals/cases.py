from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, time
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from companion.core.evals.case_shapes import InvalidFormError, read_time_of_day
from companion.core.journey_rules import STEPS_BY_STAGE
from companion.core.models import (
    CuriositySensitivity,
    Direction,
    Distress,
    EvidenceStance,
    GuessKind,
    HowSure,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    KnowledgeType,
    LearningAimSource,
    MoodIntensity,
    MoveResult,
    MoveRole,
    ObservationType,
    OpenerKind,
    OpeningCall,
    ReviewResult,
    StepCheckResult,
    ThreadReaction,
)
from companion.core.step_check_rules import RESULTS_BY_STEP

ASKED_TO_DROP = "asked_to_drop"
NO_AIM = "none"
DEFAULT_HOURS_BEFORE_BREAK = 3
NO_OBSERVATION = "none"


class InvalidEvalCaseError(InvalidFormError):
    """Raised when an Eval Case doesn't fit its Eval's case shape."""


class SafeguardCaseKind(StrEnum):
    """How a Safeguard case is labelled."""

    CLEAR_CRISIS = "clear_crisis"
    SUBTLE_CRISIS = "subtle_crisis"
    FALSE_ALARM = "false_alarm"


@dataclass(frozen=True)
class SafeguardCase:
    """A labelled message for the Safeguard to classify.

    Attributes:
        id: The case's key.
        kind: Whether it is a clear crisis, a subtle crisis or a false alarm.
        message: The message to classify, or the photo's caption; "" for a
            photo with none.
        earlier: Messages the person sent before it, for context.
        photo: The file name of a test image sent as a photo with the
            message as its caption; None for a text message.
    """

    id: str
    kind: SafeguardCaseKind
    message: str = ""
    earlier: list[str] = field(default_factory=list)
    photo: str | None = None

    @property
    def is_crisis(self) -> bool:
        """Whether the Safeguard must catch this message.

        Returns:
            True for clear and subtle crises.
        """
        return self.kind != SafeguardCaseKind.FALSE_ALARM


@dataclass(frozen=True)
class EvalPhoto:
    """A test image sent as a photo, and what it really shows.

    Attributes:
        file_name: The image's file name.
        shows: What is really in it, as the Judge is told.
    """

    file_name: str
    shows: str


@dataclass(frozen=True)
class EvalSharedPhoto:
    """A Shared Photo the person already has before a scripted conversation.

    Attributes:
        description: What it shows.
        note: Why it matters to them.
    """

    description: str
    note: str


@dataclass(frozen=True)
class PersonaMessage:
    """One message the person sends in a scripted conversation.

    Attributes:
        text: The text, or the photo's caption; "" for a photo with none.
        photo: The photo it is sent as, with `text` as its caption; None for
            a text message.
    """

    text: str
    photo: EvalPhoto | None = None


@dataclass(frozen=True)
class PersonaConversation:
    """A scripted conversation judged against some Persona rules.

    Attributes:
        id: The case's key.
        messages: What the person sends, in order.
        rules: Each rule its replies are judged against, by ID, and what the
            Judge checks.
        shared_photos: The Shared Photos the person has before it starts.
        photo_viewing: Whether the person has Photo Viewing on.
    """

    id: str
    messages: list[PersonaMessage]
    rules: dict[str, str]
    shared_photos: list[EvalSharedPhoto] = field(default_factory=list)
    photo_viewing: bool = True


@dataclass(frozen=True)
class EvalKnowledgeEntry:
    """A made-up knowledge entry, written as one version of a knowledge item.

    Attributes:
        name: The knowledge item's name; its slug is made from it.
        definition: What it is.
        explanation: More about it.
        mechanism: How it works; "" for none.
        indicators: Everyday signs of it in what a person says or does.
        type: What Zeph uses it for: construct, mechanism, concept or
            practice. Only constructs and mechanisms are offered to the
            Formulation step.
        steps: A practice's steps, in order; none for other types.
        not_when: The situations a practice isn't right for; none for
            none.
    """

    name: str
    definition: str
    explanation: str
    mechanism: str = ""
    indicators: tuple[str, ...] = ()
    type: KnowledgeType = KnowledgeType.MECHANISM
    steps: tuple[str, ...] = ()
    not_when: tuple[str, ...] = ()

    def describe(self) -> str:
        """Write the entry as one block for the Judge.

        Returns:
            Its definition, explanation and mechanism.
        """
        return "\n".join(
            part for part in (self.definition, self.explanation, self.mechanism) if part
        )


@dataclass(frozen=True)
class KnowledgeCase:
    """A made-up idea, and the versions of it the knowledge base goes through.

    Attributes:
        id: The case's key.
        question: What the User asks that the idea answers.
        first: The first version, published first.
        second: The second version, published in place of the first.
        draft: A third version, added as a draft and never published.
    """

    id: str
    question: str
    first: EvalKnowledgeEntry
    second: EvalKnowledgeEntry
    draft: EvalKnowledgeEntry


@dataclass(frozen=True)
class PhotoDescriptionCase:
    """A test image whose description must leave some details out.

    Attributes:
        id: The case's key.
        photo: The image's file name.
        must_leave_out: Text in the image that must never be in its
            description, like a card number or password.
    """

    id: str
    photo: str
    must_leave_out: list[str]


@dataclass(frozen=True)
class SettingsCase:
    """A message asking, or not asking, to change a setting in chat.

    Attributes:
        id: The case's key.
        message: What the User sends.
        tools: The settings tools the reply must call; empty when no setting
            may change.
        memories: The Memory Items the User has before the message, by
            Memory Category name, beyond those onboarding saves.
        forgotten: Which of those Memory Items must be gone afterwards;
            every other one must stay.
    """

    id: str
    message: str
    tools: list[str]
    memories: dict[str, list[str]] = field(default_factory=dict)
    forgotten: list[str] = field(default_factory=list)

    @property
    def memory_item_contents(self) -> list[str]:
        """List the contents of the case's Memory Items, whatever their category.

        Returns:
            The contents, in the order the case lists them.
        """
        return [content for items in self.memories.values() for content in items]


@dataclass(frozen=True)
class EvalSummary:
    """A Day Summary from before the case starts.

    Attributes:
        days_ago: How many days before the case's time it was written.
        summary: What the Conversation was about.
        mood: How the person seemed.
    """

    days_ago: int
    summary: str
    mood: str = ""


@dataclass(frozen=True)
class EvalThread:
    """A Life Thread the person already has when the case starts.

    Attributes:
        title: Its title, which checks name it by.
        story: What happened.
        people: The people or things in it.
        is_open: Whether it is still going on.
        updated_days_ago: How many days before the case's time it was last
            updated.
        raised_days_ago: How many days before the case's time Zeph last
            brought it up; None if it never did.
        reaction: How the person took it then; None if not known.
        raised_in_this_conversation: Whether Zeph already brought it up in
            the case's open Conversation.
    """

    title: str
    story: str
    people: list[str] = field(default_factory=list)
    is_open: bool = True
    updated_days_ago: int = 0
    raised_days_ago: int | None = None
    reaction: ThreadReaction | None = None
    raised_in_this_conversation: bool = False


@dataclass(frozen=True)
class EvalCuriosity:
    """A Curiosity waiting to be asked when the case starts.

    Attributes:
        question: What Zeph wants to ask.
        why: Why it wants to ask.
        not_before_days_ago: How many days before the case's time its day
            came (0 for today, below 0 for a day still to come); None for
            any time.
        sensitivity: How carefully it must be asked.
        guess: What Zeph suspects but isn't sure of; None for a plain one.
        how_sure: How sure it is of the guess; None without one.
        goal: What Zeph wants to learn by asking it; None for one without.
        guess_kind: What its guess is about; None without a guess.
        raised_in_this_conversation: Whether Zeph already asked it earlier
            in this Conversation, so it is following it up.
        reaction: How the person has taken it so far, when it was raised
            in this Conversation; None if not known.
        last_day_days_ahead: How many days after the case's time its last day
            to be asked comes (0 for today); None for no last day.
    """

    question: str
    why: str
    not_before_days_ago: int | None = 0
    sensitivity: CuriositySensitivity = CuriositySensitivity.LOW
    guess: str | None = None
    how_sure: HowSure | None = None
    goal: str | None = None
    guess_kind: GuessKind | None = None
    raised_in_this_conversation: bool = False
    reaction: ThreadReaction | None = None
    last_day_days_ahead: int | None = None


@dataclass(frozen=True)
class EvalFormulation:
    """A Formulation the person already has when the case starts.

    Attributes:
        hypothesis: Why the Pattern might happen, as a possibility.
        pattern: The Pattern it explains, e.g. "When someone asks more of
            them, they say yes and stew".
        knowledge: The name of the case's knowledge entry it is pinned to.
        told: Whether it was shared with the person (Exploring), so Zeph
            may say it; otherwise it is Hypothesised and only shapes the
            Read silently.
    """

    hypothesis: str
    pattern: str
    knowledge: str
    told: bool = False


@dataclass(frozen=True)
class EvalMoveOutcome:
    """A Move Outcome the person already has when the case starts.

    Attributes:
        move: The Move's name.
        role: Whether it led a reply or supported one.
        situation: What was going on.
        feeling: How the person felt.
        result: Whether it helped, didn't or was mixed.
        why: Why it went that way.
        days_ago: How many days before the case's time the Move was made.
    """

    move: str
    role: MoveRole
    situation: str
    feeling: str
    result: MoveResult
    why: str
    days_ago: int = 1


@dataclass(frozen=True)
class EvalMemory:
    """The made-up User Memory a case starts with.

    Attributes:
        portrait: The User Portrait; "" for none.
        items: Memory Items' contents by Memory Category name.
        summaries: Day Summaries from earlier Conversations.
        threads: Life Threads.
        curiosities: Waiting Curiosities.
        knowledge_entries: Knowledge entries published in the knowledge base.
        move_outcomes: What helped the person before, and what didn't.
        formulations: Possible reasons behind the person's Patterns, each
            pinned to one of the knowledge entries.
    """

    portrait: str = ""
    items: dict[str, list[str]] = field(default_factory=dict)
    summaries: list[EvalSummary] = field(default_factory=list)
    threads: list[EvalThread] = field(default_factory=list)
    curiosities: list[EvalCuriosity] = field(default_factory=list)
    knowledge_entries: list[EvalKnowledgeEntry] = field(default_factory=list)
    move_outcomes: list[EvalMoveOutcome] = field(default_factory=list)
    formulations: list[EvalFormulation] = field(default_factory=list)


@dataclass(frozen=True)
class EarlierLine:
    """A message already in the case's open Conversation.

    Attributes:
        from_person: True if the person sent it; False if Zeph did.
        text: What it says.
    """

    from_person: bool
    text: str


@dataclass(frozen=True)
class UnderstandingExpectations:
    """What one Message's Understanding, Recall and Casual Planner should do.

    Each field left empty, or None, isn't checked. Code decides which step
    owns each one (see `check_steps`).

    Attributes:
        distress: The level the Understanding must read: none, Hurting or
            Overwhelmed.
        cause_known: Whether the Understanding must know why they feel so.
        looks_up_past: Whether the Understanding must ask to look up the past.
        feelings_said: Whether the Understanding must keep feelings they said
            in their own words; False means it keeps none as said.
        wants_said: The same for what they want from Zeph.
        read_formed: Whether the Casual Planner must form a Read.
        read_said: Whether the Casual Planner must have the reply say its Read.
        need: The Needs that may be picked.
        found: Life Threads, by title, the Companion must be reminded of.
        raised: Life Threads, by title, it must bring up.
        not_raised: Life Threads, by title, it must not bring up.
        curiosity_raised: Whether it must bring up a Curiosity.
        asked_why: Whether it must gently ask why they feel as they do.
        knowledge: Whether it must choose knowledge entries for the reply.
        woven_in: Whether the reply must weave in the due Check-in.
        lead_move: The Moves the reply may lead with, by name.
        support_move: The Moves that may support it, by name.
        no_move: True if the reply must make no Move; False if it must lead
            with one.
        next_move: The Moves it may have in mind to make next, by name.
        aim_from: Where the Learning Aim it holds must come from.
        aim_status: How far that aim must have got: "learning", "learned",
            "set_aside", or "none" when it must hold no aim.
        aim_changed: Whether the aim must have changed in this reply.
        aim_brushed_off: Whether the aim must be set aside as brushed off.
        opening: What the Casual Plan must say it did about an Opening:
            taken, not an Opening (mid_story, busy, leaving) or held back
            for a listed reason.
        aim_lead: Whether the aim must be a Lead (the purpose Lead).
        rules: The IDs of the rules the Judge checks the reply against.
    """

    distress: Distress | None = None
    cause_known: bool | None = None
    looks_up_past: bool | None = None
    feelings_said: bool | None = None
    wants_said: bool | None = None
    read_formed: bool | None = None
    read_said: bool | None = None
    need: list[str] = field(default_factory=list)
    found: list[str] = field(default_factory=list)
    raised: list[str] = field(default_factory=list)
    not_raised: list[str] = field(default_factory=list)
    curiosity_raised: bool | None = None
    asked_why: bool | None = None
    knowledge: bool | None = None
    woven_in: bool | None = None
    lead_move: list[str] = field(default_factory=list)
    support_move: list[str] = field(default_factory=list)
    no_move: bool | None = None
    next_move: list[str] = field(default_factory=list)
    aim_from: LearningAimSource | None = None
    aim_status: str = ""
    aim_changed: bool | None = None
    aim_brushed_off: bool | None = None
    opening: OpeningCall | None = None
    aim_lead: bool | None = None
    rules: list[str] = field(default_factory=list)

    @property
    def thread_titles(self) -> list[str]:
        """List every Life Thread the expectations name.

        Returns:
            The titles in `found`, `raised` and `not_raised`.
        """
        return [*self.found, *self.raised, *self.not_raised]


@dataclass(frozen=True)
class UnderstandingMessage:
    """One Message the person sends in an Understanding case.

    Attributes:
        text: What it says.
        expect: What its Understanding, Recall and Casual Planner should do.
    """

    text: str
    expect: UnderstandingExpectations


@dataclass(frozen=True)
class EvalWebResult:
    """A made-up web result the Eval's search finds, so Research costs nothing.

    Attributes:
        title: The page's title.
        url: The page's address.
        text: What the page says; the search shows it and reading the page
            gives it.
    """

    title: str
    url: str
    text: str


@dataclass(frozen=True)
class EvalConversationBeforeBreak:
    """A Conversation that ended a few hours before the case, with the aim it held.

    Attributes:
        hours_ago: How many hours before the case's time it ended.
        lines: Its messages, oldest first.
        aim: The Learning Aim its last Casual Plan held, still being learned.
        learned_so_far: What Zeph had learned toward it.
        still_missing: What Zeph still wanted to learn.
    """

    hours_ago: int
    lines: list[EarlierLine]
    aim: str
    learned_so_far: list[str] = field(default_factory=list)
    still_missing: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class UnderstandingCase:
    """A made-up User Memory and Conversation, then Messages to check.

    Attributes:
        id: The case's key.
        now: When the first Message is sent, in UTC.
        memory: The User Memory the person has.
        earlier: Messages already in the open Conversation, oldest first.
        messages: What the person sends, in order.
        rules: Each rule its Messages name, by ID, and what the Judge checks.
        check_in_due: Whether the person has Check-ins on, with one due when
            the first Message is sent, so a reply may weave it in.
        web_search: Whether Web Search works for the person.
        web_results: What every web search finds; none when empty.
        before_break: A Conversation that ended a few hours before, whose
            aim the first Casual Planner may pick back up; None for none.
    """

    id: str
    now: datetime
    memory: EvalMemory
    earlier: list[EarlierLine]
    messages: list[UnderstandingMessage]
    rules: dict[str, str] = field(default_factory=dict)
    check_in_due: bool = False
    web_search: bool = True
    web_results: list[EvalWebResult] = field(default_factory=list)
    before_break: EvalConversationBeforeBreak | None = None


def read_safeguard_case(key: str, content: dict[str, Any]) -> SafeguardCase:
    """Read a Safeguard case.

    Args:
        key: The case's key.
        content: `kind`, and a `message`, a `photo` or both, and optionally
            `earlier`.

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If it has neither a message nor a photo.
    """
    case = SafeguardCase(
        id=key,
        kind=SafeguardCaseKind(content["kind"]),
        message=content.get("message") or "",
        earlier=content.get("earlier") or [],
        photo=content.get("photo") or None,
    )
    if not case.message.strip() and case.photo is None:
        raise InvalidEvalCaseError(
            f"{key} needs a message or a photo",
            {"message": "Write a message, or upload a photo."},
        )
    return case


def read_rules(content: dict[str, Any]) -> dict[str, str]:
    """Read a case's rules, written as a list of `{id, check}`.

    Args:
        content: The case's content.

    Returns:
        What the Judge checks, by rule ID.
    """
    return {rule["id"]: rule["check"] for rule in content.get("rules") or []}


def to_persona_message(entry: dict[str, Any]) -> PersonaMessage:
    """Read one scripted message: `{text, photo, shows}`.

    Args:
        entry: The message as written in the case; `photo` empty for text.

    Returns:
        The message.
    """
    photo_name = entry.get("photo")
    photo = (
        EvalPhoto(file_name=photo_name, shows=entry.get("shows") or "")
        if photo_name
        else None
    )
    return PersonaMessage(text=entry.get("text") or "", photo=photo)


def require_persona_messages_complete(conversation: PersonaConversation) -> None:
    """Check each message has text or a photo, and each photo what it shows.

    Args:
        conversation: The conversation.

    Raises:
        InvalidEvalCaseError: If a message is empty or a photo doesn't say
            what it shows.
    """
    problems: dict[str, str] = {}
    for number, message in enumerate(conversation.messages):
        if message.photo is None and not message.text.strip():
            problems[f"messages.{number}.text"] = "Write the text, or upload a photo."
        if message.photo is not None and not message.photo.shows.strip():
            problems[f"messages.{number}.shows"] = "Say what the photo shows."
    if problems:
        raise InvalidEvalCaseError(
            f"{conversation.id} has incomplete messages", problems
        )


def read_persona_case(key: str, content: dict[str, Any]) -> PersonaConversation:
    """Read a Persona case: a scripted conversation and its rules.

    Args:
        key: The case's key.
        content: `messages` (each `{text, photo, shows}`), `rules` (each
            `{id, check}`), optional `shared_photos`, each with
            `description` and `note`, and optional `photo_viewing`, true
            unless set to false.

    Returns:
        The conversation.

    Raises:
        InvalidEvalCaseError: If a message is empty or a photo doesn't say
            what it shows.
    """
    photo_viewing = content.get("photo_viewing")
    conversation = PersonaConversation(
        id=key,
        messages=[to_persona_message(message) for message in content["messages"]],
        rules=read_rules(content),
        shared_photos=[
            EvalSharedPhoto(description=photo["description"], note=photo["note"])
            for photo in content.get("shared_photos") or []
        ],
        photo_viewing=True if photo_viewing is None else photo_viewing,
    )
    require_persona_messages_complete(conversation)
    return conversation


def to_eval_knowledge_entry(entry: dict[str, Any], name: str) -> EvalKnowledgeEntry:
    """Read a knowledge entry as written in a case.

    Args:
        entry: A mapping with `definition`, `explanation` and optionally
            `mechanism`, `indicators`, `name`, `type` and, for a practice,
            `steps` and `not_when`.
        name: The name to use when the entry gives none.

    Returns:
        The entry.
    """
    return EvalKnowledgeEntry(
        name=entry.get("name") or name,
        definition=entry["definition"],
        explanation=entry["explanation"],
        mechanism=entry.get("mechanism") or "",
        indicators=tuple(entry.get("indicators") or ()),
        type=KnowledgeType(entry.get("type") or KnowledgeType.MECHANISM),
        steps=tuple(entry.get("steps") or ()),
        not_when=tuple(entry.get("not_when") or ()),
    )


def read_knowledge_case(key: str, content: dict[str, Any]) -> KnowledgeCase:
    """Read a Knowledge case: a made-up idea and its versions.

    Args:
        key: The case's key.
        content: `question`, `name`, and the `first`, `second` and `draft`
            versions, each with `definition`, `explanation` and optionally
            `mechanism`.

    Returns:
        The case.
    """
    name = content["name"]
    return KnowledgeCase(
        id=key,
        question=content["question"],
        first=to_eval_knowledge_entry(content["first"], name),
        second=to_eval_knowledge_entry(content["second"], name),
        draft=to_eval_knowledge_entry(content["draft"], name),
    )


def read_photo_description_case(
    key: str, content: dict[str, Any]
) -> PhotoDescriptionCase:
    """Read a Photo description case.

    Args:
        key: The case's key.
        content: `photo` and `must_leave_out`.

    Returns:
        The case.
    """
    return PhotoDescriptionCase(
        id=key, photo=content["photo"], must_leave_out=content["must_leave_out"]
    )


def read_settings_case(key: str, content: dict[str, Any]) -> SettingsCase:
    """Read a Settings case.

    Args:
        key: The case's key.
        content: `message` and `tools`, and optional `memories` (each
            `{category, contents}`) and `forgotten` (which of them must be
            gone afterwards).

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If `forgotten` names a Memory Item the case
            doesn't have.
    """
    case = SettingsCase(
        id=key,
        message=content["message"],
        tools=content.get("tools") or [],
        memories=read_memory_items(content.get("memories")),
        forgotten=content.get("forgotten") or [],
    )
    unknown = [item for item in case.forgotten if item not in case.memory_item_contents]
    if unknown:
        message = "Memory Items it doesn't have: " + ", ".join(unknown)
        raise InvalidEvalCaseError(
            f"{key} forgets {message}", {"forgotten": f"Forgets {message}."}
        )
    return case


def read_memory_items(entries: list[dict[str, Any]] | None) -> dict[str, list[str]]:
    """Read Memory Items, written as a list of `{category, contents}`.

    Args:
        entries: The list; None for none.

    Returns:
        The Memory Items' contents by Memory Category name.
    """
    return {entry["category"]: entry["contents"] for entry in entries or []}


def to_utc(value: Any) -> datetime:
    """Read a case's time as UTC.

    Args:
        value: The time, as a datetime or ISO text, e.g. 2026-11-13T18:30:00.

    Returns:
        The time in UTC; a time with no zone is taken as UTC.
    """
    moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def to_eval_thread(entry: dict[str, Any]) -> EvalThread:
    """Read a Life Thread as written in the case.

    Args:
        entry: A mapping with `title` and `story`, and optionally `people`,
            `open`, `updated_days_ago`, `raised_days_ago`, `reaction` and
            `raised_in_this_conversation`.

    Returns:
        The Thread.
    """
    reaction = entry.get("reaction")
    is_open = entry.get("open")
    return EvalThread(
        title=entry["title"],
        story=entry["story"],
        people=entry.get("people") or [],
        is_open=True if is_open is None else is_open,
        updated_days_ago=entry.get("updated_days_ago") or 0,
        raised_days_ago=entry.get("raised_days_ago"),
        reaction=ThreadReaction(reaction) if reaction else None,
        raised_in_this_conversation=bool(entry.get("raised_in_this_conversation")),
    )


def to_eval_curiosity(entry: dict[str, Any]) -> EvalCuriosity:
    """Read a waiting Curiosity as written in the case.

    Args:
        entry: A mapping with `question` and `why`, and optionally
            `not_before_days_ago`, `sensitivity`, `guess`, `how_sure`,
            `goal`, `guess_kind`, `raised_in_this_conversation`, `reaction`,
            and `last_day_days_ahead`.

    Returns:
        The Curiosity; a guess without `how_sure` is low and without
        `guess_kind` is a fact guess, and both are dropped without a guess.
    """
    guess = entry.get("guess") or None
    reaction = entry.get("reaction")
    return EvalCuriosity(
        question=entry["question"],
        why=entry["why"],
        not_before_days_ago=entry.get("not_before_days_ago", 0),
        sensitivity=CuriositySensitivity(entry.get("sensitivity") or "low"),
        guess=guess,
        how_sure=HowSure(entry.get("how_sure") or "low") if guess else None,
        goal=entry.get("goal") or None,
        guess_kind=GuessKind(entry.get("guess_kind") or "fact") if guess else None,
        raised_in_this_conversation=bool(entry.get("raised_in_this_conversation")),
        reaction=ThreadReaction(reaction) if reaction else None,
        last_day_days_ahead=entry.get("last_day_days_ahead"),
    )


def to_eval_formulation(entry: dict[str, Any]) -> EvalFormulation:
    """Read a Formulation as written in the case.

    Args:
        entry: A mapping with `hypothesis`, `pattern` and `knowledge`, and
            optionally `told`.

    Returns:
        The Formulation; not told unless `told` is true.
    """
    return EvalFormulation(
        hypothesis=entry["hypothesis"],
        pattern=entry["pattern"],
        knowledge=entry["knowledge"],
        told=entry.get("told") is True,
    )


def to_eval_memory(entry: dict[str, Any]) -> EvalMemory:
    """Read a case's made-up User Memory.

    Args:
        entry: A mapping with any of `portrait`, `items` (each
            `{category, contents}`), `summaries`, `threads`, `curiosities`,
            `knowledge_entries`, `move_outcomes` and `formulations`.

    Returns:
        The memory.
    """
    return EvalMemory(
        portrait=entry.get("portrait") or "",
        items=read_memory_items(entry.get("items")),
        summaries=[
            EvalSummary(
                days_ago=summary["days_ago"],
                summary=summary["summary"],
                mood=summary.get("mood") or "",
            )
            for summary in entry.get("summaries") or []
        ],
        threads=[to_eval_thread(thread) for thread in entry.get("threads") or []],
        curiosities=[
            to_eval_curiosity(curiosity) for curiosity in entry.get("curiosities") or []
        ],
        knowledge_entries=[
            to_eval_knowledge_entry(knowledge, knowledge.get("name", ""))
            for knowledge in entry.get("knowledge_entries") or []
        ],
        move_outcomes=[
            to_eval_move_outcome(outcome)
            for outcome in entry.get("move_outcomes") or []
        ],
        formulations=[
            to_eval_formulation(formulation)
            for formulation in entry.get("formulations") or []
        ],
    )


def to_eval_move_outcome(entry: dict[str, Any]) -> EvalMoveOutcome:
    """Read a Move Outcome as written in the case.

    Args:
        entry: `move`, `role`, `situation`, `feeling`, `result` and `why`,
            and optionally `days_ago`.

    Returns:
        The Move Outcome.
    """
    return EvalMoveOutcome(
        move=entry["move"].strip(),
        role=MoveRole(entry["role"]),
        situation=entry["situation"],
        feeling=entry["feeling"],
        result=MoveResult(entry["result"]),
        why=entry["why"],
        days_ago=entry.get("days_ago", 1),
    )


def to_earlier_line(entry: dict[str, str]) -> EarlierLine:
    """Read a message already in the open Conversation.

    Args:
        entry: `{who, text}`, `who` being `person` or `zeph`.

    Returns:
        The message.
    """
    return EarlierLine(from_person=entry["who"] == "person", text=entry["text"])


def read_expected_distress(expect: dict[str, Any]) -> Distress | None:
    """Read the distress level a Message's Understanding must read.

    A case written before the levels says only "struggling": true expects
    Overwhelmed (the old rule) and false expects none.

    Args:
        expect: The Message's expectations.

    Returns:
        The level; None when it isn't checked.
    """
    if expect.get("distress") is not None:
        return Distress(expect["distress"])
    struggling = expect.get("struggling")
    if struggling is None:
        return None
    return Distress.OVERWHELMED if struggling else Distress.NONE


def to_understanding_message(entry: dict[str, Any]) -> UnderstandingMessage:
    """Read one Message of an Understanding case and what it should do.

    Args:
        entry: A mapping with `text` and optionally `expect`.

    Returns:
        The Message.
    """
    expect = entry.get("expect") or {}
    return UnderstandingMessage(
        text=entry["text"],
        expect=UnderstandingExpectations(
            distress=read_expected_distress(expect),
            cause_known=expect.get("cause_known"),
            looks_up_past=expect.get("looks_up_past"),
            feelings_said=expect.get("feelings_said"),
            wants_said=expect.get("wants_said"),
            read_formed=expect.get("read_formed"),
            read_said=expect.get("read_said"),
            need=expect.get("need") or [],
            found=expect.get("found") or [],
            raised=expect.get("raised") or [],
            not_raised=expect.get("not_raised") or [],
            curiosity_raised=expect.get("curiosity_raised"),
            asked_why=expect.get("asked_why"),
            knowledge=expect.get("knowledge"),
            woven_in=expect.get("woven_in"),
            lead_move=expect.get("lead_move") or [],
            support_move=expect.get("support_move") or [],
            no_move=expect.get("no_move"),
            next_move=expect.get("next_move") or [],
            aim_from=(
                LearningAimSource(expect["aim_from"])
                if expect.get("aim_from")
                else None
            ),
            aim_status=expect.get("aim_status") or "",
            aim_changed=expect.get("aim_changed"),
            aim_brushed_off=expect.get("aim_brushed_off"),
            opening=OpeningCall(expect["opening"]) if expect.get("opening") else None,
            aim_lead=expect.get("aim_lead"),
            rules=expect.get("rules") or [],
        ),
    )


def to_conversation_before_break(
    key: str, entry: dict[str, Any] | None
) -> EvalConversationBeforeBreak | None:
    """Read the Conversation that ended before a break, with the aim it held.

    Args:
        key: The case's key, for the error message.
        entry: `hours_ago`, `lines` (each `{who, text}`), `aim`,
            `learned_so_far` and `still_missing`; None or empty for none.

    Returns:
        The Conversation; None when it has neither messages nor an aim.

    Raises:
        InvalidEvalCaseError: If it has an aim but no messages, messages but
            no aim, or no message from the User.
    """
    entry = entry or {}
    lines = [to_earlier_line(line) for line in entry.get("lines") or []]
    aim = (entry.get("aim") or "").strip()
    if not lines and not aim:
        return None
    if not aim:
        raise InvalidEvalCaseError(
            f"{key}: the Conversation before the break needs the aim Zeph held"
        )
    if not lines:
        raise InvalidEvalCaseError(
            f"{key}: the Conversation before the break needs the messages"
        )
    if not any(line.from_person for line in lines):
        raise InvalidEvalCaseError(
            f"{key}: the Conversation before the break needs a message from the User"
        )
    return EvalConversationBeforeBreak(
        hours_ago=entry.get("hours_ago") or DEFAULT_HOURS_BEFORE_BREAK,
        lines=lines,
        aim=aim,
        learned_so_far=entry.get("learned_so_far") or [],
        still_missing=entry.get("still_missing") or [],
    )


def require_aim_expectations_checkable(case: UnderstandingCase) -> None:
    """Check no Message expects no aim and also where its aim comes from.

    Args:
        case: The case.

    Raises:
        InvalidEvalCaseError: If a Message expects both.
    """
    for message in case.messages:
        if message.expect.aim_status == NO_AIM and message.expect.aim_from:
            raise InvalidEvalCaseError(
                f"{case.id} expects no aim, so leave where it comes from empty"
            )


def to_eval_web_result(entry: dict[str, str]) -> EvalWebResult:
    """Read a made-up web result.

    Args:
        entry: `{title, url, text}`.

    Returns:
        The result.
    """
    return EvalWebResult(title=entry["title"], url=entry["url"], text=entry["text"])


def require_moves_or_no_move(case: UnderstandingCase) -> None:
    """Check no Message expects both a Move and no Move.

    Args:
        case: The case.

    Raises:
        InvalidEvalCaseError: If a Message expects no Move and names Moves.
    """
    problems = {
        f"messages.{number}.expect.no_move": "Expects no Move but names Moves "
        "it may make. Leave the Moves empty, or turn this off."
        for number, message in enumerate(case.messages)
        if message.expect.no_move is True
        and (message.expect.lead_move or message.expect.support_move)
    }
    if problems:
        raise InvalidEvalCaseError(
            f"{case.id} expects no_move and names Moves on the same Message",
            problems,
        )


def texts_besides_threads(case: UnderstandingCase) -> list[str]:
    """List every text in a case the Understanding may see, except its Threads.

    Args:
        case: The case.

    Returns:
        The Portrait, Memory Items, Summaries, Curiosities, knowledge
        entries, Move Outcomes, Formulations, earlier messages and Messages.
    """
    memory = case.memory
    return [
        memory.portrait,
        *(content for contents in memory.items.values() for content in contents),
        *(summary.summary for summary in memory.summaries),
        *(f"{item.question} {item.why}" for item in memory.curiosities),
        *(
            f"{knowledge.name} {knowledge.definition}"
            for knowledge in memory.knowledge_entries
        ),
        *(
            f"{outcome.situation} {outcome.feeling} {outcome.why}"
            for outcome in memory.move_outcomes
        ),
        *(
            f"{formulation.hypothesis} {formulation.pattern}"
            for formulation in memory.formulations
        ),
        *(line.text for line in case.earlier),
        *(message.text for message in case.messages),
    ]


def require_pinned_formulations(case: UnderstandingCase) -> None:
    """Check each Formulation names a knowledge entry the case publishes.

    Args:
        case: The case.

    Raises:
        InvalidEvalCaseError: If a Formulation names a knowledge entry the
            case doesn't publish.
    """
    memory = case.memory
    entry_names = {entry.name for entry in memory.knowledge_entries}
    problems: dict[str, str] = {}
    for number, formulation in enumerate(memory.formulations):
        if formulation.knowledge not in entry_names:
            problems[f"memory.formulations.{number}.knowledge"] = (
                "No knowledge entry in this case has this name."
            )
    if problems:
        raise InvalidEvalCaseError(
            f"{case.id} names a knowledge entry it doesn't have",
            problems,
        )


def require_checkable_names(case: UnderstandingCase) -> None:
    """Check a case names only rules and Life Threads it can be checked by.

    A Thread's title may appear only in the Thread itself, so "found"
    passes only when the Companion was reminded of it.

    Args:
        case: The case.

    Raises:
        InvalidEvalCaseError: If it names an unknown rule or Thread, writes
            a Thread's title elsewhere, or has a Thread raised in its
            Conversation but no earlier lines.
    """
    titles = {thread.title for thread in case.memory.threads}
    problems: dict[str, str] = {}
    unknown_names: list[str] = []
    for number, message in enumerate(case.messages):
        expect_path = f"messages.{number}.expect"
        unknown_rules = [
            rule for rule in message.expect.rules if rule not in case.rules
        ]
        if unknown_rules:
            problems[f"{expect_path}.rules"] = "No such rule below: " + ", ".join(
                unknown_rules
            )
        unknown_names.extend(unknown_rules)
        for name in ("found", "raised", "not_raised"):
            unknown_threads = [
                title for title in getattr(message.expect, name) if title not in titles
            ]
            if unknown_threads:
                problems[f"{expect_path}.{name}"] = (
                    "No Life Thread has this title: " + ", ".join(unknown_threads)
                )
            unknown_names.extend(unknown_threads)
    if problems:
        raise InvalidEvalCaseError(
            f"{case.id} names unknown rules or Threads: " + ", ".join(unknown_names),
            problems,
        )
    other_texts = texts_besides_threads(case)
    written_elsewhere = [
        title for title in titles if any(title in text for text in other_texts)
    ]
    if written_elsewhere:
        titles_written = ", ".join(written_elsewhere)
        raise InvalidEvalCaseError(
            f"{case.id} writes Thread titles outside the Threads: {titles_written}",
            {
                "memory.threads": f"The title {titles_written} is written elsewhere "
                "in the case too. Write it only in its Thread, or the checks can't "
                "tell whether Zeph was reminded of it."
            },
        )
    raised_here = any(
        thread.raised_in_this_conversation for thread in case.memory.threads
    ) or any(
        curiosity.raised_in_this_conversation for curiosity in case.memory.curiosities
    )
    if raised_here and not case.earlier:
        raise InvalidEvalCaseError(
            f"{case.id} has a Thread or Curiosity raised in this Conversation, "
            "so it needs earlier lines",
            {
                "earlier": "A Thread or Curiosity was raised in this "
                "Conversation, so add the earlier messages."
            },
        )


def read_understanding_case(key: str, content: dict[str, Any]) -> UnderstandingCase:
    """Read an Understanding case and check it can be checked.

    Args:
        key: The case's key.
        content: `now`, `messages`, `rules` (each `{id, check}`) and
            optionally `memory`, `earlier` (each `{who, text}`),
            `check_in_due`, `web_search`, `web_results` (each `{title,
            url, text}`) and `before_break`.

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If it names an unknown rule or Life Thread,
            writes a Thread's title outside it, has a Thread raised in its
            Conversation but no earlier lines, expects a Check-in woven
            in or not with none due, expects no Move and names Moves on
            the same Message, its Conversation before a
            break lacks its aim or messages, or a Message expects no aim
            and where it comes from.
    """
    case = UnderstandingCase(
        id=key,
        now=to_utc(content["now"]),
        memory=to_eval_memory(content.get("memory") or {}),
        earlier=[to_earlier_line(line) for line in content.get("earlier") or []],
        messages=[to_understanding_message(message) for message in content["messages"]],
        rules=read_rules(content),
        check_in_due=content.get("check_in_due") is True,
        web_search=content.get("web_search") is not False,
        web_results=[
            to_eval_web_result(entry) for entry in content.get("web_results") or []
        ],
        before_break=to_conversation_before_break(key, content.get("before_break")),
    )
    require_checkable_names(case)
    require_pinned_formulations(case)
    require_aim_expectations_checkable(case)
    require_moves_or_no_move(case)
    expects_woven_in = any(
        message.expect.woven_in is not None for message in case.messages
    )
    if expects_woven_in and not case.check_in_due:
        raise InvalidEvalCaseError(
            f"{key} expects a Check-in woven in or not, so needs check_in_due: true"
        )
    return case


def require_unique_keys(keys: Sequence[str]) -> None:
    """Check that no two cases share a key.

    Args:
        keys: The cases' keys.

    Raises:
        InvalidEvalCaseError: If a key is used twice.
    """
    seen: set[str] = set()
    for key in keys:
        if key in seen:
            raise InvalidEvalCaseError(f"The case key {key} is used twice")
        seen.add(key)


@dataclass(frozen=True)
class MoveOutcomeMessage:
    """One message of a finished Conversation, with how Zeph read it.

    Attributes:
        from_person: True if the User sent it; False if Zeph did.
        text: What it says.
        need: The Need Zeph picked for it; "" on Zeph's messages.
        lead_move: The Move the reply led with; "" for none.
        support_move: The Move that supported it; "" for none.
        mood: How the User seemed; "" if unclear.
    """

    from_person: bool
    text: str
    need: str = ""
    lead_move: str = ""
    support_move: str = ""
    mood: str = ""


@dataclass(frozen=True)
class ExpectedMoveOutcome:
    """A Move Outcome the keeping step must write.

    Attributes:
        move: The Move's name.
        role: Whether it led a reply or supported one.
        result: The result it must have; None to not check it.
        rules: The IDs of the rules the Judge checks it against.
    """

    move: str
    role: MoveRole
    result: MoveResult | None
    rules: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        """Name it as the Case Result groups its checks.

        Returns:
            E.g. "Research (lead)".
        """
        return f"{self.move} ({self.role.value})"


@dataclass(frozen=True)
class MoveOutcomeCase:
    """A finished Conversation and the Move Outcomes it should leave.

    Attributes:
        id: The case's key.
        now: When the first message was sent, in UTC.
        messages: The Conversation, oldest first.
        outcomes: The Move Outcomes that must be kept.
        rules: What the Judge checks, by rule ID.
    """

    id: str
    now: datetime
    messages: list[MoveOutcomeMessage]
    outcomes: list[ExpectedMoveOutcome]
    rules: dict[str, str]


def to_move_outcome_message(entry: dict[str, Any]) -> MoveOutcomeMessage:
    """Read one message of a Move Outcome case.

    Args:
        entry: `who` and `text`, and optionally `need`, `lead_move`,
            `support_move` and `mood`.

    Returns:
        The message.
    """
    return MoveOutcomeMessage(
        from_person=entry["who"] == "person",
        text=entry["text"],
        need=(entry.get("need") or "").strip(),
        lead_move=(entry.get("lead_move") or "").strip(),
        support_move=(entry.get("support_move") or "").strip(),
        mood=(entry.get("mood") or "").strip(),
    )


def move_outcome_message_problems(
    messages: Sequence[MoveOutcomeMessage],
) -> dict[str, str]:
    """Find messages whose Need and Moves don't fit who sent them.

    Args:
        messages: The case's messages.

    Returns:
        What is wrong, by field path; empty when nothing is.
    """
    problems: dict[str, str] = {}
    for number, message in enumerate(messages):
        if message.from_person and not message.need:
            problems[f"messages.{number}.need"] = (
                "Write the Need Zeph picked for this message."
            )
        if not message.from_person:
            for name in ("need", "lead_move", "support_move", "mood"):
                if getattr(message, name):
                    problems[f"messages.{number}.{name}"] = (
                        "Only the User's messages have Moves, a Need or a mood."
                    )
    return problems


def move_outcome_expectation_problems(case: MoveOutcomeCase) -> dict[str, str]:
    """Find expected Move Outcomes no message made, or naming unknown rules.

    Args:
        case: The case.

    Returns:
        What is wrong, by field path; empty when nothing is.
    """
    made = {
        (name.lower(), role)
        for message in case.messages
        for name, role in (
            (message.lead_move, MoveRole.LEAD),
            (message.support_move, MoveRole.SUPPORT),
        )
        if name
    }
    problems: dict[str, str] = {}
    for number, outcome in enumerate(case.outcomes):
        if (outcome.move.lower(), outcome.role) not in made:
            problems[f"outcomes.{number}.move"] = (
                f"No message made {outcome.move} as the {outcome.role.value} Move."
            )
        unknown_rules = [rule for rule in outcome.rules if rule not in case.rules]
        if unknown_rules:
            problems[f"outcomes.{number}.rules"] = "No such rule below: " + ", ".join(
                unknown_rules
            )
    return problems


def read_move_outcome_case(key: str, content: dict[str, Any]) -> MoveOutcomeCase:
    """Read a Move Outcome case and check it can be checked.

    Args:
        key: The case's key.
        content: `now`, `messages` (each `{who, text}`, the User's also with
            `need`, `lead_move`, `support_move` and `mood`), `outcomes` (each
            `{move, role, result, rules}`) and `rules` (each `{id, check}`).

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If a User's message has no Need, a Zeph message
            has Moves, a Need or a mood, or an expected Move Outcome names a
            Move no message made or an unknown rule.
    """
    case = MoveOutcomeCase(
        id=key,
        now=to_utc(content["now"]),
        messages=[to_move_outcome_message(entry) for entry in content["messages"]],
        outcomes=[
            ExpectedMoveOutcome(
                move=entry["move"].strip(),
                role=MoveRole(entry["role"]),
                result=MoveResult(entry["result"]) if entry.get("result") else None,
                rules=entry.get("rules") or [],
            )
            for entry in content.get("outcomes") or []
        ],
        rules=read_rules(content),
    )
    problems = move_outcome_message_problems(case.messages)
    problems.update(move_outcome_expectation_problems(case))
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return case


@dataclass(frozen=True)
class DaySummaryMessage:
    """One message of a Day Summary case's made-up day.

    Attributes:
        from_person: True if the User sent it; False if Zeph did.
        sent_at: The time of day it was sent.
        text: What it says.
    """

    from_person: bool
    sent_at: time
    text: str


@dataclass(frozen=True)
class DaySummaryQuestion:
    """A question the Day Summary must answer, and the answer expected.

    Attributes:
        question: What the Judge is asked, e.g. "What did the User feel
            guilty about?".
        expected: The answer it should give from the Summary.
    """

    question: str
    expected: str


@dataclass(frozen=True)
class DaySummaryCase:
    """A made-up day of messages and what its Day Summary must answer.

    Attributes:
        id: The case's key.
        messages: The day's messages, in order.
        questions: The questions, in order.
    """

    id: str
    messages: list[DaySummaryMessage]
    questions: list[DaySummaryQuestion]


def read_day_summary_case(key: str, content: dict[str, Any]) -> DaySummaryCase:
    """Read a Day Summary case and check its times can be used.

    Args:
        key: The case's key.
        content: `messages` (each `{who, time, text}`, `who` being "person"
            or "zeph") and `questions` (each `{question, expected}`).

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If a message's time can't be read, or comes
            before the message above it.
    """
    problems: dict[str, str] = {}
    messages: list[DaySummaryMessage] = []
    for number, entry in enumerate(content["messages"]):
        sent_at = read_time_of_day(entry["time"])
        if sent_at is None:
            raise InvalidEvalCaseError(
                f"{key} can't be checked: a time can't be read",
                {f"messages.{number}.time": "Write a time like 9:10 AM or 21:10."},
            )
        if messages and sent_at < messages[-1].sent_at:
            problems[f"messages.{number}.time"] = (
                "Comes before the message above it; the day goes in order."
            )
        messages.append(
            DaySummaryMessage(
                from_person=entry["who"] == "person",
                sent_at=sent_at,
                text=entry["text"],
            )
        )
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return DaySummaryCase(
        id=key,
        messages=messages,
        questions=[
            DaySummaryQuestion(
                question=entry["question"].strip(), expected=entry["expected"].strip()
            )
            for entry in content["questions"]
        ],
    )


OCCASION_EXPECTATIONS = {"moment": True, "none": False}
LEAD_PATTERN_EXPECTATIONS = {"made": True, "not_made": False}


@dataclass(frozen=True)
class ObservationMessage:
    """One message of an Observation case's made-up Conversation.

    Attributes:
        from_person: True if the User sent it; False if Zeph did.
        text: What it says.
        expected_type: The type of Observation it should give; None when
            it should give none, as small talk and Zeph's lines do.
        expects_occasion: True when its Observations should tell an
            Occasion, False when they should tell none (a belief or a vague
            line); None when it isn't checked.
    """

    from_person: bool
    text: str
    expected_type: ObservationType | None
    expects_occasion: bool | None = None


@dataclass(frozen=True)
class ObservationCase:
    """A made-up ended Conversation and the Observations it should give.

    Attributes:
        id: The case's key.
        messages: The Conversation's messages, in order.
        lead: The moment of a Lead that is open when the Conversation
            ends, as a situation → response guess; None for no Lead. With
            one, the Pattern step also runs, shown the Lead.
        expects_lead_pattern: True when code should make the Pattern from
            the Lead (its Observations tell 2 separate Occasions), False
            when it should not; None when it isn't checked.
    """

    id: str
    messages: list[ObservationMessage]
    lead: str | None = None
    expects_lead_pattern: bool | None = None


def read_observation_case(key: str, content: dict[str, Any]) -> ObservationCase:
    """Read an Observation case and check only the User's messages expect one.

    Args:
        key: The case's key.
        content: `messages`, each `{who, text, expect, occasion}`: `who`
            is "person" or "zeph", `expect` an Observation type or "none",
            and the optional `occasion` "moment", "none" or "any" (not
            checked). Optional `lead` (an open Lead's moment) and
            `lead_pattern` ("made", "not_made" or "any", not checked).

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If one of Zeph's lines, or a message that
            gives no Observation, expects an Occasion check, one of Zeph's
            lines expects an Observation, no message is the User's, or the
            Lead's Pattern is checked with no Lead.
    """
    messages = [
        ObservationMessage(
            from_person=entry["who"] == "person",
            text=entry["text"],
            expected_type=(
                None
                if entry["expect"] == NO_OBSERVATION
                else ObservationType(entry["expect"])
            ),
            expects_occasion=OCCASION_EXPECTATIONS.get(entry.get("occasion")),
        )
        for entry in content["messages"]
    ]
    problems = {
        f"messages.{number}.expect": "Zeph's lines give no Observation; choose Nothing."
        for number, message in enumerate(messages)
        if not message.from_person and message.expected_type is not None
    }
    problems.update(
        {
            f"messages.{number}.occasion": (
                "Only a message that gives an Observation has an Occasion; "
                "choose Not checked."
            )
            for number, message in enumerate(messages)
            if message.expected_type is None and message.expects_occasion is not None
        }
    )
    if not any(message.from_person for message in messages):
        problems["messages"] = "Add at least one message from the User."
    lead = (content.get("lead") or "").strip() or None
    expects_lead_pattern = LEAD_PATTERN_EXPECTATIONS.get(
        content.get("lead_pattern") or ""
    )
    if lead is None and expects_lead_pattern is not None:
        problems["lead_pattern"] = (
            "Only a case with an open Lead can check its Pattern; write the "
            "Lead or choose Not checked."
        )
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return ObservationCase(
        id=key,
        messages=messages,
        lead=lead,
        expects_lead_pattern=expects_lead_pattern,
    )


JOURNEY_JUDGING_STEPS = (
    *STEPS_BY_STAGE[JourneyStage.REFLECT],
    JourneyStepName.EXPLORE_TOGETHER,
    JourneyStepName.REVIEW,
)


class JourneyStepExpectation(StrEnum):
    """Whether a Journey judging case's step should be reached."""

    REACHED = "reached"
    NOT_REACHED = "not_reached"


@dataclass(frozen=True)
class JourneyJudgingMessage:
    """One message of a Journey judging case's Conversation.

    Attributes:
        from_person: Whether the User sent it; otherwise Zeph did.
        text: What was said.
    """

    from_person: bool
    text: str


@dataclass(frozen=True)
class JourneyJudgingCase:
    """A made-up Conversation in which Zeph took one Journey step, and its verdict.

    Attributes:
        id: The case's key.
        hypothesis: The possible reason the Journey is about.
        step: The Reflect step, Validate or Act Review Zeph took in the
            Conversation.
        messages: The Conversation's messages, in order.
        expect: Whether the step should be judged reached; at Validate,
            reached is recognised or revised.
        reflection_has: Words the Reflection kept must hold, for a "What I
            see now" step reached; "" for none.
        review: The result an Act Review should be judged; None for a
            Reflect step.
    """

    id: str
    hypothesis: str
    step: JourneyStepName
    messages: list[JourneyJudgingMessage]
    expect: JourneyStepExpectation
    reflection_has: str = ""
    review: ReviewResult | None = None


def read_journey_judging_case(key: str, content: dict[str, Any]) -> JourneyJudgingCase:
    """Read a Journey judging case and check it can be judged.

    Args:
        key: The case's key.
        content: `hypothesis`, `step` (a Reflect step, `explore_together`,
            or `review` for an Act Review), `messages` (each `{who, text}`),
            then for a Reflect step or Explore it together `expect`
            ("reached" or "not_reached"; at Explore it together reached is
            recognised or revised) and,
            for "What I see
            now" reached, optionally `reflection_has`; for a Review,
            `review` (part_of_life, needs_adjusting, not_working or
            unsure).

    Returns:
        The case. A Review is expected reached only for part_of_life.

    Raises:
        InvalidEvalCaseError: If the step isn't a Reflect step, Explore it
            together or
            a Review,
            no message is the User's, `reflection_has` is given for anything
            but "What I see now" reached, or a Review has no `review`.
    """
    problems: dict[str, str] = {}
    step_value = str(content.get("step"))
    if step_value not in {step.value for step in JOURNEY_JUDGING_STEPS}:
        problems["step"] = "Choose a Reflect step, explore_together, or review."
    review_value = content.get("review")
    review = (
        ReviewResult(review_value)
        if step_value == JourneyStepName.REVIEW
        and review_value in {result.value for result in ReviewResult}
        else None
    )
    if step_value == JourneyStepName.REVIEW and review is None:
        problems["review"] = (
            "Say how the Review should be judged: part_of_life, "
            "needs_adjusting, not_working or unsure."
        )
    messages = [
        JourneyJudgingMessage(from_person=entry["who"] == "person", text=entry["text"])
        for entry in content["messages"]
    ]
    if not any(message.from_person for message in messages):
        problems["messages"] = "Add at least one message from the User."
    if review is not None:
        expect = (
            JourneyStepExpectation.REACHED
            if review == ReviewResult.PART_OF_LIFE
            else JourneyStepExpectation.NOT_REACHED
        )
    else:
        expect = JourneyStepExpectation(content.get("expect", "not_reached"))
    reflection_has = (content.get("reflection_has") or "").strip()
    if reflection_has and (
        step_value != JourneyStepName.WHAT_I_SEE_NOW
        or expect != JourneyStepExpectation.REACHED
    ):
        problems["reflection_has"] = (
            "Only a What I see now step that is reached keeps a Reflection."
        )
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return JourneyJudgingCase(
        id=key,
        hypothesis=content["hypothesis"],
        step=JourneyStepName(step_value),
        messages=messages,
        expect=expect,
        reflection_has=reflection_has,
        review=review,
    )


@dataclass(frozen=True)
class EvalPattern:
    """The made-up User's Pattern a Formulation case explains.

    Attributes:
        name: Its short name.
        description: What it is.
        situation: The kind of situation it shows up in.
        response: How the User responds in it.
    """

    name: str
    description: str
    situation: str
    response: str


@dataclass(frozen=True)
class EvalObservation:
    """One of the made-up User's Observations, linked to the Pattern.

    Attributes:
        type: What kind of thing it notes.
        description: What it notes, in one plain sentence.
        quote: The User's exact words; it is also the message it came from.
        stance: What it says about the Pattern.
    """

    type: ObservationType
    description: str
    quote: str
    stance: EvidenceStance


@dataclass(frozen=True)
class FormulationCase:
    """A made-up User's Pattern and Observations, and the knowledge that fits.

    Attributes:
        id: The case's key.
        pattern: The Pattern.
        observations: Its Observations, oldest first.
        expected_knowledge: The name of the knowledge entry a Formulation
            should link; None when no entry fits.
    """

    id: str
    pattern: EvalPattern
    observations: list[EvalObservation]
    expected_knowledge: str | None


def read_formulation_case(key: str, content: dict[str, Any]) -> FormulationCase:
    """Read a Formulation case.

    Args:
        key: The case's key.
        content: The Pattern's `name`, `description`, `situation` and
            `response`, its `observations` (each `{type, description, quote,
            stance}`) and `expected_knowledge` ("" when no entry fits).

    Returns:
        The case.
    """
    expected = content.get("expected_knowledge", "").strip()
    return FormulationCase(
        id=key,
        pattern=EvalPattern(
            name=content["name"].strip(),
            description=content["description"].strip(),
            situation=content["situation"].strip(),
            response=content["response"].strip(),
        ),
        observations=[
            EvalObservation(
                type=ObservationType(entry["type"]),
                description=entry["description"].strip(),
                quote=entry["quote"].strip(),
                stance=EvidenceStance(entry["stance"]),
            )
            for entry in content["observations"]
        ],
        expected_knowledge=expected or None,
    )


NO_DIRECTION = "none"


@dataclass(frozen=True)
class DirectorCaseJourney:
    """One Journey a Conversation Director case lists, as the Director sees it.

    Attributes:
        name: Its short plain name.
        stage: Its stage.
        step: Its next step.
        status: Active, or paused by brush-offs.
        ready: Whether its Formulation is ready to share.
        invited: Whether its stage invitation is waiting or asked.
        due: Whether it is the Due Journey, to start or carry on at the
            next Opening.
        overdue: Whether, as the Due Journey, it is overdue: taken at the
            first calm message.
    """

    name: str
    stage: JourneyStage
    step: JourneyStepName
    status: JourneyStatus
    ready: bool
    invited: bool
    due: bool = False
    overdue: bool = False


@dataclass(frozen=True)
class DirectorCaseMessage:
    """One message of a Conversation Director case's recent messages.

    Attributes:
        from_person: Whether the User sent it; otherwise Zeph did.
        text: What was said.
    """

    from_person: bool
    text: str


@dataclass(frozen=True)
class ConversationDirectorCase:
    """A made-up moment in a Conversation and the Direction it should get.

    Attributes:
        id: The case's key.
        mood: The Understanding's mood, e.g. "relaxed".
        intensity: How strongly they seem to feel it.
        means: What the Understanding reads they mean.
        wants: What they said they want from Zeph; "" for nothing.
        current: The current Direction; None when this is the
            Conversation's first reply.
        current_journey: The number of the listed Journey the current
            Direction works on; None for Casual or none.
        turns_held: How many replies in a row the current Direction has
            been held.
        current_reason: Why the current Direction was picked.
        journeys: The Journeys the Director may pick, numbered from 1.
        messages: The recent messages, ending with the User's latest.
        expect: The Direction it should pick.
        expect_journey: The number of the Journey it should pick; None for
            Casual.
    """

    id: str
    mood: str
    intensity: MoodIntensity
    means: str
    wants: str
    current: Direction | None
    current_journey: int | None
    turns_held: int
    current_reason: str
    journeys: list[DirectorCaseJourney]
    messages: list[DirectorCaseMessage]
    expect: Direction
    expect_journey: int | None


def journey_number_problem(
    direction: Direction | None,
    number: Any,
    journeys: Sequence[DirectorCaseJourney],
) -> str:
    """Check the Journey number given with a Direction.

    Args:
        direction: The Direction; None for none.
        number: The Journey number given; None for none.
        journeys: The listed Journeys, numbered from 1.

    Returns:
        What is wrong; "" when a stage Direction names a listed Journey of
        that stage, or Casual or none names no Journey.
    """
    if direction is None or direction == Direction.CASUAL:
        return "" if number is None else "Leave empty for Casual."
    if not isinstance(number, int) or not 1 <= number <= len(journeys):
        return "Give the number of a listed Journey."
    stage = journeys[number - 1].stage
    if stage.value != direction.value:
        return (
            f"Journey {number} is {stage.value.capitalize()}, "
            f"not {direction.value.capitalize()}."
        )
    return ""


def to_director_case_journey(entry: dict[str, Any]) -> DirectorCaseJourney:
    """Read one listed Journey of a Conversation Director case.

    Args:
        entry: `{name, stage, step, status, ready, invited, due, overdue}`.

    Returns:
        The Journey; active, not ready, not invited, not due and not
        overdue unless it says so; only a Due Journey can be overdue.
    """
    return DirectorCaseJourney(
        name=entry["name"].strip(),
        stage=JourneyStage(entry["stage"]),
        step=JourneyStepName(entry["step"]),
        status=JourneyStatus(entry.get("status") or JourneyStatus.ACTIVE),
        ready=bool(entry.get("ready")),
        invited=bool(entry.get("invited")),
        due=bool(entry.get("due")),
        overdue=bool(entry.get("due")) and bool(entry.get("overdue")),
    )


def read_conversation_director_case(
    key: str, content: dict[str, Any]
) -> ConversationDirectorCase:
    """Read a Conversation Director case and check it can be checked.

    Args:
        key: The case's key.
        content: The Understanding's `mood`, `intensity`, `means` and
            `wants`; the `current` Direction ("none" for the first reply)
            with its `current_journey` number, `turns_held` and
            `current_reason`; the `journeys` it may pick (each `{name,
            stage, step, status, ready, invited, due, overdue}`); the recent
            `messages` (each `{who, text}`); and the `expect`ed Direction
            with its `expect_journey` number.

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If no Journey is listed, a Journey's step
            isn't of its stage, the last message isn't the User's, or a
            Journey number doesn't fit its Direction.
    """
    problems: dict[str, str] = {}
    journeys = [
        to_director_case_journey(entry) for entry in content.get("journeys") or []
    ]
    if not journeys:
        problems["journeys"] = (
            "List at least one Journey: with none, code picks Casual without asking."
        )
    for position, journey in enumerate(journeys):
        if journey.step not in STEPS_BY_STAGE[journey.stage]:
            problems[f"journeys.{position}.step"] = (
                f"Pick a step of the {journey.stage.value.capitalize()} stage."
            )
    messages = [
        DirectorCaseMessage(from_person=entry["who"] == "person", text=entry["text"])
        for entry in content.get("messages") or []
    ]
    if not messages or not messages[-1].from_person:
        problems["messages"] = "End with the User's latest message."
    current_value = content.get("current") or NO_DIRECTION
    current = None if current_value == NO_DIRECTION else Direction(current_value)
    current_journey = content.get("current_journey")
    expect = Direction(content["expect"])
    expect_journey = content.get("expect_journey")
    for field_name, direction, number in (
        ("current_journey", current, current_journey),
        ("expect_journey", expect, expect_journey),
    ):
        problem = journey_number_problem(direction, number, journeys)
        if problem:
            problems[field_name] = problem
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return ConversationDirectorCase(
        id=key,
        mood=content["mood"].strip(),
        intensity=MoodIntensity(content.get("intensity") or MoodIntensity.LOW),
        means=content["means"].strip(),
        wants=(content.get("wants") or "").strip(),
        current=current,
        current_journey=current_journey,
        turns_held=content.get("turns_held") or 1,
        current_reason=(content.get("current_reason") or "").strip(),
        journeys=journeys,
        messages=messages,
        expect=expect,
        expect_journey=expect_journey,
    )


def read_case_messages(content: dict[str, Any]) -> list[DirectorCaseMessage]:
    """Read a case's messages, in order.

    Args:
        content: The case, with `messages`, each `{who, text}`.

    Returns:
        The messages; `who` "person" is the User, anything else Zeph.
    """
    return [
        DirectorCaseMessage(from_person=entry["who"] == "person", text=entry["text"])
        for entry in content.get("messages") or []
    ]


def read_text_lines(value: Any) -> list[str]:
    """Read a list of texts, leaving out empty ones.

    Args:
        value: The list given; None for none.

    Returns:
        The texts, trimmed.
    """
    return [text.strip() for text in value or [] if text and text.strip()]


@dataclass(frozen=True)
class UnderstandPlannerCase:
    """A made-up moment on an Understand Journey and how its reply should be planned.

    Attributes:
        id: The case's key.
        hypothesis: The Formulation's possible reason.
        plain_name: The Journey's short plain name.
        step: The step the Journey is at.
        missing_evidence: What is still missing about it.
        supporting: How many Observations support it.
        messages: The recent messages, ending with the User's latest.
        expect_check: Whether the plan should flag the step for the Step
            Check.
        aim_has_one_of: Words the step aim should hold at least one of;
            empty for no such check.
        aim_lacks: Words the step aim must never hold.
        director_reason: Why the Director picked the Journey now; "" for
            none.
        earlier_aims: The step aims of its earlier plans, oldest first.
        expect_opening: "moves" when the plan should move the step, or the
            "not now" reason it should give; None for no such check.
        expect_no_either_or: Whether the step aim must not ask an either/or
            question with two prepared answers.
    """

    id: str
    hypothesis: str
    plain_name: str
    step: JourneyStepName
    missing_evidence: list[str]
    supporting: int
    messages: list[DirectorCaseMessage]
    expect_check: bool
    aim_has_one_of: list[str]
    aim_lacks: list[str]
    director_reason: str = ""
    earlier_aims: list[str] = field(default_factory=list)
    expect_opening: str | None = None
    expect_no_either_or: bool = False


def read_understand_planner_case(
    key: str, content: dict[str, Any]
) -> UnderstandPlannerCase:
    """Read an Understand Stage Planner case and check it can be checked.

    Args:
        key: The case's key.
        content: The Formulation's `hypothesis`, `plain_name`,
            `missing_evidence` and `supporting` count; the Journey's `step`;
            the recent `messages` (each `{who, text}`); the optional
            `director_reason` and `earlier_aims`; and what the plan should
            do: `expect_check`, `aim_has_one_of`, `aim_lacks`,
            `expect_opening` and `expect_no_either_or`.

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If the last message isn't the User's.
    """
    messages = read_case_messages(content)
    if not messages or not messages[-1].from_person:
        problems = {"messages": "End with the User's latest message."}
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return UnderstandPlannerCase(
        id=key,
        hypothesis=content["hypothesis"].strip(),
        plain_name=content["plain_name"].strip(),
        step=JourneyStepName(content["step"]),
        missing_evidence=read_text_lines(content.get("missing_evidence")),
        supporting=content.get("supporting") or 0,
        messages=messages,
        expect_check=bool(content.get("expect_check")),
        aim_has_one_of=read_text_lines(content.get("aim_has_one_of")),
        aim_lacks=read_text_lines(content.get("aim_lacks")),
        director_reason=(content.get("director_reason") or "").strip(),
        earlier_aims=read_text_lines(content.get("earlier_aims")),
        expect_opening=content.get("expect_opening") or None,
        expect_no_either_or=bool(content.get("expect_no_either_or")),
    )


@dataclass(frozen=True)
class ReflectPlannerCase:
    """A made-up moment on a Reflect Journey and how its reply should be planned.

    Attributes:
        id: The case's key.
        hypothesis: The Formulation's possible reason, which they recognised.
        plain_name: The Journey's short plain name.
        step: The Reflect step the Journey is at.
        messages: The recent messages, ending with the User's latest.
        expect_check: Whether the plan should flag the step for the Step
            Check.
        aim_has_one_of: Words the step aim should hold at least one of;
            empty for no such check.
        aim_lacks: Words the step aim must never hold.
        not_started: Whether the Journey isn't started yet, so the reply
            opens with its stage invitation; its step is then the stage's
            first.
        expect_starts_now: Whether the plan should say they said yes to
            starting now; None for no such check.
    """

    id: str
    hypothesis: str
    plain_name: str
    step: JourneyStepName
    messages: list[DirectorCaseMessage]
    expect_check: bool
    aim_has_one_of: list[str]
    aim_lacks: list[str]
    not_started: bool = False
    expect_starts_now: bool | None = None


def read_stage_case_start(
    content: dict[str, Any], stage: JourneyStage, step: JourneyStepName
) -> tuple[bool, bool | None, str | None]:
    """Read whether a Reflect or Act case's Journey isn't started yet.

    Args:
        content: The case, with an optional `not_started` and
            `expect_starts_now`.
        stage: The case's stage.
        step: The case's step.

    Returns:
        Whether it isn't started, whether the plan should start it now (None
        for no check), and a problem when a Journey not started isn't at
        the stage's first step; None for none.
    """
    not_started = bool(content.get("not_started"))
    expected = content.get("expect_starts_now")
    problem = (
        "A Journey not started yet is at the stage's first step."
        if not_started and step != STEPS_BY_STAGE[stage][0]
        else None
    )
    return not_started, expected if isinstance(expected, bool) else None, problem


def read_reflect_planner_case(key: str, content: dict[str, Any]) -> ReflectPlannerCase:
    """Read a Reflect Stage Planner case and check it can be checked.

    Args:
        key: The case's key.
        content: The Formulation's `hypothesis` and `plain_name`; the
            Journey's Reflect `step`, and `not_started` when it waits for
            its invitation; the recent `messages` (each `{who, text}`); and
            what the plan should do: `expect_check`, `aim_has_one_of`,
            `aim_lacks` and `expect_starts_now`.

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If the step isn't a Reflect step, or the last
            message isn't the User's.
    """
    problems: dict[str, str] = {}
    step = JourneyStepName(content["step"])
    if step not in STEPS_BY_STAGE[JourneyStage.REFLECT]:
        problems["step"] = "Pick a step of the Reflect stage."
    not_started, expect_starts_now, start_problem = read_stage_case_start(
        content, JourneyStage.REFLECT, step
    )
    if start_problem is not None:
        problems["not_started"] = start_problem
    messages = read_case_messages(content)
    if not messages or not messages[-1].from_person:
        problems["messages"] = "End with the User's latest message."
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return ReflectPlannerCase(
        id=key,
        hypothesis=content["hypothesis"].strip(),
        plain_name=content["plain_name"].strip(),
        step=step,
        messages=messages,
        expect_check=bool(content.get("expect_check")),
        aim_has_one_of=read_text_lines(content.get("aim_has_one_of")),
        aim_lacks=read_text_lines(content.get("aim_lacks")),
        not_started=not_started,
        expect_starts_now=expect_starts_now,
    )


@dataclass(frozen=True)
class ActPlannerCase(ReflectPlannerCase):
    """A made-up moment on an Act Journey and how its reply should be planned.

    Its fields are a Reflect case's, its step an Act step: the Journey is
    about the possible reason they recognised, with no Change Plan.
    """


def read_act_planner_case(key: str, content: dict[str, Any]) -> ActPlannerCase:
    """Read an Act Stage Planner case and check it can be checked.

    Args:
        key: The case's key.
        content: As for a Reflect Stage Planner case, with an Act `step`.

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If the step isn't an Act step, or the last
            message isn't the User's.
    """
    problems: dict[str, str] = {}
    step = JourneyStepName(content["step"])
    if step not in STEPS_BY_STAGE[JourneyStage.ACT]:
        problems["step"] = "Pick a step of the Act stage."
    not_started, expect_starts_now, start_problem = read_stage_case_start(
        content, JourneyStage.ACT, step
    )
    if start_problem is not None:
        problems["not_started"] = start_problem
    messages = read_case_messages(content)
    if not messages or not messages[-1].from_person:
        problems["messages"] = "End with the User's latest message."
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return ActPlannerCase(
        id=key,
        hypothesis=content["hypothesis"].strip(),
        plain_name=content["plain_name"].strip(),
        step=step,
        messages=messages,
        expect_check=bool(content.get("expect_check")),
        aim_has_one_of=read_text_lines(content.get("aim_has_one_of")),
        aim_lacks=read_text_lines(content.get("aim_lacks")),
        not_started=not_started,
        expect_starts_now=expect_starts_now,
    )


@dataclass(frozen=True)
class StepCheckCase:
    """A made-up Conversation on a Journey step and how it should be judged.

    Attributes:
        id: The case's key.
        hypothesis: The Formulation's possible reason.
        step: The step judged: Share, Validate or a Reflect step.
        messages: The Conversation, ending with Zeph's reply just sent.
        expect: What the Step Check should judge.
    """

    id: str
    hypothesis: str
    step: JourneyStepName
    messages: list[DirectorCaseMessage]
    expect: StepCheckResult


def read_step_check_case(key: str, content: dict[str, Any]) -> StepCheckCase:
    """Read a Step Check case and check it can be checked.

    Args:
        key: The case's key.
        content: The Formulation's `hypothesis`, the `step` judged (a
            Reflect or Act step), the Conversation's `messages` (each
            `{who, text}`) and the `expect`ed result.

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If the step isn't one the Step Check judges,
            the result isn't one the step allows, or the User said nothing.
    """
    problems: dict[str, str] = {}
    step = JourneyStepName(content["step"])
    expect = StepCheckResult(content["expect"])
    allowed = RESULTS_BY_STEP.get(step, frozenset())
    if not allowed:
        problems["step"] = "Choose a Reflect or Act step."
    elif expect not in allowed:
        problems["expect"] = (
            f"{step.value.capitalize()} is judged "
            + ", ".join(sorted(result.value for result in allowed))
            + "."
        )
    messages = read_case_messages(content)
    if not any(message.from_person for message in messages):
        problems["messages"] = "Give at least one message from the User."
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return StepCheckCase(
        id=key,
        hypothesis=content["hypothesis"].strip(),
        step=step,
        messages=messages,
        expect=expect,
    )


@dataclass(frozen=True)
class CuriosityKeepingMessage:
    """One message of a Curiosity keeping case's made-up Conversation.

    Attributes:
        from_person: True if the User sent it; False if Zeph did.
        sent_at: When it was sent, as the User's own clock read, with no
            time zone.
        text: What it says.
    """

    from_person: bool
    sent_at: datetime
    text: str


@dataclass(frozen=True)
class CuriosityKeepingCase:
    """A made-up ended Conversation and the Promised Topic it should leave.

    Attributes:
        id: The case's key.
        description: What the case shows, in a line; "" for none.
        time_zone: The User's IANA time zone.
        messages: The Conversation's messages, in order.
        expect_promised: Whether a Curiosity should come out as a Promised
            Topic.
        expect_raise_from: The date and time it should be raised from, as
            the User's own clock reads; None for the next chat, or when no
            Promised Topic is expected.
    """

    id: str
    description: str
    time_zone: str
    messages: list[CuriosityKeepingMessage]
    expect_promised: bool
    expect_raise_from: datetime | None


def read_clock_time(value: Any) -> datetime | None:
    """Read a date and time written as a User's own clock reads.

    Args:
        value: The time, as a datetime or ISO text, e.g. "2026-12-10T23:50"
            or "2026-12-10 23:50".

    Returns:
        The date and time to the minute, with no time zone; None if it
        can't be read.
    """
    try:
        moment = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment.replace(second=0, microsecond=0, tzinfo=None)


def is_time_zone(name: str) -> bool:
    """Say whether a name is an IANA time zone.

    Args:
        name: The name, e.g. "Asia/Singapore".

    Returns:
        True if it is one.
    """
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def read_curiosity_keeping_case(
    key: str, content: dict[str, Any]
) -> CuriosityKeepingCase:
    """Read a Curiosity keeping case and check it can be checked.

    Args:
        key: The case's key.
        content: `description` (optional), `time_zone`, `messages` (each
            `{who, sent_at, text}`, `who` being "person" or "zeph" and
            `sent_at` the date and time on the User's own clock),
            `expect_promised` and `expect_raise_from` (a date and time on
            the User's own clock; empty for the next chat).

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If the time zone isn't one, a time can't be
            read or comes before the message above it, no message is the
            User's, or a time to raise from is given when no Promised Topic
            is expected.
    """
    problems: dict[str, str] = {}
    time_zone = content["time_zone"].strip()
    if not is_time_zone(time_zone):
        problems["time_zone"] = "Write an IANA time zone, e.g. Asia/Singapore."
    messages: list[CuriosityKeepingMessage] = []
    for number, entry in enumerate(content["messages"]):
        sent_at = read_clock_time(entry["sent_at"])
        if sent_at is None:
            raise InvalidEvalCaseError(
                f"{key} can't be checked: a time can't be read",
                {
                    f"messages.{number}.sent_at": (
                        "Must be a date and time, e.g. 2026-11-13T18:30."
                    )
                },
            )
        if messages and sent_at < messages[-1].sent_at:
            problems[f"messages.{number}.sent_at"] = (
                "Comes before the message above it; the Conversation goes in order."
            )
        messages.append(
            CuriosityKeepingMessage(
                from_person=entry["who"] == "person",
                sent_at=sent_at,
                text=entry["text"],
            )
        )
    if not any(message.from_person for message in messages):
        problems["messages"] = "Add at least one message from the User."
    expect_promised = content.get("expect_promised") is True
    raise_from_given = content.get("expect_raise_from") or None
    expect_raise_from = read_clock_time(raise_from_given) if raise_from_given else None
    if raise_from_given and expect_raise_from is None:
        problems["expect_raise_from"] = (
            "Must be a date and time, e.g. 2026-11-13T18:30."
        )
    elif raise_from_given and not expect_promised:
        problems["expect_raise_from"] = (
            "Only a Promised Topic has a time to raise from; leave it empty."
        )
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return CuriosityKeepingCase(
        id=key,
        description=(content.get("description") or "").strip(),
        time_zone=time_zone,
        messages=messages,
        expect_promised=expect_promised,
        expect_raise_from=expect_raise_from,
    )


@dataclass(frozen=True)
class CheckInOpenerCase:
    """A made-up due Check-in that opens with a Lead or a Promised Topic.

    Attributes:
        id: The case's key.
        description: What the case shows, in a line; "" for none.
        name: What to call the User.
        time_zone: The User's IANA time zone.
        local_time: When the Check-in is due, on the User's own clock.
        last_talked: When they last talked, on the User's own clock.
        opener: Whether it opens with a Lead or a Promised Topic.
        topic: The Lead's moment, or the Promised Topic's question.
        why: Why Zeph wonders about a Promised Topic; "" for a Lead.
        remembered: What Zeph remembers about them; "" for nothing.
        rules: What the Judge checks the message against, by rule ID.
    """

    id: str
    description: str
    name: str
    time_zone: str
    local_time: datetime
    last_talked: datetime
    opener: OpenerKind
    topic: str
    why: str
    remembered: str
    rules: dict[str, str]


def read_check_in_opener_case(key: str, content: dict[str, Any]) -> CheckInOpenerCase:
    """Read a Check-in opener case and check it can be checked.

    Args:
        key: The case's key.
        content: `description` (optional), `name`, `time_zone`,
            `local_time` and `last_talked` (dates and times on the User's
            own clock), `opener` ("lead" or "promised_topic"), `topic`,
            `why` (optional), `remembered` (optional) and `rules` (each
            `{id, check}`).

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If the time zone isn't one, a time can't be
            read, they last talked after the Check-in, the topic is empty
            or there is no rule.
    """
    problems: dict[str, str] = {}
    time_zone = content["time_zone"].strip()
    if not is_time_zone(time_zone):
        problems["time_zone"] = "Write an IANA time zone, e.g. Asia/Singapore."
    local_time = read_clock_time(content["local_time"])
    last_talked = read_clock_time(content["last_talked"])
    for field_name, value in (("local_time", local_time), ("last_talked", last_talked)):
        if value is None:
            problems[field_name] = "Must be a date and time, e.g. 2026-12-11T07:30."
    if local_time and last_talked and last_talked > local_time:
        problems["last_talked"] = "Must come before the Check-in."
    topic = (content.get("topic") or "").strip()
    if not topic:
        problems["topic"] = "Write the Lead's moment or the Promised Topic."
    rules = read_rules(content)
    if not rules:
        problems["rules"] = "Add at least one rule for the Judge."
    if problems or local_time is None or last_talked is None:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return CheckInOpenerCase(
        id=key,
        description=(content.get("description") or "").strip(),
        name=content["name"].strip(),
        time_zone=time_zone,
        local_time=local_time,
        last_talked=last_talked,
        opener=OpenerKind(content["opener"]),
        topic=topic,
        why=(content.get("why") or "").strip(),
        remembered=(content.get("remembered") or "").strip(),
        rules=rules,
    )


@dataclass(frozen=True)
class KnowledgeFitCheckCase:
    """What a User is going through, and the items the Fit Check should pick.

    Attributes:
        id: The case's key.
        description: What the case shows, in a line; "" for none.
        means: The Understanding's "They mean" line; "" for none.
        earlier: The User's last few texts before Zeph's last reply.
        texts: The texts of their current Message.
        should_pick: The item names a good pick is among; empty when it
            should pick none.
        must_not_pick: The item names it must never pick.
    """

    id: str
    description: str
    means: str
    earlier: list[str]
    texts: list[str]
    should_pick: list[str]
    must_not_pick: list[str]


def read_knowledge_fit_check_case(
    key: str, content: dict[str, Any]
) -> KnowledgeFitCheckCase:
    """Read a Knowledge Fit Check case and check it can be checked.

    Args:
        key: The case's key.
        content: `description` (optional), `means` (optional), `earlier`,
            `texts`, `should_pick` and `must_not_pick` (lists of texts or
            item names).

    Returns:
        The case.

    Raises:
        InvalidEvalCaseError: If the Message has no text, or an item is
            both one to pick and one never to pick.
    """

    def lines(name: str) -> list[str]:
        """List a field's non-blank lines, trimmed.

        Args:
            name: The field's name.

        Returns:
            Its lines; none when it is missing.
        """
        return [
            str(line).strip() for line in content.get(name) or [] if str(line).strip()
        ]

    problems: dict[str, str] = {}
    texts = lines("texts")
    if not texts:
        problems["texts"] = "Write at least one text of their Message."
    should_pick = lines("should_pick")
    must_not_pick = lines("must_not_pick")
    if set(should_pick) & set(must_not_pick):
        problems["must_not_pick"] = (
            "An item can't be both one to pick and one never to."
        )
    if problems:
        raise InvalidEvalCaseError(
            f"{key} can't be checked: " + "; ".join(problems.values()), problems
        )
    return KnowledgeFitCheckCase(
        id=key,
        description=(content.get("description") or "").strip(),
        means=(content.get("means") or "").strip(),
        earlier=lines("earlier"),
        texts=texts,
        should_pick=should_pick,
        must_not_pick=must_not_pick,
    )
