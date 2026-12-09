from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to, key_after_rename

SEED_PROMPTS_BEFORE_0139 = Path(__file__).parent / "seed_prompts_before_0139"
RELOADED_PROMPTS = (
    "memory_processing_prompt",
    "life_thread_keeping_prompt",
    "reply_plan_prompt",
)
USER_ID = "11111111-1111-1111-1111-111111111111"


def test_the_migration_reloads_the_prompts_that_tag_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0138")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0139 / f"{key}.txt").read_text()
                for key in RELOADED_PROMPTS
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED_PROMPTS:
        assert (
            stored_setting(engine, key_after_rename(key))
            == seeded_settings[key_after_rename(key)]
        )
    assert '"areas": ["<life area key>"]' in seeded_settings["memory_processing_prompt"]
    assert (
        '"areas": ["<life area key>"]' in seeded_settings["life_thread_keeping_prompt"]
    )
    assert "fills a gap" not in seeded_settings["casual_planner_prompt"]


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0138")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED_PROMPTS})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED_PROMPTS:
        assert stored_setting(engine, key_after_rename(key)) == f"Our own {key}."


def test_the_migration_leaves_fill_a_gap_curiosities_and_untagged_memory_as_they_are(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0138")
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, auth_id, created_at) "
                    f"VALUES ('{USER_ID}', 'user_old', now())"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO curiosities (id, user_id, question, why, "
                    "sensitivity, state, created_at, aim) VALUES "
                    f"(gen_random_uuid(), '{USER_ID}', 'Goals?', '', 'low', "
                    "'waiting', now(), 'fill_a_gap')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO life_threads (id, user_id, title, story, people, "
                    "name_keys, is_open, started_at, updated_at) VALUES "
                    f"(gen_random_uuid(), '{USER_ID}', 'Job hunt', 'Looking.', "
                    "'{}', '{}', true, now(), now())"
                )
            )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        curiosity = connection.execute(
            text("SELECT aim, state, life_area FROM curiosities")
        ).one()
        thread_areas = connection.execute(
            text("SELECT life_areas FROM life_threads")
        ).scalar_one()
        life_map = connection.execute(text("SELECT count(*) FROM life_map_areas"))
    assert tuple(curiosity) == ("fill_a_gap", "waiting", None)
    assert thread_areas == []
    assert life_map.scalar_one() == 0
