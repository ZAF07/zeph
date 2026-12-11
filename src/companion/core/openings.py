from collections.abc import Mapping, Sequence
from typing import Any

from companion.core.curiosities import NumberedCuriosity
from companion.core.models import CasualPlanForm, OpeningCall

OPENING_KEY = "opening"
OPENING_FIELD_IN_PROMPT = f'"{OPENING_KEY}"'
CALLS_A_PLAN_MAY_MAKE = frozenset(OpeningCall) - {
    OpeningCall.HELD_BACK_WITHOUT_VALID_REASON
}
TAKE_THE_OPENING_NOTE = (
    'Your plan for this reply gave no listed value in "opening", or said '
    '"overwhelmed" when the Understanding does not. Holding back at an '
    "Opening without a listed reason is not allowed. Plan again. Either ask "
    'toward the learning aim in this reply ("opening": "taken", and say in '
    '"guidance" what to ask), or give the one listed value that is true: '
    "mid_story, busy, leaving, overwhelmed, asked_to_stop or "
    "urgent_new_topic. A light or happy mood, a short or closing reply, a "
    'late hour and "keep it light" are not reasons.'
)
LIFE_MAP_WAITED_NOTE = (
    "Your plan took the Opening but left out Curiosity [{number}], a Life Map "
    "one that has waited {chats} chats. It gets the first free Opening. Plan "
    'again and ask it in this reply: put it in "bring_up" and make it the '
    "learning aim."
)


def prompt_asks_for_opening(prompt: str) -> bool:
    """Say whether a Casual Planner prompt asks the plan for its Opening call.

    An Admin-edited prompt without the field can't be held to it.

    Args:
        prompt: The Casual Planner prompt in use.

    Returns:
        True when the prompt names the "opening" field.
    """
    return OPENING_FIELD_IN_PROMPT in prompt


def read_opening_call(parsed: Mapping[str, Any]) -> OpeningCall | None:
    """Read what a Casual Plan says it did about an Opening.

    Args:
        parsed: The Casual Planner model's JSON form.

    Returns:
        None when the form has no "opening" at all; the listed value it
        gave; otherwise held back without a valid reason, since anything
        else is not a reason to hold back.
    """
    if OPENING_KEY not in parsed:
        return None
    value = parsed[OPENING_KEY]
    if not isinstance(value, str):
        return OpeningCall.HELD_BACK_WITHOUT_VALID_REASON
    try:
        call = OpeningCall(value.strip().lower())
    except ValueError:
        return OpeningCall.HELD_BACK_WITHOUT_VALID_REASON
    if call not in CALLS_A_PLAN_MAY_MAKE:
        return OpeningCall.HELD_BACK_WITHOUT_VALID_REASON
    return call


def settle_opening(
    call: OpeningCall | None, overwhelmed: bool, asked_for: bool
) -> OpeningCall | None:
    """Keep a plan's Opening call only when code agrees it holds.

    Args:
        call: What the plan said; None when it didn't say.
        overwhelmed: Whether the Understanding reads them as Overwhelmed.
        asked_for: Whether the prompt in use asks the plan for its Opening
            call (`prompt_asks_for_opening`).

    Returns:
        None when the prompt doesn't ask for it and the plan didn't say.
        Otherwise: Overwhelmed whenever the Understanding says so, since
        that is never an Opening; held back without a valid reason when the
        plan left it out, or said Overwhelmed and the Understanding
        doesn't; the plan's call in every other case.
    """
    if call is None and not asked_for:
        return None
    if overwhelmed:
        return OpeningCall.OVERWHELMED
    if call is None or call == OpeningCall.OVERWHELMED:
        return OpeningCall.HELD_BACK_WITHOUT_VALID_REASON
    return call


def retry_note(
    form: CasualPlanForm,
    offered: Sequence[NumberedCuriosity],
    promised_topic_waits: bool = False,
) -> str | None:
    """Say what to tell the Casual Planner when its plan must be made again.

    Args:
        form: The plan's form, its Opening call settled (`settle_opening`).
        offered: The Curiosities it could ask under the Need it picked.
        promised_topic_waits: Whether a Promised Topic waits to be raised in
            this reply; it comes first, so the Opening isn't free.

    Returns:
        A note when it held back without a valid reason, or took the Opening
        but passed over a Life Map Curiosity that waited long enough; None
        when the plan is used as it is. A waiting Promised Topic, and
        following up a Curiosity already asked in the Conversation, come
        before the Life Map one.
    """
    if form.opening == OpeningCall.HELD_BACK_WITHOUT_VALID_REASON:
        return TAKE_THE_OPENING_NOTE
    opening_is_free = (
        form.opening == OpeningCall.TAKEN
        and not form.follow_up_curiosity
        and not promised_topic_waits
    )
    if not opening_is_free:
        return None
    waited_long = next(
        (item for item in offered if item.chats_waited is not None), None
    )
    if waited_long is None:
        return None
    asked_ids = {chosen.curiosity_id for chosen in form.curiosities}
    if waited_long.curiosity.id in asked_ids:
        return None
    return LIFE_MAP_WAITED_NOTE.format(
        number=waited_long.number, chats=waited_long.chats_waited
    )
