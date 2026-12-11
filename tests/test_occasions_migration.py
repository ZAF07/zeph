from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_overdue_journeys_migration import column_names
from tests.test_photo_viewing import stored_setting
from tests.test_planner_split_cleanup_migration import add_user_with_a_message, run
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0177 = Path(__file__).parent / "seed_prompts_before_0177"
NEW_LINES = {
    "observation_prompt": '"occasion": always give it.',
    "pattern_prompt": '"same_occasions": [',
}
EDITED = "Our own prompt. (Edited by an Admin.)"
OCCASION_COLUMNS = {
    "occasion",
    "occasion_judged",
    "conversation_id",
    "same_occasion_as",
}


def previous_prompt(key: str) -> str:
    """A prompt as seeded before migration 0177."""
    return (SEED_PROMPTS_BEFORE_0177 / f"{key}.txt").read_text()


def add_observation(engine: Engine, user_id: str, message_id: str | None) -> str:
    """Add an Observation in SQL, as at revision 0176."""
    observation_id = str(uuid4())
    run(
        engine,
        "INSERT INTO observations (id, user_id, message_id, type, description, "
        "source_excerpt, embedding, occurred_at, created_at) VALUES (:id, "
        ":user_id, :message_id, 'behaviour', 'Said yes again.', 'I said yes', "
        "array_fill(0::real, ARRAY[384])::vector, now(), now())",
        id=observation_id,
        user_id=user_id,
        message_id=message_id,
    )
    return observation_id


def stored_observation(engine: Engine, observation_id: str) -> dict[str, Any]:
    """The Occasion columns of one Observation."""
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT occasion, occasion_judged, conversation_id, "
                "same_occasion_as FROM observations WHERE id = :id"
            ),
            {"id": observation_id},
        ).one()
        return dict(row._mapping)


@pytest.mark.parametrize("key", sorted(NEW_LINES))
def test_the_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, "0176")
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert NEW_LINES[key] in reloaded


@pytest.mark.parametrize("key", sorted(NEW_LINES))
def test_an_admins_edit_of_the_prompt_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, "0176")
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED


def test_old_observations_get_no_occasion_and_keep_their_conversation(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0176")
    try:
        ids = add_user_with_a_message(engine)
        with_message = add_observation(engine, ids["user"], ids["message"])
        message_gone = add_observation(engine, ids["user"], None)
    finally:
        migrate(database_url)

    assert stored_observation(engine, with_message) == {
        "occasion": None,
        "occasion_judged": False,
        "conversation_id": UUID(ids["conversation"]),
        "same_occasion_as": None,
    }
    assert stored_observation(engine, message_gone) == {
        "occasion": None,
        "occasion_judged": False,
        "conversation_id": None,
        "same_occasion_as": None,
    }


def test_the_open_formulations_cap_is_deleted(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0176")
    try:
        run(
            engine,
            "INSERT INTO platform_settings (key, value, updated_at) VALUES "
            "('formulations_open_per_user', '7', now()) "
            "ON CONFLICT (key) DO UPDATE SET value = '7'",
        )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        left = connection.execute(
            text(
                "SELECT count(*) FROM platform_settings "
                "WHERE key = 'formulations_open_per_user'"
            )
        ).scalar_one()
    assert left == 0


def test_the_occasion_columns_come_and_go(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, "0176")
    try:
        assert not OCCASION_COLUMNS & column_names(engine, "observations")
    finally:
        migrate(database_url)

    assert OCCASION_COLUMNS <= column_names(engine, "observations")
