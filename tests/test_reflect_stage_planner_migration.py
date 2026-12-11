from typing import Any


def test_the_new_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["reflect_stage_moves"] == [
        "Get curious",
        "Mirror",
        "Reframe",
    ]
    assert '"check_step_exit"' in seeded_settings["reflect_stage_planner_prompt"]
    assert seeded_settings["reflect_stage_planner_model"]
    assert seeded_settings["reflect_stage_planner_thinking"] is True
