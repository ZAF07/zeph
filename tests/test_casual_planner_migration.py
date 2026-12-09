from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0150 = Path(__file__).parent / "seed_prompts_before_0150"
OLD_SEED_PROMPT = (SEED_PROMPTS_BEFORE_0150 / "reply_plan_prompt.txt").read_text()


def add_reply_plan_call(engine: Engine) -> None:
    """Store a User with one Reply Plan model call, as before the migration."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, auth_id, email, created_at) VALUES "
                "(gen_random_uuid(), 'user_old', 'old@example.com', now())"
            )
        )
        connection.execute(
            text(
                "INSERT INTO model_calls (id, trace_id, trace_kind, user_id, step, "
                "model, started_at, duration_ms, tokens_in, tokens_out, "
                "reply_plan_shape) SELECT gen_random_uuid(), gen_random_uuid(), "
                "'reply', id, 'reply_plan', 'some-model', now(), 1, 1, 1, "
                "'{\"need\": \"Be heard\"}' FROM users WHERE auth_id = 'user_old'"
            )
        )


def stored_keys(engine: Engine) -> set[str]:
    """Every stored Platform Setting's key."""
    with engine.connect() as connection:
        return set(
            connection.execute(text("SELECT key FROM platform_settings")).scalars()
        )


def test_an_admins_edited_prompt_and_model_move_to_the_casual_planner(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0149")
    try:
        store_prompts(
            engine,
            {
                "reply_plan_prompt": "Our own Reply Plan prompt.",
                "reply_plan_model": "our/own-model",
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "casual_planner_prompt") == (
        "Our own Reply Plan prompt."
    )
    assert stored_setting(engine, "casual_planner_model") == "our/own-model"
    assert not {"reply_plan_prompt", "reply_plan_model", "reply_plan_thinking"} & (
        stored_keys(engine)
    )


def test_an_unedited_prompt_is_reloaded_with_the_new_wording(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0149")
    try:
        store_prompts(engine, {"reply_plan_prompt": OLD_SEED_PROMPT})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    stored = stored_setting(engine, "casual_planner_prompt")
    assert stored == seeded_settings["casual_planner_prompt"]
    assert "Reply Plan" not in stored


def test_past_model_calls_show_the_casual_planner_step_with_their_shape(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0149")
    try:
        add_reply_plan_call(engine)
    finally:
        migrate(database_url)

    with engine.begin() as connection:
        [call] = connection.execute(
            text("SELECT step, casual_plan_shape FROM model_calls")
        ).all()
        connection.execute(text("DELETE FROM users WHERE auth_id = 'user_old'"))
    assert call.step == "casual_planner"
    assert call.casual_plan_shape == {"need": "Be heard"}
