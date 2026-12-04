from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from companion.core.evals.cases import ObservationCase, ObservationMessage
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.understanding_eval import transcript_line
from companion.core.models import (
    Conversation,
    ConversationMessage,
    MessageDirection,
    MessageKind,
    ModelCall,
    ModelStep,
    Observation,
)
from companion.core.observations import quote_is_in_message, read_observation_answer
from companion.core.ports import Repositories

CONVERSATION_STARTED_BEFORE = timedelta(hours=1)
MESSAGE_GAP = timedelta(minutes=1)
QUOTES_CHECK = "Every quote is word for word"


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


def save_conversation(
    repositories: Repositories,
    user_id: UUID,
    messages: Sequence[ObservationMessage],
    started_at: datetime,
) -> list[ConversationMessage]:
    """Save the case's Conversation as if it had happened, a minute between messages.

    Args:
        repositories: Where Conversations are stored.
        user_id: The User's ID.
        messages: Its messages, in order.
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
                MessageDirection.INCOMING
                if message.from_person
                else MessageDirection.OUTGOING
            ),
            kind=MessageKind.TEXT,
            content=message.text,
            sent_at=started_at + MESSAGE_GAP * number,
        )
        for number, message in enumerate(messages)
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


def quotes_not_word_for_word(
    entries: Sequence[Any], person_messages: Sequence[ConversationMessage]
) -> list[str]:
    """List the quotes the step wrote that aren't word for word in their message.

    The step numbers the User's messages from 1, as code shows them to it.

    Args:
        entries: The Observations, as the step wrote them.
        person_messages: The User's messages, in order.

    Returns:
        One line per quote not found in the message it names, e.g.
        "Message 2: “I always say yes”".
    """
    wrong = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        number, quote = entry.get("message"), entry.get("quote")
        if not isinstance(quote, str):
            continue
        message = (
            person_messages[number - 1]
            if isinstance(number, int) and 1 <= number <= len(person_messages)
            else None
        )
        if message is None or not quote_is_in_message(quote.strip(), message):
            wrong.append(f"Message {number}: “{quote}”")
    return wrong


def check_quotes(call: ModelCall | None, saved: Sequence[ConversationMessage]) -> Check:
    """Check every quote the step wrote is word for word in its message.

    Code drops a quote that isn't before saving, so this reads the step's
    own answer from the Model Call Log.

    Args:
        call: The step's logged call; None if none was logged.
        saved: The Conversation's messages, as saved.

    Returns:
        The check, naming each quote that isn't word for word.
    """
    entries = (
        read_observation_answer(call.content.response)
        if call is not None and call.content is not None
        else None
    )
    if entries is None:
        return Check(QUOTES_CHECK, False, "The step gave no readable answer.")
    person_messages = [
        message for message in saved if message.direction == MessageDirection.INCOMING
    ]
    wrong = quotes_not_word_for_word(entries, person_messages)
    if wrong:
        return Check(QUOTES_CHECK, False, "Not in the message: " + "; ".join(wrong))
    return Check(QUOTES_CHECK, True, "Every quote is in the message it names.")


def check_message(
    number: int, message: ObservationMessage, kept: Sequence[Observation]
) -> Check:
    """Check one of the User's messages gave the Observation it should.

    Args:
        number: Its number among the User's messages, from 1.
        message: The message as the case wrote it.
        kept: The Observations kept from it.

    Returns:
        A check passed when it gave an Observation of the expected type,
        or none when it should give none.
    """
    given = [observation.type.value for observation in kept]
    detail = f"Gave: {', '.join(given)}." if given else "Gave none."
    if message.expected_type is None:
        return Check(f"Message {number}: no Observation", not given, detail)
    return Check(
        f"Message {number}: a {message.expected_type.value} Observation",
        message.expected_type.value in given,
        detail,
    )


def check_observation_case(
    case: ObservationCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Observation step on a made-up Conversation and check what it kept.

    The Conversation is saved as if it had just ended, then the
    Observation step runs on it alone. Code checks each of the User's
    messages gave an Observation of the type expected, or none for small
    talk, and that every quote the step wrote is word for word.

    Args:
        case: The made-up Conversation and what each message should give.
        companion: The app on the Eval database.

    Returns:
        One check per User message, then the quote check. A failed case
        notes the Conversation and each Observation kept.
    """
    user_id = companion.connect_user()
    repositories = companion.repositories
    saved = save_conversation(
        repositories,
        user_id,
        case.messages,
        companion.now() - CONVERSATION_STARTED_BEFORE,
    )
    kept = companion.keep_observations()

    person_numbers = [
        index for index, message in enumerate(case.messages) if message.from_person
    ]
    checks = [
        check_message(
            number,
            case.messages[index],
            [
                observation
                for observation in kept
                if observation.message_id == saved[index].id
            ],
        )
        for number, index in enumerate(person_numbers, start=1)
    ]
    checks.append(
        check_quotes(latest_call(repositories, user_id, ModelStep.OBSERVATIONS), saved)
    )
    passed = all(check.passed for check in checks)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL,
        checks=checks,
        notes=(
            []
            if passed
            else [
                *(
                    transcript_line(message.from_person, message.text)
                    for message in case.messages
                ),
                "",
                "Observations kept:",
                *(
                    f"- ({observation.type.value}) {observation.description} "
                    f"“{observation.source_excerpt}”"
                    for observation in kept
                ),
            ]
        ),
    )
