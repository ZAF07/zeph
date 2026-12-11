from typing import Any


def test_the_check_in_send_shape_shows_aim_and_when_to_add_it(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["check_in_prompt"].split())

    assert (
        '{"decision": "send", "kind": "<one Kind\'s exact name>", '
        '"message": "<the message>", "aim": true}'
    ) in prompt
    assert (
        "When your message opens with the unfinished thing you were shown, "
        'add "aim": true'
    ) in prompt
    assert 'Otherwise leave "aim" out.' in prompt
