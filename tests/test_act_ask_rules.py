from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from companion.core.act_ask import (
    AtOnceCall,
    NextDirection,
    describe_act_ask,
    find_quoted_message,
    made_at_once_in,
    next_direction_of,
    open_practices_journey,
    open_theories,
    plan_formulation_at_once,
    read_act_ask,
    theory_told,
)
from companion.core.formulation_rules import EvidenceCounts
from companion.core.journey_rules import (
    new_journey,
    next_step,
    practices_now_journey,
)
from companion.core.models import (
    ActAskCase,
    ActAskUnderstand,
    ConversationMessage,
    Direction,
    Formulation,
    FormulationStatus,
    JourneyStage,
    JourneyStepName,
    KnowledgeEntry,
    KnowledgeType,
    MessageDirection,
    MessageKind,
    Observation,
    ObservationType,
)
from companion.core.observations import without_kept_quotes

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
USER_ID = uuid4()
ABOUT = "They say yes to everyone."


def formulation(
    status: FormulationStatus = FormulationStatus.HYPOTHESISED, **fields: object
) -> Formulation:
    """A Formulation of a Pattern, written a day ago."""
    values: dict[str, object] = {
        "id": uuid4(),
        "user_id": USER_ID,
        "pattern_id": uuid4(),
        "observation_id": None,
        "knowledge_version_id": uuid4(),
        "hypothesis": "They may want to keep others pleased.",
        "reasoning": "They said so.",
        "missing_evidence": (),
        "exploration_questions": (),
        "status": status,
        "created_at": NOW - timedelta(days=1),
        "updated_at": NOW - timedelta(days=1),
        **fields,
    }
    return Formulation(**values)  # type: ignore[arg-type]


def message(
    content: str,
    direction: MessageDirection = MessageDirection.INCOMING,
    kind: MessageKind = MessageKind.TEXT,
) -> ConversationMessage:
    """One message in a Conversation."""
    return ConversationMessage(
        id=uuid4(),
        conversation_id=uuid4(),
        direction=direction,
        kind=kind,
        content=content,
        sent_at=NOW,
    )


def entry(type: KnowledgeType = KnowledgeType.MECHANISM) -> KnowledgeEntry:
    """A published knowledge entry."""
    return KnowledgeEntry(
        version_id=uuid4(),
        slug="people-pleasing",
        name="People-pleasing",
        type=type,
        version=1,
        framework=None,
        definition="Putting what others ask first.",
        explanation="It keeps others pleased.",
        mechanism=None,
    )


def observation() -> Observation:
    """The Observation of what they asked help with."""
    return Observation(
        id=uuid4(),
        user_id=USER_ID,
        message_id=uuid4(),
        type=ObservationType.BEHAVIOUR,
        description=ABOUT,
        source_excerpt="saying yes",
        occurred_at=NOW,
        created_at=NOW,
    )


def test_open_theories_are_open_and_not_supported() -> None:
    hypothesised = formulation()
    exploring = formulation(FormulationStatus.EXPLORING)
    supported = formulation(FormulationStatus.SUPPORTED_AND_RELEVANT)
    set_aside = formulation(FormulationStatus.SET_ASIDE)

    theories = open_theories([hypothesised, exploring, supported, set_aside], {})

    assert theories == {1: hypothesised, 2: exploring}


def test_theories_are_numbered_strongest_first() -> None:
    weaker = formulation()
    stronger = formulation()

    theories = open_theories(
        [weaker, stronger],
        {
            weaker.id: EvidenceCounts(supporting=1),
            stronger.id: EvidenceCounts(supporting=3),
        },
    )

    assert theories == {1: stronger, 2: weaker}


def test_a_new_observation_overlapping_a_kept_quote_is_dropped() -> None:
    kept_from = observation()
    same_words = replace(kept_from, id=uuid4(), source_excerpt="saying yes to all")
    other_words = replace(kept_from, id=uuid4(), source_excerpt="my boss")
    inside = replace(kept_from, id=uuid4(), source_excerpt="yes")

    kept = replace(kept_from, source_excerpt="saying yes to all")

    left = without_kept_quotes([same_words, other_words, inside], [kept])

    assert left == [other_words]


def test_a_theory_held_back_by_brush_offs_is_left_out() -> None:
    held = formulation(FormulationStatus.EXPLORING, brush_offs=2)

    assert open_theories([held], {held.id: EvidenceCounts(supporting=2)}) == {}


def test_the_open_case_is_shown_only_with_theories() -> None:
    without = describe_act_ask({}, ["no line"], ["open line"])
    with_one = describe_act_ask({1: formulation()}, ["no line"], ["open line"])

    assert "no line" in without and "open line" not in without
    assert "open line" in with_one and "[1] They may want" in with_one


