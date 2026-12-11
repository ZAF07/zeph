from typing import Any


def test_the_made_at_once_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["formulation_at_once_thinking"] is True
    assert seeded_settings["formulation_at_once_model"]
    assert '"formulation": null' in seeded_settings["formulation_at_once_prompt"]
