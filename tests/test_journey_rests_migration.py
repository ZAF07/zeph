from typing import Any

JUDGING_PROMPT = "journey_judging_prompt"
SHARE_LIMITS = (
    "formulations_exploring_at_once",
    "formulation_share_gap_days",
    "formulation_next_share_days",
)


def test_the_rest_settings_load_and_the_share_limits_are_gone(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_rest_after_brush_offs_days"] == 3
    assert seeded_settings["journey_pause_after_no_days"] == 7
    assert "journey_nudge_wait_days" not in seeded_settings
    for key in SHARE_LIMITS:
        assert key not in seeded_settings
    assert "talk about my sister" in seeded_settings[JUDGING_PROMPT]
