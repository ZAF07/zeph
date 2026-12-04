from dataclasses import replace
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

from companion.core.formulation_curiosities import (
    FIND_OUT_PREFIX,
    FormulationCuriosityContext,
    UsersFormulations,
    explore_curiosity,
    formulations_brought_up,
    ignored_reactions,
    mark_shared,
    next_to_explore,
    plan_formulation_curiosities,
    plan_reactions,
    read_formulation_reactions,
    share_curiosity,
)
from companion.core.formulation_read import (
    formulations_in_mind,
    read_formulations_said,
)
from companion.core.formulation_rules import EvidenceCounts
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityState,
    Formulation,
    FormulationReaction,
)
from tests.test_formulation_reaction_rules import shared
from tests.test_formulation_rules import (
    EXPLORING,
    HYPOTHESISED,
    LIMITS,
    NOW,
    SET_ASIDE,
    SUPPORTED,
    USER_ID,
    counts,
    formulation,
)

TODAY = date(2026, 12, 1)
WAIT = timedelta(days=3)
REPLY_WINDOW = timedelta(hours=24)


def context(
    formulations: list[Formulation],
    counts_by_id: dict[Any, EvidenceCounts] | None = None,
    formulation_curiosities: list[Curiosity] | None = None,
    published: bool = True,
) -> FormulationCuriosityContext:
    """Build what the Formulation Curiosities are planned from."""
    return FormulationCuriosityContext(
        user_id=USER_ID,
        now=NOW,
        today=TODAY,
        wait_before_exploring=WAIT,
        users_formulations=UsersFormulations(
            formulations=formulations,
            counts_by_id=counts_by_id
            if counts_by_id is not None
            else {f.id: counts(supporting=3) for f in formulations},
        ),
        patterns_by_id={},
        published_version_ids=(
            {f.knowledge_version_id for f in formulations} if published else set()
        ),
        limits=LIMITS,
        formulation_curiosities=formulation_curiosities or [],
        reply_window=REPLY_WINDOW,
    )


def test_a_ready_formulation_gets_a_share_curiosity() -> None:
    ready = formulation()

    changes = plan_formulation_curiosities(context([ready]))

    [share] = changes.added
    assert share.aim == CuriosityAim.SHARE_FORMULATION
    assert share.formulation_id == ready.id
    assert share.knowledge_version_id == ready.knowledge_version_id
    assert ready.hypothesis in share.question
    assert share.not_before is None and share.not_after is None
    assert changes.updated == []


def test_nothing_new_is_written_while_a_formulation_curiosity_waits() -> None:
    ready = formulation()
    waiting = share_curiosity(ready, None, USER_ID, NOW)

    changes = plan_formulation_curiosities(
        context([ready], formulation_curiosities=[waiting])
    )

    assert changes.added == []
    assert changes.updated == []


def test_a_waiting_share_for_a_formulation_already_shared_is_closed() -> None:
    exploring = shared()
    stale = share_curiosity(replace(exploring, status=HYPOTHESISED), None, USER_ID, NOW)

    changes = plan_formulation_curiosities(
        context([exploring], formulation_curiosities=[stale])
    )

    assert [c.state for c in changes.updated] == [CuriosityState.CLOSED]
    [explore] = changes.added
    assert explore.aim == CuriosityAim.EXPLORE_FORMULATION


def test_a_waiting_curiosity_for_a_set_aside_formulation_is_closed() -> None:
    rejected = shared(status=SET_ASIDE, rejected_at=NOW)
    waiting = explore_curiosity(rejected, "Why?", USER_ID, NOW, TODAY)

    changes = plan_formulation_curiosities(
        context([rejected], formulation_curiosities=[waiting])
    )

    assert [c.id for c in changes.updated] == [waiting.id]
    assert changes.added == []


