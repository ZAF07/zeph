from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0144 = Path(__file__).parent / "seed_prompts_before_0144"


def test_the_migration_reloads_the_reply_plan_prompt_where_unedited(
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
        stored_setting(engine, "reply_plan_prompt")
        == (seeded_settings["reply_plan_prompt"])
    )
    assert '"journey_step": null' in seeded_settings["reply_plan_prompt"]


def test_the_migration_keeps_a_reply_plan_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0143")
    try:
        store_prompts(engine, {"reply_plan_prompt": "Our own Reply Plan prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "reply_plan_prompt") == "Our own Reply Plan prompt."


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
