import logging
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from companion.core.curiosity_purpose import (
    keep_only_purposeful,
    missing_for_purpose,
)
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    LifeArea,
)

NOW = datetime(2026, 12, 6, 9, tzinfo=UTC)
LIFE_MAP_ONE = Curiosity(
    id=uuid4(),
    user_id=uuid4(),
    question="How did the presentation go?",
    why="They were nervous.",
    not_before=None,
    sensitivity=CuriositySensitivity.LOW,
    state=CuriosityState.WAITING,
    created_at=NOW,
    aim=CuriosityAim.LOOK_BACK,
    goal="how the board took it",
    purpose=CuriosityPurpose.LIFE_MAP,
    life_area=LifeArea.WORK,
)
JOURNEY_ONE = replace(
    LIFE_MAP_ONE,
    aim=CuriosityAim.JOURNEY_INVITATION,
    purpose=CuriosityPurpose.JOURNEY,
    life_area=None,
    formulation_id=uuid4(),
)


def test_a_life_map_curiosity_with_goal_and_area_misses_nothing() -> None:
    assert missing_for_purpose(LIFE_MAP_ONE) == ()


def test_a_journey_curiosity_with_goal_and_formulation_misses_nothing() -> None:
    assert missing_for_purpose(JOURNEY_ONE) == ()


def test_a_journey_curiosity_with_a_journey_step_misses_nothing() -> None:
    step_one = replace(JOURNEY_ONE, formulation_id=None, journey_step_id=uuid4())

    assert missing_for_purpose(step_one) == ()


@pytest.mark.parametrize(
    ("curiosity", "missing"),
    [
        (replace(LIFE_MAP_ONE, purpose=None), ("purpose", "target")),
        (replace(LIFE_MAP_ONE, goal=None), ("goal",)),
        (replace(LIFE_MAP_ONE, goal="  "), ("goal",)),
        (replace(LIFE_MAP_ONE, life_area=None), ("target",)),
        (replace(LIFE_MAP_ONE, life_area=None, formulation_id=uuid4()), ("target",)),
        (replace(JOURNEY_ONE, formulation_id=None), ("target",)),
        (
            replace(JOURNEY_ONE, formulation_id=None, life_area=LifeArea.WORK),
            ("target",),
        ),
        (
            replace(LIFE_MAP_ONE, purpose=None, goal=None, life_area=None),
            ("purpose", "goal", "target"),
        ),
    ],
)
def test_a_curiosity_missing_purpose_goal_or_target_names_what_is_missing(
    curiosity: Curiosity, missing: tuple[str, ...]
) -> None:
    assert missing_for_purpose(curiosity) == missing


def test_only_new_curiosities_with_purpose_goal_and_target_are_kept(
    caplog: pytest.LogCaptureFixture,
) -> None:
    no_area = replace(LIFE_MAP_ONE, id=uuid4(), life_area=None)
    no_goal = replace(JOURNEY_ONE, id=uuid4(), goal=None)
    old_one_changed = replace(LIFE_MAP_ONE, id=uuid4(), purpose=None)
    changes = CuriosityChanges(
        added=[LIFE_MAP_ONE, no_area, JOURNEY_ONE, no_goal],
        updated=[old_one_changed],
        reactions={},
    )

    with caplog.at_level(logging.WARNING):
        kept = keep_only_purposeful(changes)

    assert kept.added == [LIFE_MAP_ONE, JOURNEY_ONE]
    assert kept.updated == [old_one_changed]
    assert "look_back" in caplog.text and "target" in caplog.text
    assert "journey_invitation" in caplog.text and "goal" in caplog.text
    assert LIFE_MAP_ONE.question not in caplog.text


def test_nothing_is_logged_when_every_new_curiosity_is_kept(
    caplog: pytest.LogCaptureFixture,
) -> None:
    changes = CuriosityChanges(added=[LIFE_MAP_ONE], updated=[], reactions={})

    with caplog.at_level(logging.WARNING):
        assert keep_only_purposeful(changes) == changes

    assert caplog.text == ""
