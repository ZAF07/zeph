import json
import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from companion.core.gap_notes import describe_gap_notes_for
from companion.core.journey_evidence import WITH_CONTEXT
from companion.core.life_threads import incoming_messages, read_text
from companion.core.models import (
    ChatLine,
    ChatRole,
    ConversationMessage,
    MessageDirection,
    ModelStep,
    Observation,
    ObservationToSave,
    ObservationType,
    UserSnapshot,
)
from companion.core.platform_settings import (
    OBSERVATION_MODEL,
    OBSERVATION_PROMPT,
    OBSERVATION_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.transcripts import readable_content
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

OBSERVATION_TYPES = {observation_type.value for observation_type in ObservationType}

GAP_NOTES_TO_OBSERVE = (
    "Journey gaps their words filled in this Conversation (the same words are "
    f"in their numbered messages above; quote from there), {WITH_CONTEXT}"
)


def read_observation_answer(answer: str) -> list[Any] | None:
    """Read the Observations the model wrote from its JSON answer.

    Text around the JSON object, such as a code fence, is ignored.

    Args:
        answer: The model's answer.

    Returns:
        The Observations, as the model wrote them; None if it can't be read.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict) or not isinstance(parsed.get("observations"), list):
        return None
    entries: list[Any] = parsed["observations"]
    return entries


def quote_is_in_message(quote: str, message: ConversationMessage) -> bool:
    """Say whether a quote appears word for word in a message.

    Args:
        quote: The quote the model gave.
        message: The message it says the quote comes from.

    Returns:
        True if the message's text holds the quote exactly, character for
        character; False if not, or if the quote is empty.
    """
    return bool(quote) and quote in message.content


def plan_observations(
    entries: list[Any],
    messages_by_number: dict[int, ConversationMessage],
    user_id: UUID,
    now: datetime,
) -> list[Observation]:
    """Turn the Observations the model wrote into ones that are safe to save.

    An entry is dropped when it names an unknown message, has an unknown
    type, has no description, or its quote isn't word for word in its
    message. Its Occasion is judged when the entry gives "occasion", even
    an empty one (a belief or a vague line); an entry that leaves it out
    counts like one kept before Occasions, once per Conversation.

    Args:
        entries: The Observations, as the model wrote them.
        messages_by_number: The User's messages the model was shown, by
            number.
        user_id: The User the Observations are about.
        now: When they are written.

    Returns:
        The Observations to save, in the order written.
    """
    planned: list[Observation] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        number = entry.get("message")
        if not isinstance(number, int) or isinstance(number, bool):
            continue
        message = messages_by_number.get(number)
        observation_type = entry.get("type")
        description = read_text(entry, "description")
        quote = read_text(entry, "quote")
        if (
            message is None
            or observation_type not in OBSERVATION_TYPES
            or description is None
            or quote is None
        ):
            continue
        if not quote_is_in_message(quote, message):
            logger.warning("Dropped an Observation whose quote isn't in its message")
            continue
        planned.append(
            Observation(
                id=uuid4(),
                user_id=user_id,
                message_id=message.id,
                type=ObservationType(observation_type),
                description=description,
                source_excerpt=quote,
                occurred_at=message.sent_at,
                created_at=now,
                situation=read_text(entry, "situation"),
                behaviour=read_text(entry, "behaviour"),
                thought=read_text(entry, "thought"),
                emotion=read_text(entry, "emotion"),
                outcome=read_text(entry, "outcome"),
                occasion=read_text(entry, "occasion"),
                occasion_judged="occasion" in entry,
                conversation_id=message.conversation_id,
            )
        )
    return planned


def without_kept_quotes(
    planned: Sequence[Observation], kept: Sequence[Observation]
) -> list[Observation]:
    """Drop new Observations whose words were already kept from the same message.

    Args:
        planned: The new Observations.
        kept: The Observations already kept from the Conversation's messages.

    Returns:
        Those whose quote neither holds nor is held by a quote already kept
        from its message.
    """
    return [
        observation
        for observation in planned
        if not any(
            earlier.message_id == observation.message_id
            and (
                earlier.source_excerpt in observation.source_excerpt
                or observation.source_excerpt in earlier.source_excerpt
            )
            for earlier in kept
        )
    ]


def describe_observation(observation: Observation) -> str:
    """Write an Observation on one line, for a model and for its embedding.

    Args:
        observation: The Observation.

    Returns:
        Its type and description, then each part it has, e.g. "(behaviour)
        They stayed late again. Situation: the deadline moved. Emotion:
        resentful."
    """
    named_parts = {
        "Situation": observation.situation,
        "Behaviour": observation.behaviour,
        "Thought": observation.thought,
        "Emotion": observation.emotion,
        "Outcome": observation.outcome,
    }
    parts = [f"{name}: {value}." for name, value in named_parts.items() if value]
    return " ".join([f"({observation.type.value}) {observation.description}", *parts])


def describe_conversation_to_observe(
    messages: list[ConversationMessage],
    messages_by_number: dict[int, ConversationMessage],
    time_zone: str | None,
) -> str:
    """Write what the Observation model is given.

    Args:
        messages: The Conversation's messages, oldest first.
        messages_by_number: The User's messages with text, by number.
        time_zone: The User's IANA time zone, for when a Replied-to Text was
            sent.

    Returns:
        The Conversation, the User's messages numbered with their exact text
        and the Companion's lines without a number.
    """
    numbers_by_id = {
        message.id: number for number, message in messages_by_number.items()
    }
    lines = []
    for message in messages:
        if message.direction == MessageDirection.OUTGOING:
            lines.append(f"Zeph: {readable_content(message, time_zone)}")
        elif message.id in numbers_by_id:
            lines.append(f"[{numbers_by_id[message.id]}] Person: {message.content}")
    return "The Conversation:\n" + "\n".join(lines)


class ObservationKeeper:
    """Writes a User's Observations when a Conversation ends.

    One model call reads the User's messages and picks the meaningful
    things they said about themselves. Code drops any Observation whose
    quote isn't word for word in its message, and each kept one is embedded
    so it can be found by meaning.
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
    ) -> None:
        """Set up the keeper.

        Args:
            repositories: Where Observations are stored.
            chat_model: Writes the Observations and records the tokens used.
            embedder: Embeds each new Observation.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._embedder = embedder
        self._clock = clock

    def keep_from(
        self, snapshot: UserSnapshot, messages: list[ConversationMessage]
    ) -> list[Observation]:
        """Write the Observations of an ended Conversation.

        An unreadable answer is asked again once; if it is still unreadable
        nothing is saved. Observations already kept from the
        Conversation's messages (kept at once, when an Act Tier User asked
        for help) count among the Conversation's own, never as earlier ones,
        so one Conversation alone still never starts a Pattern; a new one
        whose quote overlaps one of theirs from the same message is
        dropped, so the same words never give two. The Gap notes kept in the
        Conversation are shown as evidence after it.

        Args:
            snapshot: The User whose Conversation it was.
            messages: Its messages, oldest first.

        Returns:
            The Conversation's Observations: those already kept from its
            messages, then the new ones, as saved; none if the User sent no
            text or nothing they said was meaningful.

        Raises:
            Exception: Whatever the chat model or the embedder raises;
                nothing is saved then.
        """
        messages_by_number = dict(enumerate(incoming_messages(messages), start=1))
        if not messages_by_number:
            return []
        kept_already = self._repositories.observations.list_for_messages(
            [message.id for message in messages_by_number.values()]
        )
        conversation = describe_conversation_to_observe(
            messages, messages_by_number, snapshot.user.time_zone
        )
        gap_notes = describe_gap_notes_for(
            self._repositories,
            snapshot.user.id,
            GAP_NOTES_TO_OBSERVE,
            self._repositories.gap_notes.list_for_conversation(
                messages[0].conversation_id
            ),
        )
        entries = self._ask(
            snapshot, f"{conversation}\n\n{gap_notes}" if gap_notes else conversation
        )
        if entries is None:
            logger.warning("The Observation step gave no readable answer")
            return kept_already
        planned = without_kept_quotes(
            plan_observations(
                entries, messages_by_number, snapshot.user.id, self._clock.now()
            ),
            kept_already,
        )
        if not planned:
            return kept_already
        embeddings = self._embedder.embed_passages(
            [describe_observation(observation) for observation in planned]
        )
        self._repositories.observations.add_many(
            [
                ObservationToSave(observation=observation, embedding=embedding)
                for observation, embedding in zip(planned, embeddings, strict=True)
            ]
        )
        return [*kept_already, *planned]

    def _ask(self, snapshot: UserSnapshot, description: str) -> list[Any] | None:
        """Ask the model for the Observations, once more if it can't be read.

        Args:
            snapshot: The User whose Conversation it was.
            description: The Conversation, as the model reads it.

        Returns:
            The Observations it wrote, or None if both answers were
            unreadable.
        """
        settings = snapshot.settings
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.OBSERVATIONS,
                model=settings.get(OBSERVATION_MODEL),
                thinking=thinking_to_use(
                    settings, OBSERVATION_MODEL, OBSERVATION_THINKING
                ),
                instructions=settings.get(OBSERVATION_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
            entries = read_observation_answer(answer)
            if entries is not None:
                return entries
        return None
