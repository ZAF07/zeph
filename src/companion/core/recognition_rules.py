"""Recognition rules: plain code, no model calls (ADR-0045).

A Formulation is recognised only when the User has met all three
Recognition points in their own words since it was last shared, and it is
Supported and relevant only with 3 or more supporting Observations too.
These functions say which points count, recognise it, reach Recognise and
write the aim of the summary reply that follows.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from companion.core.formulation_rules import (
    EvidenceCounts,
    formulation_status,
    hypothesis_with_scope,
)
from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
from companion.core.journey_rules import reach_step, step_of
from companion.core.models import (
    Formulation,
    FormulationStatus,
    Journey,
    JourneyStage,
    JourneyStepName,
    JourneyStepStatus,
    RecognitionPoint,
    RecognitionPointMet,
)

POINT_NAMES = {
    RecognitionPoint.UNDERSTANDS: "Understands it",
    RecognitionPoint.RECOGNISES: "Recognises it in their own experiences",
    RecognitionPoint.CONNECTS: (
        "Connects it to specific behaviours, thoughts or emotions"
    ),
}


def points_counted(
    points: Sequence[RecognitionPointMet], shared_at: datetime | None
) -> list[RecognitionPointMet]:
    """List the Recognition points kept that count for a Formulation now.

    Args:
        points: The points kept for it.
        shared_at: When it was last shared; None if it isn't shared.

    Returns:
        The points met since it was last shared; none when it isn't shared,
        so a revised or reopened Formulation is recognised afresh.
    """
    if shared_at is None:
        return []
    return [point for point in points if point.met_at >= shared_at]


def points_met(
    points: Sequence[RecognitionPointMet], shared_at: datetime | None
) -> frozenset[RecognitionPoint]:
    """Say which Recognition points count for a Formulation now.

    Args:
        points: The points kept for it.
        shared_at: When it was last shared; None if it isn't shared.

    Returns:
        The points met since it was last shared.
    """
    return frozenset(point.point for point in points_counted(points, shared_at))


def missing_points(met: Collection[RecognitionPoint]) -> list[RecognitionPoint]:
    """List the Recognition points still to be met.

    Args:
        met: The points met.

    Returns:
        The others, in their usual order.
    """
    return [point for point in RecognitionPoint if point not in met]


def with_recognition(
    formulation: Formulation,
    met: Collection[RecognitionPoint],
    counts: EvidenceCounts,
    now: datetime,
) -> Formulation:
    """Recognise a Formulation once all three points are met.

    Args:
        formulation: The Formulation.
        met: The points that count for it now.
        counts: Its evidence, added up.
        now: The current time.

    Returns:
        It with `recognised_at` set when all three are met (kept if already
        set) and its status worked out again, so it is Supported and
        relevant only with 3 or more supporting Observations; as it was
        when a point is missing.
    """
    if missing_points(met):
        return formulation
    recognised = replace(formulation, recognised_at=formulation.recognised_at or now)
    status = formulation_status(recognised, counts)
    if recognised == formulation and status == formulation.status:
        return formulation
    return replace(recognised, status=status, updated_at=now)


def recognise_reached(
    journey: Journey,
    formulation: Formulation,
    points: Sequence[RecognitionPointMet],
    now: datetime,
) -> Journey:
    """Reach Recognise once its Formulation is Supported and relevant.

    Args:
        journey: The Formulation's Understand Journey.
        formulation: The Formulation.
        points: Its Recognition points kept.
        now: The current time.

    Returns:
        The Journey with Recognise reached, keeping the "understands" point
        as its outcome, so the Journey ends; as it was when the Formulation
        isn't Supported and relevant or Recognise isn't open.
    """
    recognise = step_of(journey, JourneyStepName.RECOGNISE)
    if formulation.status != FormulationStatus.SUPPORTED_AND_RELEVANT or (
        recognise.status in (JourneyStepStatus.REACHED, JourneyStepStatus.SKIPPED)
    ):
        return journey
    understands = next(
        (
            point
            for point in reversed(points)
            if point.point == RecognitionPoint.UNDERSTANDS
        ),
        None,
    )
    return reach_step(
        journey,
        recognise.id,
        now,
        understands.quote if understands else None,
        understands.context if understands else None,
    )


def is_summary_due(formulation: Formulation) -> bool:
    """Say whether Zeph still owes the User the summary of a recognition.

    Args:
        formulation: The Formulation.

    Returns:
        True when it is Supported and relevant and not summed up yet.
    """
    return (
        formulation.status == FormulationStatus.SUPPORTED_AND_RELEVANT
        and formulation.recognised_at is not None
        and formulation.recognition_summed_up_at is None
    )


def summary_due_journey(
    journeys: Sequence[Journey], formulations: Mapping[UUID, Formulation]
) -> Journey | None:
    """Find the Understand Journey whose recognition Zeph still has to sum up.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.

    Returns:
        The first Understand Journey with Recognise reached whose
        Formulation is owed a summary; None when none is.
    """
    return next(
        (
            journey
            for journey in journeys
            if journey.stage == JourneyStage.UNDERSTAND
            and step_of(journey, JourneyStepName.RECOGNISE).status
            == JourneyStepStatus.REACHED
            and journey.formulation_id is not None
            and (formulation := formulations.get(journey.formulation_id)) is not None
            and is_summary_due(formulation)
        ),
        None,
    )


def summary_aim(
    formulation: Formulation,
    points: Sequence[RecognitionPointMet],
    offers_reflect: bool,
) -> str:
    """Write the aim of the reply that sums up a recognition.

    Args:
        formulation: The recognised Formulation.
        points: Its Recognition points, in their own words.
        offers_reflect: Whether a Reflect invitation waits to be offered.

    Returns:
        The aim: sum it up in their own terms, using their words, and say
        it is on their Dashboard; then offer Reflect when it waits.
    """
    words = "\n".join(
        describe_evidence(POINT_NAMES[point.point], point.quote, point.context)
        for point in points
    )
    lines = [
        "They have just come to see this about themselves, in their own words. "
        "This reply must sum it up, even when their latest message says "
        "something new: answer that first in a line, then sum it up warmly in "
        "a few lines, in their terms and using their words, not Zeph's: what it "
        "is, where it shows up in their life and what it does to what they do, "
        "think or feel.",
        f"The possible reason it is about: {hypothesis_with_scope(formulation)}",
        f"Their words, {WITH_CONTEXT}:\n{words}",
        "Tell them it is now on their Dashboard, on Home, so they can come back to it.",
    ]
    if offers_reflect:
        lines.append(
            "Then ask, lightly and with no pressure, whether they'd like to look "
            "at what it means for them some time (Reflect). A no or a not now "
            "is fine."
        )
    else:
        lines.append("Don't suggest a next step: this understanding is the end.")
    return "\n".join(lines)


def describe_points_met(
    points: Sequence[RecognitionPointMet], formulation: Formulation
) -> str:
    """Write the Recognition points met since the Formulation was last shared.

    Args:
        points: The points kept for the Formulation.
        formulation: The Formulation.

    Returns:
        A heading, then each point met with its quote and context.
    """
    counted = points_counted(points, formulation.shared_at)
    met_lines = "\n".join(
        describe_evidence(POINT_NAMES[point.point], point.quote, point.context)
        for point in counted
    )
    return (
        f"Recognition points met already, in their own words, {WITH_CONTEXT}:\n"
        f"{met_lines or 'None yet.'}"
    )


def points_not_yet_shown(
    points: Sequence[RecognitionPointMet], formulation: Formulation
) -> list[str]:
    """Name the Recognition points not met since the Formulation was last shared.

    Args:
        points: The points kept for the Formulation.
        formulation: The Formulation.

    Returns:
        Each missing point's name, in order.
    """
    counted = points_counted(points, formulation.shared_at)
    met = points_met(counted, formulation.shared_at)
    return [POINT_NAMES[point] for point in missing_points(met)]


def describe_points(
    points: Sequence[RecognitionPointMet], formulation: Formulation
) -> str:
    """Write the Recognition points met and still missing, for the Step Check.

    Args:
        points: The points kept for the Formulation.
        formulation: The Formulation.

    Returns:
        Each point met since it was last shared, with its quote and context,
        then the points still missing.
    """
    missing = ", ".join(points_not_yet_shown(points, formulation))
    return (
        f"{describe_points_met(points, formulation)}\n"
        f"Recognition points still missing: {missing or 'none'}."
    )
