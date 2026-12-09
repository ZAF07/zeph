from dataclasses import replace
from datetime import timedelta
from typing import Any

from companion.core.formulation_rules import (
    FEWEST_BRUSH_OFFS_TO_HOLD_BACK,
    apply_reaction,
    is_held_back,
    plan_statuses,
    with_status_from_evidence,
)
from companion.core.models import Formulation, FormulationReaction
from tests.test_formulation_rules import (
    EXPLORING,
    HYPOTHESISED,
    LIMITS,
    NOW,
    SET_ASIDE,
    SUPPORTED,
    counts,
    formulation,
    share_ready,
)

RECOGNISED = FormulationReaction.RECOGNISED
REJECTED = FormulationReaction.REJECTED
UNSURE = FormulationReaction.UNSURE
BRUSHED_OFF = FormulationReaction.BRUSHED_OFF


def shared(**changes: Any) -> Formulation:
    """Build a Formulation shared two days ago, being explored."""
    values: dict[str, Any] = {
        "status": EXPLORING,
        "shared_at": NOW - timedelta(days=2),
        **changes,
    }
    return formulation(**values)


def react(
    stored: Formulation, reaction: FormulationReaction, supporting: int = 2
) -> Formulation:
    """Apply one reaction, then work out the status as Conversation end does."""
    reacted = apply_reaction(stored, reaction, counts(supporting=supporting), NOW)
    [*changed] = plan_statuses(
        [reacted], {reacted.id: counts(supporting=supporting)}, LIMITS, NOW
    )
    return changed[0] if changed else reacted


def test_a_bare_recognised_reaction_never_makes_it_supported() -> None:
    after = react(shared(), RECOGNISED, supporting=3)

    assert after.status == EXPLORING
    assert after.recognised_at is None
    assert after.reacted_at == NOW


def test_recognised_points_with_three_supporting_are_supported_and_relevant() -> None:
    after = react(replace(shared(), recognised_at=NOW), RECOGNISED, supporting=3)

    assert after.status == SUPPORTED


def test_a_rejected_formulation_is_set_aside_for_good() -> None:
    after = react(shared(), REJECTED, supporting=5)

    assert after.status == SET_ASIDE
    assert after.rejected_at == NOW
    assert plan_statuses([after], {after.id: counts(supporting=9)}, LIMITS, NOW) == []
    assert not share_ready(after, counts(supporting=9))


def test_unsure_stays_exploring_and_counts_as_a_reaction() -> None:
    after = react(shared(), UNSURE)

    assert after.status == EXPLORING
    assert after.reacted_at == NOW
    assert after.recognised_at is None
    assert after.brush_offs == 0


def test_a_brush_off_stays_exploring_and_is_counted() -> None:
    after = react(shared(), BRUSHED_OFF)

    assert after.status == EXPLORING
    assert after.brush_offs == 1
    assert after.brushed_off_at == NOW
    assert not is_held_back(after, counts(supporting=2))


def test_two_brush_offs_hold_it_back_until_new_support() -> None:
    once = shared(brush_offs=1, brushed_off_at=NOW - timedelta(days=1))

    twice = apply_reaction(once, BRUSHED_OFF, counts(supporting=2), NOW)

    assert twice.brush_offs == FEWEST_BRUSH_OFFS_TO_HOLD_BACK
    assert is_held_back(twice, counts(supporting=2, newest_supporting_days_ago=3))
    newer_support = replace(
        counts(supporting=3),
        newest_supporting_at=NOW + timedelta(hours=1),
    )
    assert not is_held_back(twice, newer_support)


def test_brush_offs_count_again_from_one_after_new_support() -> None:
    held = shared(brush_offs=2, brushed_off_at=NOW - timedelta(days=5))
    support_since = counts(supporting=3, newest_supporting_days_ago=1)

    after = apply_reaction(held, BRUSHED_OFF, support_since, NOW)

    assert after.brush_offs == 1
    assert not is_held_back(after, support_since)


def test_a_formulation_set_aside_by_evidence_reopens_fresh() -> None:
    set_aside = formulation(
        status=SET_ASIDE,
        shared_at=NOW - timedelta(days=20),
        recognised_at=NOW - timedelta(days=19),
        reacted_at=NOW - timedelta(days=19),
        brush_offs=2,
        brushed_off_at=NOW - timedelta(days=18),
    )

    reopened = with_status_from_evidence(set_aside, counts(supporting=4), NOW)

    assert reopened.status == HYPOTHESISED
    assert reopened.shared_at is None
    assert reopened.recognised_at is None
    assert reopened.reacted_at is None
    assert reopened.brush_offs == 0
    assert reopened.brushed_off_at is None


def test_the_next_is_shared_only_after_a_reaction_or_after_the_wait() -> None:
    two_at_once = replace(LIMITS, exploring_at_once=2, share_gap=timedelta(days=7))
    no_reaction_yet = formulation(status=EXPLORING, shared_at=NOW - timedelta(days=10))
    reacted = replace(no_reaction_yet, reacted_at=NOW - timedelta(days=9))
    waited = replace(no_reaction_yet, shared_at=NOW - timedelta(days=14))

    assert not share_ready(
        formulation(), counts(supporting=2), [no_reaction_yet], limits=two_at_once
    )
    assert share_ready(
        formulation(), counts(supporting=2), [reacted], limits=two_at_once
    )
    assert share_ready(
        formulation(), counts(supporting=2), [waited], limits=two_at_once
    )
    assert share_ready(
        formulation(),
        counts(supporting=2),
        [no_reaction_yet],
        limits=replace(two_at_once, next_share_after=timedelta(days=10)),
    )


def test_a_brush_off_is_not_a_reaction_for_the_next_share() -> None:
    two_at_once = replace(LIMITS, exploring_at_once=2)
    brushed_off = apply_reaction(
        formulation(status=EXPLORING, shared_at=NOW - timedelta(days=10)),
        BRUSHED_OFF,
        counts(supporting=2),
        NOW - timedelta(days=9),
    )

    assert brushed_off.reacted_at is None
    assert not share_ready(
        formulation(), counts(supporting=2), [brushed_off], limits=two_at_once
    )
