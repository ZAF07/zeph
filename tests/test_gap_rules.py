import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from companion.core.gap_rules import (
    MOST_SENTENCES_COMPARED,
    FilledGap,
    describe_gap_notes,
    describe_gaps_to_match,
    gaps_passing_bar,
    is_new_note,
    journey_label,
    latest_user_texts,
    notes_since_last_message,
    open_gaps,
    read_gap_match_answer,
    sentences_to_compare,
)
from companion.core.journey_rules import apply_no, new_journey, start_step
from companion.core.models import (
    ConversationMessage,
    EvidenceContext,
    ExchangeMessage,
    Formulation,
    FormulationStatus,
    GapKind,
    GapNote,
    Journey,
    JourneyGap,
    JourneyStage,
    JourneyStatus,
    MessageDirection,
    MessageKind,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
USER_ID = uuid4()
CONVERSATION_ID = uuid4()


def formulation(
    missing: tuple[str, ...] = ("whether it happens with friends too",),
    questions: tuple[str, ...] = ("What do they fear would happen if they said no?",),
) -> Formulation:
    """A Formulation with missing evidence and exploration questions."""
    return Formulation(
        id=uuid4(),
        user_id=USER_ID,
        pattern_id=None,
        observation_id=None,
        knowledge_version_id=uuid4(),
        hypothesis="They say yes to keep people from being disappointed.",
        reasoning="",
        missing_evidence=missing,
        exploration_questions=questions,
        status=FormulationStatus.HYPOTHESISED,
        created_at=NOW,
        updated_at=NOW,
    )


def journey_for(made: Formulation, stage: JourneyStage) -> Journey:
    """A Journey of the stage on the Formulation, its first step in progress."""
    journey = new_journey(USER_ID, made.id, stage, NOW)
    return start_step(journey, journey.steps[0].id, NOW)


def message(direction: MessageDirection, text: str, minute: int) -> ConversationMessage:
    """A message of the Conversation, sent at the minute."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=CONVERSATION_ID,
        direction=direction,
        kind=MessageKind.TEXT,
        content=text,
        sent_at=NOW + timedelta(minutes=minute),
    )


def gap(text: str = "whether it happens with friends too") -> JourneyGap:
    """An Understand gap."""
    return JourneyGap(
        journey_id=uuid4(),
        journey_step_id=uuid4(),
        stage=JourneyStage.UNDERSTAND,
        journey_name="Saying yes first",
        kind=GapKind.MISSING_EVIDENCE,
        text=text,
    )


def note(journey_id: object, quote: str, direction_id: object = None) -> GapNote:
    """A Gap note on the Journey."""
    return GapNote(
        id=uuid4(),
        user_id=USER_ID,
        journey_id=journey_id,  # type: ignore[arg-type]
        journey_step_id=None,
        conversation_id=CONVERSATION_ID,
        direction_id=direction_id,  # type: ignore[arg-type]
        kind=GapKind.MISSING_EVIDENCE,
        gap="whether it happens with friends too",
        quote=quote,
        context=EvidenceContext(
            exchange=(
                ExchangeMessage(MessageDirection.OUTGOING, "how was the party?", NOW),
                ExchangeMessage(MessageDirection.INCOMING, quote, NOW),
            ),
            note="it happens with friends, not just at work",
        ),
        made_at=NOW,
    )


def test_an_understand_journey_has_a_gap_per_missing_evidence_and_question() -> None:
    made = formulation()
    journey = journey_for(made, JourneyStage.UNDERSTAND)

    gaps = open_gaps([journey], {made.id: made}, {journey.id: "Saying yes"}, None)

    assert [(item.kind, item.text) for item in gaps] == [
        (GapKind.MISSING_EVIDENCE, "whether it happens with friends too"),
        (
            GapKind.EXPLORATION_QUESTION,
            "What do they fear would happen if they said no?",
        ),
    ]
    assert {item.journey_step_id for item in gaps} == {journey.steps[0].id}
    assert {item.journey_name for item in gaps} == {"Saying yes"}


def test_a_reflect_or_act_journey_has_its_current_steps_goal_as_its_gap() -> None:
    made = formulation()
    reflect = journey_for(made, JourneyStage.REFLECT)

    [only] = open_gaps([reflect], {made.id: made}, {}, None)

    assert only.kind == GapKind.STEP_GOAL
    assert only.text == reflect.steps[0].goal
    assert only.stage == JourneyStage.REFLECT


def test_the_current_directions_journey_has_no_open_gaps() -> None:
    made = formulation()
    journey = journey_for(made, JourneyStage.UNDERSTAND)

    assert open_gaps([journey], {made.id: made}, {}, journey.id) == []


def test_ended_or_paused_by_no_journeys_have_no_open_gaps() -> None:
    made = formulation()
    ended = replace(journey_for(made, JourneyStage.REFLECT), status=JourneyStatus.ENDED)
    paused = apply_no(journey_for(made, JourneyStage.ACT), NOW, timedelta(days=14))
    assert paused is not None

    assert open_gaps([ended, paused], {made.id: made}, {}, None) == []


def test_an_understand_journey_without_its_formulation_has_no_gaps() -> None:
    journey = journey_for(formulation(), JourneyStage.UNDERSTAND)

    assert open_gaps([journey], {}, {}, None) == []


def test_the_latest_user_texts_are_those_the_reply_answered() -> None:
    messages = [
        message(MessageDirection.INCOMING, "work was long", 0),
        message(MessageDirection.OUTGOING, "how was the party?", 1),
        message(MessageDirection.INCOMING, "fun", 2),
        message(MessageDirection.INCOMING, "i said yes to hosting again", 3),
        message(MessageDirection.OUTGOING, "again?", 4),
    ]

    assert [item.content for item in latest_user_texts(messages)] == [
        "fun",
        "i said yes to hosting again",
    ]


def test_the_closeness_bar_decides_which_gaps_pass() -> None:
    close, far = gap("close"), gap("far")

    assert gaps_passing_bar([close, far], [0.71, 0.69], 70) == [close]
    assert gaps_passing_bar([close, far], [0.5, 0.2], 70) == []


def test_gaps_passing_the_bar_come_closest_first() -> None:
    first, second = gap("first"), gap("second")

    assert gaps_passing_bar([first, second], [0.8, 0.9], 70) == [second, first]


def test_the_gaps_to_match_are_numbered_with_their_journey_and_kind() -> None:
    described = describe_gaps_to_match([gap()])

    assert described == (
        "[1] Understand on Saying yes first, missing evidence: "
        '"whether it happens with friends too"'
    )


def test_a_filled_gap_is_read_with_a_quote_from_their_latest_texts() -> None:
    latest = [message(MessageDirection.INCOMING, "even with my friends I cave", 3)]
    gaps = [gap()]
    answer = json.dumps(
        {
            "filled": [
                {
                    "gap": 1,
                    "quote": "even with my friends I cave",
                    "note": "friends too",
                }
            ]
        }
    )

    assert read_gap_match_answer(answer, gaps, latest) == [
        FilledGap(gap=gaps[0], quote="even with my friends I cave", note="friends too")
    ]


def test_a_quote_not_word_for_word_in_their_latest_texts_is_refused() -> None:
    latest = [message(MessageDirection.INCOMING, "even with my friends I cave", 3)]
    answer = json.dumps(
        {"filled": [{"gap": 1, "quote": "I always cave with friends", "note": "x"}]}
    )

    assert read_gap_match_answer(answer, [gap()], latest) == []


def test_an_unknown_gap_number_or_unreadable_answer_gives_nothing() -> None:
    latest = [message(MessageDirection.INCOMING, "even with my friends I cave", 3)]
    unknown = json.dumps(
        {"filled": [{"gap": 2, "quote": "even with my friends I cave", "note": ""}]}
    )

    assert read_gap_match_answer(unknown, [gap()], latest) == []
    assert read_gap_match_answer("no idea", [gap()], latest) == []


def test_a_gap_filled_twice_in_one_answer_is_kept_once() -> None:
    latest = [message(MessageDirection.INCOMING, "even with my friends I cave", 3)]
    answer = json.dumps(
        {
            "filled": [
                {"gap": 1, "quote": "even with my friends", "note": "a"},
                {"gap": 1, "quote": "I cave", "note": "b"},
            ]
        }
    )

    [only] = read_gap_match_answer(answer, [gap()], latest)

    assert only.quote == "even with my friends"


def test_the_same_quote_for_the_same_gap_is_not_kept_again() -> None:
    filled = FilledGap(gap=gap(), quote="I cave", note="")
    kept = note(filled.gap.journey_id, "I cave")

    assert not is_new_note(filled, [kept])
    assert is_new_note(filled, [note(uuid4(), "I cave")])


def test_notes_since_the_last_message_are_those_kept_after_its_reply() -> None:
    journey_id, earlier_reply, last_reply = uuid4(), uuid4(), uuid4()
    old = note(journey_id, "old", earlier_reply)
    new = note(journey_id, "new", last_reply)

    assert notes_since_last_message([old, new], last_reply) == [new]
    assert notes_since_last_message([old, new], None) == []


def test_gap_notes_are_described_with_their_quote_note_and_exchange() -> None:
    journey_id = uuid4()

    described = describe_gap_notes(
        "Journey gaps their words filled",
        [note(journey_id, "I cave")],
        {journey_id: "Understand on Saying yes first"},
    )

    assert described.startswith("Journey gaps their words filled")
    assert (
        '- Understand on Saying yes first, missing evidence "whether it happens '
        'with friends too": "I cave"'
    ) in described
    assert "What it shows: it happens with friends, not just at work" in described
    assert "Companion: how was the party?" in described


def test_no_gap_notes_describe_as_nothing() -> None:
    assert describe_gap_notes("Heading", [], {}) == ""


def test_a_journey_label_names_its_stage_and_plain_name() -> None:
    journey = journey_for(formulation(), JourneyStage.REFLECT)

    assert journey_label(journey, {journey.id: "Saying yes"}) == "Reflect on Saying yes"


def test_the_latest_texts_are_compared_sentence_by_sentence() -> None:
    latest = [
        message(MessageDirection.INCOMING, "weights. my boss dumped more on me!", 1),
        message(MessageDirection.INCOMING, "if i said no he'd be angry\nugh", 2),
    ]

    assert sentences_to_compare(latest) == [
        "weights.",
        "my boss dumped more on me!",
        "if i said no he'd be angry",
        "ugh",
    ]


def test_only_the_last_sentences_are_compared_in_a_long_message() -> None:
    long_text = " ".join(f"Sentence {number}." for number in range(30))

    compared = sentences_to_compare([message(MessageDirection.INCOMING, long_text, 1)])

    assert len(compared) == MOST_SENTENCES_COMPARED
    assert compared[-1] == "Sentence 29."
