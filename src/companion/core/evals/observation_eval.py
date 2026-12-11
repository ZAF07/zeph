from collections.abc import Sequence
from datetime import timedelta
from typing import Any

from companion.core.evals.cases import ObservationCase, ObservationMessage
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.step_alone import latest_call, save_conversation
from companion.core.evals.understanding_eval import transcript_line
from companion.core.models import (
    ConversationMessage,
    MessageDirection,
    ModelCall,
    ModelStep,
    Observation,
)
from companion.core.observations import quote_is_in_message, read_observation_answer

CONVERSATION_STARTED_BEFORE = timedelta(hours=1)
QUOTES_CHECK = "Every quote is word for word"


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


def with_article(word: str) -> str:
    """Put "a" or "an" before a word, as it is said.

    Args:
        word: The word, e.g. "emotion".

    Returns:
        E.g. "an emotion" or "a value".
    """
    return f"{'an' if word[0] in 'aeiou' else 'a'} {word}"


def check_occasion(
    number: int, expects_occasion: bool, kept: Sequence[Observation]
) -> Check:
    """Check one of the User's messages gave an Occasion, or none, as it should.

    Args:
        number: Its number among the User's messages, from 1.
        expects_occasion: True when its Observations should tell an
            Occasion; False when they should tell none.
        kept: The Observations kept from it.

    Returns:
        A check passed when one of them tells an Occasion and one should,
        or none of them does and none should.
    """
    occasions = [item.occasion for item in kept if item.occasion is not None]
    detail = (
        f"Gave Occasion: {'; '.join(occasions)}." if occasions else "Gave no Occasion."
    )
    if expects_occasion:
        return Check(f"Message {number}: an Occasion", bool(occasions), detail)
    return Check(f"Message {number}: no Occasion", not occasions, detail)


def check_message(
    number: int, message: ObservationMessage, kept: Sequence[Observation]
) -> list[Check]:
    """Check one of the User's messages gave the Observation it should.

    Args:
        number: Its number among the User's messages, from 1.
        message: The message as the case wrote it.
        kept: The Observations kept from it.

    Returns:
        A check passed when it gave an Observation of the expected type,
        or none when it should give none; then, when the case checks it,
        a check of its Occasion.
    """
    checks = [check_type(number, message, kept)]
    if message.expects_occasion is not None:
        checks.append(check_occasion(number, message.expects_occasion, kept))
    return checks


def check_type(
    number: int, message: ObservationMessage, kept: Sequence[Observation]
) -> Check:
    """Check one of the User's messages gave an Observation of its type.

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
        f"Message {number}: {with_article(message.expected_type.value)} Observation",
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
    talk, and, when the case says, an Occasion or none; and that every
    quote the step wrote is word for word.

    Args:
        case: The made-up Conversation and what each message should give.
        companion: The app on the Eval database.

    Returns:
        One check per User message (two when its Occasion is checked),
        then the quote check. A failed case
        notes the Conversation and each Observation kept.
    """
    user_id = companion.connect_user()
    repositories = companion.repositories
    saved = save_conversation(
        repositories,
        user_id,
        [(message.from_person, message.text) for message in case.messages],
        companion.now() - CONVERSATION_STARTED_BEFORE,
    )
    kept = companion.keep_observations()

    person_numbers = [
        index for index, message in enumerate(case.messages) if message.from_person
    ]
    checks = [
        check
        for number, index in enumerate(person_numbers, start=1)
        for check in check_message(
            number,
            case.messages[index],
            [
                observation
                for observation in kept
                if observation.message_id == saved[index].id
            ],
        )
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
