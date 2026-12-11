from typing import Any


def test_the_new_settings_load_with_their_starting_values(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["act_stage_moves"] == [
        "Get curious",
        "Mirror",
        "Suggest",
        "Plan steps",
    ]
    assert '"act_ask"' in seeded_settings["act_stage_planner_prompt"]
    assert '"check_step_exit"' in seeded_settings["act_stage_planner_prompt"]
    assert seeded_settings["act_stage_planner_model"]
    assert seeded_settings["act_stage_planner_thinking"] is True


def test_the_reloaded_prompts_know_the_act_steps_and_the_direct_ask(
    seeded_settings: dict[str, Any],
) -> None:
    assert '"practice"' in seeded_settings["step_check_prompt"]
    assert '"part_of_life"' in seeded_settings["step_check_prompt"]
    assert '"direct_ask"' in seeded_settings["conversation_director_prompt"]
    assert "act_ask" not in seeded_settings["casual_planner_prompt"]
