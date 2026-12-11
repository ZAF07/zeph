from typing import Any


def test_the_origins_closeness_setting_loads_with_its_starting_value(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_origins_closeness_percent"] == 60
