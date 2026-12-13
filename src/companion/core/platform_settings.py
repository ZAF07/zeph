from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import Any

from companion.core.errors import InvalidError
from companion.core.models import (
    CheckInFrequency,
    PlatformSettings,
    Setting,
    StoredSetting,
    User,
)
from companion.core.ports import Clock, PlatformSettingsRepository

HELPLINES_PLACEHOLDER = "{helplines}"
FEATURES_PLACEHOLDER = "{features}"
DASHBOARD_URL_PLACEHOLDER = "{dashboard_url}"
CONFIRMATION_WORD_PLACEHOLDER = "{word}"


def read_text(value: Any) -> str:
    """Read a stored text setting.

    Args:
        value: The stored value.

    Returns:
        The text.

    Raises:
        TypeError: If the value is not text.
    """
    if not isinstance(value, str):
        raise TypeError(f"Expected text, got {value!r}.")
    return value


def read_whole_number(value: Any) -> int:
    """Read a stored whole-number setting.

    Args:
        value: The stored value.

    Returns:
        The whole number.

    Raises:
        TypeError: If the value is not a whole number.
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"Expected a whole number, got {value!r}.")
    return value


def read_number(value: Any) -> float:
    """Read a stored number setting, whole or not.

    Args:
        value: The stored value.

    Returns:
        The number.

    Raises:
        TypeError: If the value is not a number.
    """
    if not isinstance(value, int | float) or isinstance(value, bool):
        raise TypeError(f"Expected a number, got {value!r}.")
    return float(value)


def read_minutes(value: Any) -> timedelta:
    """Read a stored setting that holds a number of minutes.

    Args:
        value: The stored value.

    Returns:
        That many minutes.
    """
    return timedelta(minutes=read_whole_number(value))


def read_hours(value: Any) -> timedelta:
    """Read a stored setting that holds a number of hours.

    Args:
        value: The stored value.

    Returns:
        That many hours.
    """
    return timedelta(hours=read_whole_number(value))


def read_days(value: Any) -> timedelta:
    """Read a stored setting that holds a number of days.

    Args:
        value: The stored value.

    Returns:
        That many days.
    """
    return timedelta(days=read_whole_number(value))


def read_text_list(value: Any) -> list[str]:
    """Read a stored setting that holds a list of texts.

    Args:
        value: The stored value.

    Returns:
        The texts.

    Raises:
        TypeError: If the value is not a list of texts.
    """
    if not isinstance(value, list):
        raise TypeError(f"Expected a list, got {value!r}.")
    return [read_text(item) for item in value]


def read_on_off(value: Any) -> bool:
    """Read a stored on/off setting.

    Args:
        value: The stored value.

    Returns:
        True if it is on.

    Raises:
        TypeError: If the value is not true or false.
    """
    if not isinstance(value, bool):
        raise TypeError(f"Expected true or false, got {value!r}.")
    return value


def read_check_in_gaps(value: Any) -> dict[CheckInFrequency, timedelta]:
    """Read the fewest hours between two Check-ins, for each frequency.

    Args:
        value: The stored value: hours by frequency, e.g. {"weekly": 168}.

    Returns:
        The gap for each frequency.

    Raises:
        TypeError: If the value is not a mapping of hours.
        KeyError: If a frequency is missing.
    """
    if not isinstance(value, dict):
        raise TypeError(f"Expected hours by frequency, got {value!r}.")
    return {
        frequency: read_hours(value[frequency.value]) for frequency in CheckInFrequency
    }


def is_hours_by_frequency(value: Any, minimum: int, maximum: int) -> bool:
    """Tell whether a value gives every frequency, and only those, its hours.

    Args:
        value: The value to check, e.g. {"weekly": 168, ...}.
        minimum: The fewest hours allowed.
        maximum: The most hours allowed.

    Returns:
        True if each frequency has a whole number of hours in the range.
    """
    if not isinstance(value, dict):
        return False
    if set(value) != {frequency.value for frequency in CheckInFrequency}:
        return False
    return all(
        isinstance(hours, int)
        and not isinstance(hours, bool)
        and minimum <= hours <= maximum
        for hours in value.values()
    )


CONNECTION_TOKEN_TTL = Setting("connection_token_ttl_minutes", read_minutes)
WELCOME_MESSAGE = Setting("welcome_message", read_text)
CONNECTION_TOKEN_INVALID_REPLY = Setting("connection_token_invalid_reply", read_text)
TELEGRAM_CONNECTED_ELSEWHERE_REPLY = Setting(
    "telegram_connected_elsewhere_reply", read_text
)
ONBOARDING_UNFINISHED_REPLY = Setting("onboarding_unfinished_reply", read_text)
UNKNOWN_TELEGRAM_USER_REPLY = Setting("unknown_telegram_user_reply", read_text)
REPLY_FAILED_MESSAGES = Setting("reply_failed_messages", read_text_list)
MODEL_RETRY_COUNT = Setting("model_retry_count", read_whole_number)
UNSUPPORTED_MESSAGE_REPLY = Setting("unsupported_message_reply", read_text)
STICKER_ADDING_SUMMARY_REPLY = Setting("sticker_adding_summary_reply", read_text)
STICKER_ADDING_QUIET_GAP = Setting("sticker_adding_quiet_gap_minutes", read_minutes)
ONBOARDING_REASON_CHOICES = Setting("onboarding_reason_choices", read_text_list)
CONVERSATION_QUIET_GAP = Setting("conversation_quiet_gap_minutes", read_minutes)
MESSAGE_WAIT_SECONDS = Setting("message_wait_seconds", read_whole_number)
MESSAGE_WAIT_FINISHED_SECONDS = Setting(
    "message_wait_finished_seconds", read_whole_number
)
MESSAGE_WAIT_TRAILING_SECONDS = Setting(
    "message_wait_trailing_seconds", read_whole_number
)
MESSAGE_WAIT_CAP_SECONDS = Setting("message_wait_cap_seconds", read_whole_number)
MESSAGE_WAIT_LONG_TEXT_WORDS = Setting(
    "message_wait_long_text_words", read_whole_number
)
MESSAGE_WAIT_TRAILING_WORDS = Setting("message_wait_trailing_words", read_text_list)
MESSAGE_WAITS = (
    MESSAGE_WAIT_FINISHED_SECONDS,
    MESSAGE_WAIT_TRAILING_SECONDS,
    MESSAGE_WAIT_SECONDS,
)
TYPING_REPEAT_SECONDS = Setting("typing_repeat_seconds", read_whole_number)
MESSAGE_RETENTION_DAYS = Setting("message_retention_days", read_whole_number)
RECENT_MESSAGES_HOURS = Setting("recent_messages_hours", read_whole_number)
RECENT_MESSAGES_CAP = Setting("recent_messages_cap", read_whole_number)
TYPING_SECONDS_PER_CHARACTER = Setting("typing_seconds_per_character", read_number)
MIN_TYPING_SECONDS = Setting("min_typing_seconds", read_number)
MAX_TYPING_SECONDS = Setting("max_typing_seconds", read_number)
AVAILABLE_MODELS = Setting("available_models", read_text_list)
MODELS_THAT_CANNOT_THINK = Setting("models_that_cannot_think", read_text_list)
MODELS_THAT_ALWAYS_THINK = Setting("models_that_always_think", read_text_list)
RESPONSE_MODEL = Setting("response_model", read_text)
RESPONSE_THINKING = Setting("response_thinking", read_on_off)
PERSONA = Setting("persona", read_text)
PERSONA_OUTLOOK = Setting("persona_outlook", read_text)
RESPONSE_PROMPT = Setting("response_prompt", read_text)
PHOTO_MODEL = Setting("photo_model", read_text)
PHOTO_THINKING = Setting("photo_thinking", read_on_off)
PHOTO_DESCRIPTION_PROMPT = Setting("photo_description_prompt", read_text)
ASK_ABOUT_PHOTO_TOOL_DESCRIPTION = Setting(
    "ask_about_photo_tool_description", read_text
)
SEND_PHOTO_TOOL_DESCRIPTION = Setting("send_photo_tool_description", read_text)
PHOTO_NOT_VIEWED_NOTE = Setting("photo_not_viewed_note", read_text)
PHOTO_VIEWING_OFF_NOTE = Setting("photo_viewing_off_note", read_text)
PHOTO_RETRY_COUNT = Setting("photo_retry_count", read_whole_number)
PHOTO_ALBUM_MAX_PHOTOS = Setting("photo_album_max_photos", read_whole_number)
SAFEGUARD_MODEL = Setting("safeguard_model", read_text)
SAFEGUARD_THINKING = Setting("safeguard_thinking", read_on_off)
SAFEGUARD_PROMPT = Setting("safeguard_prompt", read_text)
CRISIS_REPLY = Setting("crisis_reply", read_text)
MEMORY_PROCESSING_MODEL = Setting("memory_processing_model", read_text)
MEMORY_PROCESSING_THINKING = Setting("memory_processing_thinking", read_on_off)
MEMORY_PROCESSING_PROMPT = Setting("memory_processing_prompt", read_text)
UNDERSTANDING_MODEL = Setting("understanding_model", read_text)
UNDERSTANDING_THINKING = Setting("understanding_thinking", read_on_off)
UNDERSTANDING_PROMPT = Setting("understanding_prompt", read_text)
CONVERSATION_DIRECTOR_MODEL = Setting("conversation_director_model", read_text)
CONVERSATION_DIRECTOR_THINKING = Setting("conversation_director_thinking", read_on_off)
CONVERSATION_DIRECTOR_PROMPT = Setting("conversation_director_prompt", read_text)
GAP_MATCH_MODEL = Setting("gap_match_model", read_text)
GAP_MATCH_THINKING = Setting("gap_match_thinking", read_on_off)
GAP_MATCH_PROMPT = Setting("gap_match_prompt", read_text)
GAP_MATCH_CLOSENESS_PERCENT = Setting("gap_match_closeness_percent", read_whole_number)
JOURNEY_DRIFT_LIMIT = Setting("journey_drift_limit", read_whole_number)
JOURNEY_REST_AFTER_BRUSH_OFFS = Setting("journey_rest_after_brush_offs_days", read_days)
CASUAL_PLANNER_MODEL = Setting("casual_planner_model", read_text)
CASUAL_PLANNER_THINKING = Setting("casual_planner_thinking", read_on_off)
CASUAL_PLANNER_PROMPT = Setting("casual_planner_prompt", read_text)
UNDERSTAND_STAGE_PLANNER_MODEL = Setting("understand_stage_planner_model", read_text)
UNDERSTAND_STAGE_PLANNER_THINKING = Setting(
    "understand_stage_planner_thinking", read_on_off
)
UNDERSTAND_STAGE_PLANNER_PROMPT = Setting("understand_stage_planner_prompt", read_text)
UNDERSTAND_GET_CONTEXT_MOVES = Setting("understand_get_context_moves", read_text_list)
UNDERSTAND_SHARE_MOVES = Setting("understand_share_moves", read_text_list)
UNDERSTAND_EXPLORE_TOGETHER_MOVES = Setting(
    "understand_explore_together_moves", read_text_list
)
UNDERSTAND_AWARE_MOVES = Setting("understand_aware_moves", read_text_list)
REFLECT_STAGE_PLANNER_MODEL = Setting("reflect_stage_planner_model", read_text)
REFLECT_STAGE_PLANNER_THINKING = Setting("reflect_stage_planner_thinking", read_on_off)
REFLECT_STAGE_PLANNER_PROMPT = Setting("reflect_stage_planner_prompt", read_text)
REFLECT_STAGE_MOVES = Setting("reflect_stage_moves", read_text_list)
ACT_STAGE_PLANNER_MODEL = Setting("act_stage_planner_model", read_text)
ACT_STAGE_PLANNER_THINKING = Setting("act_stage_planner_thinking", read_on_off)
ACT_STAGE_PLANNER_PROMPT = Setting("act_stage_planner_prompt", read_text)
ACT_STAGE_MOVES = Setting("act_stage_moves", read_text_list)
STEP_CHECK_MODEL = Setting("step_check_model", read_text)
STEP_CHECK_THINKING = Setting("step_check_thinking", read_on_off)
STEP_CHECK_PROMPT = Setting("step_check_prompt", read_text)
JOURNEY_CHECK_MODEL = Setting("journey_check_model", read_text)
JOURNEY_CHECK_THINKING = Setting("journey_check_thinking", read_on_off)
JOURNEY_CHECK_PROMPT = Setting("journey_check_prompt", read_text)
REPLY_ASK_WHY_NOTE = Setting("reply_ask_why_note", read_text)
SHARED_PHOTOS_MEMORY_DESCRIPTION = Setting(
    "shared_photos_memory_description", read_text
)
REPLY_MEMORY_INTRO = Setting("reply_memory_intro", read_text)
RECENT_CONVERSATION_SUMMARIES = Setting(
    "recent_conversation_summaries", read_whole_number
)
OLDER_SUMMARIES_PER_REPLY = Setting("older_summaries_per_reply", read_whole_number)
OLDER_SUMMARIES_CLOSENESS_PERCENT = Setting(
    "older_summaries_closeness_percent", read_whole_number
)
LIFE_THREADS_PER_REPLY = Setting("life_threads_per_reply", read_whole_number)
LIFE_THREADS_TEXTS_TO_SEARCH = Setting(
    "life_threads_texts_to_search", read_whole_number
)
LIFE_THREADS_CLOSENESS_PERCENT = Setting(
    "life_threads_closeness_percent", read_whole_number
)
MOVE_OUTCOMES_PER_UNDERSTANDING = Setting(
    "move_outcomes_per_understanding", read_whole_number
)
MOVE_OUTCOMES_CLOSENESS_PERCENT = Setting(
    "move_outcomes_closeness_percent", read_whole_number
)
LIFE_THREAD_BRUSHED_OFF_WAIT = Setting("life_thread_brushed_off_wait_days", read_days)
LIFE_THREAD_KEEPING_MODEL = Setting("life_thread_keeping_model", read_text)
LIFE_THREAD_KEEPING_THINKING = Setting("life_thread_keeping_thinking", read_on_off)
LIFE_THREAD_KEEPING_PROMPT = Setting("life_thread_keeping_prompt", read_text)
LIFE_MAP_MODEL = Setting("life_map_model", read_text)
LIFE_MAP_THINKING = Setting("life_map_thinking", read_on_off)
LIFE_MAP_PROMPT = Setting("life_map_prompt", read_text)
OBSERVATION_MODEL = Setting("observation_model", read_text)
OBSERVATION_THINKING = Setting("observation_thinking", read_on_off)
OBSERVATION_PROMPT = Setting("observation_prompt", read_text)
PATTERN_MODEL = Setting("pattern_model", read_text)
PATTERN_THINKING = Setting("pattern_thinking", read_on_off)
PATTERN_PROMPT = Setting("pattern_prompt", read_text)
PATTERN_FADE = Setting("pattern_fade_days", read_days)
FORMULATION_MODEL = Setting("formulation_model", read_text)
FORMULATION_THINKING = Setting("formulation_thinking", read_on_off)
FORMULATION_PROMPT = Setting("formulation_prompt", read_text)
FORMULATION_AT_ONCE_MODEL = Setting("formulation_at_once_model", read_text)
FORMULATION_AT_ONCE_THINKING = Setting("formulation_at_once_thinking", read_on_off)
FORMULATION_AT_ONCE_PROMPT = Setting("formulation_at_once_prompt", read_text)
FORMULATION_CALLS_PER_CONVERSATION_END = Setting(
    "formulation_calls_per_conversation_end", read_whole_number
)
FORMULATION_KNOWLEDGE_ENTRIES = Setting(
    "formulation_knowledge_entries", read_whole_number
)
FORMULATIONS_OPEN_PER_PATTERN = Setting(
    "formulations_open_per_pattern", read_whole_number
)
CURIOSITIES_PER_CONVERSATION = Setting(
    "curiosities_per_conversation", read_whole_number
)
CURIOSITIES_WAITING_LIMIT = Setting("curiosities_waiting_limit", read_whole_number)
CURIOSITY_ASK_BY = Setting("curiosity_ask_by_days", read_days)
CURIOSITIES_PER_REPLY = Setting("curiosities_per_reply", read_whole_number)
CURIOSITY_HELD_WHEN_ASKING_WHY = Setting("curiosity_held_when_asking_why", read_on_off)
FOLLOW_UPS_PER_CONVERSATION = Setting("follow_ups_per_conversation", read_whole_number)
CURIOSITY_BRUSH_OFFS_TO_BACK_OFF = Setting(
    "curiosity_brush_offs_to_back_off", read_whole_number
)
LIFE_MAP_CHATS_TO_WAIT = Setting("life_map_chats_to_wait", read_whole_number)
CURIOSITY_CHECK_INS_PER_WEEK = Setting(
    "curiosity_check_ins_per_week", read_whole_number
)
CURIOSITY_KEEPING_MODEL = Setting("curiosity_keeping_model", read_text)
CURIOSITY_KEEPING_THINKING = Setting("curiosity_keeping_thinking", read_on_off)
CURIOSITY_KEEPING_PROMPT = Setting("curiosity_keeping_prompt", read_text)
JOURNEY_JUDGING_MODEL = Setting("journey_judging_model", read_text)
JOURNEY_JUDGING_THINKING = Setting("journey_judging_thinking", read_on_off)
JOURNEY_JUDGING_PROMPT = Setting("journey_judging_prompt", read_text)
JOURNEY_FOLLOW_UP_MODEL = Setting("journey_follow_up_model", read_text)
JOURNEY_FOLLOW_UP_THINKING = Setting("journey_follow_up_thinking", read_on_off)
JOURNEY_FOLLOW_UP_PROMPT = Setting("journey_follow_up_prompt", read_text)
PROMISED_TOPIC_FOLLOW_UP_PROMPT = Setting("promised_topic_follow_up_prompt", read_text)
JOURNEY_FOLLOW_UP_CHECK_IN_WINDOW = Setting(
    "journey_follow_up_check_in_window_hours", read_hours
)
JOURNEYS_ACTIVE_AT_ONCE = Setting("journeys_active_at_once", read_whole_number)
JOURNEY_ASKS_PER_WEEK = Setting("journey_asks_per_week", read_whole_number)
JOURNEY_PAUSE_AFTER_NO = Setting("journey_pause_after_no_days", read_days)
JOURNEY_ORIGINS_CLOSENESS_PERCENT = Setting(
    "journey_origins_closeness_percent", read_whole_number
)
JOURNEY_REVIEW_AFTER = Setting("journey_review_after_days", read_days)
JOURNEY_EVIDENCE_CONTEXT_MESSAGES = Setting(
    "journey_evidence_context_messages", read_whole_number
)
EXIT_CRITERIA_GET_CONTEXT = Setting("exit_criteria_get_context", read_text)
EXIT_CRITERIA_SHARE = Setting("exit_criteria_share", read_text)
EXIT_CRITERIA_EXPLORE_TOGETHER = Setting("exit_criteria_explore_together", read_text)
EXIT_CRITERIA_AWARE = Setting("exit_criteria_aware", read_text)
EXIT_CRITERIA_MEANING = Setting("exit_criteria_meaning", read_text)
EXIT_CRITERIA_ORIGINS = Setting("exit_criteria_origins", read_text)
EXIT_CRITERIA_COSTS_AND_GAINS = Setting("exit_criteria_costs_and_gains", read_text)
EXIT_CRITERIA_LINKS = Setting("exit_criteria_links", read_text)
EXIT_CRITERIA_WHAT_I_SEE_NOW = Setting("exit_criteria_what_i_see_now", read_text)
EXIT_CRITERIA_CHOOSE_A_CHANGE = Setting("exit_criteria_choose_a_change", read_text)
EXIT_CRITERIA_PICK_A_PRACTICE = Setting("exit_criteria_pick_a_practice", read_text)
EXIT_CRITERIA_PLAN = Setting("exit_criteria_plan", read_text)
EXIT_CRITERIA_TRY_AND_FOLLOW_UP = Setting("exit_criteria_try_and_follow_up", read_text)
EXIT_CRITERIA_REVIEW = Setting("exit_criteria_review", read_text)
INVITATION_LINES_ACT_NO_FORMULATION = Setting(
    "invitation_lines_act_no_formulation", read_text_list
)
INVITATION_LINES_ACT_OPEN_FORMULATIONS = Setting(
    "invitation_lines_act_open_formulations", read_text_list
)
INVITATION_LINES_START_REFLECT = Setting(
    "invitation_lines_start_reflect", read_text_list
)
INVITATION_LINES_START_ACT = Setting("invitation_lines_start_act", read_text_list)
INVITATION_LINES_FOLLOW_UP_TIME = Setting(
    "invitation_lines_follow_up_time", read_text_list
)
MOVE_OUTCOME_KEEPING_MODEL = Setting("move_outcome_keeping_model", read_text)
MOVE_OUTCOME_KEEPING_THINKING = Setting("move_outcome_keeping_thinking", read_on_off)
MOVE_OUTCOME_KEEPING_PROMPT = Setting("move_outcome_keeping_prompt", read_text)
CURIOSITY_WAIT_AGAIN = Setting("curiosity_wait_again_days", read_days)
CURIOSITY_WAIT_AGAIN_GENTLE = Setting("curiosity_wait_again_days_gentle", read_days)
CURIOSITY_WAIT_AGAIN_DIRECT = Setting("curiosity_wait_again_days_direct", read_days)
PORTRAIT_MODEL = Setting("portrait_model", read_text)
PORTRAIT_THINKING = Setting("portrait_thinking", read_on_off)
PORTRAIT_PROMPT = Setting("portrait_prompt", read_text)
KNOWLEDGE_ENTRIES_PER_REPLY = Setting("knowledge_entries_per_reply", read_whole_number)
KNOWLEDGE_CLOSENESS_PERCENT = Setting("knowledge_closeness_percent", read_whole_number)
KNOWLEDGE_CARDS_TRIM_PAST = Setting("knowledge_cards_trim_past", read_whole_number)
KNOWLEDGE_FIT_CHECK_MODEL = Setting("knowledge_fit_check_model", read_text)
KNOWLEDGE_FIT_CHECK_THINKING = Setting("knowledge_fit_check_thinking", read_on_off)
KNOWLEDGE_FIT_CHECK_PROMPT = Setting("knowledge_fit_check_prompt", read_text)
REPLY_KNOWLEDGE_INTRO = Setting("reply_knowledge_intro", read_text)
DAILY_MESSAGE_LIMIT = Setting("daily_message_limit", read_whole_number)
DAILY_LIMIT_REPLY = Setting("daily_limit_reply", read_text)
WEB_SEARCH_DAILY_LIMIT = Setting("web_search_daily_limit", read_whole_number)
WEB_SEARCH_TOOL_DESCRIPTION = Setting("web_search_tool_description", read_text)
PAGE_FETCH_TOOL_DESCRIPTION = Setting("page_fetch_tool_description", read_text)
WEB_RESULT_SOURCE_REMINDER = Setting("web_result_source_reminder", read_text)
REPLY_WEB_SEARCH_INSTRUCTIONS = Setting("reply_web_search_instructions", read_text)
REPLY_WEB_SEARCH_LIMIT_NOTE = Setting("reply_web_search_limit_note", read_text)
REPLY_SETTINGS_INSTRUCTIONS = Setting("reply_settings_instructions", read_text)
REPLY_DELETE_DATA_INSTRUCTIONS = Setting("reply_delete_data_instructions", read_text)
REPLY_FEATURES_UNAVAILABLE_NOTE = Setting("reply_features_unavailable_note", read_text)
DATA_DELETION_CONFIRMATION_WORD = Setting("data_deletion_confirmation_word", read_text)
DATA_DELETED_REPLY = Setting("data_deleted_reply", read_text)
DATA_DELETION_STARTED_NOTE = Setting("data_deletion_started_note", read_text)
REPLY_DATA_DELETION_CANCELLED_NOTE = Setting(
    "reply_data_deletion_cancelled_note", read_text
)
REPLY_DATA_DELETION_WORD_NOT_ALONE_NOTE = Setting(
    "reply_data_deletion_word_not_alone_note", read_text
)
ONBOARDING_NAME_MEMORY_CATEGORY = Setting("onboarding_name_memory_category", read_text)
ONBOARDING_REASONS_MEMORY_CATEGORY = Setting(
    "onboarding_reasons_memory_category", read_text
)
HOME_GOALS_MEMORY_CATEGORY = Setting("home_goals_memory_category", read_text)
STICKER_TOOL_DESCRIPTION = Setting("sticker_tool_description", read_text)
PERSONAL_STICKER_KEEPING_MODEL = Setting("personal_sticker_keeping_model", read_text)
PERSONAL_STICKER_KEEPING_THINKING = Setting(
    "personal_sticker_keeping_thinking", read_on_off
)
PERSONAL_STICKER_KEEPING_PROMPT = Setting("personal_sticker_keeping_prompt", read_text)
PERSONAL_STICKERS_LIMIT = Setting("personal_stickers_limit", read_whole_number)
CHECK_IN_MODEL = Setting("check_in_model", read_text)
CHECK_IN_THINKING = Setting("check_in_thinking", read_on_off)
CHECK_IN_PROMPT = Setting("check_in_prompt", read_text)
CHECK_IN_IGNORE_THRESHOLD = Setting("check_in_ignore_threshold", read_whole_number)
CHECK_IN_FEWER_MESSAGE = Setting("check_in_fewer_message", read_text)
CHECK_IN_GAPS = Setting("check_in_hours_between", read_check_in_gaps)
CHECK_IN_REPLY_WINDOW = Setting("check_in_reply_window_hours", read_hours)


@dataclass(frozen=True)
class ModelPrice:
    """What one model costs in SGD per 1,000,000 tokens.

    Attributes:
        model: The model's name, e.g. "deepseek/deepseek-v4.1-flash-1017".
        sgd_in: SGD per 1,000,000 tokens it reads.
        sgd_out: SGD per 1,000,000 tokens it writes.
    """

    model: str
    sgd_in: float
    sgd_out: float


def read_model_prices(value: Any) -> dict[str, ModelPrice]:
    """Read the stored Model Prices.

    Args:
        value: The stored value: SGD in and out by model, e.g.
            {"deepseek/deepseek-v4.1-flash-1017": {"in": 0.38, "out": 1.54}}.

    Returns:
        Each priced model's price, by name.

    Raises:
        TypeError: If the value is not prices by model.
    """
    if not isinstance(value, dict):
        raise TypeError(f"Expected prices by model, got {value!r}.")
    return {
        model: ModelPrice(model, read_number(price["in"]), read_number(price["out"]))
        for model, price in value.items()
    }


MODEL_PRICES = Setting("model_prices", read_model_prices)
EVAL_RUN_TOKEN_LIMIT = Setting("eval_run_token_limit", read_whole_number)


class SettingKind(StrEnum):
    """What kind of value a setting holds, which decides how it is checked."""

    TEXT = "text"
    WHOLE_NUMBER = "whole_number"
    MODEL = "model"
    ON_OFF = "on_off"
    HOURS_BY_FREQUENCY = "hours_by_frequency"
    TEXT_LIST = "text_list"
    TEXT_LINES = "text_lines"


@dataclass(frozen=True)
class RequiredPlaceholder:
    """A placeholder a text setting must keep.

    Attributes:
        text: The placeholder, e.g. "{helplines}".
        meaning: What it stands for, as Admins are told when it is missing.
    """

    text: str
    meaning: str


@dataclass(frozen=True)
class EditableSetting:
    """A platform setting Admins may change, and the rule its value must meet.

    Attributes:
        key: The setting's key.
        label: The setting's name, as Admins see it.
        kind: What kind of value it holds.
        hint: One or two sentences shown under its label: what it is, what
            it serves, and which step reads it and when.
        minimum: The smallest allowed whole number, or number of hours for
            each frequency.
        maximum: The largest allowed whole number, or number of hours for
            each frequency.
        max_length: The longest allowed text.
        required_placeholders: The placeholders the text must keep.
    """

    key: str
    label: str
    kind: SettingKind
    hint: str
    minimum: int = 0
    maximum: int = 0
    max_length: int = 20_000
    required_placeholders: tuple[RequiredPlaceholder, ...] = ()


@dataclass(frozen=True)
class ExtraPromptGroup:
    """A named group of extra prompts on a core service's card.

    Attributes:
        name: The group's name, as Admins see it.
        keys: The text settings in the group, in order.
    """

    name: str
    keys: tuple[str, ...]


@dataclass(frozen=True)
class CoreService:
    """A core service whose prompt and model Admins can change.

    Attributes:
        name: The service's name, as Admins see it.
        runs_when: When the service runs.
        description: What the service does.
        prompt_key: The setting holding its prompt.
        model_key: The setting holding the model it uses.
        thinking_key: The setting holding whether that model thinks first.
        extra_prompt_keys: Other text settings shown with its prompt, e.g.
            a tool description it uses.
        extra_prompt_groups: Other text settings shown with its prompt in
            named groups.
        limit_keys: Whole-number settings that limit what it is given,
            shown with its model and thinking switch.
    """

    name: str
    runs_when: str
    description: str
    prompt_key: str
    model_key: str
    thinking_key: str
    extra_prompt_keys: tuple[str, ...] = ()
    extra_prompt_groups: tuple[ExtraPromptGroup, ...] = ()
    limit_keys: tuple[str, ...] = ()


MODEL_HINT = (
    "Which model this step calls. A larger model is slower and costs more per Message."
)
THINKING_HINT = (
    "Lets the model reason before it answers. Slower, and better on steps that decide."
)

EDITABLE_SETTINGS: tuple[EditableSetting, ...] = (
    EditableSetting(
        PERSONA.key,
        "Voice",
        SettingKind.TEXT,
        hint=(
            "How Zeph speaks: its tone, values and boundaries. The Reply reads this "
            "before every message, and so does a Check-in sent on its own."
        ),
    ),
    EditableSetting(
        PERSONA_OUTLOOK.key,
        "Outlook",
        SettingKind.TEXT,
        hint=(
            "How Zeph sees people and what helps them grow, in plain prose. Zeph "
            "forms its Read of each User from this before every reply."
        ),
    ),
    EditableSetting(
        SAFEGUARD_PROMPT.key,
        "Safeguard prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Safeguard what counts as a crisis. The Safeguard reads each "
            "text as it arrives, before any reply is written."
        ),
    ),
    EditableSetting(
        SAFEGUARD_MODEL.key,
        "Safeguard model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        SAFEGUARD_THINKING.key,
        "Safeguard thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        CRISIS_REPLY.key,
        "Crisis Reply",
        SettingKind.TEXT,
        max_length=4_000,
        required_placeholders=(
            RequiredPlaceholder(HELPLINES_PLACEHOLDER, "where the Helplines go"),
        ),
        hint=(
            "Sent at once, instead of a normal reply, when the Safeguard finds a "
            "crisis. {helplines} becomes the Helplines for the User’s country."
        ),
    ),
    EditableSetting(
        RESPONSE_PROMPT.key,
        "Response composition prompt",
        SettingKind.TEXT,
        hint=(
            "The Reply’s own instructions for writing Zeph’s texts. Combined with the "
            "Persona and the priority order on every reply."
        ),
    ),
    EditableSetting(
        RESPONSE_MODEL.key,
        "Response composition model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        RESPONSE_THINKING.key,
        "Response composition thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        STICKER_TOOL_DESCRIPTION.key,
        "send_sticker tool description",
        SettingKind.TEXT,
        max_length=4_000,
        hint=(
            "Tells the Reply when to use the send_sticker tool. Offered on every reply "
            "while Stickers works for the User."
        ),
    ),
    EditableSetting(
        WEB_SEARCH_TOOL_DESCRIPTION.key,
        "web_search tool description",
        SettingKind.TEXT,
        max_length=4_000,
        hint=(
            "Tells the Reply when to use the web_search tool. Offered on every reply "
            "while Web Search works for the User."
        ),
    ),
    EditableSetting(
        PAGE_FETCH_TOOL_DESCRIPTION.key,
        "fetch_page tool description",
        SettingKind.TEXT,
        max_length=4_000,
        hint=(
            "Tells the Reply when to use the fetch_page tool to read a web page. "
            "Offered together with web_search."
        ),
    ),
    EditableSetting(
        REPLY_WEB_SEARCH_INSTRUCTIONS.key,
        "Web search instructions",
        SettingKind.TEXT,
        max_length=4_000,
        hint="Added to the reply instructions when web search is offered.",
    ),
    EditableSetting(
        REPLY_WEB_SEARCH_LIMIT_NOTE.key,
        "Web Search Limit reached note",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "Used instead of the web search instructions once the User has reached "
            "their Web Search Limit for the day."
        ),
    ),
    EditableSetting(
        WEB_RESULT_SOURCE_REMINDER.key,
        "Web source reminder",
        SettingKind.TEXT,
        max_length=2_000,
        hint="Put at the end of every web search result and page the reply reads.",
    ),
    EditableSetting(
        REPLY_SETTINGS_INSTRUCTIONS.key,
        "Settings in Chat instructions",
        SettingKind.TEXT,
        max_length=4_000,
        hint=(
            "Added to the reply instructions, so the reply can change the User’s "
            "settings when they ask in chat."
        ),
    ),
    EditableSetting(
        REPLY_DELETE_DATA_INSTRUCTIONS.key,
        "Delete data instructions",
        SettingKind.TEXT,
        max_length=4_000,
        hint=(
            "Used instead of the Settings in Chat instructions when Settings in Chat "
            "doesn’t work for the User."
        ),
    ),
    EditableSetting(
        DATA_DELETION_STARTED_NOTE.key,
        "Data deletion started note",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "What the reply is told once the User asks in chat to delete their data, "
            "so it can explain and ask for the confirmation word."
        ),
        required_placeholders=(
            RequiredPlaceholder(CONFIRMATION_WORD_PLACEHOLDER, "the confirmation word"),
        ),
    ),
    EditableSetting(
        REPLY_DATA_DELETION_CANCELLED_NOTE.key,
        "Data deletion cancelled note",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "Added when the User’s message cancelled their request to delete their "
            "data."
        ),
    ),
    EditableSetting(
        REPLY_DATA_DELETION_WORD_NOT_ALONE_NOTE.key,
        "Data deletion word-not-alone note",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "Added instead when the User sent the confirmation word together with "
            "other texts in one Message, so it didn’t count."
        ),
    ),
    EditableSetting(
        REPLY_MEMORY_INTRO.key,
        "Memory intro",
        SettingKind.TEXT,
        max_length=2_000,
        hint="Put before the User Memory given to each reply.",
    ),
    EditableSetting(
        REPLY_KNOWLEDGE_INTRO.key,
        "Knowledge intro",
        SettingKind.TEXT,
        max_length=2_000,
        hint="Put before the knowledge entries given to each reply.",
    ),
    EditableSetting(
        REPLY_FEATURES_UNAVAILABLE_NOTE.key,
        "Features unavailable note",
        SettingKind.TEXT,
        max_length=2_000,
        required_placeholders=(
            RequiredPlaceholder(
                FEATURES_PLACEHOLDER,
                "the names of the Features that don’t work for them",
            ),
            RequiredPlaceholder(DASHBOARD_URL_PLACEHOLDER, "the link to the Dashboard"),
        ),
        hint=(
            "Added when a Feature doesn’t work for the User. {features} becomes those "
            "Features’ names and {dashboard_url} the Dashboard’s address."
        ),
    ),
    EditableSetting(
        MEMORY_PROCESSING_PROMPT.key,
        "Post-conversation processing prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the first Conversation-end step how to rewrite the day’s Day "
            "Summary and mood, change Memory Items and keep Shared Photos. Runs when a "
            "Conversation ends after the quiet gap."
        ),
    ),
    EditableSetting(
        MEMORY_PROCESSING_MODEL.key,
        "Post-conversation processing model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        MEMORY_PROCESSING_THINKING.key,
        "Post-conversation processing thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        UNDERSTANDING_PROMPT.key,
        "Understanding prompt",
        SettingKind.TEXT,
        hint=(
            "What the Understanding is told to read. It runs first on every Message, "
            "and its answer goes to the Casual Planner."
        ),
    ),
    EditableSetting(
        UNDERSTANDING_MODEL.key,
        "Understanding model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        UNDERSTANDING_THINKING.key,
        "Understanding thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        CONVERSATION_DIRECTOR_PROMPT.key,
        "Conversation Director prompt",
        SettingKind.TEXT,
        hint=(
            "How the Conversation Director picks what the next reply is for: "
            "Casual, or one Journey's stage. It runs after the Understanding, "
            "only when the User has a Journey it could pick."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        CONVERSATION_DIRECTOR_MODEL.key,
        "Conversation Director model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        CONVERSATION_DIRECTOR_THINKING.key,
        "Conversation Director thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        GAP_MATCH_PROMPT.key,
        "Gap Match prompt",
        SettingKind.TEXT,
        hint=(
            "How the Gap Match decides whether what the User just said fills "
            "a gap in one of their Journeys. It runs after a reply is sent, "
            "only when their words pass the Gap Match closeness bar."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        GAP_MATCH_MODEL.key,
        "Gap Match model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        GAP_MATCH_THINKING.key,
        "Gap Match thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        CASUAL_PLANNER_PROMPT.key,
        "Casual Planner prompt",
        SettingKind.TEXT,
        hint=(
            "How the Casual Planner weighs what a reply could do. It runs after the "
            "Understanding, and the Reply follows what it picks."
        ),
        max_length=60_000,
    ),
    EditableSetting(
        CASUAL_PLANNER_MODEL.key,
        "Casual Planner model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        CASUAL_PLANNER_THINKING.key,
        "Casual Planner thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        UNDERSTAND_STAGE_PLANNER_PROMPT.key,
        "Understand Stage Planner prompt",
        SettingKind.TEXT,
        hint=(
            "How the Understand Stage Planner plans a reply on one Understand "
            "Journey: the step aim, the Read about the possible reason, the Moves "
            "and Knowledge, and whether to check the step once the reply is sent."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        UNDERSTAND_STAGE_PLANNER_MODEL.key,
        "Understand Stage Planner model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        UNDERSTAND_STAGE_PLANNER_THINKING.key,
        "Understand Stage Planner thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        REFLECT_STAGE_PLANNER_PROMPT.key,
        "Reflect Stage Planner prompt",
        SettingKind.TEXT,
        hint=(
            "How the Reflect Stage Planner plans a reply on one Reflect Journey: "
            "the step aim, the Read, the Moves and concept Knowledge, and whether "
            "to check the step once the reply is sent."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        REFLECT_STAGE_PLANNER_MODEL.key,
        "Reflect Stage Planner model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        REFLECT_STAGE_PLANNER_THINKING.key,
        "Reflect Stage Planner thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        ACT_STAGE_PLANNER_PROMPT.key,
        "Act Stage Planner prompt",
        SettingKind.TEXT,
        hint=(
            "How the Act Stage Planner plans a reply on one Act Journey, or on "
            "an Act Tier User's Direct ask: the step aim, the Read, the Moves "
            "and practice Knowledge, the Direct ask offer and choice, and "
            "whether to check the step once the reply is sent."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        ACT_STAGE_PLANNER_MODEL.key,
        "Act Stage Planner model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        ACT_STAGE_PLANNER_THINKING.key,
        "Act Stage Planner thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        STEP_CHECK_PROMPT.key,
        "Step Check prompt",
        SettingKind.TEXT,
        hint=(
            "How the Step Check judges a Journey step against its Exit criteria, "
            "after a reply the Stage Planner flagged is sent."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        STEP_CHECK_MODEL.key,
        "Step Check model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        STEP_CHECK_THINKING.key,
        "Step Check thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        JOURNEY_CHECK_PROMPT.key,
        "Journey check prompt",
        SettingKind.TEXT,
        hint=(
            "How the Journey check reads the User's latest message on an "
            "Understand Journey, before planning, and says whether its state "
            "changes, against the state's Exit criteria."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        JOURNEY_CHECK_MODEL.key,
        "Journey check model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        JOURNEY_CHECK_THINKING.key,
        "Journey check thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        KNOWLEDGE_FIT_CHECK_PROMPT.key,
        "Knowledge Fit Check prompt",
        SettingKind.TEXT,
        hint=(
            "How the Knowledge Fit Check picks which knowledge entries found for a "
            "Casual reply fit the message, best first, or none."
        ),
        max_length=20_000,
    ),
    EditableSetting(
        KNOWLEDGE_FIT_CHECK_MODEL.key,
        "Knowledge Fit Check model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        KNOWLEDGE_FIT_CHECK_THINKING.key,
        "Knowledge Fit Check thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        REPLY_ASK_WHY_NOTE.key,
        "“Gently ask why” note",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "Added when the Casual Planner says to gently ask why the User feels as "
            "they do and Zeph doesn’t know why, unless the previous reply already "
            "asked."
        ),
    ),
    EditableSetting(
        SHARED_PHOTOS_MEMORY_DESCRIPTION.key,
        "Shared Photos description for the Casual Planner",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "Describes the User’s Shared Photos to the Casual Planner, which picks "
            "them like a Memory Category before each reply. When picked, the Reply can "
            "send "
            "one back."
        ),
    ),
    EditableSetting(
        PHOTO_DESCRIPTION_PROMPT.key,
        "Photo description prompt",
        SettingKind.TEXT,
        hint=(
            "Tells Photo viewing how to describe each photo a User sends. Runs on "
            "every photo, before the Safeguard."
        ),
    ),
    EditableSetting(
        PHOTO_MODEL.key,
        "Photo viewing model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        PHOTO_THINKING.key,
        "Photo viewing thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        ASK_ABOUT_PHOTO_TOOL_DESCRIPTION.key,
        "ask_about_photo tool description",
        SettingKind.TEXT,
        max_length=4_000,
        hint=(
            "Tells the Reply when to use the ask_about_photo tool to look at a photo "
            "again with a question. Offered when the Conversation has a viewed photo."
        ),
    ),
    EditableSetting(
        SEND_PHOTO_TOOL_DESCRIPTION.key,
        "send_photo tool description",
        SettingKind.TEXT,
        max_length=4_000,
        hint=(
            "Tells the Reply when to use the send_photo tool to send back one of the "
            "User’s Shared Photos. Offered when the Casual Planner picked Shared "
            "Photos."
        ),
    ),
    EditableSetting(
        PHOTO_NOT_VIEWED_NOTE.key,
        "“Didn’t come through” note",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "Added to the Message the Safeguard and the Reply read when a photo "
            "couldn’t be downloaded or looked at, so Zeph says so honestly."
        ),
    ),
    EditableSetting(
        PHOTO_VIEWING_OFF_NOTE.key,
        "“Photo Viewing off” note",
        SettingKind.TEXT,
        max_length=2_000,
        hint=(
            "Added to the Message the Reply reads while Photo Viewing is off for the "
            "User, so Zeph says plainly it didn’t look at the photo."
        ),
    ),
    EditableSetting(
        MODEL_RETRY_COUNT.key,
        "Model retries",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=5,
        hint=(
            "Extra tries any model call makes after a timeout, a busy model (429) "
            "or a server error (5xx), waiting 1 second, then 2, and so on. More "
            "tries save more replies but make a failed one slower."
        ),
    ),
    EditableSetting(
        REPLY_FAILED_MESSAGES.key,
        "“Couldn’t reply” texts",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "Sent when a reply can’t be written, even after the retries. One text "
            "per line; Zeph picks one at random each time so it doesn’t repeat."
        ),
    ),
    EditableSetting(
        PHOTO_RETRY_COUNT.key,
        "Photo retries",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=5,
        hint=(
            "Extra tries Photo viewing makes when a photo fails to download or be "
            "looked at, before Zeph says it didn’t come through."
        ),
    ),
    EditableSetting(
        PHOTO_ALBUM_MAX_PHOTOS.key,
        "Most photos per album",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=10,
        hint=(
            "How many photos in one album Photo viewing looks at. The Reply mentions "
            "any it didn’t look at."
        ),
    ),
    EditableSetting(
        LIFE_THREAD_KEEPING_PROMPT.key,
        "Life Thread keeping prompt",
        SettingKind.TEXT,
        hint=(
            "Tells Life Thread keeping how to start and add to the User’s Life "
            "Threads, with the commitments they agreed to. Runs when a Conversation "
            "ends, after the Day Summary."
        ),
    ),
    EditableSetting(
        LIFE_THREAD_KEEPING_MODEL.key,
        "Life Thread keeping model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        LIFE_THREAD_KEEPING_THINKING.key,
        "Life Thread keeping thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        LIFE_MAP_PROMPT.key,
        "Life Map prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Life Map step how to write what Zeph knows and is missing "
            "in each life area the Conversation touched. Runs when a Conversation "
            "ends, after Life Thread keeping."
        ),
    ),
    EditableSetting(
        LIFE_MAP_MODEL.key,
        "Life Map model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        LIFE_MAP_THINKING.key,
        "Life Map thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        OBSERVATION_PROMPT.key,
        "Observation prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Observation step how to pick the meaningful things the User "
            "said about themselves, each with their exact words. Runs when a "
            "Conversation ends, after Life Thread keeping."
        ),
    ),
    EditableSetting(
        OBSERVATION_MODEL.key,
        "Observation model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        OBSERVATION_THINKING.key,
        "Observation thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        PATTERN_PROMPT.key,
        "Pattern prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Pattern step how to link new Observations to the User’s "
            "Patterns, and when to start a Pattern. Runs when a Conversation ends, "
            "after the Observation step, only when it wrote new Observations."
        ),
    ),
    EditableSetting(
        PATTERN_MODEL.key,
        "Pattern model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        PATTERN_THINKING.key,
        "Pattern thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        FORMULATION_PROMPT.key,
        "Formulation prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Formulation step how to weigh competing explanations, assess "
            "each Observation and write or update a hypothesis on why a Pattern "
            "happens, grounded in one of the knowledge entries it is shown. Runs "
            "when a Conversation ends, after the Pattern step, once per Formulation."
        ),
    ),
    EditableSetting(
        FORMULATION_MODEL.key,
        "Formulation model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        FORMULATION_THINKING.key,
        "Formulation thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        FORMULATION_AT_ONCE_PROMPT.key,
        "Formulation made at once prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the step that writes a possible reason at once, when an Act "
            "Tier User asks for help and wants to look at why now, how to write "
            "it from their own words, grounded in one of the construct or "
            "mechanism entries it is shown. Runs in the reply, before Zeph "
            "answers."
        ),
    ),
    EditableSetting(
        FORMULATION_AT_ONCE_MODEL.key,
        "Formulation made at once model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        FORMULATION_AT_ONCE_THINKING.key,
        "Formulation made at once thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        PORTRAIT_PROMPT.key,
        "User Portrait prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the User Portrait step how to write a short picture of the User, "
            "which every Understanding, Casual Plan and reply sees. Runs last when "
            "a Conversation ends, and after the User deletes something."
        ),
    ),
    EditableSetting(
        PORTRAIT_MODEL.key,
        "User Portrait model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        PORTRAIT_THINKING.key,
        "User Portrait thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        CURIOSITY_KEEPING_PROMPT.key,
        "Curiosity keeping prompt",
        SettingKind.TEXT,
        hint=(
            "Tells Curiosity keeping what Zeph should ask the User later, including "
            "how a commitment went. Runs when a Conversation ends, after Life Thread "
            "keeping."
        ),
    ),
    EditableSetting(
        CURIOSITY_KEEPING_MODEL.key,
        "Curiosity keeping model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        CURIOSITY_KEEPING_THINKING.key,
        "Curiosity keeping thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        JOURNEY_JUDGING_PROMPT.key,
        "Journey judging prompt",
        SettingKind.TEXT,
        hint=(
            "Tells Journey judging how the User answered a stage invitation (now, "
            "a time, not now, no) and whether each Journey step raised was "
            "reached, brushed off or refused. Runs when a Conversation ends in "
            "which a Journey was raised, after Curiosity keeping."
        ),
    ),
    EditableSetting(
        JOURNEY_JUDGING_MODEL.key,
        "Journey judging model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        JOURNEY_JUDGING_THINKING.key,
        "Journey judging thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        JOURNEY_FOLLOW_UP_PROMPT.key,
        "Journey Follow-up prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Journey Follow-up call how to write the message Zeph sends "
            "at the exact time a User agreed to come back to a Journey step. It "
            "is given the step, its goal, the time agreed and the possible reason."
        ),
    ),
    EditableSetting(
        PROMISED_TOPIC_FOLLOW_UP_PROMPT.key,
        "Promised Topic at its named time prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Journey Follow-up call how to write the message Zeph sends "
            'at the time of day a User named to come back to a topic ("tomorrow '
            'morning"), when no chat raised it by then. It is given the topic, '
            "why Zeph wonders and the time they named."
        ),
    ),
    EditableSetting(
        JOURNEY_FOLLOW_UP_MODEL.key,
        "Journey Follow-up model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        JOURNEY_FOLLOW_UP_THINKING.key,
        "Journey Follow-up thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        JOURNEY_FOLLOW_UP_CHECK_IN_WINDOW.key,
        "Hours a Check-in waits after a Follow-up",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=168,
        hint=(
            "A regular Check-in due within this many hours after a Journey "
            "Follow-up is skipped, so the User isn't messaged twice; 0 never "
            "skips. The skip shows in the Check-in Log."
        ),
    ),
    EditableSetting(
        JOURNEYS_ACTIVE_AT_ONCE.key,
        "Most active Journeys at once",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=10,
        hint=(
            "How many Journeys a User can have started and active at one time, "
            "any stage; resting ones don't count. Zeph starts no new Journey while "
            "they are full, but still carries on the started ones."
        ),
    ),
    EditableSetting(
        JOURNEY_ASKS_PER_WEEK.key,
        "Journey asks per week",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=50,
        hint=(
            "How many Journeys Zeph may start on its own in 7 days: an Understand "
            "Journey's first step, or a Reflect or Act invitation. Carrying on a "
            "started Journey, steps the User raises and Follow-ups they agreed to "
            "don't count."
        ),
    ),
    EditableSetting(
        JOURNEY_PAUSE_AFTER_NO.key,
        "Days a Journey rests after a first no",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=365,
        hint=(
            "After a User first says they don't want to go on, the Journey rests "
            "this many days, then Zeph brings it up again itself. A second no ends "
            "and deletes it."
        ),
    ),
    EditableSetting(
        JOURNEY_ORIGINS_CLOSENESS_PERCENT.key,
        "Origins closeness bar",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=100,
        hint=(
            "How close in meaning one of an idea’s routes (how it tends to start) "
            "must be to one of the User’s Life Threads for the Origins step to "
            "offer it. Below the bar, Zeph asks openly, with no route."
        ),
    ),
    EditableSetting(
        JOURNEY_REVIEW_AFTER.key,
        "Days until an Act Review",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=180,
        hint=(
            "How many days after a User agrees their Change Plan Zeph follows up "
            "to review it: is the practice becoming part of their life, does it "
            "need adjusting, or is it not working?"
        ),
    ),
    EditableSetting(
        JOURNEY_EVIDENCE_CONTEXT_MESSAGES.key,
        "Messages kept around Journey evidence",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=20,
        hint=(
            "How many messages, both sides, are kept with each quote a Journey "
            "keeps as evidence: the message it answered and the ones just before "
            "and after. Later steps read them with the quote."
        ),
    ),
    EditableSetting(
        GAP_MATCH_CLOSENESS_PERCENT.key,
        "Gap Match closeness bar",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=100,
        hint=(
            "How close in meaning, as a percent, the User’s latest texts must "
            "be to a gap in one of their Journeys (missing evidence, an "
            "exploration question or a step’s goal) for the Gap Match model to "
            "be asked whether they filled it. Higher means fewer calls."
        ),
    ),
    EditableSetting(
        JOURNEY_DRIFT_LIMIT.key,
        "Drift pull-backs",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=10,
        hint=(
            "How many times in a Conversation Zeph pulls a User back to a "
            "Journey when they drift off it. On the next drift Zeph asks whether "
            "they want to go on now or come back another time."
        ),
    ),
    EditableSetting(
        JOURNEY_REST_AFTER_BRUSH_OFFS.key,
        "Days a Journey rests after two brush-offs",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=365,
        hint=(
            "When a User brushes a Journey off twice, it rests this many days, "
            "then Zeph brings it up again itself. It never waits for the User to "
            "raise it."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_GET_CONTEXT.key,
        "Exit criteria: Understand, Get context",
        SettingKind.TEXT,
        hint=(
            "When the Journey check moves an Understand Journey from Get context "
            "to Share, in plain words. The check reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_SHARE.key,
        "Exit criteria: Understand, Share",
        SettingKind.TEXT,
        hint=(
            "When the Journey check reads a yes to hearing the possible reason at "
            "Share, in plain words. The check reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_EXPLORE_TOGETHER.key,
        "Exit criteria: Understand, Explore it together",
        SettingKind.TEXT,
        hint=(
            "When the Journey check ends Explore it together as revised or "
            "rejected, in plain words. The check reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_AWARE.key,
        "Exit criteria: Understand, Aware",
        SettingKind.TEXT,
        hint=(
            "What counts as the User being aware of the possible reason in their "
            "own life, in plain words. The Journey check reads it at Explore it "
            "together, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_MEANING.key,
        "Exit criteria: Reflect, Meaning",
        SettingKind.TEXT,
        hint=(
            "What counts as the Reflect step Meaning being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_ORIGINS.key,
        "Exit criteria: Reflect, Origins",
        SettingKind.TEXT,
        hint=(
            "What counts as the Reflect step Origins being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_COSTS_AND_GAINS.key,
        "Exit criteria: Reflect, Costs and gains",
        SettingKind.TEXT,
        hint=(
            "What counts as the Reflect step Costs and gains being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_LINKS.key,
        "Exit criteria: Reflect, Links",
        SettingKind.TEXT,
        hint=(
            "What counts as the Reflect step Links being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_WHAT_I_SEE_NOW.key,
        "Exit criteria: Reflect, What I see now",
        SettingKind.TEXT,
        hint=(
            "What counts as the Reflect step What I see now being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_CHOOSE_A_CHANGE.key,
        "Exit criteria: Act, Choose a change",
        SettingKind.TEXT,
        hint=(
            "What counts as the Act step Choose a change being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_PICK_A_PRACTICE.key,
        "Exit criteria: Act, Pick a practice",
        SettingKind.TEXT,
        hint=(
            "What counts as the Act step Pick a practice being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_PLAN.key,
        "Exit criteria: Act, Plan",
        SettingKind.TEXT,
        hint=(
            "What counts as the Act step Plan being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_TRY_AND_FOLLOW_UP.key,
        "Exit criteria: Act, Try and follow up",
        SettingKind.TEXT,
        hint=(
            "What counts as the Act step Try and follow up being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        EXIT_CRITERIA_REVIEW.key,
        "Exit criteria: Act, Review",
        SettingKind.TEXT,
        hint=(
            "What counts as the Act step Review being reached, in plain "
            "words. The model judging the step reads it, never its own idea."
        ),
    ),
    EditableSetting(
        UNDERSTAND_GET_CONTEXT_MOVES.key,
        "Moves for Understand, Get context",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "The Moves the Understand Stage Planner may make at Get context, one "
            "Move name per line, as named on the Moves page. Other Moves are "
            "never offered in that state."
        ),
    ),
    EditableSetting(
        UNDERSTAND_SHARE_MOVES.key,
        "Moves for Understand, Share",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "The Moves the Understand Stage Planner may make at Share, one Move "
            "name per line, as named on the Moves page. Other Moves are never "
            "offered in that state."
        ),
    ),
    EditableSetting(
        UNDERSTAND_EXPLORE_TOGETHER_MOVES.key,
        "Moves for Understand, Explore it together",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "The Moves the Understand Stage Planner may make at Explore it "
            "together, one Move name per line, as named on the Moves page. Other "
            "Moves are never offered in that state."
        ),
    ),
    EditableSetting(
        UNDERSTAND_AWARE_MOVES.key,
        "Moves for Understand, Aware",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "The Move the reply that sums up Aware leads with (the first one "
            "named), one Move name per line, as named on the Moves page."
        ),
    ),
    EditableSetting(
        REFLECT_STAGE_MOVES.key,
        "Moves for the Reflect stage",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "The Moves the Reflect Stage Planner may make, one Move name per "
            "line, as named on the Moves page. Other Moves are never offered on "
            "a Reflect Journey."
        ),
    ),
    EditableSetting(
        ACT_STAGE_MOVES.key,
        "Moves for the Act stage",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "The Moves the Act Stage Planner may make, one Move name per line, "
            "as named on the Moves page. Other Moves are never offered on an "
            "Act Journey or a Direct ask."
        ),
    ),
    EditableSetting(
        INVITATION_LINES_START_REFLECT.key,
        "Invitation lines: start Reflect",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "Examples, one per line, of how Zeph invites a User to look at what a "
            "recognised possible reason means for their life. Zeph words it in its "
            "own voice, in their spirit."
        ),
    ),
    EditableSetting(
        INVITATION_LINES_FOLLOW_UP_TIME.key,
        "Invitation lines: pick a Follow-up time",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "Examples of how Zeph asks when to come back to it, after a User says "
            "not now. One per line."
        ),
    ),
    EditableSetting(
        INVITATION_LINES_START_ACT.key,
        "Invitation lines: start Act",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "Examples of how Zeph invites a User to act on what they now see, "
            "after a Reflection, one per line. Zeph words it in its own voice, in "
            "their spirit."
        ),
    ),
    EditableSetting(
        INVITATION_LINES_ACT_NO_FORMULATION.key,
        "Invitation lines: Act ask, no possible reason yet",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "Examples, one per line, for an Act User asking for help on something "
            "Zeph has no possible reason for yet: practices now, or explore why "
            "first. Not used yet."
        ),
    ),
    EditableSetting(
        INVITATION_LINES_ACT_OPEN_FORMULATIONS.key,
        "Invitation lines: Act ask, possible reasons still open",
        SettingKind.TEXT_LINES,
        max_length=500,
        hint=(
            "Examples, one per line, for an Act User asking for help when Zeph has "
            "theories not settled yet: hear them, or get practices now. Not used "
            "yet."
        ),
    ),
    EditableSetting(
        MOVE_OUTCOME_KEEPING_PROMPT.key,
        "Move Outcome keeping prompt",
        SettingKind.TEXT,
        hint=(
            "Tells Move Outcome keeping how to write whether each Move Zeph made "
            "helped, and why. Runs when a Conversation ends in which a Move was made."
        ),
    ),
    EditableSetting(
        MOVE_OUTCOME_KEEPING_MODEL.key,
        "Move Outcome keeping model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        MOVE_OUTCOME_KEEPING_THINKING.key,
        "Move Outcome keeping thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        PERSONAL_STICKER_KEEPING_PROMPT.key,
        "Personal Sticker keeping prompt",
        SettingKind.TEXT,
        hint=(
            "Tells Personal Sticker keeping which of the User’s stickers to keep and "
            "when to use each. Runs when a Conversation ends in which the User sent "
            "stickers."
        ),
    ),
    EditableSetting(
        PERSONAL_STICKER_KEEPING_MODEL.key,
        "Personal Sticker keeping model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        PERSONAL_STICKER_KEEPING_THINKING.key,
        "Personal Sticker keeping thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        PERSONAL_STICKERS_LIMIT.key,
        "Most Personal Stickers per User",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=200,
        hint=(
            "Most stickers Personal Sticker keeping keeps from one User. When it would "
            "keep more, it drops the one used longest ago."
        ),
    ),
    EditableSetting(
        STICKER_ADDING_QUIET_GAP.key,
        "Sticker adding quiet gap",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=60,
        hint=(
            "Minutes without a sticker before adding stickers in chat ends and the "
            "Reply says what was added."
        ),
    ),
    EditableSetting(
        CHECK_IN_PROMPT.key,
        "Check-in prompt",
        SettingKind.TEXT,
        hint=(
            "Tells the Check-ins step whether to reach out, with which Check-in Kind "
            "and what to say, or to give space. Runs on the scheduler tick for Users "
            "who are due."
        ),
    ),
    EditableSetting(
        CHECK_IN_MODEL.key,
        "Check-in model",
        SettingKind.MODEL,
        hint=MODEL_HINT,
    ),
    EditableSetting(
        CHECK_IN_THINKING.key,
        "Check-in thinking",
        SettingKind.ON_OFF,
        hint=THINKING_HINT,
    ),
    EditableSetting(
        CHECK_IN_GAPS.key,
        "Check-in gaps",
        SettingKind.HOURS_BY_FREQUENCY,
        minimum=1,
        maximum=720,
        hint=(
            "Fewest hours between two Check-ins, for each frequency a User can pick. "
            "The scheduler checks it before a User is due."
        ),
    ),
    EditableSetting(
        CHECK_IN_IGNORE_THRESHOLD.key,
        "Ignore threshold",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=10,
        hint=(
            "Unanswered Check-ins in a row before the scheduler pauses a User’s "
            "Check-ins and asks once about fewer."
        ),
    ),
    EditableSetting(
        CHECK_IN_FEWER_MESSAGE.key,
        "“Would you like fewer?” message",
        SettingKind.TEXT,
        max_length=1_000,
        hint=(
            "Sent once by the Check-ins scheduler when a User reaches the ignore "
            "threshold, asking whether they’d like fewer Check-ins."
        ),
    ),
    EditableSetting(
        OLDER_SUMMARIES_PER_REPLY.key,
        "Most older Conversations per reply",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=10,
        hint=(
            "When the Understanding asks to look up the past, how many older Day "
            "Summaries Recall may add beyond the newest ones."
        ),
    ),
    EditableSetting(
        OLDER_SUMMARIES_CLOSENESS_PERCENT.key,
        "Older Conversation closeness bar",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=100,
        hint=(
            "How close in meaning an older Day Summary must be to what the "
            "Understanding looks up for Recall to add it. Real matches score about "
            "70–80; unrelated ones up to about 65."
        ),
    ),
    EditableSetting(
        LIFE_THREADS_PER_REPLY.key,
        "Most Life Threads in mind",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=30,
        hint=(
            "How many Life Threads the Casual Planner can have in mind at once: those "
            "the message brings to mind first, then earlier ones in the "
            "Conversation. Set high; it is only there to protect cost."
        ),
    ),
    EditableSetting(
        LIFE_THREADS_TEXTS_TO_SEARCH.key,
        "Texts searched for Life Threads",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=30,
        hint=(
            "How many of the User’s latest texts Recall searches Life Threads "
            "on, together with what the Understanding says they mean."
        ),
    ),
    EditableSetting(
        LIFE_THREADS_CLOSENESS_PERCENT.key,
        "Life Thread closeness bar",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=100,
        hint=(
            "How close in meaning a Thread’s story must be to what the User means "
            "and their latest texts for Recall to bring it to mind. A Thread naming "
            "someone or something they mention always counts."
        ),
    ),
    EditableSetting(
        MOVE_OUTCOMES_PER_UNDERSTANDING.key,
        "Most Move Outcomes per Casual Plan",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=10,
        hint=(
            "How many of the User’s past Move Outcomes, closest first, the "
            "Casual Planner sees before each reply."
        ),
    ),
    EditableSetting(
        MOVE_OUTCOMES_CLOSENESS_PERCENT.key,
        "Move Outcome closeness bar",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=100,
        hint=(
            "How close in meaning a Move Outcome must be to the User’s last few texts "
            "for the Casual Planner to see it. Real matches score about 75–85; "
            "unrelated ones up to about 62."
        ),
    ),
    EditableSetting(
        LIFE_THREAD_BRUSHED_OFF_WAIT.key,
        "Wait after a brushed-off Life Thread",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=365,
        hint=(
            "Days before the Casual Planner may bring up a Life Thread again after the "
            "User brushed it off. One they asked to drop is never brought up again."
        ),
    ),
    EditableSetting(
        PATTERN_FADE.key,
        "Days before a Pattern fades",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=3650,
        hint=(
            "A Pattern with no new supporting Observation in this many days becomes "
            "Faded. A new supporting Observation brings it back."
        ),
    ),
    EditableSetting(
        FORMULATION_CALLS_PER_CONVERSATION_END.key,
        "Most Formulation calls per Conversation end",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=20,
        hint=(
            "How many Formulations are written or updated when a Conversation ends, "
            "one model call each; 0 means none. The ones with the most new evidence "
            "go first and the rest wait for the next Conversation end."
        ),
    ),
    EditableSetting(
        FORMULATION_KNOWLEDGE_ENTRIES.key,
        "Knowledge entries shown per Formulation",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=20,
        hint=(
            "How many published knowledge entries, found by meaning and by keyword, "
            "the Formulation step is shown. It may link only one of them."
        ),
    ),
    EditableSetting(
        FORMULATIONS_OPEN_PER_PATTERN.key,
        "Most open Formulations per Pattern",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=10,
        hint=(
            "Open means not Set aside. When a Pattern is full, a stronger new "
            "Formulation replaces its weakest Hypothesised one."
        ),
    ),
    EditableSetting(
        CURIOSITY_WAIT_AGAIN.key,
        "Wait before asking again: balanced",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=365,
        hint=(
            "Days before a Curiosity that was only partly or not learned is "
            "asked again, from another angle. For a User set to balanced; "
            "gentle and direct have their own."
        ),
    ),
    EditableSetting(
        CURIOSITY_WAIT_AGAIN_GENTLE.key,
        "Wait before asking again: gentle",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=365,
        hint=(
            "The same wait for a User set to gentle. Longer leaves them more "
            "room between questions."
        ),
    ),
    EditableSetting(
        CURIOSITY_WAIT_AGAIN_DIRECT.key,
        "Wait before asking again: direct",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=365,
        hint=(
            "The same wait for a User set to direct. Shorter means Zeph comes "
            "back to it sooner."
        ),
    ),
    EditableSetting(
        CURIOSITIES_PER_CONVERSATION.key,
        "Most Curiosities raised per Conversation",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=5,
        hint=(
            "How many Curiosities can be raised in one Conversation; until then, due "
            "ones are offered to the Casual Plan before each reply. 0 means none."
        ),
    ),
    EditableSetting(
        CURIOSITIES_PER_REPLY.key,
        "Most Curiosities per reply",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=5,
        hint=(
            "A quiet safety cap on how many Curiosities one reply may ask; the "
            "Casual Planner isn't told it. Most Curiosities raised per Conversation "
            "still caps it."
        ),
    ),
    EditableSetting(
        CURIOSITY_HELD_WHEN_ASKING_WHY.key,
        "Hold a Curiosity when the reply asks why",
        SettingKind.ON_OFF,
        hint=(
            "When on, a reply that asks why they feel as they do asks no "
            "Curiosity too, and it stays due. When off, the reply can ask both."
        ),
    ),
    EditableSetting(
        CURIOSITIES_WAITING_LIMIT.key,
        "Most Curiosities waiting at once",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=50,
        hint=(
            "Most Curiosities waiting at once. When a Conversation’s end makes more, "
            "Curiosity keeping closes the oldest."
        ),
    ),
    EditableSetting(
        CURIOSITY_ASK_BY.key,
        "Days a Curiosity can be asked",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=60,
        hint=(
            "When Curiosity keeping gives no “ask by” date, a new Curiosity "
            "can be asked for this many days after it is saved, or after its "
            "“ask not before” day if later. After that it is no longer offered."
        ),
    ),
    EditableSetting(
        FOLLOW_UPS_PER_CONVERSATION.key,
        "Most follow-up questions per Conversation",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=10,
        hint=(
            "How many replies in one Conversation may make a Move that asks a "
            "question, such as Get curious. These don't use the Curiosity limit."
        ),
    ),
    EditableSetting(
        CURIOSITY_BRUSH_OFFS_TO_BACK_OFF.key,
        "Brush-offs before backing off",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=10,
        hint=(
            "After this many Curiosities brushed off in a row, none is offered for "
            "the rest of the Conversation. The next Conversation may ask again, "
            "and one engaged answer ends it."
        ),
    ),
    EditableSetting(
        LIFE_MAP_CHATS_TO_WAIT.key,
        "Chats a Life Map Curiosity waits",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=20,
        hint=(
            "Once a Life Map Curiosity has waited through this many "
            "Conversations without being asked, Zeph asks it at the first "
            "free Opening."
        ),
    ),
    EditableSetting(
        CURIOSITY_CHECK_INS_PER_WEEK.key,
        "Most Curiosity Check-ins per week",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=7,
        hint=(
            "How many “Something I’ve been wondering” Check-ins the Check-ins step may "
            "send a User in any 7 days; 0 means none."
        ),
    ),
    EditableSetting(
        KNOWLEDGE_CLOSENESS_PERCENT.key,
        "Knowledge closeness bar",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=100,
        hint=(
            "How close in meaning a knowledge entry must be to be found for a "
            "Reflect or Act reply; ones sharing two words are found too. Almost "
            "every entry scores 55–70 against any emotional text, so this is "
            "only a floor."
        ),
    ),
    EditableSetting(
        KNOWLEDGE_CARDS_TRIM_PAST.key,
        "Knowledge cards trimmed past",
        SettingKind.WHOLE_NUMBER,
        minimum=100,
        maximum=5000,
        hint=(
            "The Knowledge Fit Check reads a short card for every published item. "
            "Past this many items, search first trims the cards to the best 100 "
            "for what the User is going through."
        ),
    ),
    EditableSetting(
        KNOWLEDGE_ENTRIES_PER_REPLY.key,
        "Knowledge entries per reply",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=10,
        hint=(
            "The most knowledge items the Knowledge Fit Check may pick, best fit "
            "first, for the Casual or Understand Stage Planner to think with in "
            "each reply; 0 means none."
        ),
    ),
    EditableSetting(
        CONVERSATION_QUIET_GAP.key,
        "Conversation quiet gap",
        SettingKind.WHOLE_NUMBER,
        minimum=5,
        maximum=1440,
        hint=(
            "Minutes of silence before a Conversation ends and the Conversation-end "
            "steps run."
        ),
    ),
    EditableSetting(
        MESSAGE_WAIT_FINISHED_SECONDS.key,
        "Wait after a finished text",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=60,
        hint=(
            "Seconds Zeph waits for more when the User’s last text reads finished "
            "(a question, or a long text ending in a full stop, “!” or an emoji). "
            "Shorter means quicker replies, with more chance of cutting the User off."
        ),
    ),
    EditableSetting(
        MESSAGE_WAIT_TRAILING_SECONDS.key,
        "Wait after a trailing text",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=60,
        hint=(
            "Seconds Zeph waits for more when the User’s last text ends unfinished "
            "(“and…”, “so”, “wait”, a photo with no caption). Longer means fewer "
            "cut-offs but slower replies."
        ),
    ),
    EditableSetting(
        MESSAGE_WAIT_SECONDS.key,
        "Wait after any other text",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=60,
        hint=(
            "Seconds Zeph waits for more when the User’s last text reads neither "
            "finished nor trailing, or is a sticker. Longer gathers more texts into "
            "one reply but makes every reply slower."
        ),
    ),
    EditableSetting(
        MESSAGE_WAIT_CAP_SECONDS.key,
        "Wait cap",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=60,
        hint=(
            "Most seconds Zeph waits from the first text of a Message, however many "
            "texts follow, and never less than the longest wait. Shorter means a "
            "long burst of texts is answered sooner, with more chance of cutting "
            "the User off."
        ),
    ),
    EditableSetting(
        MESSAGE_WAIT_LONG_TEXT_WORDS.key,
        "Long text",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=100,
        hint=(
            "How many words a text ending in a full stop, “!” or an emoji needs to "
            "read finished and get the short wait. Fewer words means more texts are "
            "answered quickly."
        ),
    ),
    EditableSetting(
        MESSAGE_WAIT_TRAILING_WORDS.key,
        "Trailing words",
        SettingKind.TEXT_LIST,
        hint=(
            "Words that make a text trail off when they end it, and short openers "
            "(“ok so”, “hmm”) that do when sent alone, separated by commas. Adding "
            "a word makes Zeph wait longer after texts that end with it."
        ),
    ),
    EditableSetting(
        RECENT_MESSAGES_HOURS.key,
        "Recent messages",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=72,
        hint=(
            "Hours of messages, across Conversations, that the Understanding, Reply "
            "Plan and Reply see word for word. More hours remember more and cost "
            "more per Message."
        ),
    ),
    EditableSetting(
        RECENT_MESSAGES_CAP.key,
        "Recent messages cap",
        SettingKind.WHOLE_NUMBER,
        minimum=4,
        maximum=2000,
        hint=(
            "On a very heavy day, the oldest messages past this many are left out "
            "of the Recent Messages and their Day Summary stands in, to keep the cost "
            "fixed."
        ),
    ),
    EditableSetting(
        TYPING_REPEAT_SECONDS.key,
        "Typing repeat",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=5,
        hint=(
            "How often the Reply shows “typing” again while it is being written, since "
            "Telegram hides it after about 5 seconds."
        ),
    ),
    EditableSetting(
        DAILY_MESSAGE_LIMIT.key,
        "Daily message limit",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=10_000,
        hint=(
            "Messages a User can send per day before the Reply gate stops replying and "
            "sends the Limit-reached reply. Safety replies never count toward it."
        ),
    ),
    EditableSetting(
        DAILY_LIMIT_REPLY.key,
        "Limit-reached reply",
        SettingKind.TEXT,
        max_length=1_000,
        hint=(
            "Sent in Telegram by the Reply gate when a User hits the daily message "
            "limit."
        ),
    ),
    EditableSetting(
        ONBOARDING_UNFINISHED_REPLY.key,
        "“Finish onboarding first” reply",
        SettingKind.TEXT,
        max_length=1_000,
        required_placeholders=(
            RequiredPlaceholder(DASHBOARD_URL_PLACEHOLDER, "the link to the Dashboard"),
        ),
        hint=(
            "Sent by the Telegram connection step when someone uses a connection link "
            "before finishing onboarding. {dashboard_url} becomes the Dashboard’s "
            "address."
        ),
    ),
    EditableSetting(
        MESSAGE_RETENTION_DAYS.key,
        "Message retention",
        SettingKind.WHOLE_NUMBER,
        minimum=1,
        maximum=365,
        hint=(
            "Days messages are kept before the Message Retention clean-up deletes "
            "them; Day Summaries stay. Shown to Users on Account & privacy."
        ),
    ),
    EditableSetting(
        WEB_SEARCH_DAILY_LIMIT.key,
        "Per-user daily web search limit",
        SettingKind.WHOLE_NUMBER,
        minimum=0,
        maximum=1000,
        hint=(
            "Web searches and page reads the Reply may make for one User per day, "
            "reset at their midnight. After that the Web Search Limit reached note is "
            "used instead."
        ),
    ),
    EditableSetting(
        DATA_DELETED_REPLY.key,
        "“Data deleted” reply",
        SettingKind.TEXT,
        max_length=1_000,
        hint=(
            "Sent by Delete My Data in chat once the User’s data is deleted, after "
            "they sent the confirmation word."
        ),
    ),
)

CORE_SERVICES: tuple[CoreService, ...] = (
    CoreService(
        name="Safeguard",
        runs_when="Every incoming message, first",
        description=(
            "Checks each message for crisis. On a crisis Zeph sends the Crisis "
            "Reply with Helplines instead of a normal reply."
        ),
        prompt_key=SAFEGUARD_PROMPT.key,
        model_key=SAFEGUARD_MODEL.key,
        thinking_key=SAFEGUARD_THINKING.key,
    ),
    CoreService(
        name="Understanding",
        runs_when="Every Message · first",
        description=(
            "Reads each Message: what the User said and means, how they feel, "
            "and what they want. It reads only and decides nothing."
        ),
        prompt_key=UNDERSTANDING_PROMPT.key,
        model_key=UNDERSTANDING_MODEL.key,
        thinking_key=UNDERSTANDING_THINKING.key,
    ),
    CoreService(
        name="Conversation Director",
        runs_when="Every Message with a Journey to pick · after the Understanding",
        description=(
            "Picks what the reply is for: Casual, or one Journey’s stage "
            "(Understand, Reflect or Act), with a one-line reason. It sees "
            "only a short list of Journeys, never their step details. Code "
            "goes Casual without asking it when the User is Overwhelmed or "
            "has no Journey to pick."
        ),
        prompt_key=CONVERSATION_DIRECTOR_PROMPT.key,
        model_key=CONVERSATION_DIRECTOR_MODEL.key,
        thinking_key=CONVERSATION_DIRECTOR_THINKING.key,
    ),
    CoreService(
        name="Casual Planner",
        runs_when="Every Message · after the Understanding",
        description=(
            "Decides what the reply should do: the Need, the Moves, which "
            "Threads to bring up, whether a Check-in fits, and Zeph’s Read."
        ),
        prompt_key=CASUAL_PLANNER_PROMPT.key,
        model_key=CASUAL_PLANNER_MODEL.key,
        thinking_key=CASUAL_PLANNER_THINKING.key,
        extra_prompt_keys=(SHARED_PHOTOS_MEMORY_DESCRIPTION.key,),
    ),
    CoreService(
        name="Understand Stage Planner",
        runs_when="Every Message on an Understand Journey · after the Director",
        description=(
            "Plans a reply on one Understand Journey (Explore, Share, Validate, "
            "Recognise): the step aim, the Read about the possible reason, the "
            "Moves and Knowledge. It sees the Journey's step, Exit criteria and "
            "evidence, never Curiosities or Learning Aims, and flags when the "
            "step should be checked."
        ),
        prompt_key=UNDERSTAND_STAGE_PLANNER_PROMPT.key,
        model_key=UNDERSTAND_STAGE_PLANNER_MODEL.key,
        thinking_key=UNDERSTAND_STAGE_PLANNER_THINKING.key,
    ),
    CoreService(
        name="Reflect Stage Planner",
        runs_when="Every Message on a Reflect Journey · after the Director",
        description=(
            "Plans a reply on one Reflect Journey (Meaning, Origins, Costs and "
            "gains, Links, What I see now): the step aim, the Read, the Moves "
            "and concept Knowledge. It sees the Journey's step, Exit criteria, "
            "earlier outcomes and Gap notes, never Curiosities or Learning "
            "Aims, and flags when the step should be checked."
        ),
        prompt_key=REFLECT_STAGE_PLANNER_PROMPT.key,
        model_key=REFLECT_STAGE_PLANNER_MODEL.key,
        thinking_key=REFLECT_STAGE_PLANNER_THINKING.key,
    ),
    CoreService(
        name="Act Stage Planner",
        runs_when="Every Message on an Act Journey or Direct ask · after the Director",
        description=(
            "Plans a reply on one Act Journey (Choose a change, Pick a practice, "
            "Plan, Try and follow up, Review): the step aim, the Read, the Moves "
            "and practice Knowledge from published Knowledge only. On an Act "
            "Tier User's Direct ask it offers the choice from the Admin-edited "
            "lines and reads what they chose. It never sees Curiosities or "
            "Learning Aims, and flags when the step should be checked."
        ),
        prompt_key=ACT_STAGE_PLANNER_PROMPT.key,
        model_key=ACT_STAGE_PLANNER_MODEL.key,
        thinking_key=ACT_STAGE_PLANNER_THINKING.key,
    ),
    CoreService(
        name="Step Check",
        runs_when="After a flagged reply is sent · before the next Message",
        description=(
            "Judges whether a Journey step was reached, against its Exit "
            "criteria, with the User's own words as evidence. Code applies it, "
            "and refuses a quote not found word for word in their messages."
        ),
        prompt_key=STEP_CHECK_PROMPT.key,
        model_key=STEP_CHECK_MODEL.key,
        thinking_key=STEP_CHECK_THINKING.key,
    ),
    CoreService(
        name="Journey check",
        runs_when="Every Message on an Understand Journey · before its planner",
        description=(
            "Reads the User's latest message with the Journey's state, its Exit "
            "criteria, the possible reason and what they said so far, and says "
            "whether the state changes (to Share, a yes to hearing it, aware, "
            "revised or rejected). Code applies it, and refuses a quote not "
            "found word for word in their messages."
        ),
        prompt_key=JOURNEY_CHECK_PROMPT.key,
        model_key=JOURNEY_CHECK_MODEL.key,
        thinking_key=JOURNEY_CHECK_THINKING.key,
    ),
    CoreService(
        name="Knowledge Fit Check",
        runs_when="Every Casual reply or Direct ask whose knowledge search found any",
        description=(
            "Reads the Message and each entry the Casual knowledge search found, "
            "with what it is and when it fits, and keeps only the ones that fit, "
            "best first, or none, before the Casual Planner sees them."
        ),
        prompt_key=KNOWLEDGE_FIT_CHECK_PROMPT.key,
        model_key=KNOWLEDGE_FIT_CHECK_MODEL.key,
        thinking_key=KNOWLEDGE_FIT_CHECK_THINKING.key,
    ),
    CoreService(
        name="Response composition",
        runs_when="Every reply",
        description=(
            "Writes Zeph’s reply from the Persona, the relevant memories, recent "
            "Day Summaries, Knowledge and the Conversation so far."
        ),
        prompt_key=RESPONSE_PROMPT.key,
        model_key=RESPONSE_MODEL.key,
        thinking_key=RESPONSE_THINKING.key,
        extra_prompt_groups=(
            ExtraPromptGroup(
                "Web search",
                (
                    WEB_SEARCH_TOOL_DESCRIPTION.key,
                    PAGE_FETCH_TOOL_DESCRIPTION.key,
                    REPLY_WEB_SEARCH_INSTRUCTIONS.key,
                    REPLY_WEB_SEARCH_LIMIT_NOTE.key,
                    WEB_RESULT_SOURCE_REMINDER.key,
                ),
            ),
            ExtraPromptGroup(
                "Settings in chat",
                (
                    REPLY_SETTINGS_INSTRUCTIONS.key,
                    REPLY_DELETE_DATA_INSTRUCTIONS.key,
                    DATA_DELETION_STARTED_NOTE.key,
                    REPLY_DATA_DELETION_CANCELLED_NOTE.key,
                    REPLY_DATA_DELETION_WORD_NOT_ALONE_NOTE.key,
                ),
            ),
            ExtraPromptGroup(
                "Memory and Knowledge",
                (REPLY_MEMORY_INTRO.key, REPLY_KNOWLEDGE_INTRO.key),
            ),
            ExtraPromptGroup("Casual Planner", (REPLY_ASK_WHY_NOTE.key,)),
            ExtraPromptGroup("Features", (REPLY_FEATURES_UNAVAILABLE_NOTE.key,)),
            ExtraPromptGroup("Stickers", (STICKER_TOOL_DESCRIPTION.key,)),
        ),
    ),
    CoreService(
        name="Gap Match",
        runs_when=(
            "After a reply · only when the User’s words come close to a gap in "
            "a Journey the reply wasn’t on"
        ),
        description=(
            "Decides whether what the User just said fills a gap in one of "
            "their Journeys, and keeps their words with the exchange around "
            "them as a Gap note. It never moves a step. The next Understanding "
            "and Conversation Director are shown it."
        ),
        prompt_key=GAP_MATCH_PROMPT.key,
        model_key=GAP_MATCH_MODEL.key,
        thinking_key=GAP_MATCH_THINKING.key,
    ),
    CoreService(
        name="Post-conversation processing",
        runs_when="After quiet gap",
        description=(
            "After a Conversation goes quiet, rewrites the day's Day Summary "
            "and mood, and adds, updates or removes Memory Items by category."
        ),
        prompt_key=MEMORY_PROCESSING_PROMPT.key,
        model_key=MEMORY_PROCESSING_MODEL.key,
        thinking_key=MEMORY_PROCESSING_THINKING.key,
    ),
    CoreService(
        name="Photo viewing",
        runs_when="Every photo, before the Safeguard",
        description=(
            "Looks at each photo a User sends and writes a detailed "
            "description. The Safeguard, the reply and memory read the "
            "description; the photo itself is never kept. The reply can look "
            "again with a question when the description can’t answer."
        ),
        prompt_key=PHOTO_DESCRIPTION_PROMPT.key,
        model_key=PHOTO_MODEL.key,
        thinking_key=PHOTO_THINKING.key,
        extra_prompt_keys=(
            ASK_ABOUT_PHOTO_TOOL_DESCRIPTION.key,
            SEND_PHOTO_TOOL_DESCRIPTION.key,
        ),
    ),
    CoreService(
        name="Life Thread keeping",
        runs_when="After quiet gap",
        description=(
            "Starts and adds to the User’s Life Threads: the ongoing stories "
            "in their life, open or settled, with the people or things in "
            "them. Records how the User took each Thread Zeph brought up, so "
            "it isn’t raised again too soon, or at all once they asked to "
            "drop it."
        ),
        prompt_key=LIFE_THREAD_KEEPING_PROMPT.key,
        model_key=LIFE_THREAD_KEEPING_MODEL.key,
        thinking_key=LIFE_THREAD_KEEPING_THINKING.key,
    ),
    CoreService(
        name="Life Map",
        runs_when="After quiet gap",
        description=(
            "Writes, for each life area the Conversation touched, what Zeph "
            "knows and which points a close friend would know are still "
            "missing. The areas come from the tags on the Memory Items and "
            "Life Threads the Conversation changed; with none touched it "
            "makes no call."
        ),
        prompt_key=LIFE_MAP_PROMPT.key,
        model_key=LIFE_MAP_MODEL.key,
        thinking_key=LIFE_MAP_THINKING.key,
    ),
    CoreService(
        name="Observations",
        runs_when="After quiet gap",
        description=(
            "Picks the meaningful things the User said about themselves in the "
            "Conversation, each from one message with their exact words. Small "
            "talk gives none. Code drops any whose quote isn’t word for word in "
            "its message."
        ),
        prompt_key=OBSERVATION_PROMPT.key,
        model_key=OBSERVATION_MODEL.key,
        thinking_key=OBSERVATION_THINKING.key,
    ),
    CoreService(
        name="Patterns",
        runs_when="After quiet gap, when the Conversation gave new Observations",
        description=(
            "Links each new Observation to the User’s Patterns (supports, "
            "contradicts or unclear), and starts a Pattern when at least 2 "
            "Observations share a similar situation and response. Code sets each "
            "Pattern’s status: Emerging, Established or Faded."
        ),
        prompt_key=PATTERN_PROMPT.key,
        model_key=PATTERN_MODEL.key,
        thinking_key=PATTERN_THINKING.key,
    ),
    CoreService(
        name="Formulations",
        runs_when="After quiet gap, when the Conversation gave new Observations",
        description=(
            "Writes or updates a hypothesis on why a Pattern happens, one call per "
            "Formulation: it weighs competing explanations, assesses each "
            "Observation and names what is missing and what to ask. Code finds the "
            "evidence and the knowledge entries, refuses a link to an entry it "
            "didn’t show, and sets every status and limit."
        ),
        prompt_key=FORMULATION_PROMPT.key,
        model_key=FORMULATION_MODEL.key,
        thinking_key=FORMULATION_THINKING.key,
    ),
    CoreService(
        name="Formulation made at once",
        runs_when=(
            "In the reply, when an Act Tier User asks for help and wants to look "
            "at why now"
        ),
        description=(
            "Writes a possible reason at once from what the User just said, "
            "grounded in one construct or mechanism entry it is shown, or says "
            "none fits. Code keeps their words as an Observation, refuses a link "
            "to an entry it didn’t show, and tells the reply to share it."
        ),
        prompt_key=FORMULATION_AT_ONCE_PROMPT.key,
        model_key=FORMULATION_AT_ONCE_MODEL.key,
        thinking_key=FORMULATION_AT_ONCE_THINKING.key,
    ),
    CoreService(
        name="Curiosity keeping",
        runs_when="After quiet gap, while Curiosities work",
        description=(
            "Writes the things Zeph wants to ask the User later, each with why, "
            "a “not before” day and how sensitive it is. Records how the User "
            "took the ones Zeph asked, closes ones no longer relevant, and "
            "closes the oldest waiting ones over the limit."
        ),
        prompt_key=CURIOSITY_KEEPING_PROMPT.key,
        model_key=CURIOSITY_KEEPING_MODEL.key,
        thinking_key=CURIOSITY_KEEPING_THINKING.key,
    ),
    CoreService(
        name="Journey judging",
        runs_when="After quiet gap",
        description=(
            "For each Journey raised in the Conversation, judges how the User "
            "answered its stage invitation (now, a time, not now, no) and whether "
            "the step raised was reached, brushed off or refused. Code then "
            "starts, schedules, pauses or deletes the Journey. With no Journey "
            "raised it makes no call."
        ),
        prompt_key=JOURNEY_JUDGING_PROMPT.key,
        model_key=JOURNEY_JUDGING_MODEL.key,
        thinking_key=JOURNEY_JUDGING_THINKING.key,
        extra_prompt_groups=(
            ExtraPromptGroup(
                "Exit criteria: Understand",
                (
                    EXIT_CRITERIA_GET_CONTEXT.key,
                    EXIT_CRITERIA_SHARE.key,
                    EXIT_CRITERIA_EXPLORE_TOGETHER.key,
                    EXIT_CRITERIA_AWARE.key,
                ),
            ),
            ExtraPromptGroup(
                "Exit criteria: Reflect",
                (
                    EXIT_CRITERIA_MEANING.key,
                    EXIT_CRITERIA_ORIGINS.key,
                    EXIT_CRITERIA_COSTS_AND_GAINS.key,
                    EXIT_CRITERIA_LINKS.key,
                    EXIT_CRITERIA_WHAT_I_SEE_NOW.key,
                ),
            ),
            ExtraPromptGroup(
                "Exit criteria: Act",
                (
                    EXIT_CRITERIA_CHOOSE_A_CHANGE.key,
                    EXIT_CRITERIA_PICK_A_PRACTICE.key,
                    EXIT_CRITERIA_PLAN.key,
                    EXIT_CRITERIA_TRY_AND_FOLLOW_UP.key,
                    EXIT_CRITERIA_REVIEW.key,
                ),
            ),
        ),
    ),
    CoreService(
        name="Journey Follow-up",
        runs_when="At the time agreed",
        description=(
            "When the day and time a User agreed to come back to a Journey step "
            "comes, writes the message Zeph sends, from the step, its goal and "
            "what was agreed. Not a Check-in: it ignores Quiet Hours and Check-in "
            "limits, waits during a Check-in Pause, and mid-Conversation is woven "
            "into the reply instead. Also writes a Promised Topic Zeph sends at "
            "the time of day the User named, when no chat raised it by then."
        ),
        prompt_key=JOURNEY_FOLLOW_UP_PROMPT.key,
        model_key=JOURNEY_FOLLOW_UP_MODEL.key,
        thinking_key=JOURNEY_FOLLOW_UP_THINKING.key,
        extra_prompt_keys=(PROMISED_TOPIC_FOLLOW_UP_PROMPT.key,),
    ),
    CoreService(
        name="Move Outcome keeping",
        runs_when="After quiet gap",
        description=(
            "Writes what Zeph learned about each Move it made: the situation, "
            "how the User felt, whether it helped, didn’t or was mixed, and "
            "why. Runs only when the Conversation’s Casual Plans made a "
            "Move. Users see these under “What helps you”."
        ),
        prompt_key=MOVE_OUTCOME_KEEPING_PROMPT.key,
        model_key=MOVE_OUTCOME_KEEPING_MODEL.key,
        thinking_key=MOVE_OUTCOME_KEEPING_THINKING.key,
    ),
    CoreService(
        name="User Portrait",
        runs_when="After quiet gap, and after a deletion",
        description=(
            "Writes a short picture of the User from their Memory Items, Life "
            "Threads, Move Outcomes and newest Day Summaries: who "
            "they are, what’s going on now, recurring themes, what helps and "
            "what doesn’t, and where they stand on their Goals. Every "
            "Understanding, Casual Plan and reply sees it. When the User deletes "
            "a Memory Item, Life Thread, Move Outcome or Summary, it is written "
            "again without it."
        ),
        prompt_key=PORTRAIT_PROMPT.key,
        model_key=PORTRAIT_MODEL.key,
        thinking_key=PORTRAIT_THINKING.key,
    ),
    CoreService(
        name="Personal Sticker keeping",
        runs_when="After quiet gap, when the User sent stickers",
        description=(
            "Keeps the stickers a User sent whose meaning was clear, each with "
            "a “when to use” note about the moment, so Zeph can reply in their "
            "own stickers. Runs only while Personal Stickers works for them."
        ),
        prompt_key=PERSONAL_STICKER_KEEPING_PROMPT.key,
        model_key=PERSONAL_STICKER_KEEPING_MODEL.key,
        thinking_key=PERSONAL_STICKER_KEEPING_THINKING.key,
    ),
    CoreService(
        name="Check-ins",
        runs_when=(
            "Scheduler tick, for Users who are due; after a reply offered a "
            "Woven-in Check-in"
        ),
        description=(
            "Decides whether to reach out to a User who opted in, which "
            "Check-in Kind to use and what to say, or to skip and give space, "
            "from their recent Day Summaries and Memory Items. When one "
            "comes due mid-Conversation, the Casual Planner weighs it instead; "
            "this model, without thinking, then checks whether the reply "
            "brought it up, so it is logged only when sent."
        ),
        prompt_key=CHECK_IN_PROMPT.key,
        model_key=CHECK_IN_MODEL.key,
        thinking_key=CHECK_IN_THINKING.key,
    ),
)


EDITABLE_SETTINGS_BY_KEY: dict[str, EditableSetting] = {
    setting.key: setting for setting in EDITABLE_SETTINGS
}


@dataclass(frozen=True)
class DashboardContent:
    """Admin-managed settings the Dashboard shows to Users.

    The words around them are Copy (ADR-0019).

    Attributes:
        onboarding_reason_choices: The "What brings you here?" choices.
        message_retention_days: How many days messages are kept.
    """

    onboarding_reason_choices: list[str]
    message_retention_days: int


class InvalidSettingError(InvalidError):
    """Raised when a setting change is not allowed or its value is not valid."""


def checked_text_list(setting: EditableSetting, value: Any) -> list[str]:
    """Check a new list of words, trimming and lower-casing each.

    Args:
        setting: The list setting.
        value: The new value.

    Returns:
        The words, trimmed and lower-cased, with blank ones left out.

    Raises:
        InvalidSettingError: If the value is not a list of texts, or has no
            words in it.
    """
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise InvalidSettingError(f"The {setting.label} must be a list of words.")
    words = [item.strip().lower() for item in value if item.strip()]
    if not words:
        raise InvalidSettingError(f"The {setting.label} needs at least one word.")
    return words


def checked_text_lines(setting: EditableSetting, value: Any) -> list[str]:
    """Check a new list of texts, trimming each and keeping it as written.

    Args:
        setting: The list setting.
        value: The new value.

    Returns:
        The texts, trimmed, with blank ones left out.

    Raises:
        InvalidSettingError: If the value is not a list of texts, has no
            text in it, or has one longer than the setting allows.
    """
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise InvalidSettingError(f"The {setting.label} must be a list of texts.")
    texts = [item.strip() for item in value if item.strip()]
    if not texts:
        raise InvalidSettingError(f"The {setting.label} needs at least one text.")
    if any(len(text) > setting.max_length for text in texts):
        raise InvalidSettingError(
            f"Each of the {setting.label} must be at most "
            f"{setting.max_length} characters."
        )
    return texts


def check_waits_fit_under_the_cap(
    settings: PlatformSettings, values: Mapping[str, Any]
) -> None:
    """Check the Message wait cap is at least as long as each wait, after a change.

    Only a change to a wait or the cap is checked, so other settings can
    always be saved.

    Args:
        settings: The platform settings before the change.
        values: The checked new value for each setting key being changed.

    Raises:
        InvalidSettingError: If the cap would be shorter than any of the
            three waits.
    """
    keys_checked = {wait.key for wait in MESSAGE_WAITS} | {MESSAGE_WAIT_CAP_SECONDS.key}
    if not keys_checked & values.keys():
        return
    longest_wait = max(
        values.get(wait.key, settings.get(wait)) for wait in MESSAGE_WAITS
    )
    cap = values.get(
        MESSAGE_WAIT_CAP_SECONDS.key, settings.get(MESSAGE_WAIT_CAP_SECONDS)
    )
    if cap < longest_wait:
        raise InvalidSettingError(
            f"The Wait cap must be at least the longest wait ({longest_wait} seconds)."
        )


def thinking_for_model(settings: PlatformSettings, model: str, wanted: bool) -> bool:
    """Say whether a call should ask its model to think.

    Args:
        settings: The platform settings.
        model: The model the call uses.
        wanted: Whether the caller wants the model to think.

    Returns:
        True for a model that always thinks, False for one that can't
        think, and what the caller wants for any other model.
    """
    if model in settings.get(MODELS_THAT_ALWAYS_THINK):
        return True
    if model in settings.get(MODELS_THAT_CANNOT_THINK):
        return False
    return wanted


def thinking_to_use(
    settings: PlatformSettings, model: Setting[str], thinking: Setting[bool]
) -> bool:
    """Say whether a core service's call should ask its model to think.

    Args:
        settings: The platform settings.
        model: The setting holding the model the service uses.
        thinking: The setting holding the service's thinking switch.

    Returns:
        True if the model always thinks, or the switch is on and the model
        can think.
    """
    return thinking_for_model(settings, settings.get(model), settings.get(thinking))


def with_thinking_fitted_to_the_models(
    settings: PlatformSettings, values: Mapping[str, Any]
) -> dict[str, Any]:
    """Keep each core service's thinking as its model needs it, after a change.

    Thinking stays off for a model that can't think and on for one that
    always thinks. Only a service whose model or thinking is being changed
    is looked at, so other settings can always be saved.

    Args:
        settings: The platform settings before the change.
        values: The checked new value for each setting key being changed.

    Returns:
        The values to save: the ones given, plus thinking off for each
        service on a model that can't think whose thinking is saved as on,
        and thinking on for each service on a model that always thinks
        whose thinking is saved as off.

    Raises:
        InvalidSettingError: If thinking would be turned on for a model
            that can't think, or off for a model that always thinks.
    """
    models_that_cannot_think = settings.get(MODELS_THAT_CANNOT_THINK)
    models_that_always_think = settings.get(MODELS_THAT_ALWAYS_THINK)
    fitted_values = dict(values)
    for service in CORE_SERVICES:
        if not {service.model_key, service.thinking_key} & values.keys():
            continue
        model = values.get(service.model_key, settings.values[service.model_key])
        label = EDITABLE_SETTINGS_BY_KEY[service.thinking_key].label
        new_thinking = values.get(service.thinking_key)
        saved_thinking = settings.values[service.thinking_key]
        if model in models_that_always_think:
            if new_thinking is False:
                raise InvalidSettingError(
                    f"The {label} can't be off: {model} always thinks."
                )
            if not saved_thinking:
                fitted_values[service.thinking_key] = True
        elif model in models_that_cannot_think:
            if new_thinking:
                raise InvalidSettingError(
                    f"The {label} can't be on: {model} can't think."
                )
            if saved_thinking:
                fitted_values[service.thinking_key] = False
    return fitted_values


class PlatformSettingsService:
    """Lets Admins read and change the platform settings they manage.

    Every core service reads its settings when it runs, so a saved change
    applies to the next message without a restart (ADR-0004).
    """

    def __init__(self, settings: PlatformSettingsRepository, clock: Clock) -> None:
        """Set up the service.

        Args:
            settings: Where platform settings are stored.
            clock: Tells the current time.
        """
        self._settings = settings
        self._clock = clock
        self._editable_by_key = {setting.key: setting for setting in EDITABLE_SETTINGS}

    def list_editable(self) -> list[StoredSetting]:
        """Read every setting Admins may change.

        Returns:
            The settings with when and by whom they were last saved.
        """
        return self._settings.get_many(list(self._editable_by_key))

    def dashboard_content(self) -> DashboardContent:
        """Read the Admin-managed settings the Dashboard shows to Users.

        Returns:
            The onboarding choices and how long messages are kept.
        """
        settings = self._settings.load()
        return DashboardContent(
            onboarding_reason_choices=settings.get(ONBOARDING_REASON_CHOICES),
            message_retention_days=settings.get(MESSAGE_RETENTION_DAYS),
        )

    def model_choices(self) -> list[str]:
        """List the models Admins can pick for a core service.

        Returns:
            The model names.
        """
        return self._settings.load().get(AVAILABLE_MODELS)

    def models_that_cannot_think(self) -> list[str]:
        """List the models whose thinking can't be turned on.

        Returns:
            The model names.
        """
        return self._settings.load().get(MODELS_THAT_CANNOT_THINK)

    def models_that_always_think(self) -> list[str]:
        """List the models whose thinking can't be turned off.

        Returns:
            The model names.
        """
        return self._settings.load().get(MODELS_THAT_ALWAYS_THINK)

    def update(self, admin: User, values: Mapping[str, Any]) -> list[StoredSetting]:
        """Check and save setting changes, all together or not at all.

        A core service changed to a model that can't think gets its thinking
        saved as off, and one changed to a model that always thinks gets it
        saved as on.

        Args:
            admin: The Admin making the change.
            values: The new value for each setting key.

        Returns:
            Every editable setting after the change.

        Raises:
            InvalidSettingError: If a key may not be changed, a value is not
                valid, the Message wait cap would be shorter than a wait, or
                thinking would be on for a model that can't think, or off
                for a model that always thinks; nothing is saved.
        """
        checked_values = {
            key: self.checked_value(key, value) for key, value in values.items()
        }
        settings = self._settings.load()
        check_waits_fit_under_the_cap(settings, checked_values)
        values_to_save = with_thinking_fitted_to_the_models(settings, checked_values)
        if values_to_save:
            self._settings.save_many(values_to_save, self._clock.now(), admin.id)
        return self.list_editable()

    def checked_value(self, key: str, value: Any) -> Any:
        """Check one new value against its setting's rule, without saving it.

        Args:
            key: The setting's key.
            value: The new value.

        Returns:
            The value to save; text has surrounding spaces removed.

        Raises:
            InvalidSettingError: If the key may not be changed or the value
                does not meet the rule.
        """
        setting = self._editable_by_key.get(key)
        if setting is None:
            raise InvalidSettingError(f"'{key}' can't be changed here.")
        if setting.kind == SettingKind.TEXT:
            if not isinstance(value, str) or not value.strip():
                raise InvalidSettingError(f"The {setting.label} needs some text.")
            if len(value) > setting.max_length:
                raise InvalidSettingError(
                    f"The {setting.label} must be at most "
                    f"{setting.max_length} characters."
                )
            for placeholder in setting.required_placeholders:
                if placeholder.text not in value:
                    raise InvalidSettingError(
                        f"The {setting.label} must include {placeholder.text}, "
                        f"{placeholder.meaning}."
                    )
            return value.strip()
        if setting.kind == SettingKind.WHOLE_NUMBER:
            is_whole_number = isinstance(value, int) and not isinstance(value, bool)
            if not is_whole_number or not setting.minimum <= value <= setting.maximum:
                raise InvalidSettingError(
                    f"The {setting.label} must be a whole number from "
                    f"{setting.minimum} to {setting.maximum}."
                )
            return value
        if setting.kind == SettingKind.ON_OFF:
            if not isinstance(value, bool):
                raise InvalidSettingError(f"The {setting.label} must be on or off.")
            return value
        if setting.kind == SettingKind.TEXT_LIST:
            return checked_text_list(setting, value)
        if setting.kind == SettingKind.TEXT_LINES:
            return checked_text_lines(setting, value)
        if setting.kind == SettingKind.HOURS_BY_FREQUENCY:
            if not is_hours_by_frequency(value, setting.minimum, setting.maximum):
                raise InvalidSettingError(
                    f"The {setting.label} must give each frequency a whole "
                    f"number of hours from {setting.minimum} to {setting.maximum}."
                )
            return value
        if value not in self.model_choices():
            raise InvalidSettingError(
                f"The {setting.label} must be one of the listed models."
            )
        return value
