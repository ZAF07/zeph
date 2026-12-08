from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, TypeGuard
from uuid import UUID

from companion.core.formulation_rules import (
    EvidenceCounts,
    counts_for,
    is_sayable,
)
from companion.core.models import (
    Formulation,
    FormulationStatus,
    KnowledgeEntry,
)

SAYABLE_HEADER = (
    "Possible reasons behind what they keep doing (Formulations), grounded in "
    "the knowledge base. They have been told these, so your Read may draw on "
    "one and say it as your view: a possibility, with a question, never a fact "
    "or a diagnosis. When your said Read draws on one, add its number to "
    '"formulations_said" in your form. When they ask about one ("why do I do '
    'that?", "tell me more"), choose its knowledge entry so the reply explains '
    "the idea in plain words; if it doesn't answer their question, use "
    "Research when you can:"
)
SILENT_HEADER = (
    "Possible reasons they have not been told yet. Let these shape your Read "
    "silently: never say them, hint at them or ask about them:"
)
STATUS_WORDS = {
    FormulationStatus.EXPLORING: "exploring",
    FormulationStatus.SUPPORTED_AND_RELEVANT: "they said it fits",
}


@dataclass(frozen=True)
class FormulationsInMind:
    """The User's Formulations, as the Casual Planner is shown them.

    Attributes:
        sayable: Those they were told about and may be said, by the number
            the Casual Plan names them with.
        silent: Those not told yet, which only shape the Read silently.
        pinned: The knowledge version each sayable one is pinned to, by
            Formulation ID.
    """

    sayable: Mapping[int, Formulation] = field(default_factory=dict)
    silent: Sequence[Formulation] = ()
    pinned: Mapping[UUID, UUID] = field(default_factory=dict)


NO_FORMULATIONS_IN_MIND = FormulationsInMind()


def is_whole_number(value: Any) -> TypeGuard[int]:
    """Say whether a value a model wrote is a whole number, not true or false.

    Args:
        value: The value.

    Returns:
        True for an int that isn't a bool.
    """
    return isinstance(value, int) and not isinstance(value, bool)


def formulations_in_mind(
    formulations: Sequence[Formulation],
    counts_by_id: Mapping[UUID, EvidenceCounts],
) -> FormulationsInMind:
    """Sort a User's Formulations into those Zeph may say and those it keeps silent.

    Args:
        formulations: All of the User's Formulations.
        counts_by_id: Their evidence, added up, by Formulation ID.

    Returns:
        Exploring and Supported ones not held back by brush-offs as
        sayable, numbered from 1; Hypothesised ones as silent. Set aside
        and held back ones are left out.
    """
    sayable = [
        formulation
        for formulation in formulations
        if is_sayable(formulation, counts_for(formulation, counts_by_id))
    ]
    return FormulationsInMind(
        sayable=dict(enumerate(sayable, start=1)),
        silent=[
            formulation
            for formulation in formulations
            if formulation.status == FormulationStatus.HYPOTHESISED
        ],
        pinned={
            formulation.id: formulation.knowledge_version_id for formulation in sayable
        },
    )


def with_pinned_knowledge(
    candidates: Sequence[KnowledgeEntry], pinned: Sequence[KnowledgeEntry]
) -> list[KnowledgeEntry]:
    """Put the knowledge entries the sayable Formulations are pinned to first.

    Args:
        candidates: The knowledge entries found for the Message, best first.
        pinned: The still published entries the sayable Formulations are
            pinned to.

    Returns:
        The pinned entries, then the others found, each once.
    """
    pinned_ids = {entry.version_id for entry in pinned}
    return [
        *pinned,
        *(entry for entry in candidates if entry.version_id not in pinned_ids),
    ]


def describe_formulations_for_casual_planner(
    in_mind: FormulationsInMind, knowledge_numbers: Mapping[UUID, int]
) -> str:
    """Write the User's Formulations as the Casual Planner reads them.

    Args:
        in_mind: Their Formulations, sorted.
        knowledge_numbers: The number each knowledge entry the Casual Plan
            may choose has, by knowledge version ID.

    Returns:
        The section with a blank line before it, e.g. "[1] (exploring) They
        may ... Knowledge entry: [2]."; "" when they have none.
    """
    if not in_mind.sayable and not in_mind.silent:
        return ""
    sections: list[str] = []
    if in_mind.sayable:
        lines = []
        for number, formulation in in_mind.sayable.items():
            knowledge_number = knowledge_numbers.get(formulation.knowledge_version_id)
            knowledge = (
                f" Knowledge entry: [{knowledge_number}]."
                if knowledge_number is not None
                else ""
            )
            lines.append(
                f"[{number}] ({STATUS_WORDS[formulation.status]}) "
                f"{formulation.hypothesis}{knowledge}"
            )
        sections.append(SAYABLE_HEADER + "\n" + "\n".join(lines))
    if in_mind.silent:
        sections.append(
            SILENT_HEADER
            + "\n"
            + "\n".join(f"- {formulation.hypothesis}" for formulation in in_mind.silent)
        )
    return "\n\n" + "\n\n".join(sections)


def read_formulations_said(
    value: Any, in_mind: FormulationsInMind, say_read: bool
) -> tuple[UUID, ...]:
    """Read the form's `formulations_said`: the Formulations the said Read draws on.

    Args:
        value: The field as the model wrote it: a list of numbers.
        in_mind: The Formulations it was shown.
        say_read: Whether the Read is said in this reply.

    Returns:
        The IDs of the sayable Formulations named, each once; none when the
        Read isn't said. A silent one can't be named, since only sayable
        ones have numbers.
    """
    if not say_read or not isinstance(value, list):
        return ()
    said: list[UUID] = []
    for number in value:
        formulation = in_mind.sayable.get(number) if is_whole_number(number) else None
        if formulation is not None and formulation.id not in said:
            said.append(formulation.id)
    return tuple(said)
