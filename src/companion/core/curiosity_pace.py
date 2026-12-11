from collections.abc import Sequence
from uuid import UUID

from companion.core.models import Curiosity, ThreadReaction

BRUSH_OFFS = {ThreadReaction.BRUSHED_OFF, ThreadReaction.ASKED_TO_DROP}


def brush_offs_in_a_row(recently_raised: Sequence[Curiosity]) -> list[Curiosity]:
    """Find the Curiosities brushed off since the User last engaged with one.

    Asking to drop one counts as a brush-off. One whose reaction isn't known
    is skipped: it neither counts nor ends the run.

    Args:
        recently_raised: The Curiosities raised with the User, newest first.

    Returns:
        The brush-offs before the newest engaged answer, newest first.
    """
    streak = []
    for curiosity in recently_raised:
        if curiosity.reaction == ThreadReaction.ENGAGED:
            break
        if curiosity.reaction in BRUSH_OFFS:
            streak.append(curiosity)
    return streak


def backed_off_by(
    recently_raised: Sequence[Curiosity], brush_offs_to_back_off: int
) -> Curiosity | None:
    """Find the brush-off that made Zeph back off, if it is backing off.

    Args:
        recently_raised: The Curiosities raised with the User, newest first.
        brush_offs_to_back_off: How many brush-offs in a row make Zeph back
            off, set by Admins.

    Returns:
        The newest brush-off, when the brush-offs in a row reached the
        Admin-set number; None otherwise.
    """
    streak = brush_offs_in_a_row(recently_raised)
    return streak[0] if len(streak) >= brush_offs_to_back_off else None


def may_offer_curiosity(
    recently_raised: Sequence[Curiosity],
    conversation_id: UUID,
    brush_offs_to_back_off: int,
) -> bool:
    """Decide whether backing off lets a Curiosity be offered in this reply.

    There is no fixed gap between Curiosities: Zeph asks at every Opening.
    It only backs off after brush-offs in a row, and only for the rest of the
    Conversation the last of them was raised in.

    Args:
        recently_raised: The Curiosities raised with the User, newest first.
        conversation_id: The Conversation being answered.
        brush_offs_to_back_off: How many brush-offs in a row make Zeph back
            off, set by Admins.

    Returns:
        False for the rest of a Conversation in which Zeph backed off; True
        otherwise, the next Conversation included.
    """
    brush_off = backed_off_by(recently_raised, brush_offs_to_back_off)
    return brush_off is None or brush_off.raised_conversation_id != conversation_id
