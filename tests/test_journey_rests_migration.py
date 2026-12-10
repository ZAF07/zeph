from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import Engine, inspect, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0162 = Path(__file__).parent / "seed_prompts_before_0162"
JUDGING_PROMPT = "journey_judging_prompt"
EDITED = "Judge the Journeys. (Edited by an Admin.)"
PAUSED_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
SHARE_LIMITS = (
    "formulations_exploring_at_once",
    "formulation_share_gap_days",
    "formulation_next_share_days",
)


def previous_prompt() -> str:
    """Journey judging's prompt as seeded before migration 0162."""
    return (SEED_PROMPTS_BEFORE_0162 / f"{JUDGING_PROMPT}.txt").read_text()


def store_number(engine: Engine, key: str, value: int) -> None:
    """Store a number setting, adding it when it isn't stored."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO platform_settings (key, value, updated_at) "
                "VALUES (:key, to_jsonb(CAST(:value AS integer)), :now) "
                "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value"
            ),
            {"key": key, "value": value, "now": PAUSED_AT},
        )


def stored_keys(engine: Engine) -> set[str]:
    """Every stored platform setting's key."""
    with engine.connect() as connection:
        return set(
            connection.execute(text("SELECT key FROM platform_settings")).scalars()
        )


def add_journey(
    engine: Engine, status: str, pause_until: datetime | None = None
) -> str:
    """Add a User and a Journey in SQL, as the database is at revision 0161."""
    user_id, journey_id = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, auth_id, email, created_at) "
                "VALUES (:id, :auth_id, :email, :now)"
            ),
            {
                "id": user_id,
                "auth_id": str(user_id),
                "email": f"{user_id}@example.com",
                "now": PAUSED_AT,
            },
        )
        connection.execute(
            text(
                "INSERT INTO journeys (id, user_id, stage, status, pause_until, "
                "paused_at, brush_offs, created_at, updated_at) VALUES (:id, "
                ":user_id, 'reflect', :status, :pause_until, :paused_at, 2, :now, "
                ":now)"
            ),
            {
                "id": journey_id,
                "user_id": user_id,
                "status": status,
                "pause_until": pause_until,
                "paused_at": PAUSED_AT if status == "paused" else None,
                "now": PAUSED_AT - timedelta(days=1),
            },
        )
    return str(journey_id)


def pause_until(engine: Engine, journey_id: str) -> datetime | None:
    """When a Journey's rest ends."""
    with engine.connect() as connection:
        value: datetime | None = connection.execute(
            text("SELECT pause_until FROM journeys WHERE id = :id"),
            {"id": journey_id},
        ).scalar_one()
    return value


def ask_columns(engine: Engine) -> set[str]:
    """The Journey asks table's column names."""
    return {column["name"] for column in inspect(engine).get_columns("journey_asks")}


def test_the_rest_settings_load_and_the_share_limits_are_gone(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_rest_after_brush_offs_days"] == 3
    assert seeded_settings["journey_pause_after_no_days"] == 7
    assert "journey_nudge_wait_days" not in seeded_settings
    for key in SHARE_LIMITS:
        assert key not in seeded_settings
    assert "talk about my sister" in seeded_settings[JUDGING_PROMPT]


def test_a_pause_after_no_still_at_30_becomes_7(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0161")
    try:
        store_number(engine, "journey_pause_after_no_days", 30)
    finally:
        migrate(database_url)

    assert stored_setting(engine, "journey_pause_after_no_days") == 7


def test_an_admins_pause_after_no_is_kept(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, "0161")
    try:
        store_number(engine, "journey_pause_after_no_days", 21)
    finally:
        migrate(database_url)

    assert stored_setting(engine, "journey_pause_after_no_days") == 21


def test_the_nudge_wait_is_renamed_keeping_an_admins_value(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0161")
    try:
        store_number(engine, "journey_nudge_wait_days", 5)
    finally:
        migrate(database_url)

    assert stored_setting(engine, "journey_rest_after_brush_offs_days") == 5
    assert "journey_nudge_wait_days" not in stored_keys(engine)


def test_journeys_paused_by_brush_offs_get_their_rest_end(
    engine: Engine, database_url: str
) -> None:
    after_no = PAUSED_AT + timedelta(days=30)
    downgrade_to(database_url, "0161")
    try:
        store_number(engine, "journey_nudge_wait_days", 4)
        by_brush_offs = add_journey(engine, "paused")
        by_no = add_journey(engine, "paused", after_no)
        active = add_journey(engine, "active")
    finally:
        migrate(database_url)

    assert pause_until(engine, by_brush_offs) == PAUSED_AT + timedelta(days=4)
    assert pause_until(engine, by_no) == after_no
    assert pause_until(engine, active) is None


def test_the_share_limits_are_deleted(engine: Engine, database_url: str) -> None:
    downgrade_to(database_url, "0161")
    try:
        for key in SHARE_LIMITS:
            store_number(engine, key, 9)
    finally:
        migrate(database_url)

    assert stored_keys(engine).isdisjoint(SHARE_LIMITS)


def test_the_judging_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0161")
    try:
        store_prompts(engine, {JUDGING_PROMPT: previous_prompt()})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, JUDGING_PROMPT) == seeded_settings[JUDGING_PROMPT]


def test_an_admins_edit_of_the_judging_prompt_is_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0161")
    try:
        store_prompts(engine, {JUDGING_PROMPT: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, JUDGING_PROMPT) == EDITED


def test_starts_journey_goes_on_downgrade(engine: Engine, database_url: str) -> None:
    assert "starts_journey" in ask_columns(engine)

    downgrade_to(database_url, "0161")
    try:
        assert "starts_journey" not in ask_columns(engine)
    finally:
        migrate(database_url)

    assert "starts_journey" in ask_columns(engine)
