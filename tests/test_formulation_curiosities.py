from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from companion.core.formulation_curiosities import (
    FormulationCuriosityContext,
    UsersFormulations,
    formulations_brought_up,
    ignored_reactions,
    plan_formulation_curiosities,
    plan_reactions,
    read_formulation_reactions,
)
from companion.core.formulation_read import (
    formulations_in_mind,
    read_formulations_said,
)
from companion.core.formulation_rules import mark_shared
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    Formulation,
    FormulationReaction,
)
from tests.test_formulation_reaction_rules import shared
from tests.test_formulation_rules import (
    EXPLORING,
    LIMITS,
    NOW,
    SET_ASIDE,
    USER_ID,
    counts,
    formulation,
)

REPLY_WINDOW = timedelta(hours=24)


def old_curiosity(
    stored: Formulation, aim: CuriosityAim = CuriosityAim.SHARE_FORMULATION
) -> Curiosity:
    """A Share or Explore Curiosity written before they were retired."""
    return Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question=f"Share this possible reason: {stored.hypothesis}",
        why="",
        not_before=None,
        sensitivity=CuriositySensitivity.MEDIUM,
        state=CuriosityState.WAITING,
        created_at=NOW - timedelta(days=2),
        aim=aim,
        goal="Whether it fits them.",
        formulation_id=stored.id,
        knowledge_version_id=stored.knowledge_version_id,
        purpose=CuriosityPurpose.JOURNEY,
    )


def check_in_curiosity(stored: Formulation, hours_ago: int) -> Curiosity:
    """A Share Curiosity a Check-in raised some hours ago, answered by no one."""
    return replace(
        old_curiosity(stored),
        state=CuriosityState.RAISED,
        raised_at=NOW - timedelta(hours=hours_ago),
    )


def context(curiosities: list[Curiosity]) -> FormulationCuriosityContext:
    """Build what the old Formulation Curiosities are closed from."""
    return FormulationCuriosityContext(
        now=NOW, formulation_curiosities=curiosities, reply_window=REPLY_WINDOW
    )


def test_no_formulation_curiosity_is_written_and_waiting_ones_are_closed() -> None:
    ready = formulation()
    waiting = [
        old_curiosity(ready),
        old_curiosity(shared(), CuriosityAim.EXPLORE_FORMULATION),
    ]

    changes = plan_formulation_curiosities(context(waiting))

    assert changes.added == []
    assert [(c.id, c.state) for c in changes.updated] == [
        (curiosity.id, CuriosityState.CLOSED) for curiosity in waiting
    ]


def test_a_check_in_still_awaiting_a_reply_stays_open() -> None:
    awaiting = check_in_curiosity(shared(), hours_ago=2)

    changes = plan_formulation_curiosities(context([awaiting]))

    assert changes.updated == []
    assert changes.judged == []


def test_an_ignored_check_in_is_a_brush_off_and_closed() -> None:
    exploring = shared()
    ignored = check_in_curiosity(exploring, hours_ago=30)

    assert ignored_reactions([ignored], NOW, REPLY_WINDOW) == {
        exploring.id: FormulationReaction.BRUSHED_OFF
    }
    assert (
        ignored_reactions(
            [check_in_curiosity(exploring, hours_ago=2)], NOW, REPLY_WINDOW
        )
        == {}
    )
    changes = plan_formulation_curiosities(context([ignored]))
    assert [(c.id, c.state) for c in changes.judged] == [
        (ignored.id, CuriosityState.CLOSED)
    ]


def test_a_raised_curiosity_a_conversation_answered_is_closed() -> None:
    answered = replace(
        check_in_curiosity(shared(), hours_ago=2), raised_conversation_id=uuid4()
    )

    changes = plan_formulation_curiosities(context([answered]))

    assert [c.id for c in changes.judged] == [answered.id]


def test_only_a_hypothesised_formulation_is_marked_shared() -> None:
    marked = mark_shared(formulation(), NOW)

    assert marked is not None
    assert marked.status == EXPLORING
    assert marked.shared_at == NOW
    assert mark_shared(shared(), NOW) is None
    assert mark_shared(formulation(status=SET_ASIDE), NOW) is None


def test_the_formulations_brought_up_come_from_curiosities_and_reads() -> None:
    from_curiosity, from_read, rejected, untouched = (
        shared(),
        shared(),
        shared(rejected_at=NOW),
        shared(),
    )
    raised = old_curiosity(from_curiosity, CuriosityAim.EXPLORE_FORMULATION)
    raised_rejected = old_curiosity(rejected, CuriosityAim.EXPLORE_FORMULATION)

    brought_up = formulations_brought_up(
        [from_curiosity, from_read, rejected, untouched],
        [raised, raised_rejected],
        {from_read.id},
    )

    assert brought_up == {1: from_curiosity, 2: from_read}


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


def test_only_sayable_formulations_can_be_named_in_a_said_read() -> None:
    exploring, hypothesised = shared(), formulation()
    in_mind = formulations_in_mind(
        [exploring, hypothesised],
        {exploring.id: counts(supporting=2), hypothesised.id: counts(supporting=2)},
    )

    assert in_mind.sayable == {1: exploring}
    assert list(in_mind.silent) == [hypothesised]
    assert read_formulations_said([1, 1, 2, "1", True], in_mind, True) == (
        exploring.id,
    )
    assert read_formulations_said([1], in_mind, False) == ()
    assert read_formulations_said("1", in_mind, True) == ()
