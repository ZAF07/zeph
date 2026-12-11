from typing import Any

NEW_TEXT = {
    "conversation_director_prompt": '"For sure man"',
    "understand_stage_planner_prompt": '"not_now_reason"',
    "reflect_stage_planner_prompt": '"not_now_reason"',
    "act_stage_planner_prompt": '"not_now_reason"',
}


def test_the_stage_planner_prompts_no_longer_say_carry_on_from_earlier_plans(
    seeded_settings: dict[str, Any],
) -> None:
    for key in NEW_TEXT:
        assert "Carry on from your earlier plans" not in seeded_settings[key]
    assert (
        "When unsure, pick Casual."
        not in (seeded_settings["conversation_director_prompt"])
    )
