"""Journey check rules: plain code, no model calls (ADR-0051).

The Journey check model reads the User's latest message on an Understand
Journey and says whether its state changes. These functions write what it
is shown, read its answer and say which changes each state allows. Code
applies a change only when its quote is the User's own words, word for
word; the Journey check (`core/journey_check.py`) does that. The answer
also carries the Journey's memory updates (`core/journey_memory_rules.py`).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from companion.core.formulation_rules import hypothesis_with_scope
from companion.core.journey_evidence import WITH_CONTEXT
from companion.core.journey_memory_rules import (
    MemoryUpdates,
    NumberedMemory,
    describe_journey_so_far,
    read_memory_updates,
)
from companion.core.journey_rules import (
    EXIT_CRITERIA_SETTINGS,
    STEP_GOALS,
    STEP_NAMES,
)
from companion.core.json_answer import read_json_object, read_text
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    Formulation,
    Journey,
    JourneyStepName,
    UserSnapshot,
)
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.stage_planner import describe_steps_so_far


class StateChange(StrEnum):
    """What the Journey check says happens to an Understand Journey's state."""

    NONE = "none"
    TO_SHARE = "to_share"
    SHARED = "shared"
    AWARE = "aware"
    REVISED = "revised"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"


CHANGES_BY_STATE: Mapping[JourneyStepName, frozenset[StateChange]] = {
    JourneyStepName.GET_CONTEXT: frozenset({StateChange.TO_SHARE}),
    JourneyStepName.SHARE: frozenset({StateChange.SHARED}),
    JourneyStepName.EXPLORE_TOGETHER: frozenset(
        {
            StateChange.AWARE,
            StateChange.REVISED,
            StateChange.REJECTED,
            StateChange.INCONCLUSIVE,
        }
    ),
}
QUOTE_NOT_NEEDED = frozenset(
    {StateChange.NONE, StateChange.TO_SHARE, StateChange.INCONCLUSIVE}
)


@dataclass(frozen=True)
class JourneyCheckVerdict:
    """What the Journey check model said, read but not yet checked.

    Attributes:
        state_change: The change it said happens; NONE for none.
        quote: The User's words it rests on; None for none given.
        note: One line on what the quote shows; None for none given.
        memory_updates: What it says changes in the Journey's memory.
    """

    state_change: StateChange
    quote: str | None
    note: str | None
    memory_updates: MemoryUpdates = field(default_factory=MemoryUpdates)


def allowed_changes(state: JourneyStepName) -> frozenset[StateChange]:
    """List the changes a state allows, besides none.

    Args:
        state: The Understand Journey's state.

    Returns:
        Get context: to Share. Share: shared (their yes). Explore it
        together: aware, revised, rejected or inconclusive. Aware: none.
    """
    return CHANGES_BY_STATE.get(state, frozenset())


def read_journey_check(
    answer: str, state: JourneyStepName
) -> JourneyCheckVerdict | None:
    """Read the Journey check model's answer.

    Args:
        answer: The model's answer: JSON, maybe with prose or ```json marks
            around it, with "state_change", "quote", "note" and
            "memory_updates".
        state: The state it judged.

    Returns:
        The verdict; None when it can't be read, gives an unknown change or
        one the state doesn't allow, or gives no quote for a change that
        needs one (every change but none, to Share and inconclusive).
    """
    parsed = read_json_object(answer)
    if parsed is None:
        return None
    try:
        change = StateChange(str(parsed.get("state_change")))
    except ValueError:
        return None
    if change != StateChange.NONE and change not in allowed_changes(state):
        return None
    quote = read_text(parsed.get("quote"))
    if quote is None and change not in QUOTE_NOT_NEEDED:
        return None
    return JourneyCheckVerdict(
        state_change=change,
        quote=quote,
        note=read_text(parsed.get("note")),
        memory_updates=read_memory_updates(parsed.get("memory_updates")),
    )


def describe_for_journey_check(
    snapshot: UserSnapshot,
    journey: Journey,
    state: JourneyStepName,
    formulation: Formulation,
    recent: RecentMessages,
    numbered: NumberedMemory,
) -> str:
    """Write what the Journey check is given.

    Args:
        snapshot: The User being answered.
        journey: The Understand Journey.
        state: Its state now.
        formulation: Its Formulation.
        recent: The Recent Messages, ending with their latest message.
        numbered: The Journey's memory, numbered.

    Returns:
        The time, the state with its goal, its Exit criteria (at Explore it
        together also Aware's), the changes it allows, the Formulation, the
        evidence so far, the "Journey so far" block and the recent messages.
    """
    settings = snapshot.settings
    criteria = settings.get(EXIT_CRITERIA_SETTINGS[state])
    if state == JourneyStepName.EXPLORE_TOGETHER:
        criteria = (
            f"{criteria}\n\nWhat counts as Aware:\n"
            f"{settings.get(EXIT_CRITERIA_SETTINGS[JourneyStepName.AWARE])}"
        )
    changes = ", ".join(
        sorted(change.value for change in allowed_changes(state) | {StateChange.NONE})
    )
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"The state: Understand, {STEP_NAMES[state]}.\n"
        f"What Zeph does in it: {STEP_GOALS[state]}\n"
        f"Its Exit criteria:\n{criteria}\n\n"
        f"The changes you may give now: {changes}\n\n"
        f"The possible reason: {hypothesis_with_scope(formulation)}\n"
        f"How the evidence leads there: {formulation.reasoning}\n\n"
        f"What they said at earlier states, in their own words, {WITH_CONTEXT}:\n"
        f"{describe_steps_so_far(journey)}\n\n"
        f"{describe_journey_so_far(formulation, numbered)}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )
