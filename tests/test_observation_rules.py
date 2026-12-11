from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest

from companion.core.models import (
    ConversationMessage,
    MessageDirection,
    MessageKind,
    Observation,
    ObservationType,
)
from companion.core.observations import (
    describe_observation,
    plan_observations,
    quote_is_in_message,
    read_observation_answer,
)

USER_ID = uuid4()
SENT_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
STORY = "My manager moved the deadline again, so I stayed late and said nothing."


def message(content: str = STORY) -> ConversationMessage:
    """Build a text message from the User."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=uuid4(),
        direction=MessageDirection.INCOMING,
        kind=MessageKind.TEXT,
        content=content,
        sent_at=SENT_AT,
    )


def entry(**changes: Any) -> dict[str, Any]:
    """Build an Observation as the model writes it, for message 1."""
    return {
        "message": 1,
        "type": "behaviour",
        "description": "They stayed late instead of saying the deadline was too much.",
        "quote": "I stayed late and said nothing",
        **changes,
    }


def plan(entries: list[Any], *messages: ConversationMessage) -> list[Observation]:
    """Plan Observations against the given messages, numbered from 1."""
    return plan_observations(
        entries, dict(enumerate(messages or (message(),), start=1)), USER_ID, NOW
    )


def test_an_observation_keeps_its_message_type_quote_and_parts() -> None:
    said = message()

    [observation] = plan(
        [entry(situation="The deadline moved", emotion="resentful", thought="  ")],
        said,
    )

    assert observation.user_id == USER_ID
    assert observation.message_id == said.id
    assert observation.type == ObservationType.BEHAVIOUR
    assert observation.source_excerpt == "I stayed late and said nothing"
    assert observation.occurred_at == SENT_AT
    assert observation.created_at == NOW
    assert observation.situation == "The deadline moved"
    assert observation.emotion == "resentful"
    assert observation.thought is None
    assert observation.behaviour is None
    assert observation.outcome is None


@pytest.mark.parametrize(
    "quote",
    [
        "I stayed late and kept quiet",
        "i stayed late and said nothing",
        "I stayed late  and said nothing",
        "My manager moved the deadline ... said nothing.",
        "I stayed late and said nothing!",
    ],
)
def test_an_observation_whose_quote_is_not_word_for_word_is_dropped(
    quote: str,
) -> None:
    assert plan([entry(quote=quote)]) == []


def test_a_quote_from_another_message_is_dropped() -> None:
    first, second = message("morning!"), message()

    assert plan([entry(message=1)], first, second) == []
    assert len(plan([entry(message=2)], first, second)) == 1


def test_the_whole_message_is_a_quote_in_it() -> None:
    assert quote_is_in_message(STORY, message())
    assert not quote_is_in_message("", message())


@pytest.mark.parametrize(
    "bad_entry",
    [
        "not an object",
        entry(message=2),
        entry(message="1"),
        entry(message=True),
        entry(type="diagnosis"),
        entry(type=None),
        entry(description=""),
        entry(quote=None),
    ],
)
def test_an_observation_with_a_bad_field_is_dropped(bad_entry: Any) -> None:
    assert plan([bad_entry]) == []


@pytest.mark.parametrize("observation_type", list(ObservationType))
def test_each_of_the_seven_types_is_kept(observation_type: ObservationType) -> None:
    [observation] = plan([entry(type=observation_type.value)])

    assert observation.type == observation_type


def test_the_answer_is_read_from_inside_a_code_fence() -> None:
    answer = '```json\n{"observations": [{"message": 1}]}\n```'

    assert read_observation_answer(answer) == [{"message": 1}]


@pytest.mark.parametrize(
    "answer", ["", "no json", "{not json}", "[]", '{"observations": "none"}']
)
def test_an_unreadable_answer_is_none(answer: str) -> None:
    assert read_observation_answer(answer) is None


def test_an_observation_is_described_with_only_the_parts_it_has() -> None:
    [observation] = plan([entry(situation="the deadline moved", emotion="resentful")])

    assert describe_observation(observation) == (
        "(behaviour) They stayed late instead of saying the deadline was too much. "
        "Situation: the deadline moved. Emotion: resentful."
    )


def test_an_observation_keeps_its_occasion_and_conversation() -> None:
    said = message()

    [observation] = plan([entry(occasion="when the deadline moved on Friday")], said)

    assert observation.occasion == "when the deadline moved on Friday"
    assert observation.occasion_judged is True
    assert observation.conversation_id == said.conversation_id
    assert observation.same_occasion_as is None


@pytest.mark.parametrize("no_occasion", [None, "", "  "])
def test_an_observation_said_to_have_no_occasion_is_judged_with_none(
    no_occasion: str | None,
) -> None:
    [observation] = plan([entry(occasion=no_occasion)])

    assert observation.occasion is None
    assert observation.occasion_judged is True


def test_an_observation_the_model_said_nothing_of_an_occasion_for_is_not_judged() -> (
    None
):
    [observation] = plan([entry()])

    assert observation.occasion is None
    assert observation.occasion_judged is False
