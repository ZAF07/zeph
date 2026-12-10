from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_planner_split_cleanup_migration import (
    add_user_with_a_message,
    run,
)
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0163"
SEED_PROMPTS_BEFORE = Path(__file__).parent / "seed_prompts_before_0164"
RELOADED_PROMPTS = (
    "conversation_director_prompt",
    "casual_planner_prompt",
    "reflect_stage_planner_prompt",
    "act_stage_planner_prompt",
)
EDITED = "Plan the reply. (Edited by an Admin.)"


def previous_prompt(key: str) -> str:
    """A prompt as seeded before Reflect and Act invitations moved."""
    return (SEED_PROMPTS_BEFORE / f"{key}.txt").read_text()


def add_reflect_journey(engine: Engine, user_id: str) -> str:
    """Add an active Reflect Journey not started yet, with no Formulation."""
    journey_id = str(uuid4())
    run(
        engine,
        "INSERT INTO journeys (id, user_id, stage, status, created_at, updated_at) "
        "VALUES (:id, :user_id, 'reflect', 'active', now(), now())",
        id=journey_id,
        user_id=user_id,
    )
    return journey_id


def add_curiosity(engine: Engine, user_id: str, aim: str, state: str) -> None:
    """Add a Curiosity with an aim, in a state."""
    run(
        engine,
        "INSERT INTO curiosities (id, user_id, question, why, sensitivity, state, "
        "created_at, aim) VALUES (gen_random_uuid(), :user_id, :aim, 'Because.', "
        "'low', :state, now(), :aim)",
        user_id=user_id,
        aim=aim,
        state=state,
    )


def stored(engine: Engine, query: str) -> list[dict[str, Any]]:
    """Run a query and return its rows."""
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(text(query)).mappings()]


def test_open_invitation_curiosities_are_closed_and_their_journeys_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        user_id = add_user_with_a_message(engine)["user"]
        journey_id = add_reflect_journey(engine, user_id)
        for aim, state in (
            ("journey_invitation", "waiting"),
            ("journey_invitation", "raised"),
            ("journey_invitation", "closed"),
            ("look_back", "waiting"),
        ):
            add_curiosity(engine, user_id, aim, state)
    finally:
        migrate(database_url)

    curiosities = stored(engine, "SELECT aim, state FROM curiosities ORDER BY aim")
    assert curiosities == [
        {"aim": "journey_invitation", "state": "closed"},
        {"aim": "journey_invitation", "state": "closed"},
        {"aim": "journey_invitation", "state": "closed"},
        {"aim": "look_back", "state": "waiting"},
    ]
    [journey] = stored(engine, "SELECT id, stage, status, no_count FROM journeys")
    assert (str(journey["id"]), journey["stage"], journey["status"]) == (
        journey_id,
        "reflect",
        "active",
    )
    assert journey["no_count"] == 0


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_each_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert "Casual reply asks" not in reloaded
    assert "a stage invitation (a Curiosity)" not in reloaded


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_an_admins_edit_of_each_prompt_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, BEFORE)
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED


def test_the_start_invitation_lines_come_back_from_the_seed(
    engine: Engine, seeded_settings: dict[str, Any]
) -> None:
    seed_platform_settings(engine, SEED_FILE)

    for key in ("invitation_lines_start_reflect", "invitation_lines_start_act"):
        assert stored_setting(engine, key) == seeded_settings[key]
        assert seeded_settings[key]
