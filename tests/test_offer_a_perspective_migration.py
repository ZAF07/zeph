import json
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.migration_helpers import downgrade_to, run
from tests.test_curiosity_goals import store_prompts
from tests.test_moves import how_to_do_it, stored_rule_outs, when_it_fits
from tests.test_moves_migration import move_names
from tests.test_photo_viewing import stored_setting

OFFER = "Offer a perspective"
PROMPT = "understand_stage_planner_prompt"
OLD_MIRROR = (
    "You can see a pattern in what they say or have said before that they may "
    "not have noticed, and pointing it out would help them see themselves."
)
SEED_PROMPTS_BEFORE_0186 = Path(__file__).parent / "seed_prompts_before_0186"


def store_list(engine: Engine, key: str, names: list[str]) -> None:
    """Store a list Platform Setting as given."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE platform_settings SET value = CAST(:value AS jsonb) "
                "WHERE key = :key"
            ),
            {"key": key, "value": json.dumps(names)},
        )


def stored_move(engine: Engine, name: str) -> tuple[Any, ...]:
    """A stored Move's name, wording and whether it asks a question."""
    with engine.connect() as connection:
        return tuple(
            connection.execute(
                text(
                    "SELECT name, when_it_fits, how_to_do_it, asks_a_question "
                    "FROM moves WHERE lower(name) = lower(:name)"
                ),
                {"name": name},
            ).one()
        )


def before_0186(engine: Engine, database_url: str) -> None:
    """Take the database back to 0185, as an install with no Offer a perspective."""
    downgrade_to(database_url, "0185")
    run(engine, "DELETE FROM moves WHERE name = :name", name=OFFER)


def test_the_move_is_added_last_ruled_out_like_reframe_and_offered_at_understand(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    before_0186(engine, database_url)
    try:
        run(
            engine,
            "UPDATE moves SET when_it_fits = :old WHERE name = 'Mirror'",
            old=OLD_MIRROR,
        )
        store_list(
            engine, "understand_stage_moves", ["Get curious", "Mirror", "Reframe"]
        )
        store_prompts(
            engine,
            {PROMPT: (SEED_PROMPTS_BEFORE_0186 / f"{PROMPT}.txt").read_text()},
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert move_names(engine)[-1] == OFFER
    assert stored_move(engine, OFFER) == (
        OFFER,
        when_it_fits(OFFER),
        how_to_do_it(OFFER),
        False,
    )
    rule_outs = stored_rule_outs(engine)
    assert {need for need, moves in rule_outs.items() if OFFER in moves} == {
        need for need, moves in rule_outs.items() if "Reframe" in moves
    }
    assert stored_move(engine, "Mirror")[1] == when_it_fits("Mirror")
    assert when_it_fits("Mirror").endswith(
        "Repeating their words back is not a Mirror."
    )
    assert stored_setting(engine, "understand_stage_moves") == [
        "Get curious",
        "Mirror",
        "Reframe",
        OFFER,
    ]
    assert stored_setting(engine, PROMPT) == seeded_settings[PROMPT]
    assert "try rewriting your musts as preferences this week" in stored_setting(
        engine, PROMPT
    )


def test_an_admins_mirror_moves_setting_move_and_prompt_are_kept(
    engine: Engine, database_url: str
) -> None:
    before_0186(engine, database_url)
    try:
        run(engine, "UPDATE moves SET when_it_fits = 'My Mirror' WHERE name = 'Mirror'")
        store_list(engine, "understand_stage_moves", ["Mirror"])
        store_list(engine, "reflect_stage_moves", ["Mirror"])
        store_prompts(engine, {PROMPT: "My own planner prompt."})
    finally:
        migrate(database_url)

    assert stored_move(engine, "Mirror")[1] == "My Mirror"
    assert stored_setting(engine, "understand_stage_moves") == ["Mirror", OFFER]
    assert stored_setting(engine, "reflect_stage_moves") == ["Mirror"]
    assert stored_setting(engine, PROMPT) == "My own planner prompt."


def test_a_move_or_listing_an_admin_already_made_is_left_alone(
    engine: Engine, database_url: str
) -> None:
    before_0186(engine, database_url)
    try:
        run(
            engine,
            "INSERT INTO moves (id, name, when_it_fits, how_to_do_it, sort_order, "
            "asks_a_question) VALUES (gen_random_uuid(), 'offer a Perspective', "
            "'Mine', 'My way', 0, true)",
        )
        store_list(engine, "understand_stage_moves", ["offer a Perspective", "Mirror"])
    finally:
        migrate(database_url)

    assert stored_move(engine, OFFER) == ("offer a Perspective", "Mine", "My way", True)
    assert all(
        "offer a Perspective" not in moves
        for moves in stored_rule_outs(engine).values()
    )
    assert stored_setting(engine, "understand_stage_moves") == [
        "offer a Perspective",
        "Mirror",
    ]
