from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from companion.core.models import (
    Conversation,
    ConversationMessage,
    MessageDirection,
    MessageKind,
    ModelCall,
    ModelStep,
)
from companion.core.ports import Repositories

MESSAGE_GAP = timedelta(minutes=1)


def save_conversation(
    repositories: Repositories,
    user_id: UUID,
    lines: Sequence[tuple[bool, str]],
    started_at: datetime,
) -> list[ConversationMessage]:
    """Save a made-up Conversation as if it had happened, a minute between messages.

    Args:
        repositories: Where Conversations are stored.
        user_id: The User's ID.
        lines: Its messages in order, each as (sent by the User, text).
        started_at: When its first message was sent.

    Returns:
        The messages as saved, in order.
    """
    conversation_id = uuid4()
    saved = [
        ConversationMessage(
            id=uuid4(),
            conversation_id=conversation_id,
            direction=(
                MessageDirection.INCOMING if from_person else MessageDirection.OUTGOING
            ),
            kind=MessageKind.TEXT,
            content=text,
            sent_at=started_at + MESSAGE_GAP * number,
        )
        for number, (from_person, text) in enumerate(lines)
    ]
    repositories.conversations.add(
        Conversation(
            id=conversation_id,
            user_id=user_id,
            started_at=saved[0].sent_at,
            last_message_at=saved[-1].sent_at,
        )
    )
    for message in saved:
        repositories.conversations.add_message(message)
    return saved


def latest_call(
    repositories: Repositories, user_id: UUID, step: ModelStep
) -> ModelCall | None:
    """Read the User's latest logged model call of one step.

    Args:
        repositories: Where the Model Call Log is stored.
        user_id: The User's ID.
        step: The step, e.g. Observations.

    Returns:
        The step's last call in the newest trace that has one; None if
        there is none.
    """
    model_calls = repositories.model_calls
    overviews = model_calls.list_traces(
        user_id=user_id, since=None, step=step, errors_only=False, limit=1
    )
    if not overviews:
        return None
    details = model_calls.get_trace(overviews[0].trace.id)
    calls = [call for call in details.calls if call.step == step] if details else []
    return calls[-1] if calls else None
