"""Learning Aims: what Zeph is trying to understand about the User (ADR-0037).

The Casual Planner model writes a Learning Aim in its form, and each later Reply
Plan of the Conversation is shown it, so Zeph holds one aim across replies
instead of deciding fresh each time. The last aim carries over a break and
into a Check-in.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from companion.core.curiosities import NumberedCuriosity
from companion.core.held_learning_aims import BRUSHED_OFF, describe_progress
from companion.core.life_map import read_life_area
from companion.core.life_threads import RemindedThread
from companion.core.models import (
    CasualPlan,
    LearningAim,
    LearningAimPurpose,
    LearningAimShape,
    LearningAimSource,
    LearningAimStatus,
)
from companion.core.understanding import read_form_text, read_text_list

SOURCE_WORDS = {
    LearningAimSource.CONVERSATION: "from the conversation",
    LearningAimSource.CURIOSITY: "from a Curiosity",
    LearningAimSource.THREAD: "from a Life Thread",
    LearningAimSource.ENGAGING: "keeping it engaging",
}
PURPOSE_WORDS = {
    LearningAimPurpose.LIFE_MAP: "for the Life Map",
    LearningAimPurpose.NATURAL_CHAT: "for natural chat",
    LearningAimPurpose.LEAD: "a Lead",
}


def read_learning_aim_purpose(value: Any) -> LearningAimPurpose | None:
    """Read the purpose the model gave a Learning Aim.

    Args:
        value: The `purpose` field's value, e.g. "life_map".

    Returns:
        The purpose; None if it names none.
    """
    if value in {purpose.value for purpose in LearningAimPurpose}:
        return LearningAimPurpose(value)
    return None


def find_listed[Item](value: Any, by_number: dict[int, Item]) -> Item | None:
    """Find the item a number in the form names, from a list the model was shown.

    Args:
        value: The number, as the model wrote it.
        by_number: The items the model was shown, by number.

    Returns:
        The item; None if the value isn't a whole number in the list.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return by_number.get(value)


def read_changed_because(value: Any) -> str:
    """Read why a Learning Aim changed, keeping a brush-off as its fixed value.

    Args:
        value: The `changed_because` field's value, e.g. "brushed off".

    Returns:
        "brushed_off" for a brush-off however it is written, otherwise the
        text; "" when it isn't text.
    """
    text = read_form_text(value)
    written_as_words = text.lower().replace("-", " ").replace("_", " ")
    return BRUSHED_OFF if written_as_words == "brushed off" else text


def read_learning_aim(
    value: Any,
    curiosities_by_number: dict[int, NumberedCuriosity],
    threads_by_number: dict[int, RemindedThread],
    pattern_numbers: Collection[int] = (),
) -> LearningAim | None:
    """Read the form's `learning_aim` field.

    An aim points at a due Curiosity only when it comes from one, and at a
    reminded Life Thread only when it comes from one, so at most one is
    set; a number not in the list shown is dropped and the aim kept. Its
    life area is kept only for a Life Map aim. A purpose other than Life Map,
    Natural chat or Lead, such as the retired Journey, reads as none. A Lead
    keeps its moment (the aim's own words when it gives none); one that
    names a Pattern it was shown as covering the moment is no Lead, and is
    held for natural chat.

    Args:
        value: The field's value, e.g. {"aim": "...", "from":
            "conversation", "status": "learning", "learned_so_far": [...],
            "still_missing": [...], "changed_because": null}.
        curiosities_by_number: The due Curiosities the model was shown, by
            number.
        threads_by_number: The Life Threads the model was shown, by number.
        pattern_numbers: The numbers of the Patterns the model was shown.

    Returns:
        The aim; None if the value isn't an object with an aim, a known
        "from" and a known status. A brush-off is saved as "brushed_off"
        however it is written. A missing or odd purpose reads as none.
    """
    if not isinstance(value, dict):
        return None
    aim = read_form_text(value.get("aim"))
    source_written = value.get("from")
    status_written = value.get("status")
    if (
        not aim
        or source_written not in {item.value for item in LearningAimSource}
        or status_written not in {item.value for item in LearningAimStatus}
    ):
        return None
    source = LearningAimSource(source_written)
    curiosity = (
        find_listed(value.get("curiosity"), curiosities_by_number)
        if source == LearningAimSource.CURIOSITY
        else None
    )
    thread = (
        find_listed(value.get("thread"), threads_by_number)
        if source == LearningAimSource.THREAD
        else None
    )
    purpose = read_learning_aim_purpose(value.get("purpose"))
    covered = find_listed(
        value.get("covered_by_pattern"), dict.fromkeys(pattern_numbers, True)
    )
    if purpose == LearningAimPurpose.LEAD and covered:
        purpose = LearningAimPurpose.NATURAL_CHAT
    is_lead = purpose == LearningAimPurpose.LEAD
    area = read_life_area(value.get("area"))
    life_area = area if purpose == LearningAimPurpose.LIFE_MAP else None
    return LearningAim(
        aim=aim,
        source=source,
        status=LearningAimStatus(status_written),
        curiosity_id=curiosity.curiosity.id if curiosity else None,
        curiosity_question=curiosity.curiosity.question if curiosity else "",
        thread_id=thread.thread.id if thread else None,
        thread_title=thread.thread.title if thread else "",
        learned_so_far=read_text_list(value.get("learned_so_far")),
        still_missing=read_text_list(value.get("still_missing")),
        changed_because=read_changed_because(value.get("changed_because")),
        purpose=purpose,
        life_area=life_area,
        moment=(read_form_text(value.get("moment")) or aim) if is_lead else "",
    )


