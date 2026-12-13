from typing import Any

import pytest

from companion.core.models import Setting
from companion.core.platform_settings import (
    ACT_STAGE_PLANNER_THINKING,
    AVAILABLE_MODELS,
    CASUAL_PLANNER_THINKING,
    CHECK_IN_THINKING,
    CONVERSATION_DIRECTOR_THINKING,
    CORE_SERVICES,
    CURIOSITY_KEEPING_THINKING,
    FORMULATION_AT_ONCE_THINKING,
    FORMULATION_THINKING,
    GAP_MATCH_THINKING,
    JOURNEY_CHECK_MODEL,
    JOURNEY_CHECK_THINKING,
    JOURNEY_FOLLOW_UP_THINKING,
    JOURNEY_JUDGING_THINKING,
    KNOWLEDGE_FIT_CHECK_THINKING,
    LIFE_MAP_THINKING,
    LIFE_THREAD_KEEPING_THINKING,
    MEMORY_PROCESSING_THINKING,
    MODEL_PRICES,
    MOVE_OUTCOME_KEEPING_THINKING,
    OBSERVATION_THINKING,
    PATTERN_THINKING,
    PERSONAL_STICKER_KEEPING_THINKING,
    PHOTO_THINKING,
    PORTRAIT_THINKING,
    REFLECT_STAGE_PLANNER_THINKING,
    RESPONSE_THINKING,
    SAFEGUARD_THINKING,
    STEP_CHECK_THINKING,
    UNDERSTAND_STAGE_PLANNER_THINKING,
    UNDERSTANDING_THINKING,
)

CURRENT_MODEL = "deepseek/deepseek-v4.1-flash-1017"
PRO_MODEL = "deepseek/deepseek-v4-pro-0813"
CLAUDE_MODELS = [
    "anthropic/claude-haiku-5.5",
    "anthropic/claude-sonnet-5.5",
    "anthropic/claude-opus-5.5",
    "anthropic/claude-fable-5.2",
]

SONNET = "anthropic/claude-sonnet-5.5"
STARTS_ON_SONNET = {JOURNEY_CHECK_MODEL.key}

THINKING_CALLS: list[Setting[bool]] = [
    UNDERSTANDING_THINKING,
    CASUAL_PLANNER_THINKING,
    UNDERSTAND_STAGE_PLANNER_THINKING,
    REFLECT_STAGE_PLANNER_THINKING,
    ACT_STAGE_PLANNER_THINKING,
    STEP_CHECK_THINKING,
    JOURNEY_CHECK_THINKING,
    SAFEGUARD_THINKING,
    MEMORY_PROCESSING_THINKING,
    LIFE_MAP_THINKING,
    LIFE_THREAD_KEEPING_THINKING,
    OBSERVATION_THINKING,
    PATTERN_THINKING,
    FORMULATION_THINKING,
    FORMULATION_AT_ONCE_THINKING,
    PORTRAIT_THINKING,
    CURIOSITY_KEEPING_THINKING,
    JOURNEY_JUDGING_THINKING,
    MOVE_OUTCOME_KEEPING_THINKING,
    CHECK_IN_THINKING,
]

NOT_THINKING_CALLS: list[Setting[bool]] = [
    RESPONSE_THINKING,
    CONVERSATION_DIRECTOR_THINKING,
    GAP_MATCH_THINKING,
    PERSONAL_STICKER_KEEPING_THINKING,
    PHOTO_THINKING,
    JOURNEY_FOLLOW_UP_THINKING,
    KNOWLEDGE_FIT_CHECK_THINKING,
]


def test_the_deepseek_and_claude_models_are_the_ones_to_pick(
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings[AVAILABLE_MODELS.key] == [
        CURRENT_MODEL,
        PRO_MODEL,
        *CLAUDE_MODELS,
    ]


def test_every_model_to_pick_has_a_price(seeded_settings: dict[str, Any]) -> None:
    assert set(seeded_settings[MODEL_PRICES.key]) == set(
        seeded_settings[AVAILABLE_MODELS.key]
    )


@pytest.mark.parametrize(
    "service", CORE_SERVICES, ids=lambda service: service.model_key
)
def test_every_call_starts_on_the_current_model_but_the_journey_check(
    service: Any, seeded_settings: dict[str, Any]
) -> None:
    expected = SONNET if service.model_key in STARTS_ON_SONNET else CURRENT_MODEL
    assert seeded_settings[service.model_key] == expected


@pytest.mark.parametrize("setting", THINKING_CALLS, ids=lambda setting: setting.key)
def test_calls_that_make_judgments_start_with_thinking_on(
    setting: Setting[bool], seeded_settings: dict[str, Any]
) -> None:
    assert seeded_settings[setting.key] is True


@pytest.mark.parametrize("setting", NOT_THINKING_CALLS, ids=lambda setting: setting.key)
def test_other_calls_start_with_thinking_off(
    setting: Setting[bool], seeded_settings: dict[str, Any]
) -> None:
    assert seeded_settings[setting.key] is False


def test_every_core_service_has_a_thinking_setting() -> None:
    assert len(THINKING_CALLS + NOT_THINKING_CALLS) == len(CORE_SERVICES)
    assert {setting.key for setting in THINKING_CALLS + NOT_THINKING_CALLS} == {
        service.thinking_key for service in CORE_SERVICES
    }