def test_an_ask_is_read_with_its_choice() -> None:
    theory = formulation()

    ask = read_act_ask(
        {
            "case": "open_formulations",
            "about": ABOUT,
            "quote": "yes to everyone",
            "observation_type": "belief",
            "understand": "another_time",
            "practices_now": True,
            "theory": 1,
        },
        {1: theory},
    )

    assert ask is not None
    assert ask.case == ActAskCase.OPEN_FORMULATIONS
    assert ask.understand == ActAskUnderstand.ANOTHER_TIME
    assert ask.observation_type == ObservationType.BELIEF
    assert ask.practices_now and ask.theory_id == theory.id
    assert ask.chose


def test_odd_choices_read_as_not_chosen() -> None:
    ask = read_act_ask(
        {
            "case": "no_formulation",
            "about": ABOUT,
            "understand": "maybe",
            "practices_now": "yes",
            "theory": True,
            "observation_type": "mood",
        },
        {1: formulation()},
    )

    assert ask is not None and not ask.chose
    assert ask.observation_type == ObservationType.BEHAVIOUR


def test_an_ask_with_no_case_no_about_or_no_theories_for_its_case_is_none() -> None:
    assert read_act_ask(None, {}) is None
    assert read_act_ask({"case": "help", "about": ABOUT}, {}) is None
    assert read_act_ask({"case": "no_formulation"}, {}) is None
    assert read_act_ask({"case": "open_formulations", "about": ABOUT}, {}) is None


def test_a_quote_is_found_only_word_for_word_in_their_own_texts() -> None:
    theirs = message("what can I do about saying yes to everyone?")
    zephs = message("saying yes to everyone is hard", MessageDirection.OUTGOING)
    reaction = message(
        '[reacted 😢 to your text "saying yes"]', kind=MessageKind.REACTION
    )
    messages = [theirs, zephs, reaction]

    assert find_quoted_message("saying yes to everyone", messages) == theirs
    assert find_quoted_message("Saying yes to everyone", messages) is None
    assert find_quoted_message("saying yes", [zephs, reaction]) is None
    assert find_quoted_message("", messages) is None


def test_a_formulation_made_at_once_has_no_pattern_and_is_exploring() -> None:
    shown = entry()
    kept = observation()
    call = AtOnceCall(knowledge_by_number={1: shown}, observation=kept)

    made = plan_formulation_at_once(
        {"knowledge": 1, "hypothesis": "They may.", "reasoning": "Because."}, call, NOW
    )

    assert made is not None
    assert (made.pattern_id, made.observation_id) == (None, kept.id)
    assert made.knowledge_version_id == shown.version_id
    assert made.status == FormulationStatus.EXPLORING
    assert made.shared_at == NOW
    assert made.recognised_at is None


def test_a_formulation_with_an_unshown_entry_or_no_hypothesis_is_refused() -> None:
    call = AtOnceCall(knowledge_by_number={1: entry()}, observation=observation())

    assert (
        plan_formulation_at_once(
            {"knowledge": 2, "hypothesis": "x", "reasoning": "y"}, call, NOW
        )
        is None
    )
    assert (
        plan_formulation_at_once({"knowledge": 1, "reasoning": "y"}, call, NOW) is None
    )


def test_only_one_formulation_is_made_at_once_per_conversation() -> None:
    made = formulation(observation_id=uuid4(), pattern_id=None, created_at=NOW)

    assert made_at_once_in([made], NOW - timedelta(minutes=5))
    assert not made_at_once_in([made], NOW + timedelta(minutes=5))
    assert not made_at_once_in([formulation(created_at=NOW)], NOW)


def test_practices_now_is_not_started_twice() -> None:
    open_one = practices_now_journey(USER_ID, None, NOW)

    assert open_practices_journey([open_one], None) == open_one
    assert open_practices_journey([open_one], uuid4()) is None
    assert (
        open_practices_journey(
            [new_journey(USER_ID, None, JourneyStage.REFLECT, NOW)], None
        )
        is None
    )


def test_each_choice_leads_to_its_next_direction() -> None:
    understand_id, act_id = uuid4(), uuid4()

    assert next_direction_of(understand_id, act_id) == NextDirection(
        Direction.UNDERSTAND, understand_id
    )
    assert next_direction_of(None, act_id) == NextDirection(Direction.ACT, act_id)
    assert next_direction_of(None, None) == NextDirection(Direction.CASUAL)


def test_a_theory_told_moves_its_journey_on_to_validate() -> None:
    journey = new_journey(USER_ID, uuid4(), JourneyStage.UNDERSTAND, NOW)

    told = theory_told(journey, NOW)

    step = next_step(told)
    assert step is not None
    assert step.step == JourneyStepName.EXPLORE_TOGETHER
