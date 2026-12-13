"""Understand states: plain code, no model calls (ADR-0051).

An Understand Journey moves Get context → Share → Explore it together →
Aware, or ends Rejected; Revised rewrites the Formulation and stays in
Explore it together; Inconclusive rests it until new matching words are
kept. The Journey check before planning and Conversation-end
judging both apply a state change with these functions, so a Journey moves
the same way whichever judged it. They also find the Journey whose Aware
Zeph still has to sum up, and write that summary's aim.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from companion.core.formulation_rules import hypothesis_with_scope, mark_shared
from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
from companion.core.journey_rules import (
    end_journey,
    reach_step,
    step_of,
    understand_journey_for,
)
from companion.core.models import (
    EvidenceContext,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
)


@dataclass(frozen=True)
class RevisionIntoNew:
    """What a revision into a new Formulation changes.

    Attributes:
        old_journey: The old Formulation's Understand Journey, ended.
        old: The old Formulation, Set aside as revised.
        new: The new Formulation, shared and marked revised.
        new_journey: The new Formulation's Understand Journey, at Explore it
            together.
    """

    old_journey: Journey
    old: Formulation
    new: Formulation
    new_journey: Journey


def ready_to_share(
    journey: Journey, quote: str | None, context: EvidenceContext | None, now: datetime
) -> Journey:
    """Move from Get context to Share: Zeph knows enough of the scope to say it.

    Args:
        journey: The Understand Journey at Get context.
        quote: Their words it rests on; None for none.
        context: The exchange around the quote and the note; None for none.
        now: The current time.

    Returns:
        The Journey with Get context reached, so Share is next.
    """
    get_context = step_of(journey, JourneyStepName.GET_CONTEXT)
    return reach_step(journey, get_context.id, now, quote, context)


def shared(
    journey: Journey,
    formulation: Formulation,
    their_yes: str,
    context: EvidenceContext | None,
    now: datetime,
) -> tuple[Journey, Formulation]:
    """Reach Share once the reply that says the possible reason was sent.

    Args:
        journey: The Understand Journey at Share.
        formulation: Its Formulation.
        their_yes: Their yes to hearing it, in their own words.
        context: The exchange around their yes and the note.
        now: When the reply was sent.

    Returns:
        The Journey with Share reached, so Explore it together is next, and
        the Formulation shared and Exploring (as it was if already shared).
    """
    share = step_of(journey, JourneyStepName.SHARE)
    marked = mark_shared(formulation, now) or formulation
    return reach_step(journey, share.id, now, their_yes, context), marked


def aware(
    journey: Journey,
    formulation: Formulation,
    quote: str,
    context: EvidenceContext | None,
    now: datetime,
) -> tuple[Journey, Formulation]:
    """Apply Aware: they show they see it in their own life.

    Args:
        journey: The Understand Journey at Explore it together.
        formulation: Its Formulation.
        quote: Their words showing they see it.
        context: The exchange around it and the note.
        now: The current time.

    Returns:
        The Journey with Explore it together and Aware reached on their
        words, so it ends, and the Formulation recognised and Supported and
        relevant, with no Observation floor.
    """
    explore = step_of(journey, JourneyStepName.EXPLORE_TOGETHER)
    reached = reach_step(journey, explore.id, now, quote, context)
    aware_step = step_of(reached, JourneyStepName.AWARE)
    done = reach_step(reached, aware_step.id, now, quote, context)
    recognised = replace(
        formulation,
        status=FormulationStatus.SUPPORTED_AND_RELEVANT,
        recognised_at=formulation.recognised_at or now,
        updated_at=now,
    )
    return done, recognised


def rejected(
    journey: Journey,
    formulation: Formulation,
    quote: str,
    context: EvidenceContext | None,
    now: datetime,
) -> tuple[Journey, Formulation]:
    """Apply Rejected: it isn't them.

    Args:
        journey: The Understand Journey at Explore it together.
        formulation: Its Formulation.
        quote: Their words saying it isn't them.
        context: The exchange around it and the note.
        now: The current time.

    Returns:
        The Journey with Explore it together reached on their words, then
        ended, and the Formulation rejected and Set aside for good.
    """
    set_aside = replace(
        formulation,
        status=FormulationStatus.SET_ASIDE,
        rejected_at=formulation.rejected_at or now,
        reacted_at=now,
        updated_at=now,
    )
    explore = step_of(journey, JourneyStepName.EXPLORE_TOGETHER)
    reached = reach_step(journey, explore.id, now, quote, context)
    return end_journey(reached, now), set_aside


def inconclusive(journey: Journey, now: datetime) -> Journey:
    """Apply Inconclusive: explored, still unsure, and the talk stopped moving.

    Args:
        journey: The Understand Journey at Explore it together.
        now: When the reply saying so was sent.

    Returns:
        The Journey resting with no end time, marked Inconclusive: it is
        not Due and Zeph never brings it up until new words supporting its
        Formulation are kept (`woken_by_new_words`).
    """
    return replace(
        journey,
        status=JourneyStatus.PAUSED,
        pause_until=None,
        paused_at=now,
        inconclusive_at=now,
        due_conversations=0,
        updated_at=now,
    )


def woken_by_new_words(
    journey: Journey, newest_supporting_at: datetime | None, now: datetime
) -> Journey | None:
    """Make an Inconclusive Journey active again once new matching words are kept.

    Args:
        journey: The Journey.
        newest_supporting_at: When the User said the newest Observation
            supporting its Formulation; None for none.
        now: The current time.

    Returns:
        The Journey active again, no longer Inconclusive, when it was
        Inconclusive and the User said something supporting its Formulation
        after that; None otherwise.
    """
    if (
        journey.inconclusive_at is None
        or newest_supporting_at is None
        or newest_supporting_at <= journey.inconclusive_at
    ):
        return None
    return replace(
        journey,
        status=JourneyStatus.ACTIVE,
        pause_until=None,
        paused_at=None,
        inconclusive_at=None,
        updated_at=now,
    )


def revised_in_place(
    rewritten: Formulation, doesnt_fit: str, now: datetime
) -> Formulation:
    """Apply Revised when the same knowledge still fits.

    The Journey stays in Explore it together: no second Get context and
    Share.

    Args:
        rewritten: The Formulation as the Formulation call rewrote it.
        doesnt_fit: What didn't fit, in their own words.
        now: The current time.

    Returns:
        The Formulation still shared and Exploring, no longer recognised,
        marked revised with what didn't fit.
    """
    return replace(
        rewritten,
        status=FormulationStatus.EXPLORING,
        shared_at=rewritten.shared_at or now,
        recognised_at=None,
        revised_at=now,
        revised_because=doesnt_fit,
        updated_at=now,
    )


def revised_into_new(
    journey: Journey,
    old: Formulation,
    new: Formulation,
    doesnt_fit: str,
    now: datetime,
) -> RevisionIntoNew:
    """Apply Revised when other knowledge fits: a new Formulation.

    Args:
        journey: The old Formulation's Understand Journey.
        old: The old Formulation.
        new: The new Formulation the Formulation call wrote.
        doesnt_fit: What didn't fit the old one, in their own words.
        now: The current time.

    Returns:
        The old Journey ended and the old Formulation Set aside as revised
        (not rejected, so it can reopen), and the new Formulation shared and
        marked revised, with what didn't fit, and its own Understand
        Journey at Explore it together.
    """
    set_aside = replace(
        old,
        status=FormulationStatus.SET_ASIDE,
        set_aside_revised_at=now,
        updated_at=now,
    )
    revised_new = replace(
        new,
        status=FormulationStatus.EXPLORING,
        shared_at=now,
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


def is_summary_due(formulation: Formulation) -> bool:
    """Say whether Zeph still owes the User the summary of what they now see.

    Args:
        formulation: The Formulation.

    Returns:
        True when it is Supported and relevant, recognised and not summed
        up yet.
    """
    return (
        formulation.status == FormulationStatus.SUPPORTED_AND_RELEVANT
        and formulation.recognised_at is not None
        and formulation.recognition_summed_up_at is None
    )


def summary_due_journey(
    journeys: Sequence[Journey], formulations: Mapping[UUID, Formulation]
) -> Journey | None:
    """Find the Understand Journey whose Aware Zeph still has to sum up.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.

    Returns:
        The first Understand Journey with Aware reached whose Formulation
        is owed a summary; None when none is.
    """
    return next(
        (
            journey
            for journey in journeys
            if journey.stage == JourneyStage.UNDERSTAND
            and step_of(journey, JourneyStepName.AWARE).status
            == JourneyStepStatus.REACHED
            and journey.formulation_id is not None
            and (formulation := formulations.get(journey.formulation_id)) is not None
            and is_summary_due(formulation)
        ),
        None,
    )


def summary_aim(
    journey: Journey, formulation: Formulation, offers_reflect: bool
) -> str:
    """Write the aim of the reply that sums up what they now see.

    Args:
        journey: The Understand Journey with Aware reached.
        formulation: The recognised Formulation.
        offers_reflect: Whether a Reflect invitation waits to be offered.

    Returns:
        The aim: sum it up in their own terms, using their words at Aware,
        and say it is on their Dashboard; then offer Reflect when it waits.
    """
    aware_step = step_of(journey, JourneyStepName.AWARE)
    words = (
        describe_evidence(
            "What showed they see it",
            aware_step.outcome,
            aware_step.outcome_context,
        )
        if aware_step.outcome
        else "- None kept."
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
