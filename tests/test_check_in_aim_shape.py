from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0125 = Path(__file__).parent / "seed_prompts_before_0125"


def test_the_check_in_send_shape_shows_aim_and_when_to_add_it(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["check_in_prompt"].split())

    assert (
        '{"decision": "send", "kind": "<one Kind\'s exact name>", '
        '"message": "<the message>", "aim": true}'
    ) in prompt
    assert (
        "When your message opens with the unfinished thing you were shown, "
        'add "aim": true'
    ) in prompt
    assert 'Otherwise leave "aim" out.' in prompt


def test_the_migration_reloads_the_check_in_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0124")
    try:
        store_prompts(
            engine,
            {
                "check_in_prompt": (
                    SEED_PROMPTS_BEFORE_0125 / "check_in_prompt.txt"
                ).read_text()
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "check_in_prompt") == seeded_settings["check_in_prompt"]
    )


def test_the_migration_keeps_a_check_in_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0124")
    try:
        store_prompts(engine, {"check_in_prompt": "Our own Check-in prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "check_in_prompt") == "Our own Check-in prompt."
