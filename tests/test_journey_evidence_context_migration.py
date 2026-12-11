from typing import Any


def test_the_evidence_context_size_is_seeded_at_six(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["journey_evidence_context_messages"] == 6
