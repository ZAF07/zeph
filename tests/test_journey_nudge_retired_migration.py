from typing import Any


def test_no_nudge_setting_is_left(seeded_settings: dict[str, Any]) -> None:
    assert not [key for key in seeded_settings if "nudge" in key]
