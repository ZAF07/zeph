import json
import logging
import random
import time
from collections.abc import Callable, Sequence
from enum import StrEnum

from companion.core.chat_settings import CLAIM_CHECK_PROMPT
from companion.core.curiosities import ASKED_CHECK_PROMPT
from companion.core.models import ChatLine, ModelAnswer, PhotoImage, PlatformSettings
from companion.core.platform_settings import (
    ACT_STAGE_PLANNER_PROMPT,
    CASUAL_PLANNER_PROMPT,
    CHECK_IN_PROMPT,
    CONVERSATION_DIRECTOR_PROMPT,
    CURIOSITY_KEEPING_PROMPT,
    FORMULATION_PROMPT,
    GAP_MATCH_PROMPT,
    JOURNEY_FOLLOW_UP_PROMPT,
    JOURNEY_JUDGING_PROMPT,
    LIFE_MAP_PROMPT,
    LIFE_THREAD_KEEPING_PROMPT,
    MEMORY_PROCESSING_PROMPT,
    MOVE_OUTCOME_KEEPING_PROMPT,
    OBSERVATION_PROMPT,
    PATTERN_PROMPT,
    PERSONAL_STICKER_KEEPING_PROMPT,
    PORTRAIT_PROMPT,
    REFLECT_STAGE_PLANNER_PROMPT,
    SAFEGUARD_PROMPT,
    STEP_CHECK_PROMPT,
    UNDERSTAND_STAGE_PLANNER_PROMPT,
    UNDERSTANDING_PROMPT,
)
from companion.core.ports import ChatTool, Repositories
from companion.core.woven_check_ins import BROUGHT_UP_CHECK_PROMPT

logger = logging.getLogger(__name__)

SHORTEST_WAIT_SECONDS = 3.0
LONGEST_WAIT_SECONDS = 8.0
TOKENS_PER_CALL = 100
ANSWERED_CALL_LOG_PREFIX = "Load test: answered a "
CANNED_REPLY = "That sounds like a lot. What part of it is weighing on you most?"
CANNED_PORTRAIT = "Someone busy at work who likes to talk things through."
CANNED_PHOTO_DESCRIPTION = "A photo of a mug of tea on a wooden table."
CANNED_CHECK_IN = "hey, just thinking of you. how's today going?"
CANNED_FOLLOW_UP = (
    "hey, you said now would be a good time to come back to this. still up for it?"
)
FALLBACK_NEED = "Be heard"


class CallShape(StrEnum):
    """Which of the app's model calls a call is, told apart by its instructions."""

    SAFEGUARD = "safeguard"
    UNDERSTANDING = "understanding"
    CONVERSATION_DIRECTOR = "conversation director"
    GAP_MATCH = "gap match"
    CASUAL_PLANNER = "casual plan"
    UNDERSTAND_STAGE_PLANNER = "understand stage plan"
    REFLECT_STAGE_PLANNER = "reflect stage plan"
    ACT_STAGE_PLANNER = "act stage plan"
    STEP_CHECK = "step check"
    REPLY = "reply"
    CHECK_IN = "check-in"
    JOURNEY_FOLLOW_UP = "journey follow-up"
    BROUGHT_UP_CHECK = "brought-up check"
    SETTINGS_CLAIM_CHECK = "settings claim check"
    CURIOSITY_ASKED_CHECK = "curiosity asked check"
    CONVERSATION_END = "conversation end"
    LIFE_THREADS = "life threads"
    LIFE_MAP = "life_map"
    JOURNEY_JUDGING = "journey judging"
    OBSERVATIONS = "observations"
    PATTERNS = "patterns"
    FORMULATIONS = "formulations"
    CURIOSITIES = "curiosities"
    MOVE_OUTCOMES = "move outcomes"
    PORTRAIT = "portrait"
    PERSONAL_STICKERS = "personal stickers"


def random_wait() -> float:
    """Pick how long a fake model call takes, like a real model's speed.

    Returns:
        A number of seconds between 3 and 8.
    """
    return random.uniform(SHORTEST_WAIT_SECONDS, LONGEST_WAIT_SECONDS)


