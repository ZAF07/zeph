"""Validate rules: plain code, no model calls (ADR-0045, ADR-0050).

Validate ends recognised, revised or rejected, on the User's own words. The
Step Check mid-Conversation and Journey judging at Conversation end both
apply a Validate verdict with these functions, and read the Recognition
points met at Validate recognised (each with its own quote) the same way.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from companion.core.journey_evidence import evidence_context_for
from companion.core.journey_rules import (
    end_journey,
    reach_step,
    reopen_from,
    step_of,
    understand_journey_for,
)
from companion.core.json_answer import read_text
from companion.core.models import (
    ConversationMessage,
    EvidenceContext,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyStepName,
    RecognitionPoint,
)


@dataclass(frozen=True)
class PointVerdict:
    """A Recognition point the Step Check model judged met, not yet checked.

    Attributes:
        point: Which point.
        quote: The User's words showing it.
        note: One line on what the quote shows; None for none given.
    """

    point: RecognitionPoint
    quote: str
    note: str | None


@dataclass(frozen=True)
class RevisionIntoNew:
    """What a revision into a new Formulation changes.

    Attributes:
        old_journey: The old Formulation's Understand Journey, ended.
        old: The old Formulation, Set aside as revised.
        new: The new Formulation, marked revised.
        new_journey: The new Formulation's Understand Journey, at Explore.
    """

    old_journey: Journey
    old: Formulation
    new: Formulation
    new_journey: Journey


def read_points(value: object) -> tuple[PointVerdict, ...]:
    """Read the Recognition points the Step Check model judged met.

    Args:
        value: The answer's "points" list.

    Returns:
        Each point with a known name and a quote; others are skipped.
    """
    if not isinstance(value, list):
        return ()
    known = {point.value: point for point in RecognitionPoint}
    points: list[PointVerdict] = []
    for entry in value:
        if not isinstance(entry, dict):
            continue
        point = known.get(str(entry.get("point")))
        quote = read_text(entry.get("quote"))
        if point is None or quote is None:
            continue
        points.append(PointVerdict(point, quote, read_text(entry.get("note"))))
    return tuple(points)


def checked_points(
    points: Sequence[PointVerdict],
    messages: Sequence[ConversationMessage],
    size: int,
) -> list[tuple[RecognitionPoint, str, EvidenceContext]]:
    """Keep the Recognition points whose quote is the User's own words.

    Args:
        points: The points the model judged met.
        messages: The Conversation's messages, oldest first.
        size: The most messages kept around each quote (Admin-set).

    Returns:
        Each point kept, with its quote and context; a point whose quote
        none of their messages holds word for word is refused.
    """
    kept: list[tuple[RecognitionPoint, str, EvidenceContext]] = []
    for point in points:
        context = evidence_context_for(messages, point.quote, point.note, size)
        if context is not None:
            kept.append((point.point, point.quote, context))
    return kept


def validate_recognised(
    journey: Journey, quote: str, context: EvidenceContext | None, now: datetime
) -> Journey:
    """Apply Validate recognised: the possible reason fits them.

    Args:
        journey: The Understand Journey.
        quote: Their words showing it fits.
        context: The exchange around it and the note.
        now: The current time.

    Returns:
        The Journey with Validate reached, so Recognise is next.
    """
    validate = step_of(journey, JourneyStepName.VALIDATE)
    return reach_step(journey, validate.id, now, quote, context)


def rejected(
    journey: Journey,
    formulation: Formulation,
    quote: str,
    context: EvidenceContext | None,
    now: datetime,
) -> tuple[Journey, Formulation]:
    """Apply Validate rejected: it isn't them.

    Args:
        journey: The Understand Journey.
        formulation: Its Formulation.
        quote: Their words saying it isn't them.
        context: The exchange around it and the note.
        now: The current time.

    Returns:
        The Journey with Validate reached on their words, then ended, and
        the Formulation rejected and Set aside for good.
    """
    set_aside = replace(
        formulation,
        status=FormulationStatus.SET_ASIDE,
        rejected_at=formulation.rejected_at or now,
        reacted_at=now,
        updated_at=now,
    )
    validate = step_of(journey, JourneyStepName.VALIDATE)
    reached = reach_step(journey, validate.id, now, quote, context)
    return end_journey(reached, now), set_aside


def revised_in_place(
    journey: Journey, rewritten: Formulation, doesnt_fit: str, now: datetime
) -> tuple[Journey, Formulation]:
    """Apply Validate revised when the same knowledge still fits.

    Args:
        journey: The Understand Journey.
        rewritten: The Formulation as the Formulation call rewrote it.
        doesnt_fit: What didn't fit, in their own words.
        now: The current time.

    Returns:
        The Journey back at Explore, and the Formulation Hypothesised and
        no longer shared or recognised, marked revised (with what didn't
        fit) so the gap between shares is waived once it is ready again.
    """
    revised = replace(
        rewritten,
        status=FormulationStatus.HYPOTHESISED,
        shared_at=None,
        recognised_at=None,
        reacted_at=None,
        brush_offs=0,
        brushed_off_at=None,
        revised_at=now,
        revised_because=doesnt_fit,
        updated_at=now,
    )
    return reopen_from(journey, JourneyStepName.EXPLORE, now), revised


def revised_into_new(
    journey: Journey,
    old: Formulation,
    new: Formulation,
    doesnt_fit: str,
    now: datetime,
) -> RevisionIntoNew:
    """Apply Validate revised when other knowledge fits: a new Formulation.

    Args:
        journey: The old Formulation's Understand Journey.
        old: The old Formulation.
        new: The new Formulation the Formulation call wrote.
        doesnt_fit: What didn't fit the old one, in their own words.
        now: The current time.

    Returns:
        The old Journey ended and the old Formulation Set aside as revised
        (not rejected, so it can reopen), and the new Formulation marked
        revised, with what didn't fit, and its own Understand Journey at
        Explore.
    """
    set_aside = replace(
        old,
        status=FormulationStatus.SET_ASIDE,
        set_aside_revised_at=now,
        updated_at=now,
    )
    revised_new = replace(
        new,
        status=FormulationStatus.HYPOTHESISED,
        revised_at=now,
        revised_because=doesnt_fit,
        updated_at=now,
    )
    new_journey = understand_journey_for(revised_new, now)
    assert new_journey is not None
    return RevisionIntoNew(
        old_journey=end_journey(journey, now),
        old=set_aside,
        new=revised_new,
        new_journey=new_journey,
    )
