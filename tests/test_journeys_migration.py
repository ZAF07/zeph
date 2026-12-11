from typing import Any


def test_the_new_journey_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journeys_active_at_once"] == 2
    assert seeded_settings["journey_asks_per_week"] == 3
    assert seeded_settings["journey_pause_after_no_days"] == 7
    for key in (
        "invitation_lines_act_no_formulation",
        "invitation_lines_act_open_formulations",
        "invitation_lines_follow_up_time",
    ):
        assert 3 <= len(seeded_settings[key]) <= 5, key


def test_the_follow_up_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_follow_up_check_in_window_hours"] == 24
    assert seeded_settings["journey_follow_up_thinking"] is False
    assert "exact day and time" in seeded_settings["journey_follow_up_prompt"]
