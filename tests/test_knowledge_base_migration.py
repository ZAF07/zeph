import json
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import (
    MIGRATIONS_DIR,
    migrate,
    seed_platform_settings,
)
from tests.conftest import SEED_FILE
from tests.test_photo_viewing import stored_setting

OLD_PROMPTS = Path(__file__).parent / "seed_prompts_before_0132"
EDITED_INTRO = "My own words before the Knowledge passages."


def old_prompt(key: str) -> str:
    return (OLD_PROMPTS / f"{key}.txt").read_text()


def migrate_from_0131_with(
    engine: Engine, database_url: str, stored: dict[str, str]
) -> None:
    """Go back to before the knowledge base, store old values, migrate again."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0131")
    try:
        with engine.begin() as connection:
            for key, value in stored.items():
                connection.execute(
                    text(
                        "INSERT INTO platform_settings (key, value, updated_at) "
                        "VALUES (:key, :value, now()) ON CONFLICT (key) "
                        "DO UPDATE SET value = :value"
                    ),
                    {"key": key, "value": json.dumps(value)},
                )
            connection.execute(
                text(
                    "INSERT INTO knowledge_documents (id, title, source, tradition, "
                    "file_name, file_type, content, status, created_at) VALUES "
                    "(gen_random_uuid(), 'Breath', 'Owner', 'Mindfulness', "
                    "'breath.txt', 'text', 'x', 'ready', now())"
                )
            )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)


def test_an_existing_install_gets_the_knowledge_base_and_loses_knowledge_documents(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    migrate_from_0131_with(
        engine,
        database_url,
        {
            "reply_plan_prompt": old_prompt("reply_plan_prompt"),
            "reply_knowledge_intro": old_prompt("reply_knowledge_intro"),
            "knowledge_when_it_helps_prompt": "Draft when it helps.",
            "knowledge_chunks_per_reply": "3",
        },
    )

    tables = set(inspect(engine).get_table_names())
    assert {
        "frameworks",
        "knowledge_items",
        "knowledge_versions",
        "knowledge_claims",
        "sources",
        "claim_evidence",
    } <= tables
    assert not {"knowledge_documents", "knowledge_chunks"} & tables
    assert (
        stored_setting(engine, "casual_planner_prompt")
        == (seeded_settings["casual_planner_prompt"])
    )
    assert (
        stored_setting(engine, "reply_knowledge_intro")
        == (seeded_settings["reply_knowledge_intro"])
    )
    with engine.connect() as connection:
        removed = connection.execute(
            text(
                "SELECT count(*) FROM platform_settings WHERE key IN "
                "('knowledge_when_it_helps_prompt', 'knowledge_chunks_per_reply')"
            )
        ).scalar_one()
    assert removed == 0


def test_an_admins_edited_knowledge_intro_is_kept(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    migrate_from_0131_with(
        engine, database_url, {"reply_knowledge_intro": EDITED_INTRO}
    )

    assert stored_setting(engine, "reply_knowledge_intro") == EDITED_INTRO
    assert EDITED_INTRO != seeded_settings["reply_knowledge_intro"]