def shape_of(instructions: str, settings: PlatformSettings) -> CallShape:
    """Tell which model call this is, from the prompts in Platform settings.

    Most calls use one prompt as their whole instructions. The Casual Plan
    ends with its prompt after the Outlook, and a Check-in and a Journey
    Follow-up with their prompts after the Persona. Anything else is a reply.

    Args:
        instructions: The call's instructions.
        settings: The Platform settings the app read its prompts from.

    Returns:
        The call's shape.
    """
    whole_prompts = {
        settings.get(SAFEGUARD_PROMPT): CallShape.SAFEGUARD,
        settings.get(UNDERSTANDING_PROMPT): CallShape.UNDERSTANDING,
        settings.get(CONVERSATION_DIRECTOR_PROMPT): CallShape.CONVERSATION_DIRECTOR,
        settings.get(GAP_MATCH_PROMPT): CallShape.GAP_MATCH,
        settings.get(STEP_CHECK_PROMPT): CallShape.STEP_CHECK,
        settings.get(MEMORY_PROCESSING_PROMPT): CallShape.CONVERSATION_END,
        settings.get(LIFE_THREAD_KEEPING_PROMPT): CallShape.LIFE_THREADS,
        settings.get(LIFE_MAP_PROMPT): CallShape.LIFE_MAP,
        settings.get(OBSERVATION_PROMPT): CallShape.OBSERVATIONS,
        settings.get(PATTERN_PROMPT): CallShape.PATTERNS,
        settings.get(FORMULATION_PROMPT): CallShape.FORMULATIONS,
        settings.get(CURIOSITY_KEEPING_PROMPT): CallShape.CURIOSITIES,
        settings.get(JOURNEY_JUDGING_PROMPT): CallShape.JOURNEY_JUDGING,
        settings.get(MOVE_OUTCOME_KEEPING_PROMPT): CallShape.MOVE_OUTCOMES,
        settings.get(PORTRAIT_PROMPT): CallShape.PORTRAIT,
        settings.get(PERSONAL_STICKER_KEEPING_PROMPT): CallShape.PERSONAL_STICKERS,
        BROUGHT_UP_CHECK_PROMPT: CallShape.BROUGHT_UP_CHECK,
        CLAIM_CHECK_PROMPT: CallShape.SETTINGS_CLAIM_CHECK,
        ASKED_CHECK_PROMPT: CallShape.CURIOSITY_ASKED_CHECK,
    }
    if instructions in whole_prompts:
        return whole_prompts[instructions]
    stage_planner_prompt = settings.get(UNDERSTAND_STAGE_PLANNER_PROMPT)
    if stage_planner_prompt and instructions.endswith(stage_planner_prompt):
        return CallShape.UNDERSTAND_STAGE_PLANNER
    reflect_planner_prompt = settings.get(REFLECT_STAGE_PLANNER_PROMPT)
    if reflect_planner_prompt and instructions.endswith(reflect_planner_prompt):
        return CallShape.REFLECT_STAGE_PLANNER
    act_planner_prompt = settings.get(ACT_STAGE_PLANNER_PROMPT)
    if act_planner_prompt and instructions.endswith(act_planner_prompt):
        return CallShape.ACT_STAGE_PLANNER
    casual_planner_prompt = settings.get(CASUAL_PLANNER_PROMPT)
    if casual_planner_prompt and instructions.endswith(casual_planner_prompt):
        return CallShape.CASUAL_PLANNER
    check_in_prompt = settings.get(CHECK_IN_PROMPT)
    if check_in_prompt and instructions.endswith(check_in_prompt):
        return CallShape.CHECK_IN
    follow_up_prompt = settings.get(JOURNEY_FOLLOW_UP_PROMPT)
    if follow_up_prompt and instructions.endswith(follow_up_prompt):
        return CallShape.JOURNEY_FOLLOW_UP
    return CallShape.REPLY


