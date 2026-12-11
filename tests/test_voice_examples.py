from pathlib import Path
from typing import Any

import pytest

SEED_PROMPTS_BEFORE_0128 = Path(__file__).parent / "seed_prompts_before_0128"
VOICE_HEADING = (
    "How you sound (the examples below are for feel only, never reuse these words):"
)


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
