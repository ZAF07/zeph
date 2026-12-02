from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0127 = Path(__file__).parent / "seed_prompts_before_0127"
RELOADED_PROMPTS = ("response_prompt", "understanding_prompt")


def test_the_response_prompt_says_when_to_use_an_emoji(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["response_prompt"].split())

    assert "Use an emoji only when it fits the moment" in prompt
    assert "At most one emoji in a text" in prompt
    assert "No emoji when the moment is heavy or sad" in prompt
    assert "Copy their emoji habits" in prompt


def test_the_understanding_prompt_reads_emojis_as_feeling(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["understanding_prompt"].split())

    assert "Read their emojis, and the emoji of a sticker" in prompt
    assert '"fine 🙂" is not "fine 😭"' in prompt


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_the_migration_reloads_the_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, "0126")
    try:
        store_prompts(
            engine, {key: (SEED_PROMPTS_BEFORE_0127 / f"{key}.txt").read_text()}
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == seeded_settings[key]


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_the_migration_keeps_a_prompt_an_admin_edited(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, "0126")
    try:
        store_prompts(engine, {key: "Our own prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == "Our own prompt."
