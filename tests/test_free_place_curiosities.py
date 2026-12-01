from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import Engine

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.curiosities import due_curiosities
from companion.core.models import (
    AgendaChanges,
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    Exploration,
    ExplorationApproach,
    ExplorationKind,
    ExplorationNeed,
    ExplorationState,
    ExplorationTry,
    Feature,
    PatternArea,
    User,
)
from tests.test_reply_tools import NOW, add_user, snapshot_for

USER = User(id=uuid4(), auth_id="user_free_places", email=None, created_at=NOW)
EVERY_PATTERN_FEATURE = (
    Feature.CURIOSITIES,
    Feature.PATTERN_NOTICING,
    Feature.PATTERN_EXPLORING,
    Feature.PATTERN_SHARING,
)


def waiting(aim: CuriosityAim, minutes_ago: int) -> Curiosity:
    """Make a waiting Curiosity with this aim, saved some minutes ago.

    Args:
        aim: What it is trying to learn.
        minutes_ago: How long ago it was saved.

    Returns:
        The Curiosity, with no "not before" day.
    """
    return Curiosity(
        id=uuid4(),
        user_id=USER.id,
        question=f"Ask about {aim.value}.",
        why="To learn.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.WAITING,
        created_at=NOW - timedelta(minutes=minutes_ago),
        aim=aim,
    )


def test_free_place_aims_come_after_every_other_code_written_curiosity() -> None:
    opening = waiting(CuriosityAim.OPENING, 30)
    exploration = waiting(CuriosityAim.EXPLORATION, 20)
    prediction = waiting(CuriosityAim.PREDICTION, 10)
    look_back = waiting(CuriosityAim.LOOK_BACK, 40)

    due = due_curiosities(
        [look_back, opening, exploration, prediction],
        snapshot_for(USER, *EVERY_PATTERN_FEATURE),
    )

    assert due == [exploration, prediction, opening, look_back]


def test_a_check_in_is_never_offered_a_free_place_aim() -> None:
    opening = waiting(CuriosityAim.OPENING, 30)
    look_back = waiting(CuriosityAim.LOOK_BACK, 40)
    snapshot = snapshot_for(USER, *EVERY_PATTERN_FEATURE)

    assert due_curiosities([opening, look_back], snapshot, for_check_in=True) == [
        look_back
    ]


def test_free_place_aims_wait_while_pattern_exploring_is_off() -> None:
    opening = waiting(CuriosityAim.OPENING, 30)

    assert due_curiosities([opening], snapshot_for(USER, Feature.CURIOSITIES)) == []


def test_an_opening_aim_is_kept_and_read_back_with_the_agendas_aimed_curiosities(
    engine: Engine,
) -> None:
    repositories = build_postgres_repositories(engine)
    user = add_user(repositories)
    part_of_life = Exploration(
        id=uuid4(),
        user_id=user.id,
        pattern_id=None,
        pattern_type_id=None,
        state=ExplorationState.ACTIVE,
        created_at=NOW,
        updated_at=NOW,
        kind=ExplorationKind.PART_OF_LIFE,
        pattern_area=PatternArea.CONFLICT,
    )
    curiosity = replace(
        waiting(CuriosityAim.OPENING, 0),
        user_id=user.id,
        exploration_id=part_of_life.id,
    )
    attempt = ExplorationTry(
        curiosity_id=curiosity.id,
        exploration_id=part_of_life.id,
        user_id=user.id,
        need=ExplorationNeed.PART_OF_LIFE,
        approach=ExplorationApproach.STORY_FOLLOW_UP,
        created_at=NOW,
    )

    repositories.explorations.save_agenda(
        AgendaChanges(
            added=[part_of_life],
            changed=[],
            judged=[],
            closed_curiosity_ids=[],
            new_curiosities=[curiosity],
            new_tries=[attempt],
        )
    )

    assert repositories.explorations.list_for_user(user.id) == [part_of_life]
    assert [item.id for item in repositories.curiosities.list_aimed(user.id)] == [
        curiosity.id
    ]
    assert repositories.explorations.list_tries(user.id) == [attempt]
