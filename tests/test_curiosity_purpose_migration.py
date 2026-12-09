from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.fakes import FakeAuthVerifier, FakeChatChannel, ScriptedChatModel
from tests.telegram_helpers import (
    connect_telegram,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_curiosities import bring_up_curiosity
from tests.test_curiosity_goals import store_prompts
from tests.test_formulation_sharing import the_user_id
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to, key_after_rename

SEED_PROMPTS_BEFORE_0141 = Path(__file__).parent / "seed_prompts_before_0141"
RELOADED_PROMPTS = ("curiosity_keeping_prompt", "reply_plan_prompt")
OLD_QUESTION = "How did the move go?"


def test_the_migration_reloads_the_prompts_that_name_purposes_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0140")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0141 / f"{key}.txt").read_text()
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
    assert '"area": "<life area key>"' in seeded_settings["curiosity_keeping_prompt"]
    assert '"purpose": "natural_chat"' in seeded_settings["casual_planner_prompt"]


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0140")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED_PROMPTS})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED_PROMPTS:
        assert stored_setting(engine, key_after_rename(key)) == f"Our own {key}."


def test_an_existing_curiosity_without_a_purpose_still_loads_and_can_be_asked(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    engine: Engine,
    database_url: str,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    user_id = the_user_id(engine)
    downgrade_to(database_url, "0140")
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO curiosities (id, user_id, question, why, "
                    "sensitivity, state, created_at, aim) VALUES "
                    "(gen_random_uuid(), :user_id, :question, 'They moved.', "
                    "'low', 'waiting', now() - interval '1 day', 'look_back')"
                ),
                {"user_id": user_id, "question": OLD_QUESTION},
            )
    finally:
        migrate(database_url)

    bring_up_curiosity(chat_model, 1)
    chat_model.script("mm, how did it go?")
    send_to_webhook(client, telegram_text_update("hey"))

    shown = chat_model.casual_planner_calls[-1].history[0].text
    assert f"[1] {OLD_QUESTION}" in shown
    assert "Purpose:" not in shown.split(f"[1] {OLD_QUESTION}")[1].split("\n")[0]
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT state, purpose, life_area FROM curiosities")
        ).one()
    assert tuple(row) == ("raised", None, None)
