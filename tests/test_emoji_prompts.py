from typing import Any


def test_the_response_prompt_says_when_to_use_an_emoji(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["response_prompt"].split())

    assert "Use an emoji only when it fits the moment" in prompt
    assert "At most one emoji in a text" in prompt
    assert "No emoji when the moment is heavy or sad" in prompt
    assert "Copy their emoji habits" in prompt


def test_the_understanding_prompt_reads_emojis_as_feeling(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["understanding_prompt"].split())

    assert "Read their emojis, and the emoji of a sticker" in prompt
    assert '"fine 🙂" is not "fine 😭"' in prompt
