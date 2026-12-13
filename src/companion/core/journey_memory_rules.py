"""Journey memory rules: plain code, no model calls (ADR-0051).

Journey memory is what Zeph remembers of one Journey beyond its state: its
Journey questions (queued, asked, answered or held), the User's words that
fit its Formulation or don't, and the knowledge offered with how it landed.
These functions number it, write the "Journey so far" block the Journey
check and the Understand Stage Planner read, read the check's
`memory_updates`, and work out a planned question's row.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.formulation_rules import hypothesis_with_scope
from companion.core.json_answer import read_text
from companion.core.models import (
    EvidenceContext,
    Formulation,
    HowItLanded,
    JourneyMemory,
    JourneyQuestion,
    JourneyStepName,
    KnowledgeOffered,
    QuestionStatus,
    StagePlanForm,
    WordsFit,
)

MOST_WORDS_SHOWN = 12
MOST_OFFERED_SHOWN = 8
HELD_BY_QUESTION_RULE = "The last reply on this Journey already asked a question."
OPEN_STATUSES = (QuestionStatus.ASKED, QuestionStatus.QUEUED, QuestionStatus.HELD)
FIT_WORDS = {
    WordsFit.FITS: "fits",
    WordsFit.DOES_NOT_FIT: "doesn't fit",
    WordsFit.UNCLEAR: "unclear",
}
LANDED_WORDS = {
    HowItLanded.LANDED: "landed",
    HowItLanded.DID_NOT_LAND: "didn't land",
    HowItLanded.NO_REACTION: "no reaction yet",
}


@dataclass(frozen=True)
class NumberedMemory:
    """A Journey's memory, with the numbers a model names its parts by.

    Attributes:
        memory: The Journey's memory.
        questions: Its questions not answered yet, by number.
        offered: The latest knowledge offered, by number.
    """

    memory: JourneyMemory
    questions: Mapping[int, JourneyQuestion] = field(default_factory=dict)
    offered: Mapping[int, KnowledgeOffered] = field(default_factory=dict)


@dataclass(frozen=True)
class AnsweredQuestion:
    """A Journey question the check says the User answered.

    Attributes:
        number: The question's number, as listed.
        quote: Their answer, in their own words.
    """

    number: int
    quote: str


@dataclass(frozen=True)
class WordsSaid:
    """Words of the User's the check says speak to the Formulation.

    Attributes:
        quote: Their words.
        fit: Whether they fit it, don't, or it is unclear.
        part: The part of the Formulation they speak to; "" for none given.
    """

    quote: str
    fit: WordsFit
    part: str


@dataclass(frozen=True)
class KnowledgeLanded:
    """How the check says a piece of knowledge offered landed.

    Attributes:
        number: The knowledge offered, by its number as listed.
        landed: How it landed.
    """

    number: int
    landed: HowItLanded


@dataclass(frozen=True)
class MemoryUpdates:
    """What the Journey check says changes in a Journey's memory, not yet checked.

    Attributes:
        answered: The questions answered.
        words: Their words that fit the Formulation or don't.
        landed: How knowledge offered landed.
        scope: A sharper Scope for the Formulation; None for none.
    """

    answered: tuple[AnsweredQuestion, ...] = ()
    words: tuple[WordsSaid, ...] = ()
    landed: tuple[KnowledgeLanded, ...] = ()
    scope: str | None = None


def number_memory(memory: JourneyMemory) -> NumberedMemory:
    """Number the parts of a Journey's memory a model may name.

    Args:
        memory: The Journey's memory.

    Returns:
        The memory, its questions not answered yet numbered from 1 (asked,
        then queued, then held) and its latest knowledge offered numbered
        from 1, oldest first.
    """
    open_questions = [
        question
        for status in OPEN_STATUSES
        for question in memory.questions
        if question.status == status
    ]
    return NumberedMemory(
        memory=memory,
        questions=dict(enumerate(open_questions, start=1)),
        offered=dict(enumerate(memory.offered[-MOST_OFFERED_SHOWN:], start=1)),
    )


def lines_or_none(lines: Sequence[str]) -> str:
    """Join lines, or say there are none.

    Args:
        lines: The lines.

    Returns:
        The lines, one per row; "- None." for none.
    """
    return "\n".join(lines) or "- None."


def waits_because(question: JourneyQuestion) -> str:
    """Write why a queued or held Journey question waits, when it adds something.

    Args:
        question: The question.

    Returns:
        " Waits because: ..." when a reason is kept that isn't just the
        question's why again; "" otherwise.
    """
    if not question.held_reason or question.held_reason == question.why:
        return ""
    return f" Waits because: {question.held_reason}"


def describe_journey_so_far(formulation: Formulation, numbered: NumberedMemory) -> str:
    """Write the "Journey so far" block a model reads.

    Args:
        formulation: The Journey's Formulation.
        numbered: The Journey's memory, numbered.

    Returns:
        The possible reason with its Scope, their words about it, the
        questions answered, asked and queued, and the knowledge offered.
    """
    memory = numbered.memory
    words = [
        f"- {FIT_WORDS[item.fit]}{f' ({item.part})' if item.part else ''}: "
        f'"{item.quote}"'
        for item in memory.words[-MOST_WORDS_SHOWN:]
    ]
    answered = [
        f'- "{question.question}" They said: "{question.answer}"'
        for question in memory.questions
        if question.status == QuestionStatus.ANSWERED
    ]
    asked = [
        f'- [Q{number}] "{question.question}"'
        for number, question in numbered.questions.items()
        if question.status == QuestionStatus.ASKED
    ]
    queued = [
        f'- [Q{number}] "{question.question}" Why: {question.why or "not given"}'
        f"{waits_because(question)}"
        for number, question in numbered.questions.items()
        if question.status != QuestionStatus.ASKED
    ]
    offered = [
        f'- [K{number}] {item.name}: "{item.said}" ({LANDED_WORDS[item.landed]})'
        for number, item in numbered.offered.items()
    ]
    return (
        "Journey so far (what Zeph remembers of this Journey):\n"
        f"The possible reason: {hypothesis_with_scope(formulation)}\n"
        "Their words about it, with the part each speaks to:\n"
        f"{lines_or_none(words)}\n"
        "Questions asked and answered (never ask these again):\n"
        f"{lines_or_none(answered)}\n"
        "Questions asked, not answered yet:\n"
        f"{lines_or_none(asked)}\n"
        "Questions queued, not asked yet:\n"
        f"{lines_or_none(queued)}\n"
        "Knowledge offered, and how it landed:\n"
        f"{lines_or_none(offered)}"
    )


def read_number(value: object) -> int | None:
    """Read a listed item's number from a model's answer.

    Args:
        value: The number, or text such as "Q2" or "K1".

    Returns:
        The number; None when it isn't one.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("QqKk").isdecimal():
        return int(value.strip().lstrip("QqKk"))
    return None