def describe_source(aim: LearningAim) -> str:
    """Say where a Learning Aim came from, as the next Casual Planner reads it.

    Args:
        aim: The Learning Aim.

    Returns:
        E.g. 'from the Curiosity "How did the board presentation go?"'.
    """
    if aim.curiosity_question:
        return f'from the Curiosity "{aim.curiosity_question}"'
    if aim.thread_title:
        return f'from the Life Thread "{aim.thread_title}"'
    return SOURCE_WORDS[aim.source]


def describe_purpose(aim: LearningAim) -> str:
    """Say why Zeph holds a Learning Aim, as the next Casual Planner reads it.

    Args:
        aim: The Learning Aim.

    Returns:
        E.g. ", for the Life Map: money", or ", a Lead: when she needed
        support, they weren't there → she gives up on them"; "" for one
        held before purposes.
    """
    if aim.purpose is None:
        return ""
    area = f": {aim.life_area.value}" if aim.life_area else ""
    moment = f": {aim.moment}" if aim.moment else ""
    return f", {PURPOSE_WORDS[aim.purpose]}{area}{moment}"


def format_learning_aim(aim: LearningAim) -> str:
    """Write a Learning Aim as a later Casual Plan of the Conversation reads it.

    Args:
        aim: The Learning Aim.

    Returns:
        E.g. "Learning aim (learning, from the conversation, for the Life
        Map: money): understand their money situation. Learned so far:
        about 3 months of savings. Still missing: any debts."
    """
    status = aim.status.value.replace("_", " ")
    why = f", {aim.changed_because.replace('_', ' ')}" if aim.changed_because else ""
    progress = describe_progress(aim)
    return " ".join(
        part
        for part in (
            f"Learning aim ({status}{why}, {describe_source(aim)}"
            f"{describe_purpose(aim)}): {aim.aim}.",
            progress,
        )
        if part
    )


def describe_learning_aim_shape(aim: LearningAim) -> LearningAimShape:
    """Describe a Learning Aim's shape for the Model Call Log.

    Args:
        aim: The Learning Aim.

    Returns:
        Where it came from, its status, whether it changed in this reply and
        whether because it was brushed off, how many things were learned
        and are still missing, and its purpose; never any words.
    """
    return LearningAimShape(
        source=aim.source,
        status=aim.status,
        changed=bool(aim.changed_because),
        brushed_off=aim.changed_because == BRUSHED_OFF,
        learned=len(aim.learned_so_far),
        missing=len(aim.still_missing),
        purpose=aim.purpose,
    )


@dataclass(frozen=True)
class HeldAim:
    """A Learning Aim with the Casual Plan that held it.

    Attributes:
        casual_plan_id: The Casual Plan whose form holds the aim.
        aim: The Learning Aim.
    """

    casual_plan_id: UUID
    aim: LearningAim


def last_held_aim(casual_plans: Sequence[CasualPlan]) -> HeldAim | None:
    """Find a Conversation's last Learning Aim.

    Args:
        casual_plans: The Conversation's Casual Plans, oldest first.

    Returns:
        The aim of its last Casual Plan; None if it has no Casual Plan or the
        last one holds no aim, so an aim dropped since never comes back.
    """
    if not casual_plans or casual_plans[-1].form.learning_aim is None:
        return None
    return HeldAim(casual_plans[-1].id, casual_plans[-1].form.learning_aim)


def is_worth_picking_back_up(aim: LearningAim) -> bool:
    """Say whether a Learning Aim is still worth picking back up in a Check-in.

    Args:
        aim: The Learning Aim.

    Returns:
        True while it is being learned or was set aside, unless it was
        brushed off or only kept the conversation engaging.
    """
    return (
        aim.status in {LearningAimStatus.LEARNING, LearningAimStatus.SET_ASIDE}
        and aim.changed_because != BRUSHED_OFF
        and aim.source != LearningAimSource.ENGAGING
    )


def describe_carried_aim(
    previous_conversation_aim: LearningAim | None, check_in_aim: LearningAim | None
) -> str:
    """Write the Learning Aim carried into a Conversation, for the Casual Planner.

    The aim a replied-to Check-in carried comes from the same last
    Conversation, so it is shown instead of that Conversation's aim.

    Args:
        previous_conversation_aim: The last aim of the previous Conversation
            among the Recent Messages; None for none.
        check_in_aim: The aim the Check-in they are replying to carried;
            None unless this is the Conversation's first Casual Plan.

    Returns:
        One line ending in a blank line, e.g. "Your last learning aim in the
        previous Conversation: Learning aim (learning, …): …"; "" for none.
    """
    if check_in_aim is not None:
        return (
            "The Check-in they are replying to opened with this aim, to pick "
            f"back up: {format_learning_aim(check_in_aim)}\n\n"
        )
    if previous_conversation_aim is not None:
        return (
            "Your last learning aim in the previous Conversation: "
            f"{format_learning_aim(previous_conversation_aim)}\n\n"
        )
    return ""


def describe_unfinished_aim_for_check_in(held: HeldAim | None) -> str:
    """Write the last unfinished Learning Aim for the Check-in model.

    Args:
        held: The last unfinished aim; None for none.

    Returns:
        The aim and how to say the message opens with it; "" for none.
    """
    if held is None:
        return ""
    return (
        "What you were trying to understand about them when you last talked, "
        f"not finished yet:\n{format_learning_aim(held.aim)}\n"
        'If your message opens with it, also add "aim": true to your answer.'
    )
