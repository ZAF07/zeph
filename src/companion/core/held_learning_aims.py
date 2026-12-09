"""The Learning Aims Zeph held in a Conversation, each as it last stood (ADR-0037).

Each Casual Plan writes the aim it holds, so one aim runs across several
Casual Plans. A Casual Planner can only name a Curiosity or Life Thread from the
lists it was shown, and a Curiosity once asked leaves the due list, so a
later Casual Planner may hold the same aim without naming it: the pointer is
carried on from earlier in the run.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from uuid import UUID

from companion.core.models import CasualPlan, LearningAim, LearningAimStatus

BRUSHED_OFF = "brushed_off"


@dataclass(frozen=True)
class AimAsItLastStood:
    """A Learning Aim as it last stood in a Conversation.

    Attributes:
        aim: Its last state, pointing at the Curiosity or Life Thread it came
            from if any Casual Plan of its run named one.
        brushed_off: Whether the User brushed it off: it was set aside as
            brushed off, or the aim after it says it changed because of one.
    """

    aim: LearningAim
    brushed_off: bool = False


def describe_progress(aim: LearningAim) -> str:
    """Say how far a Learning Aim got.

    Args:
        aim: The Learning Aim.

    Returns:
        E.g. "Learned so far: about 3 months of savings. Still missing: any
        debts."; "" when both lists are empty.
    """
    parts = []
    if aim.learned_so_far:
        parts.append(f"Learned so far: {'; '.join(aim.learned_so_far)}.")
    if aim.still_missing:
        parts.append(f"Still missing: {'; '.join(aim.still_missing)}.")
    return " ".join(parts)


def points_elsewhere(earlier: UUID | None, later: UUID | None) -> bool:
    """Check two pointers name different things.

    Args:
        earlier: What the earlier aim points at; None for nothing.
        later: What the later aim points at; None for nothing.

    Returns:
        True only when both point at something, and not the same thing.
    """
    return earlier is not None and later is not None and earlier != later


def drops_a_pointer(earlier: LearningAim, later: LearningAim) -> bool:
    """Check a later aim names nothing where the earlier one named something.

    Args:
        earlier: The aim of the Casual Plan before.
        later: The aim of this Casual Plan.

    Returns:
        True when the earlier aim points at a Curiosity or Life Thread and
        the later one at neither of them.
    """
    return (earlier.curiosity_id is not None and later.curiosity_id is None) or (
        earlier.thread_id is not None and later.thread_id is None
    )


def continues(earlier: LearningAim, later: LearningAim) -> bool:
    """Check a later Casual Plan's aim is the same aim as the one before it.

    It is when it comes from the same place, points at nothing else, and
    keeps the same words. In other words it still is when it names what
    the earlier one named, or neither names anything, and it didn't change
    or is being set aside. One that names nothing in other words, after
    one that named a Curiosity or Thread, is another aim: Zeph may have
    moved on to a Curiosity already asked, which the list no longer shows.

    Args:
        earlier: The aim of the Casual Plan before.
        later: The aim of this Casual Plan.

    Returns:
        Whether it continues the earlier aim.
    """
    if (
        later.source != earlier.source
        or points_elsewhere(earlier.curiosity_id, later.curiosity_id)
        or points_elsewhere(earlier.thread_id, later.thread_id)
    ):
        return False
    if later.aim == earlier.aim:
        return True
    return not drops_a_pointer(earlier, later) and (
        not later.changed_because or later.status == LearningAimStatus.SET_ASIDE
    )


def with_pointer_from_same_words(
    aim: LearningAim, held: Sequence[AimAsItLastStood]
) -> LearningAim:
    """Give an aim that names nothing the pointer of an earlier aim in the same words.

    Args:
        aim: The aim, as this Casual Plan wrote it.
        held: The aims held before it, oldest first.

    Returns:
        The aim, pointing where the newest earlier aim with the same source
        and words did; unchanged when there is none.
    """
    for earlier in reversed(held):
        if earlier.aim.source == aim.source and earlier.aim.aim == aim.aim:
            return carry_pointer(earlier.aim, aim)
    return aim


def carry_pointer(earlier: LearningAim, later: LearningAim) -> LearningAim:
    """Give a continuing aim the Curiosity or Thread its run already named.

    Args:
        earlier: The aim as it stood before.
        later: The same aim, as this Casual Plan wrote it.

    Returns:
        The later aim, pointing where the earlier one did when it names
        nothing itself.
    """
    if later.curiosity_id is None and earlier.curiosity_id is not None:
        later = replace(
            later,
            curiosity_id=earlier.curiosity_id,
            curiosity_question=earlier.curiosity_question,
        )
    if later.thread_id is None and earlier.thread_id is not None:
        later = replace(
            later, thread_id=earlier.thread_id, thread_title=earlier.thread_title
        )
    return later


def same_aim_key(aim: LearningAim) -> tuple[object, ...]:
    """Tell which aims are the same aim, when Zeph comes back to one.

    Args:
        aim: The aim.

    Returns:
        The Curiosity it points at, else the Thread it points at with its
        words, else where it came from with its words.
    """
    if aim.curiosity_id is not None:
        return ("curiosity", aim.curiosity_id)
    return (aim.source, aim.thread_id, aim.aim)


def aims_held_in(casual_plans: Sequence[CasualPlan]) -> list[AimAsItLastStood]:
    """List the Learning Aims Zeph held in a Conversation, each as it last stood.

    An aim Zeph came back to after another one is listed once, where it
    last stood.

    Args:
        casual_plans: The Conversation's Casual Plans, oldest first; the
            fallback ones and those with no aim are skipped.

    Returns:
        The aims, in the order they were last held.
    """
    held: list[AimAsItLastStood] = []
    for casual_plan in casual_plans:
        aim = casual_plan.form.learning_aim
        if casual_plan.is_fallback or aim is None:
            continue
        brushed_off_now = aim.changed_because == BRUSHED_OFF
        previous = held[-1] if held else None
        if previous is not None and continues(previous.aim, aim):
            held[-1] = AimAsItLastStood(
                carry_pointer(previous.aim, aim),
                previous.brushed_off or brushed_off_now,
            )
            continue
        if previous is not None and brushed_off_now:
            held[-1] = replace(previous, brushed_off=True)
        held.append(
            AimAsItLastStood(
                with_pointer_from_same_words(aim, held),
                brushed_off_now and aim.status == LearningAimStatus.SET_ASIDE,
            )
        )
    last_of_each = {same_aim_key(item.aim): item for item in held}
    return [item for item in held if last_of_each[same_aim_key(item.aim)] is item]


def learned_curiosity_ids(casual_plans: Sequence[CasualPlan]) -> set[UUID]:
    """Find the Curiosities a Learning Aim of the Conversation marked learned.

    Args:
        casual_plans: The Conversation's Casual Plans, oldest first.

    Returns:
        The IDs of the Curiosities whose aim last stood as learned.
    """
    return {
        item.aim.curiosity_id
        for item in aims_held_in(casual_plans)
        if item.aim.curiosity_id is not None
        and item.aim.status == LearningAimStatus.LEARNED
    }
