"""The Gap Match's rules: plain code, no I/O (ADR-0044, GRILL Q4).

After each reply, what the User said is checked against the gaps of their
Journeys that the reply wasn't working on. These rules list the gaps, apply
the Admin-set closeness bar that decides whether the model is asked, read
and check its answer (a quote must be word for word from the User's latest
texts), and write Gap notes for the steps that read them.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from companion.core.direction_rules import journey_name, read_object
from companion.core.journey_evidence import describe_evidence
from companion.core.journey_rules import is_paused_by_no, next_step, plain_name_from
from companion.core.models import (
    ConversationMessage,
    Formulation,
    GapKind,
    GapNote,
    Journey,
    JourneyGap,
    JourneyStage,
    JourneyStatus,
    MessageDirection,
)

MOST_SENTENCES_COMPARED = 12
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")
GAP_KIND_NAMES: Mapping[GapKind, str] = {
    GapKind.MISSING_EVIDENCE: "missing evidence",
    GapKind.EXPLORATION_QUESTION: "exploration question",
    GapKind.STEP_GOAL: "step goal",
    GapKind.MISSING_KNOWLEDGE: "missing knowledge",
}


@dataclass(frozen=True)
class FilledGap:
    """A gap the Gap Match found filled, checked by code.

    Attributes:
        gap: The gap.
        quote: The User's words that filled it, word for word from their
            latest texts.
        note: One line on what the words show; "" for none given.
    """

    gap: JourneyGap
    quote: str
    note: str


def journey_gaps(
    journey: Journey, formulation: Formulation | None, name: str
) -> list[JourneyGap]:
    """List one open Journey's gaps.

    Args:
        journey: The Journey.
        formulation: Its Formulation; None for none.
        name: Its plain name.

    Returns:
        For Understand, its Formulation's missing evidence and exploration
        questions; for Reflect and Act, its current step's goal. None when
        it has no step left, or an Understand Journey has no Formulation.
    """
    step = next_step(journey)
    if step is None:
        return []
    if journey.stage != JourneyStage.UNDERSTAND:
        texts = [(GapKind.STEP_GOAL, step.goal)]
    elif formulation is None:
        return []
    else:
        texts = [
            *(
                (GapKind.MISSING_EVIDENCE, text)
                for text in formulation.missing_evidence
            ),
            *(
                (GapKind.EXPLORATION_QUESTION, text)
                for text in formulation.exploration_questions
            ),
        ]
    return [
        JourneyGap(
            journey_id=journey.id,
            journey_step_id=step.id,
            stage=journey.stage,
            journey_name=name,
            kind=kind,
            text=text,
        )
        for kind, text in texts
        if text.strip()
    ]


def open_gaps(
    journeys: Sequence[Journey],
    formulations: Mapping[UUID, Formulation],
    names: Mapping[UUID, str],
    current_journey_id: UUID | None,
) -> list[JourneyGap]:
    """List the gaps the Gap Match checks the User's words against.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.
        names: The Journeys' plain names, by ID.
        current_journey_id: The Journey the reply worked on; None for
            Casual.

    Returns:
        Every gap of each Journey that is not the current Direction's, not
        ended and not paused after a "no".
    """
    gaps: list[JourneyGap] = []
    for journey in journeys:
        if (
            journey.id == current_journey_id
            or journey.status == JourneyStatus.ENDED
            or is_paused_by_no(journey)
        ):
            continue
        formulation = (
            formulations.get(journey.formulation_id) if journey.formulation_id else None
        )
        gaps.extend(
            journey_gaps(
                journey,
                formulation,
                journey_name(journey.stage, names.get(journey.id)),
            )
        )
    return gaps


def latest_user_texts(
    messages: Sequence[ConversationMessage],
) -> list[ConversationMessage]:
    """Find the User's texts the latest reply answered.

    Args:
        messages: The Conversation's messages, oldest first, ending with
            the reply.

    Returns:
        Their texts with words, after the Companion's message before them,
        oldest first.
    """
    end = len(messages)
    while end > 0 and messages[end - 1].direction == MessageDirection.OUTGOING:
        end -= 1
    start = end
    while start > 0 and messages[start - 1].direction == MessageDirection.INCOMING:
        start -= 1
    return [message for message in messages[start:end] if message.content.strip()]


def sentences_to_compare(latest: Sequence[ConversationMessage]) -> list[str]:
    """Split the User's latest texts into the sentences compared with gaps.

    One sentence that fills a gap gets lost when a long Message is
    compared as a whole, so each sentence is compared on its own.

    Args:
        latest: The User's texts the reply answered, oldest first.

    Returns:
        Their sentences in order, split at a full stop, "!" or "?" before a
        space, or a line break; only the last `MOST_SENTENCES_COMPARED`.
    """
    sentences = [
        sentence.strip()
        for message in latest
        for sentence in SENTENCE_BREAK.split(message.content)
        if sentence.strip()
    ]
    return sentences[-MOST_SENTENCES_COMPARED:]


def gaps_passing_bar(
    gaps: Sequence[JourneyGap], closeness: Sequence[float], bar_percent: int
) -> list[JourneyGap]:
    """Keep the gaps close enough in meaning to the User's latest texts.

    Args:
        gaps: The gaps.
        closeness: Each gap's closeness to the closest of the texts'
            sentences, from 0 to 1, in the same order.
        bar_percent: The Admin-set closeness bar, in percent.

    Returns:
        The gaps at or over the bar, closest first; none means no Gap
        Match call.
    """
    passing = [
        (score, index)
        for index, score in enumerate(closeness)
        if score * 100 >= bar_percent
    ]
    return [gaps[index] for _, index in sorted(passing, key=lambda item: -item[0])]


def stage_label(stage: JourneyStage, name: str) -> str:
    """Name a Journey with its stage.

    Args:
        stage: The Journey's stage.
        name: Its plain name.

    Returns:
        E.g. "Reflect on Saying yes first".
    """
    return f"{stage.value.capitalize()} on {name}"


def describe_gap(gap: JourneyGap) -> str:
    """Write one gap with its Journey.

    Args:
        gap: The gap.

    Returns:
        E.g. 'Understand on Saying yes first, missing evidence: "whether it
        happens with friends too"'.
    """
    return (
        f"{stage_label(gap.stage, gap.journey_name)}, "
        f'{GAP_KIND_NAMES[gap.kind]}: "{gap.text}"'
    )


def describe_gaps_to_match(gaps: Sequence[JourneyGap]) -> str:
    """Write the gaps the Gap Match call may find filled, numbered.

    Args:
        gaps: The gaps that passed the bar.

    Returns:
        One numbered line per gap, from 1.
    """
    return "\n".join(
        f"[{number}] {describe_gap(gap)}" for number, gap in enumerate(gaps, start=1)
    )


def read_gap_match_answer(
    answer: str,
    gaps: Sequence[JourneyGap],
    latest: Sequence[ConversationMessage],
) -> list[FilledGap]:
    """Read and check the Gap Match call's answer.

    Args:
        answer: The model's answer, e.g. {"filled": [{"gap": 1, "quote":
            "...", "note": "..."}]}.
        gaps: The gaps it was shown, numbered from 1.
        latest: The User's texts the reply answered.

    Returns:
        The gaps filled, each once, the first quote kept; an entry with an
        unknown number, or a quote not word for word in one of the texts,
        is dropped; none for an unreadable answer.
    """
    parsed = read_object(answer)
    entries = parsed.get("filled") if parsed is not None else None
    if not isinstance(entries, list):
        return []
    filled: dict[int, FilledGap] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        number, quote, note = entry.get("gap"), entry.get("quote"), entry.get("note")
        if (
            not isinstance(number, int)
            or not 1 <= number <= len(gaps)
            or number in filled
            or not isinstance(quote, str)
            or not quote.strip()
            or not any(quote in message.content for message in latest)
        ):
            continue
        filled[number] = FilledGap(
            gap=gaps[number - 1],
            quote=quote,
            note=note.strip() if isinstance(note, str) else "",
        )
    return list(filled.values())


def is_new_note(filled: FilledGap, kept: Sequence[GapNote]) -> bool:
    """Say whether a filled gap isn't kept as a Gap note already.

    Args:
        filled: The filled gap.
        kept: The Gap notes already kept in the Conversation.

    Returns:
        False when a note on the same Journey and gap holds the same quote.
    """
    return not any(
        note.journey_id == filled.gap.journey_id
        and note.gap == filled.gap.text
        and note.quote == filled.quote
        for note in kept
    )


def notes_since_last_message(
    notes: Sequence[GapNote], last_direction_id: UUID | None
) -> list[GapNote]:
    """Keep the Gap notes made since the User's last message was answered.

    Args:
        notes: The Conversation's Gap notes, oldest first.
        last_direction_id: The Direction record of the last reply; None
            when there was no reply yet, so no Gap Match has run.

    Returns:
        The notes the Gap Match kept after that reply.
    """
    if last_direction_id is None:
        return []
    return [note for note in notes if note.direction_id == last_direction_id]


def journey_label(journey: Journey, names: Mapping[UUID, str]) -> str:
    """Name a Journey with its stage.

    Args:
        journey: The Journey.
        names: The Journeys' plain names, by ID.

    Returns:
        E.g. "Reflect on Saying yes first".
    """
    return stage_label(
        journey.stage, journey_name(journey.stage, names.get(journey.id))
    )


def journey_plain_names(
    journeys: Sequence[Journey], formulations: Mapping[UUID, Formulation]
) -> dict[UUID, str]:
    """Name each Journey that has a Formulation, in the User's terms.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.

    Returns:
        Each named Journey's plain name, by Journey ID.
    """
    return {
        journey.id: formulation.plain_name or plain_name_from(formulation.hypothesis)
        for journey in journeys
        if journey.formulation_id is not None
        and (formulation := formulations.get(journey.formulation_id)) is not None
    }


def journey_labels(
    journeys: Sequence[Journey], formulations: Mapping[UUID, Formulation]
) -> dict[UUID, str]:
    """Name each Journey with its stage, for Gap notes.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.

    Returns:
        E.g. "Reflect on Saying yes first", by Journey ID.
    """
    names = journey_plain_names(journeys, formulations)
    return {journey.id: journey_label(journey, names) for journey in journeys}


def describe_gap_notes(
    heading: str, notes: Sequence[GapNote], labels: Mapping[UUID, str]
) -> str:
    """Write Gap notes for a model to read, each with its context.

    Args:
        heading: The section's heading, without a colon.
        notes: The notes, oldest first.
        labels: Each Journey's label, e.g. "Reflect on Saying yes first",
            by ID.

    Returns:
        The heading, then each note's Journey, gap, quote, what it shows
        and the exchange around it; "" when there are no notes.
    """
    if not notes:
        return ""
    lines = [
        describe_evidence(
            f"{labels.get(note.journey_id, 'A Journey')}, "
            f'{GAP_KIND_NAMES[note.kind]} "{note.gap}"',
            note.quote,
            note.context,
        )
        for note in notes
    ]
    return f"{heading}:\n" + "\n".join(lines)
