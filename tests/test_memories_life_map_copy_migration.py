import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_copy
from tests.conftest import COPY_SEED_FILE
from tests.test_remove_old_pattern_pipeline_migration import rows
from tests.test_understanding_migrations import downgrade_to
from tests.test_user_memory_always_on_migration import copy_text, set_copy_text

HERO_LEAD = "memories.hero.lead"
NEW_HERO_LEAD = (
    "What Zeph knows about each part of your life, the patterns it has "
    "noticed, what's going on in your life, the facts it remembers, a short "
    "account of each day you talked and the photos it kept. Delete anything "
    "you'd rather it forgot."
)
EARLIER_HERO_LEADS = [
    (
        "What Zeph remembers, what it knows about you, what's going on in "
        "your life, what helps you, the patterns it has noticed, a short "
        "account of each day you talked and the photos it kept. Delete "
        "anything you'd rather it forgot."
    ),
    (
        "What Zeph remembers, what it knows about you, what's going on in "
        "your life, what helps you, the patterns it has noticed, short "
        "summaries of past Conversations and the photos it kept. Delete "
        "anything you'd rather it forgot."
    ),
    (
        "What Zeph remembers, what it knows about you, what's going on in "
        "your life, what helps you, short summaries of past Conversations "
        "and the photos it kept. Delete anything you'd rather it forgot."
    ),
]
ADMIN_HERO_LEAD = "Our own line about what Zeph remembers."


def migrate_from_0138_with_hero_lead(
    engine: Engine, database_url: str, stored_text: str
) -> None:
    """Move back to revision 0138, store the line, then migrate and seed.

    Args:
        engine: The test database.
        database_url: Its address.
        stored_text: The line under the Memories heading as stored before.
    """
    seed_copy(engine, COPY_SEED_FILE)
    downgrade_to(database_url, "0138")
    try:
        set_copy_text(engine, HERO_LEAD, stored_text)
    finally:
        migrate(database_url)
    seed_copy(engine, COPY_SEED_FILE)


@pytest.mark.parametrize("earlier_text", EARLIER_HERO_LEADS)
def test_an_earlier_seed_line_under_the_memories_heading_reloads(
    engine: Engine, database_url: str, earlier_text: str
) -> None:
    migrate_from_0138_with_hero_lead(engine, database_url, earlier_text)

    assert copy_text(engine, HERO_LEAD) == NEW_HERO_LEAD


def test_an_admins_line_under_the_memories_heading_stays(
    engine: Engine, database_url: str
) -> None:
    migrate_from_0138_with_hero_lead(engine, database_url, ADMIN_HERO_LEAD)

    assert copy_text(engine, HERO_LEAD) == ADMIN_HERO_LEAD


def test_the_seed_adds_the_life_map_slots_and_removes_what_helps_you(
    engine: Engine,
) -> None:
    seed_copy(engine, COPY_SEED_FILE)

    keys = {row.key for row in rows(engine, "SELECT key FROM copy_slots")}

    assert {
        "memories.tabs.life_map",
        "memories.tabs.facts",
        "memories.life_map.heading",
        "memories.life_map.unknown",
    } <= keys
    assert not {key for key in keys if key.startswith("memories.helps.")}
    assert not keys & {
        "memories.tabs.helps",
        "memories.tabs.about",
        "memories.tabs.memories",
    }
