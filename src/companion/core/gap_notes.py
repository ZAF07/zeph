"""Writes a User's Gap notes for the model calls that read them (ADR-0044).

The Understanding, the Director and the Conversation-end steps (Observations,
Formulations and Journey judging) are shown Gap notes, each named by its
Journey and with its quote, note and exchange.
"""

from collections.abc import Sequence
from uuid import UUID

from companion.core.gap_rules import describe_gap_notes, journey_labels
from companion.core.journeys import formulations_by_id
from companion.core.models import GapNote
from companion.core.ports import Repositories


def describe_gap_notes_for(
    repositories: Repositories, user_id: UUID, heading: str, notes: Sequence[GapNote]
) -> str:
    """Write a User's Gap notes for a model, each named by its Journey.

    Args:
        repositories: Where Journeys and Formulations are stored.
        user_id: The User's ID.
        heading: The section's heading, without a colon.
        notes: The notes, oldest first.

    Returns:
        The heading and each note with its context; "" when there are none,
        and then nothing is read.
    """
    if not notes:
        return ""
    journeys = repositories.journeys.list_for_user(user_id)
    return describe_gap_notes(
        heading,
        notes,
        journey_labels(journeys, formulations_by_id(repositories, user_id)),
    )
