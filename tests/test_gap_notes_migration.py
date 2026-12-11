from typing import Any


def test_the_gap_match_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["gap_match_model"] == "deepseek/deepseek-v4.1-flash-1017"
    assert seeded_settings["gap_match_thinking"] is False
    assert seeded_settings["gap_match_closeness_percent"] == 60
    assert '"filled"' in seeded_settings["gap_match_prompt"]
