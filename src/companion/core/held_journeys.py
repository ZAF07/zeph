"""Tells the Casual Planner about the Held Journey (ADR-0044).

While code keeps a reply Casual because the User is upset, the Journey that
was under way is held, not dropped. The Casual Planner is told which Journey
and step are open and what the User already answered on it in this
Conversation, so the Casual reply neither does the Journey's work nor asks
again what they answered.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import dropwhile, takewhile
from uuid import UUID

from companion.core.direction_rules import journey_name
from companion.core.journey_rules import STEP_NAMES, next_step
from companion.core.journeys import formulations_by_id, journey_names
from companion.core.models import (
    ConversationMessage,
    JourneyStage,
    JourneyStepName,
    MessageDirection,
    StagePlan,
)
from companion.core.ports import Repositories
from companion.core.recent_messages import RecentMessages

ANSWERS_SHOWN = 3
ANSWER_LENGTH = 200
AIM_LENGTH = 160


@dataclass(frozen=True)
class AnsweredAsk:
    """One thing a Stage Planner had a reply ask, with what the User said next.

    Attributes:
        aim: What that reply set out to say or ask.
        answer: The User's texts that followed it, joined.
    """

    aim: str
    answer: str


def answer_after(message_id: UUID, messages: Sequence[ConversationMessage]) -> str:
    """Find what the User said after the reply to one of their messages.

    Args:
        message_id: The User's message a reply answered.
        messages: The Conversation's messages, oldest first.

    Returns:
        Their texts after Zeph's next reply (one or more texts), up to its
        reply after that, joined with " / "; "" when they haven't answered
        yet or the message is no longer among them.
    """
    ids = [message.id for message in messages]
    if message_id not in ids:
        return ""
    after = messages[ids.index(message_id) + 1 :]
    reply_and_on = dropwhile(lambda message: not is_zephs(message), after)
    answers = takewhile(
        lambda message: not is_zephs(message), dropwhile(is_zephs, reply_and_on)
    )
    return " / ".join(message.content for message in answers)


def is_zephs(message: ConversationMessage) -> bool:
    """Say whether Zeph sent a message.

    Args:
        message: A saved message.

    Returns:
        True for one Zeph sent; False for one the User sent.
    """
    return message.direction == MessageDirection.OUTGOING


def answered_on_journey(
    journey_id: UUID,
    plans: Sequence[StagePlan],
    messages: Sequence[ConversationMessage],
) -> list[AnsweredAsk]:
    """Pair each ask on a Journey in this Conversation with what they answered.

    Args:
        journey_id: The Held Journey.
        plans: The Conversation's Stage Plans, oldest first.
        messages: The Conversation's messages, oldest first.

    Returns:
        The last `ANSWERS_SHOWN` asks on that Journey they answered, oldest
        first, each aim cut to `AIM_LENGTH` characters and each answer to
        `ANSWER_LENGTH`.
    """
    answered = [
        AnsweredAsk(plan.form.step_aim[:AIM_LENGTH], answer[:ANSWER_LENGTH])
        for plan in plans
        if plan.journey_id == journey_id
        and plan.message_id is not None
        and (answer := answer_after(plan.message_id, messages))
    ]
    return answered[-ANSWERS_SHOWN:]


def describe_held_journey_for_casual_planner(
    name: str,
    stage: JourneyStage,
    step: JourneyStepName,
    answered: Sequence[AnsweredAsk],
    held_because: str = "",
) -> str:
    """Write the Held Journey as the Casual Planner reads it.

    Args:
        name: The Journey's short plain name.
        stage: Its stage.
        step: Its open step.
        answered: What it asked in this Conversation, with their answers.
        held_because: Why its Stage Planner held it back this turn, with
            the Director's reason; "" when it was held earlier.

    Returns:
        A few lines: the Journey and step held open, why when its Stage
        Planner just held it back, that this reply does no work on it, and
        what they already answered.
    """
    lines = "\n".join(f'- {item.aim} They said: "{item.answer}"' for item in answered)
    why = f" {held_because}" if held_because else ""
    return (
        f"A Journey is held open: {name} ({stage.value.capitalize()}, step "
        f"{STEP_NAMES[step]}). Zeph paused it for now;{why} the "
        f"Director decides when to go back to it. Do no work on it in this "
        f"reply. Don't ask again what they already "
        f"answered on it in this Conversation:\n"
        f"{lines or 'None in this Conversation.'}"
    )


def describe_held_journey(
    repositories: Repositories,
    user_id: UUID,
    journey_id: UUID | None,
    recent: RecentMessages,
    held_because: str = "",
) -> str:
    """Write the Held Journey note for a Casual reply that holds a Journey.

    Args:
        repositories: Where Journeys, Formulations and Stage Plans are stored.
        user_id: The User being answered.
        journey_id: The Direction record's Held Journey; None for none.
        recent: The Recent Messages, ending with the Message.
        held_because: Why its Stage Planner held it back this turn; "" for
            a Journey held earlier.

    Returns:
        The note; "" when no Journey is held, or it is gone or has no step
        left.
    """
    if journey_id is None:
        return ""
    journeys = repositories.journeys.list_for_user(user_id)
    journey = next((item for item in journeys if item.id == journey_id), None)
    step = next_step(journey) if journey is not None else None
    if journey is None or step is None:
        return ""
    names = journey_names([journey], formulations_by_id(repositories, user_id))
    messages = [
        message
        for message in recent.messages
        if message.conversation_id == recent.conversation_id
    ]
    plans = repositories.stage_plans.list_for_conversation(recent.conversation_id)
    return describe_held_journey_for_casual_planner(
        journey_name(journey.stage, names.get(journey.id)),
        journey.stage,
        step.step,
        answered_on_journey(journey.id, plans, messages),
        held_because,
    )