def dicts_in(value: object) -> list[dict[str, object]]:
    """Keep the objects of a list in a model's answer.

    Args:
        value: The field's value.

    Returns:
        Its objects; none when it isn't a list.
    """
    return (
        [item for item in value if isinstance(item, dict)]
        if isinstance(value, list)
        else []
    )


def read_memory_updates(value: object) -> MemoryUpdates:
    """Read the Journey check's `memory_updates`.

    Args:
        value: {"answered": [{"question", "quote"}], "words": [{"quote",
            "fit", "part"}], "knowledge": [{"offer", "landed"}], "scope"}.

    Returns:
        The updates, leaving out any that can't be read; none when the
        value isn't an object.
    """
    if not isinstance(value, dict):
        return MemoryUpdates()
    answered = [
        AnsweredQuestion(number, quote)
        for item in dicts_in(value.get("answered"))
        if (number := read_number(item.get("question"))) is not None
        and (quote := read_text(item.get("quote"))) is not None
    ]
    words = [
        WordsSaid(quote, WordsFit(str(fit)), read_text(item.get("part")) or "")
        for item in dicts_in(value.get("words"))
        if (quote := read_text(item.get("quote"))) is not None
        and (fit := item.get("fit")) in tuple(WordsFit)
    ]
    landed = [
        KnowledgeLanded(number, HowItLanded(str(how)))
        for item in dicts_in(value.get("knowledge"))
        if (number := read_number(item.get("offer"))) is not None
        and (how := item.get("landed")) in tuple(HowItLanded)
    ]
    return MemoryUpdates(
        answered=tuple(answered),
        words=tuple(words),
        landed=tuple(landed),
        scope=read_text(value.get("scope")),
    )


def answer_question(
    question: JourneyQuestion, quote: str, context: EvidenceContext, now: datetime
) -> JourneyQuestion:
    """Mark a Journey question answered, in the User's own words.

    Args:
        question: The question.
        quote: Their answer, word for word.
        context: The exchange around it.
        now: The current time.

    Returns:
        The question answered, with their words and the exchange.
    """
    return replace(
        question,
        status=QuestionStatus.ANSWERED,
        answer=quote,
        answer_context=context,
        updated_at=now,
    )


def mark_asked(question: JourneyQuestion, now: datetime) -> JourneyQuestion:
    """Mark a Journey question asked, once the reply asking it was sent.

    Args:
        question: The question.
        now: When the reply was sent.

    Returns:
        The question asked now; as it was when already answered.
    """
    if question.status == QuestionStatus.ANSWERED:
        return question
    return replace(
        question,
        status=QuestionStatus.ASKED,
        asked_at=now,
        held_reason="",
        updated_at=now,
    )


def planned_question(
    form: StagePlanForm,
    numbered: NumberedMemory,
    user_id: UUID,
    journey_id: UUID,
    state: JourneyStepName,
    held_by_code: bool,
    now: datetime,
) -> JourneyQuestion | None:
    """Work out the Journey question a plan keeps, before its reply is sent.

    A question the reply asks is kept queued until the reply was sent. One
    planned for later is queued with why it waits. One code kept out of
    the reply is held.

    Args:
        form: The Stage Planner's form.
        numbered: The Journey's memory, numbered as the planner saw it.
        user_id: The User.
        journey_id: The Journey.
        state: The Journey's state.
        held_by_code: Whether code told the reply to ask nothing.
        now: The current time.

    Returns:
        The question to save: the queued one the form names, the one with
        the same words, or a new one; None when the form plans none.
    """
    listed = numbered.questions.get(form.queued_question or 0)
    if listed is None and not form.question:
        return None
    same_words = next(
        (
            question
            for question in numbered.questions.values()
            if question.question.strip().lower() == form.question.strip().lower()
        ),
        None,
    )
    question = (
        listed
        or same_words
        or JourneyQuestion(
            id=uuid4(),
            user_id=user_id,
            journey_id=journey_id,
            question=form.question,
            why=form.question_why,
            state=state,
            status=QuestionStatus.QUEUED,
            created_at=now,
            updated_at=now,
        )
    )
    if question.status == QuestionStatus.ASKED:
        return question
    if form.question_now and held_by_code:
        return replace(
            question,
            status=QuestionStatus.HELD,
            held_reason=HELD_BY_QUESTION_RULE,
            updated_at=now,
        )
    if form.question_now:
        return replace(question, status=QuestionStatus.QUEUED, updated_at=now)
    return replace(
        question,
        status=QuestionStatus.QUEUED,
        held_reason=form.question_why or question.held_reason,
        updated_at=now,
    )
