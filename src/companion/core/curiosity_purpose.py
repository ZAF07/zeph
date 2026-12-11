"""Curiosity purpose: every new Curiosity has a purpose, a Goal and a target.

A Curiosity's purpose is Life Map (fill a gap in a life area, its target)
or Journey (move a Formulation's Journey forward; its target is the Journey
Step, or the Formulation until Journey Steps exist) or Lead (find one more
Occasion of a strong moment, its target). Code checks the rule
when Curiosities are saved, so a prompt can't skip it. Curiosities saved
before purposes are left as they are.
"""

import logging
from dataclasses import replace

from companion.core.models import Curiosity, CuriosityChanges, CuriosityPurpose

logger = logging.getLogger(__name__)


def has_target(curiosity: Curiosity) -> bool:
    """Say whether a Curiosity names the target its purpose needs.

    Args:
        curiosity: The Curiosity.

    Returns:
        True for a Life Map one with a life area, a Journey one with a
        Journey Step or a Formulation, or a Lead one with its moment;
        False otherwise, also without a purpose.
    """
    if curiosity.purpose == CuriosityPurpose.LIFE_MAP:
        return curiosity.life_area is not None
    if curiosity.purpose == CuriosityPurpose.JOURNEY:
        return (
            curiosity.journey_step_id is not None
            or curiosity.formulation_id is not None
        )
    if curiosity.purpose == CuriosityPurpose.LEAD:
        return bool((curiosity.moment or "").strip())
    return False


def missing_for_purpose(curiosity: Curiosity) -> tuple[str, ...]:
    """Name what a Curiosity misses of its purpose, Goal and target.

    Args:
        curiosity: The Curiosity.

    Returns:
        Any of "purpose", "goal" and "target", in that order; empty when it
        has all three.
    """
    missing = []
    if curiosity.purpose is None:
        missing.append("purpose")
    if not (curiosity.goal or "").strip():
        missing.append("goal")
    if not has_target(curiosity):
        missing.append("target")
    return tuple(missing)


def keep_only_purposeful(changes: CuriosityChanges) -> CuriosityChanges:
    """Leave out every new Curiosity missing a purpose, a Goal or a target.

    Each one left out is logged with its aim and what it misses, never its
    words. Changes to Curiosities already saved are kept as they are. A
    Promised Topic is always kept: its purpose is the User's own ask.

    Args:
        changes: The changes to be saved.

    Returns:
        The changes, with only the new Curiosities that pass.
    """
    kept: list[Curiosity] = []
    for curiosity in changes.added:
        missing = missing_for_purpose(curiosity)
        if missing and not curiosity.promised:
            logger.warning(
                "A new %s Curiosity was not saved: it has no %s",
                curiosity.aim.value,
                ", ".join(missing),
            )
            continue
        kept.append(curiosity)
    if len(kept) == len(changes.added):
        return changes
    return replace(changes, added=kept)
