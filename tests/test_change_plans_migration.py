from typing import Any


def test_the_review_days_setting_loads_with_its_starting_value(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_review_after_days"] == 14
