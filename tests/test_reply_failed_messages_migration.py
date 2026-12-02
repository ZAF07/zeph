import json
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import (
    MIGRATIONS_DIR,
    migrate,
    seed_platform_settings,
)
from tests.conftest import SEED_FILE
from tests.test_photo_viewing import stored_setting

OLD_SEED_TEXT = (
    "Sorry, my thoughts got tangled for a second there. Could you send that again?"
)


def migrate_from_0125_with(engine: Engine, database_url: str, stored_text: str) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0125")
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE platform_settings SET value = :stored "
                    "WHERE key = 'reply_failed_message'"
                ),
                {"stored": json.dumps(stored_text)},
            )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)


def stored_keys(engine: Engine) -> set[str]:
    with engine.connect() as connection:
        return set(
            connection.execute(text("SELECT key FROM platform_settings")).scalars()
        )


def test_an_unedited_text_is_replaced_by_the_seeded_list(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    migrate_from_0125_with(engine, database_url, OLD_SEED_TEXT)

    texts = stored_setting(engine, "reply_failed_messages")
    assert texts == seeded_settings["reply_failed_messages"]
    assert texts[0] == OLD_SEED_TEXT
    assert len(texts) == 4
    assert "reply_failed_message" not in stored_keys(engine)


def test_an_edited_text_is_kept_as_a_one_item_list(
    engine: Engine, database_url: str
) -> None:
    migrate_from_0125_with(engine, database_url, "The Admin's own words.")

    assert stored_setting(engine, "reply_failed_messages") == ["The Admin's own words."]
    assert "reply_failed_message" not in stored_keys(engine)