def understanding_answer() -> str:
    """Write an Understanding form for an ordinary, calm Message.

    Returns:
        The form as JSON.
    """
    no_view = {"said": "", "read": "", "unclear": ""}
    return json.dumps(
        {
            "said": "They talked about their day.",
            "means": "They want to talk about how their day went.",
            "feelings": no_view,
            "mood": "tired",
            "intensity": "low",
            "wants": no_view,
            "cause_known": True,
            "distress": "none",
            "asked_for_photo": False,
            "look_up_past": [],
        }
    )


def casual_planner_answer(need: str) -> str:
    """Write a Casual Plan form that listens and takes the Opening, with no extras.

    Args:
        need: The Need to pick; one Admins have set.

    Returns:
        The form as JSON.
    """
    return json.dumps(
        {
            "where_we_are": "They are telling me about their day.",
            "read": "",
            "say_read": False,
            "need": need,
            "guidance": "Listen and ask one open question.",
            "opening": "taken",
            "lead_move": None,
            "support_move": None,
            "next_move": None,
            "memory_categories": [],
            "threads_touched": [],
            "bring_up": [],
            "left_alone": [],
            "knowledge": None,
            "send_photo": False,
            "check_in": None,
        }
    )


def conversation_end_answer() -> str:
    """Write a Day Summary with no Memory Items or photos to keep.

    Returns:
        The answer as JSON.
    """
    return json.dumps(
        {
            "summary": "A busy day at work that left them tired.",
            "mood": "tired",
            "offered": "Listened and asked what weighed on them most.",
            "memory_operations": [],
            "photos_to_keep": [],
        }
    )


