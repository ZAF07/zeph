from datetime import timedelta

from companion.core.formulation_reactions import (
    UsersFormulations,
    formulations_brought_up,
    plan_reactions,
    read_formulation_reactions,
)
from companion.core.formulation_rules import mark_shared
from companion.core.models import FormulationReaction
from tests.test_formulation_reaction_rules import shared
from tests.test_formulation_rules import (
    EXPLORING,
    LIMITS,
    NOW,
    SET_ASIDE,
    counts,
    formulation,
)


def test_only_a_hypothesised_formulation_is_marked_shared() -> None:
    marked = mark_shared(formulation(), NOW)

    assert marked is not None
    assert marked.status == EXPLORING
    assert marked.shared_at == NOW
    assert mark_shared(shared(), NOW) is None
    assert mark_shared(formulation(status=SET_ASIDE), NOW) is None


def test_the_formulations_brought_up_are_those_shared_in_the_conversation() -> None:
    started_at = NOW - timedelta(hours=1)
    shared_here, rejected_here, shared_before, never_shared = (
        shared(shared_at=NOW - timedelta(minutes=30)),
        shared(shared_at=NOW - timedelta(minutes=20), rejected_at=NOW),
        shared(),
        formulation(),
    )
    every_formulation = [shared_here, rejected_here, shared_before, never_shared]

    assert formulations_brought_up(every_formulation, started_at) == {1: shared_here}
    assert formulations_brought_up(every_formulation, None) == {}


def test_reactions_are_read_by_number_and_odd_ones_skipped() -> None:
    first, second = shared(), shared()
    entries = [
        {"formulation": 1, "reaction": "recognised"},
        {"formulation": 1, "reaction": "rejected"},
        {"formulation": 2, "reaction": "loved it"},
        {"formulation": 9, "reaction": "unsure"},
        {"formulation": True, "reaction": "unsure"},
        {"curiosity": 1, "outcome": "learned"},
        "nonsense",
    ]

    assert read_formulation_reactions(entries, {1: first, 2: second}) == {
        first.id: FormulationReaction.RECOGNISED
    }


def test_planned_reactions_save_the_reaction_and_the_new_status() -> None:
    recognised, untouched = shared(), shared()
    by_id = {recognised.id: counts(supporting=3), untouched.id: counts(supporting=2)}

    [changed] = plan_reactions(
        UsersFormulations([recognised, untouched], by_id),
        {recognised.id: FormulationReaction.RECOGNISED},
        LIMITS,
        NOW,
    )

    assert changed.id == recognised.id
    assert (changed.status, changed.reacted_at) == (EXPLORING, NOW)
    assert changed.recognised_at is None
