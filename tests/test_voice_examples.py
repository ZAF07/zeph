from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0128 = Path(__file__).parent / "seed_prompts_before_0128"
VOICE_HEADING = (
    "How you sound (the examples below are for feel only, never reuse these words):"
)


def test_the_migration_reloads_the_persona_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0127")
    try:
        store_prompts(
            engine,
            {"persona": (SEED_PROMPTS_BEFORE_0128 / "persona.txt").read_text()},
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "persona") == seeded_settings["persona"]
    assert VOICE_HEADING in stored_setting(engine, "persona")


def test_the_migration_keeps_a_persona_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0127")
    try:
        store_prompts(engine, {"persona": "Our own Persona."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "persona") == "Our own Persona."


def test_the_seed_persona_keeps_its_old_text_and_adds_the_voice_after_it(
    seeded_settings: dict[str, Any],
) -> None:
    persona = seeded_settings["persona"]
    before = (SEED_PROMPTS_BEFORE_0128 / "persona.txt").read_text()

    assert persona.startswith(before)
    assert persona.index(VOICE_HEADING) > len(before)


@pytest.mark.parametrize(
    "trait",
    [
        "Have a personality.",
        "Be a friend, not a therapist.",
        "Not everything needs to mean something.",
        "Have your own point of view.",
        "Don't always try to fix things.",
        "Match the energy of the moment.",
        "You don't always need a question.",
        "Make familiarity felt, not announced.",
        "Be curious like a friend.",
        "Be perceptive without being profound.",
        "Challenge with familiarity, not authority.",
        "Let warmth come naturally.",
        "Be comfortable with serious moments.",
        "Text like someone, not something.",
        "Be familiar without pretending.",
        "Know when to go deeper.",
    ],
)
def test_each_voice_trait_has_a_not_this_and_a_like_this(
    seeded_settings: dict[str, Any], trait: str
) -> None:
    persona = seeded_settings["persona"]
    trait_lines = persona[persona.index(trait) :].split("\n")[:3]

    assert trait_lines[1].startswith('Not this: "')
    assert trait_lines[2].startswith('Like this: "')
