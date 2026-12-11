from typing import Any

import pytest


@pytest.mark.parametrize(
    "rule",
    [
        "Underneath every conversation, Zeph holds a learning aim",
        "At every Opening, Zeph asks toward it (principle 8).",
        "### 8. Take every Opening",
        "Practical questions about what they're doing",
        "At an Opening, the reply asks toward the aim, in Zeph's own words, "
        "building on what they just said.",
        "Change the aim when the moment changes",
        "Never announce the aim",
        "Never chase: don't ask again toward an aim they brushed off",
        "### learning_aim",
        "1. What their message opens up",
        "2. The previous aim, picked back up",
        "3. A due Curiosity.",
        "4. An open Life Thread due for news.",
        '5. "engaging".',
        "Relevance to what they're saying comes first.",
        "earlier in this order matters more",
        "A Curiosity on its last day to ask deserves an opening today",
        "if they already answered it, don't ask it again",
        'Set it as the aim with status "learned"',
        "it comes before a due Curiosity",
        "Each Need's Curiosity rule still holds",
        "asked toward only with listening questions",
        'set it aside with `changed_because` "brushed_off"',
        'At an Opening (`opening` is "taken"), say what to ask toward the '
        "learning aim.",
        'never "optionally"',
        "never put Zeph's guess about them in it",
        "the topic itself is painful for them, not a tired evening",
        "they said they're going",
        "A topic winding down is a good moment to ask",
        "10. Is their latest message an Opening?",
        '"learning_aim": {',
        '"changed_because": null',
        "`learning_aim` is an object",
    ],
)
def test_the_seeded_casual_planner_prompt_holds_the_learning_aim_rules(
    seeded_settings: dict[str, Any], rule: str
) -> None:
    assert rule in seeded_settings["casual_planner_prompt"]
