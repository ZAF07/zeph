from typing import Any


def test_the_drift_limit_loads_with_its_starting_value(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_drift_limit"] == 2
    assert '"drift"' in seeded_settings["conversation_director_prompt"]
