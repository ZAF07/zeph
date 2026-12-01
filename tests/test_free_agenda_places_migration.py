import importlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from companion.adapters.postgres.prompt_reload import prompt_hash
from tests.conftest import SEED_FILE
from tests.test_curiosities_ask_by_migration import add_user
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

MIGRATION = importlib.import_module(
    "companion.adapters.postgres.migrations.versions.0117_free_agenda_places"
)
SITUATION_PARAGRAPH_START = "Each unmatched Pattern also gets a situation:"
WHEN = datetime(2026, 11, 20, tzinfo=UTC)


def keeping_prompt_before(seeded_settings: dict[str, Any]) -> str:
    """The Pattern keeping seed prompt as it was before situations were asked for."""
    prompt: str = seeded_settings["pattern_keeping_prompt"]
    start = prompt.index(SITUATION_PARAGRAPH_START)
    end = prompt.index("Answer with JSON only", start)
    return (
        (prompt[:start] + prompt[end:])
        .replace(
            "nothing new and no general description or situation to write:",
            "nothing new and no general description to write:",
        )
        .replace('     "situation": "how they …",\n', "")
        .replace(
            '    {"pattern": <number of one that needs a general description or a\n'
            "                 situation>,\n",
            '    {"pattern": <number of one that needs a general description>,\n',
        )
    )


def store_keeping_prompt(engine: Engine, prompt: str) -> None:
    """Store the Pattern keeping prompt as given."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE platform_settings SET value = to_jsonb(CAST(:value AS TEXT)) "
                "WHERE key = 'pattern_keeping_prompt'"
            ),
            {"value": prompt},
        )


def add_pattern_and_exploration(engine: Engine, user_id: UUID) -> UUID:
    """Add a noticed Pattern and its Exploration in SQL, as before the migration."""
    pattern_id, exploration_id = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO patterns (id, user_id, pattern_type_id, state, "
                "started_at, updated_at) VALUES (:id, :user_id, "
                "'CONF.AVOID.BELONG', 'noticed', :when, :when)"
            ),
            {"id": pattern_id, "user_id": user_id, "when": WHEN},
        )
        connection.execute(
            text(
                "INSERT INTO explorations (id, user_id, pattern_id, pattern_type_id, "
                "state, created_at, updated_at) VALUES (:id, :user_id, :pattern_id, "
                "'CONF.AVOID.BELONG', 'active', :when, :when)"
            ),
            {
                "id": exploration_id,
                "user_id": user_id,
                "pattern_id": pattern_id,
                "when": WHEN,
            },
        )
    return exploration_id


def kinds_of_explorations(engine: Engine, user_id: UUID) -> list[tuple[str, Any]]:
    """Each of a User's Explorations' kind and Pattern Area."""
    with engine.connect() as connection:
        return [
            (row.kind, row.pattern_area)
            for row in connection.execute(
                text(
                    "SELECT kind, pattern_area FROM explorations "
                    "WHERE user_id = :user_id ORDER BY kind"
                ),
                {"user_id": user_id},
            )
        ]


def test_keeping_never_starts_a_pattern_from_how_they_react_to_zeph(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = seeded_settings["pattern_keeping_prompt"]

    assert "Never start a Pattern\nabout how they react to Zeph" in prompt


def test_the_previous_seed_hash_is_the_keeping_prompt_before_situations(
    seeded_settings: dict[str, Any],
) -> None:
    assert (
        prompt_hash(keeping_prompt_before(seeded_settings))
        == (MIGRATION.PREVIOUS_SEED_HASHES["pattern_keeping_prompt"])
    )


def test_the_keeping_prompt_at_the_previous_seed_is_reloaded(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0116")
    try:
        store_keeping_prompt(engine, keeping_prompt_before(seeded_settings))
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "pattern_keeping_prompt")
        == (seeded_settings["pattern_keeping_prompt"])
    )


def test_an_admins_edited_keeping_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0116")
    try:
        store_keeping_prompt(engine, "Our own keeping prompt.")
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "pattern_keeping_prompt") == (
        "Our own keeping prompt."
    )


def test_explorations_kept_so_far_are_of_patterns_and_downgrade_drops_the_rest(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0116")
    try:
        user_id = add_user(engine)
        add_pattern_and_exploration(engine, user_id)
    finally:
        migrate(database_url)

    assert kinds_of_explorations(engine, user_id) == [("pattern", None)]

    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO explorations (id, user_id, state, created_at, "
                "updated_at, kind, pattern_area) VALUES (:id, :user_id, 'active', "
                ":when, :when, 'part_of_life', 'conflict')"
            ),
            {"id": uuid4(), "user_id": user_id, "when": WHEN},
        )
    assert kinds_of_explorations(engine, user_id) == [
        ("part_of_life", "conflict"),
        ("pattern", None),
    ]
    downgrade_to(database_url, "0116")
    try:
        with engine.connect() as connection:
            count = connection.execute(
                text("SELECT count(*) FROM explorations WHERE user_id = :user_id"),
                {"user_id": user_id},
            ).scalar_one()
    finally:
        migrate(database_url)
    assert count == 1