def test_a_waiting_curiosity_for_a_held_back_formulation_is_closed() -> None:
    held = shared(brush_offs=2, brushed_off_at=NOW - timedelta(hours=1))
    waiting = explore_curiosity(held, "Why?", USER_ID, NOW, TODAY)

    changes = plan_formulation_curiosities(
        context([held], formulation_curiosities=[waiting])
    )

    assert [c.id for c in changes.updated] == [waiting.id]
    assert changes.added == []


def test_explore_asks_the_questions_first_then_the_missing_evidence() -> None:
    exploring = shared()
    first = explore_curiosity(
        exploring, exploring.exploration_questions[0], USER_ID, NOW, TODAY
    )
    asked_first = replace(first, state=CuriosityState.CLOSED)

    assert next_to_explore(exploring, []) == exploring.exploration_questions[0]
    assert next_to_explore(exploring, [asked_first]) == (
        f"{FIND_OUT_PREFIX}{exploring.missing_evidence[0]}"
    )
    asked_both = replace(
        asked_first,
        id=uuid4(),
        question=f"{FIND_OUT_PREFIX}{exploring.missing_evidence[0]}",
    )
    assert next_to_explore(exploring, [asked_first, asked_both]) is None


def test_an_explore_curiosity_waits_the_users_wait_before_it_is_due() -> None:
    [explore] = plan_formulation_curiosities(context([shared()])).added

    assert explore.not_before == TODAY + WAIT


def test_a_supported_formulation_is_explored_too() -> None:
    supported = shared(status=SUPPORTED, recognised_at=NOW)

    [explore] = plan_formulation_curiosities(context([supported])).added

    assert explore.formulation_id == supported.id


def test_sharing_comes_before_exploring() -> None:
    ready = formulation()
    exploring = shared(
        shared_at=NOW - timedelta(days=10), reacted_at=NOW - timedelta(days=9)
    )
    two_at_once = replace(LIMITS, exploring_at_once=2)
    planned = replace(context([ready, exploring]), limits=two_at_once)

    [added] = plan_formulation_curiosities(planned).added

    assert added.aim == CuriosityAim.SHARE_FORMULATION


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
    raised = explore_curiosity(from_curiosity, "Why?", USER_ID, NOW, TODAY)
    raised_rejected = explore_curiosity(rejected, "Why?", USER_ID, NOW, TODAY)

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
    assert changed.status == SUPPORTED
    assert changed.recognised_at == NOW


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


def test_a_waiting_share_no_longer_ready_is_closed() -> None:
    ready = formulation()
    waiting = share_curiosity(ready, None, USER_ID, NOW)

    changes = plan_formulation_curiosities(
        context([ready], formulation_curiosities=[waiting], published=False)
    )

    assert [c.id for c in changes.updated] == [waiting.id]
    assert changes.added == []


def check_in_curiosity(stored: Formulation, hours_ago: int) -> Curiosity:
    """A Share Curiosity a Check-in raised some hours ago, answered by no one."""
    return replace(
        share_curiosity(stored, None, USER_ID, NOW),
        state=CuriosityState.RAISED,
        raised_at=NOW - timedelta(hours=hours_ago),
    )


def test_a_check_in_still_awaiting_a_reply_holds_back_a_new_curiosity() -> None:
    exploring = shared()
    awaiting = check_in_curiosity(exploring, hours_ago=2)

    changes = plan_formulation_curiosities(
        context([exploring], formulation_curiosities=[awaiting])
    )

    assert changes.added == []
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
    changes = plan_formulation_curiosities(
        context([exploring], formulation_curiosities=[ignored])
    )
    assert [(c.id, c.state) for c in changes.judged] == [
        (ignored.id, CuriosityState.CLOSED)
    ]
    [explore] = changes.added
    assert explore.aim == CuriosityAim.EXPLORE_FORMULATION


def test_a_raised_curiosity_a_conversation_answered_is_closed() -> None:
    exploring = shared()
    answered = replace(
        check_in_curiosity(exploring, hours_ago=2), raised_conversation_id=uuid4()
    )

    changes = plan_formulation_curiosities(
        context([exploring], formulation_curiosities=[answered])
    )

    assert [c.id for c in changes.judged] == [answered.id]
