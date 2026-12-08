from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_moves_migration import upgrade_to
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to, key_after_rename

SEED_PROMPTS_BEFORE_0144 = Path(__file__).parent / "seed_prompts_before_0144"
SEED_PROMPTS_BEFORE_0145 = Path(__file__).parent / "seed_prompts_before_0145"


def test_the_migration_reloads_the_casual_planner_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0143")
    try:
        store_prompts(
            engine,
            {
                "reply_plan_prompt": (
                    SEED_PROMPTS_BEFORE_0144 / "reply_plan_prompt.txt"
                ).read_text()
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "casual_planner_prompt")
        == (seeded_settings["casual_planner_prompt"])
    )
    assert '"journey_step": null' in seeded_settings["casual_planner_prompt"]


def test_the_migration_keeps_a_casual_planner_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0143")
    try:
        store_prompts(engine, {"reply_plan_prompt": "Our own Casual Planner prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "casual_planner_prompt")
        == "Our own Casual Planner prompt."
    )


def test_the_new_journey_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journeys_active_at_once"] == 2
    assert seeded_settings["journey_asks_per_week"] == 3
    assert seeded_settings["journey_pause_after_no_days"] == 30
    for key in (
        "invitation_lines_act_no_formulation",
        "invitation_lines_act_open_formulations",
        "invitation_lines_start_reflect",
        "invitation_lines_start_act",
        "invitation_lines_follow_up_time",
    ):
        assert 3 <= len(seeded_settings[key]) <= 5, key


def test_the_downgrade_drops_the_journey_tables_and_the_curiosity_key(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0143")
    try:
        with engine.connect() as connection:
            tables = set(
                connection.execute(
                    text(
                        "SELECT table_name FROM information_schema.tables "
                        "WHERE table_schema = 'public'"
                    )
                ).scalars()
            )
            constraints = set(
                connection.execute(
                    text(
                        "SELECT constraint_name FROM "
                        "information_schema.table_constraints "
                        "WHERE table_name = 'curiosities'"
                    )
                ).scalars()
            )
    finally:
        migrate(database_url)

    assert not tables & {
        "journeys",
        "journey_steps",
        "journey_asks",
        "declined_journeys",
    }
    assert "curiosities_journey_step_id_fkey" not in constraints


def test_existing_steps_are_neither_held_nor_waiting_after_the_follow_up_migration(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0144")
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, auth_id, email, created_at) VALUES "
                    "(gen_random_uuid(), 'user_old', 'old@example.com', now())"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO journeys (id, user_id, stage, status, created_at, "
                    "updated_at) SELECT gen_random_uuid(), id, 'reflect', 'active', "
                    "now(), now() FROM users WHERE auth_id = 'user_old'"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO journey_steps (id, journey_id, position, stage, "
                    "step, status, goal, scheduled_at, updated_at) SELECT "
                    "gen_random_uuid(), id, 0, 'reflect', 'meaning', 'in_progress', "
                    "'Where it shows up.', now(), now() FROM journeys"
                )
            )
        upgrade_to(database_url, "0145")
        with engine.connect() as connection:
            [step] = connection.execute(
                text("SELECT follow_up_held, follow_up_retry_at FROM journey_steps")
            ).all()
            follow_ups = connection.execute(
                text("SELECT count(*) FROM journey_follow_ups")
            ).scalar_one()
    finally:
        migrate(database_url)

    assert (step.follow_up_held, step.follow_up_retry_at) == (False, None)
    assert follow_ups == 0


def test_the_follow_up_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_follow_up_check_in_window_hours"] == 24
    assert seeded_settings["journey_follow_up_thinking"] is False
    assert "exact day and time" in seeded_settings["journey_follow_up_prompt"]


def test_the_follow_up_migration_reloads_judging_and_casual_planner_prompts_if_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0144")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0145 / f"{key}.txt").read_text()
                for key in ("journey_judging_prompt", "reply_plan_prompt")
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in ("journey_judging_prompt", "reply_plan_prompt"):
        stored = stored_setting(engine, key_after_rename(key))
        assert stored == seeded_settings[key_after_rename(key)]
        assert "make it Friday instead" in stored


def test_the_follow_up_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0144")
    try:
        store_prompts(
            engine,
            {
                "journey_judging_prompt": "Our own judging prompt.",
                "reply_plan_prompt": "Our own Casual Planner prompt.",
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "journey_judging_prompt") == (
        "Our own judging prompt."
    )
    assert (
        stored_setting(engine, "casual_planner_prompt")
        == "Our own Casual Planner prompt."
    )