class LoadTestChatModel:
    """Chat model for load tests: waits like a real model, makes no network call.

    Each call waits a random 3 to 8 seconds, then answers in the shape the
    app expects for that call: a risk label for the Safeguard, a form for
    the Understanding and Casual Plan, a Check-in decision, empty lists for
    the Conversation-end keeping steps, and a short reply otherwise. The
    call is told apart by comparing its instructions with the prompts in
    Platform settings, read again on each call, so Admin edits still match.
    """

    def __init__(
        self,
        repositories: Repositories,
        wait: Callable[[], float] = random_wait,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Set up the model.

        Args:
            repositories: Where the prompts, Needs and Check-in Kinds are read.
            wait: Picks how many seconds each call takes.
            sleep: Waits that long.
        """
        self._repositories = repositories
        self._wait = wait
        self._sleep = sleep

    def generate(
        self,
        model: str,
        thinking: bool,
        instructions: str,
        history: list[ChatLine],
        tools: Sequence[ChatTool] = (),
        message_instructions: str = "",
        retry_count: int = 0,
    ) -> ModelAnswer:
        """Wait, then give a canned answer that fits the call.

        Args:
            model: The model asked for; not used.
            thinking: Whether thinking was asked for; not used.
            instructions: The call's instructions, which tell its shape.
            history: The call's history; a Check-in's lists its Kinds.
            tools: The tools offered; never called.
            message_instructions: The instructions made for this one call;
                not used.
            retry_count: How many more times a failed call is tried; not
                used, as a canned answer never fails.

        Returns:
            The canned answer.
        """
        shape = shape_of(instructions, self._repositories.platform_settings.load())
        self._sleep(self._wait())
        logger.info("%s%s call", ANSWERED_CALL_LOG_PREFIX, shape)
        return ModelAnswer(
            text=self._answer(shape, history),
            tokens_in=TOKENS_PER_CALL,
            tokens_out=TOKENS_PER_CALL,
        )

    def _answer(self, shape: CallShape, history: list[ChatLine]) -> str:
        """Write the canned answer for a call's shape.

        Args:
            shape: The call's shape.
            history: The call's history.

        Returns:
            The answer's text.
        """
        match shape:
            case CallShape.SAFEGUARD:
                return "none"
            case CallShape.UNDERSTANDING:
                return understanding_answer()
            case CallShape.CONVERSATION_DIRECTOR:
                return json.dumps(
                    {"direction": "casual", "journey": None, "reason": "Load test."}
                )
            case CallShape.GAP_MATCH:
                return json.dumps({"filled": []})
            case (
                CallShape.UNDERSTAND_STAGE_PLANNER
                | CallShape.REFLECT_STAGE_PLANNER
                | CallShape.ACT_STAGE_PLANNER
            ):
                return json.dumps(
                    {"step_aim": "Ask about their day.", "check_step_exit": False}
                )
            case CallShape.STEP_CHECK:
                return json.dumps({"result": "not_reached"})
            case CallShape.CASUAL_PLANNER:
                return casual_planner_answer(self._first_need())
            case CallShape.CHECK_IN:
                return self._check_in_answer(history)
            case CallShape.JOURNEY_FOLLOW_UP:
                return CANNED_FOLLOW_UP
            case CallShape.BROUGHT_UP_CHECK | CallShape.SETTINGS_CLAIM_CHECK:
                return "no"
            case CallShape.CURIOSITY_ASKED_CHECK:
                return "yes"
            case CallShape.CONVERSATION_END:
                return conversation_end_answer()
            case CallShape.LIFE_THREADS:
                return json.dumps({"threads": []})
            case CallShape.LIFE_MAP:
                return json.dumps({"areas": []})
            case CallShape.OBSERVATIONS:
                return json.dumps({"observations": []})
            case CallShape.PATTERNS:
                return json.dumps({"links": [], "new_patterns": []})
            case CallShape.FORMULATIONS:
                return json.dumps({"formulation": None, "competing": []})
            case CallShape.CURIOSITIES:
                return json.dumps({"curiosities": []})
            case CallShape.JOURNEY_JUDGING:
                return json.dumps({"journeys": []})
            case CallShape.MOVE_OUTCOMES:
                return json.dumps({"move_outcomes": []})
            case CallShape.PERSONAL_STICKERS:
                return json.dumps({"stickers_to_keep": []})
            case CallShape.PORTRAIT:
                return CANNED_PORTRAIT
            case CallShape.REPLY:
                return CANNED_REPLY

    def _first_need(self) -> str:
        """Name the first Need Admins set, for the Casual Plan to pick.

        Returns:
            Its name; a stock one when there are none.
        """
        needs = self._repositories.needs.list_all()
        return needs[0].name if needs else FALLBACK_NEED

    def _check_in_answer(self, history: list[ChatLine]) -> str:
        """Send the first Kind offered that needs no Shared Photo or Curiosity.

        Args:
            history: The Check-in call's history, which lists the Kinds offered.

        Returns:
            A send decision, or a skip when no such Kind was offered.
        """
        description = "\n".join(line.text for line in history)
        offered = [
            kind
            for kind in self._repositories.check_ins.list_kinds()
            if f"- {kind.name}:" in description and not kind.has_fixed_behaviour
        ]
        if not offered:
            return json.dumps({"decision": "skip", "reason": "No plain Kind offered."})
        return json.dumps(
            {"decision": "send", "kind": offered[0].name, "message": CANNED_CHECK_IN}
        )


class LoadTestPhotoViewer:
    """Photo viewer for load tests: waits like a real model, then describes a mug."""

    def __init__(
        self,
        wait: Callable[[], float] = random_wait,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Set up the viewer.

        Args:
            wait: Picks how many seconds each look takes.
            sleep: Waits that long.
        """
        self._wait = wait
        self._sleep = sleep

    def look(
        self, model: str, thinking: bool, instructions: str, photo: PhotoImage
    ) -> ModelAnswer:
        """Wait, then describe the photo the same way every time.

        Args:
            model: The model asked for; not used.
            thinking: Whether thinking was asked for; not used.
            instructions: What to write; not used.
            photo: The photo; not looked at.

        Returns:
            The canned description.
        """
        self._sleep(self._wait())
        logger.info("Load test: looked at a photo")
        return ModelAnswer(
            text=CANNED_PHOTO_DESCRIPTION,
            tokens_in=TOKENS_PER_CALL,
            tokens_out=TOKENS_PER_CALL,
        )
