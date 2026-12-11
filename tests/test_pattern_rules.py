from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from companion.core.models import (
    EvidenceStance,
    Observation,
    ObservationType,
    OccasionFacts,
    Pattern,
    PatternStatus,
    SupportingObservation,
)
from companion.core.patterns import (
    ShownObservations,
    count_occasions,
    pattern_status,
    plan_links,
    plan_new_patterns,
    plan_same_occasions,
    read_pattern_answer,
    shown_status,
    with_status_from_evidence,
)

USER_ID = uuid4()
PATTERN_ID = uuid4()
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
FADE_AFTER = timedelta(days=90)


def told(
    occasion: str | None = None,
    judged: bool = True,
    conversation_id: UUID | None = None,
    same_as: OccasionFacts | None = None,
    days_ago: int = 1,
) -> OccasionFacts:
    """One Observation as counting Occasions sees it."""
    return OccasionFacts(
        observation_id=uuid4(),
        occurred_at=NOW - timedelta(days=days_ago),
        occasion=occasion,
        occasion_judged=judged,
        conversation_id=conversation_id or uuid4(),
        same_occasion_as=same_as.observation_id if same_as else None,
    )


def supporting(
    count: int, occasions: list[str | None], days_ago: int = 1
) -> list[SupportingObservation]:
    """Build supporting Observations, each its own moment, taking Occasions in turn.

    Observations given the same Occasion words tell the same moment again.
    """
    first_by_occasion: dict[str | None, OccasionFacts] = {}
    built: list[SupportingObservation] = []
    for index in range(count):
        occasion = occasions[index % len(occasions)]
        facts = told(
            occasion,
            same_as=first_by_occasion.get(occasion) if occasion else None,
            days_ago=days_ago + index,
        )
        first_by_occasion.setdefault(occasion, facts)
        built.append(SupportingObservation(pattern_id=PATTERN_ID, observation=facts))
    return built


def observation(
    days_ago: int = 0,
    occasion: str | None = None,
    judged: bool = False,
    conversation_id: UUID | None = None,
) -> Observation:
    """Build an Observation said some days ago; not judged for an Occasion."""
    return Observation(
        id=uuid4(),
        user_id=USER_ID,
        message_id=uuid4(),
        type=ObservationType.BEHAVIOUR,
        description="They said yes to extra work.",
        source_excerpt="I said yes again",
        occurred_at=NOW - timedelta(days=days_ago),
        created_at=NOW - timedelta(days=days_ago),
        occasion=occasion,
        occasion_judged=judged,
        conversation_id=conversation_id,
    )


def moment(occasion: str | None, conversation_id: UUID) -> Observation:
    """Build a new Observation judged for an Occasion, from one Conversation."""
    return observation(occasion=occasion, judged=True, conversation_id=conversation_id)


def pattern(status: PatternStatus = PatternStatus.EMERGING) -> Pattern:
    """Build a stored Pattern."""
    return Pattern(
        id=PATTERN_ID,
        user_id=USER_ID,
        name="Says yes, then resents it",
        description="They take on extra work and resent it later.",
        situation="Someone asks for more than they have time for",
        response="They say yes",
        status=status,
        first_observed_at=NOW - timedelta(days=5),
        last_observed_at=NOW - timedelta(days=1),
        created_at=NOW - timedelta(days=1),
        updated_at=NOW - timedelta(days=1),
    )


def shown(new: list[Observation], earlier: list[Observation]) -> ShownObservations:
    """Number the Observations the way the Pattern model is shown them."""
    return ShownObservations(
        by_number=dict(enumerate([*new, *earlier], start=1)),
        new_ids=frozenset(item.id for item in new),
    )


def new_pattern(observations: list[Any], **changes: Any) -> dict[str, Any]:
    """Build a new Pattern as the model writes it."""
    return {
        "name": "Says yes, then resents it",
        "description": "They take on extra work and resent it later.",
        "situation": "Someone asks for more than they have time for",
        "response": "They say yes",
        "observations": observations,
        **changes,
    }


def supports(number: Any) -> dict[str, Any]:
    """Build one supporting Observation of a new Pattern, as the model writes it."""
    return {"observation": number, "reasoning": "Same ask, same yes."}


@pytest.mark.parametrize(
    ("count", "occasions", "status"),
    [
        (0, ["work"], PatternStatus.EMERGING),
        (1, ["work"], PatternStatus.EMERGING),
        (2, ["work", "family"], PatternStatus.EMERGING),
        (3, ["work", "family"], PatternStatus.EMERGING),
        (4, ["work"], PatternStatus.EMERGING),
        (4, [None], PatternStatus.EMERGING),
        (4, ["work", None], PatternStatus.EMERGING),
        (4, ["work", "family"], PatternStatus.ESTABLISHED),
        (9, ["work", "family", "friends"], PatternStatus.ESTABLISHED),
    ],
)
def test_status_by_how_many_support_it_and_from_how_many_occasions(
    count: int, occasions: list[str | None], status: PatternStatus
) -> None:
    assert pattern_status(supporting(count, occasions), NOW, FADE_AFTER) == status


@pytest.mark.parametrize(
    ("days_ago", "status"),
    [
        (89, PatternStatus.ESTABLISHED),
        (90, PatternStatus.ESTABLISHED),
        (91, PatternStatus.FADED),
        (400, PatternStatus.FADED),
    ],
)
def test_a_pattern_fades_when_its_newest_support_is_older_than_the_fade_time(
    days_ago: int, status: PatternStatus
) -> None:
    evidence = supporting(4, ["work", "family"], days_ago=days_ago)

    assert pattern_status(evidence, NOW, FADE_AFTER) == status


def test_one_new_supporting_observation_brings_a_faded_pattern_back() -> None:
    evidence = supporting(2, ["work"], days_ago=200) + supporting(1, ["work"])

    assert pattern_status(evidence, NOW, FADE_AFTER) == PatternStatus.EMERGING


def test_the_fade_time_is_the_one_given() -> None:
    evidence = supporting(2, ["work"], days_ago=10)

    assert pattern_status(evidence, NOW, timedelta(days=7)) == PatternStatus.FADED
    assert pattern_status(evidence, NOW, timedelta(days=30)) == PatternStatus.EMERGING


def test_two_people_are_two_occasions() -> None:
    conversation = uuid4()
    daughter = told(
        "when her daughter didn't visit her in hospital", True, conversation
    )
    twin = told("when her twin forgot her birthday", True, conversation)

    assert count_occasions([daughter, twin]) == 2


def test_the_same_person_on_two_dates_is_two_occasions() -> None:
    conversation = uuid4()
    march = told("when she was sick in March and her daughter didn't come")
    birthday = told("when her daughter ignored her birthday")

    assert (
        count_occasions(
            [
                replace(march, conversation_id=conversation),
                replace(birthday, conversation_id=conversation),
            ]
        )
        == 2
    )


def test_the_same_moment_told_twice_is_one_occasion() -> None:
    first = told("when she was sick in March")
    again = told("the time she was ill and alone", same_as=first)

    assert count_occasions([first, again]) == 1


def test_a_moment_told_again_in_a_later_conversation_is_still_one() -> None:
    first = told("when she was sick in March", days_ago=10)
    again = told("in March, ill", same_as=first)
    third = told("sick in March, nobody came", same_as=again)

    assert count_occasions([first, again, third]) == 1


def test_a_moment_told_again_of_one_not_supporting_counts_as_its_own() -> None:
    elsewhere = told("when she was sick in March")
    again = told("ill in March", same_as=elsewhere)

    assert count_occasions([again]) == 1


@pytest.mark.parametrize(
    "line",
    ["they never help", "most people don't care about anyone"],
    ids=["vague", "belief"],
)
def test_a_vague_line_or_a_belief_is_no_occasion(line: str) -> None:
    moment = told("when her twin forgot her birthday")
    no_occasion = told(None)

    assert count_occasions([no_occasion]) == 0
    assert count_occasions([moment, no_occasion]) == 1, line


def test_old_observations_count_one_occasion_per_conversation() -> None:
    first_chat, second_chat = uuid4(), uuid4()
    old = [
        told(judged=False, conversation_id=first_chat),
        told(judged=False, conversation_id=first_chat),
        told(judged=False, conversation_id=second_chat),
    ]

    assert count_occasions(old[:2]) == 1
    assert count_occasions(old) == 2


def test_an_old_observation_with_no_conversation_counts_once_per_day() -> None:
    same_day = [
        replace(told(judged=False, days_ago=3), conversation_id=None),
        replace(told(judged=False, days_ago=3), conversation_id=None),
    ]
    other_day = replace(told(judged=False, days_ago=5), conversation_id=None)

    assert count_occasions(same_day) == 1
    assert count_occasions([*same_day, other_day]) == 2


def test_an_old_observation_and_a_new_moment_in_its_conversation_are_two() -> None:
    conversation = uuid4()
    old = told(judged=False, conversation_id=conversation)
    moment = told("when her twin forgot her birthday", conversation_id=conversation)

    assert count_occasions([old, moment]) == 2


def test_a_moment_told_again_of_an_old_observation_joins_its_conversation() -> None:
    conversation = uuid4()
    old = told(judged=False, conversation_id=conversation)
    old_same_chat = told(judged=False, conversation_id=conversation)
    again = told("when she was sick in March", same_as=old)

    assert count_occasions([old, old_same_chat, again]) == 1


def test_the_gate_case_told_twice_is_one_occasion_so_not_established() -> None:
    at_gate = told("at the gate, as the dogs run up to them")
    again = told("at the gate, when the dogs run up", same_as=at_gate)
    evidence = [
        SupportingObservation(PATTERN_ID, facts)
        for facts in [at_gate, again, told(None), told(None)]
    ]

    assert pattern_status(evidence, NOW, FADE_AFTER) == PatternStatus.EMERGING


@pytest.mark.parametrize(
    ("days_since_last_observed", "status"),
    [
        (1, PatternStatus.ESTABLISHED),
        (90, PatternStatus.ESTABLISHED),
        (91, PatternStatus.FADED),
    ],
)
def test_a_pattern_is_shown_faded_once_its_fade_time_has_passed(
    days_since_last_observed: int, status: PatternStatus
) -> None:
    stored = pattern(PatternStatus.ESTABLISHED)
    now = stored.last_observed_at + timedelta(days=days_since_last_observed)

    assert shown_status(stored, now, FADE_AFTER) == status


def test_standing_sets_status_and_observed_times_from_the_evidence() -> None:
    evidence = supporting(4, ["work", "family"], days_ago=2)

    updated = with_status_from_evidence(pattern(), evidence, NOW, FADE_AFTER)

    assert updated.status == PatternStatus.ESTABLISHED
    assert updated.first_observed_at == NOW - timedelta(days=5)
    assert updated.last_observed_at == NOW - timedelta(days=2)
    assert updated.updated_at == NOW


def test_standing_leaves_an_unchanged_pattern_as_it_was() -> None:
    stored = pattern()
    evidence = [
        SupportingObservation(
            PATTERN_ID, replace(told("work"), occurred_at=stored.first_observed_at)
        ),
        SupportingObservation(
            PATTERN_ID, replace(told("work"), occurred_at=stored.last_observed_at)
        ),
    ]

    assert with_status_from_evidence(stored, evidence, NOW, FADE_AFTER) is stored


def test_two_observations_one_new_start_an_emerging_pattern_both_supporting() -> None:
    new, earlier = observation(), observation(days_ago=3)

    changes = plan_new_patterns(
        [new_pattern([supports(1), supports(2)], reported_outcome="They burn out")],
        shown([new], [earlier]),
        {},
        USER_ID,
        NOW,
    )

    [started] = changes.new_patterns
    assert started.status == PatternStatus.EMERGING
    assert started.user_id == USER_ID
    assert started.reported_outcome == "They burn out"
    assert started.first_observed_at == earlier.occurred_at
    assert started.last_observed_at == new.occurred_at
    assert {(link.pattern_id, link.observation_id) for link in changes.evidence} == {
        (started.id, new.id),
        (started.id, earlier.id),
    }
    assert {link.stance for link in changes.evidence} == {EvidenceStance.SUPPORTS}
    assert {link.reasoning for link in changes.evidence} == {"Same ask, same yes."}


@pytest.mark.parametrize(
    "observations",
    [
        [],
        [supports(1)],
        [supports(1), supports(1)],
        [supports(1), supports(9)],
        [supports(1), {"observation": 2}],
        [supports(1), supports(True)],
        [supports(1), supports(4)],
        "1, 2",
    ],
)
def test_a_pattern_needs_known_observations_from_two_occasions(
    observations: Any,
) -> None:
    new, earlier, older = observation(), observation(3), observation(9)

    also_new = observation()
    numbered = ShownObservations(
        by_number={1: new, 2: earlier, 3: older, 4: also_new},
        new_ids=frozenset({new.id, also_new.id}),
    )

    changes = plan_new_patterns([new_pattern(observations)], numbered, {}, USER_ID, NOW)

    assert changes.new_patterns == []
    assert changes.evidence == []


def test_two_separate_occasions_in_one_conversation_start_a_pattern() -> None:
    chat = uuid4()
    daughter = moment("when her daughter didn't visit her in hospital", chat)
    twin = moment("when her twin forgot her birthday", chat)

    changes = plan_new_patterns(
        [new_pattern([supports(1), supports(2)])],
        shown([daughter, twin], []),
        {},
        USER_ID,
        NOW,
    )

    assert len(changes.new_patterns) == 1


def test_the_same_moment_told_twice_in_one_conversation_starts_no_pattern() -> None:
    chat = uuid4()
    first = moment("when she was sick in March", chat)
    again = moment("the time she was ill and alone", chat)

    changes = plan_new_patterns(
        [new_pattern([supports(1), supports(2)])],
        shown([first, again], []),
        {again.id: first.id},
        USER_ID,
        NOW,
    )

    assert changes.new_patterns == []


def test_a_belief_and_one_moment_start_no_pattern() -> None:
    chat = uuid4()
    belief = moment(None, chat)
    twin = moment("when her twin forgot her birthday", chat)

    changes = plan_new_patterns(
        [new_pattern([supports(1), supports(2)])],
        shown([belief, twin], []),
        {},
        USER_ID,
        NOW,
    )

    assert changes.new_patterns == []


def test_two_occasions_from_earlier_conversations_start_a_pattern() -> None:
    new, earlier, older = observation(), observation(3), observation(9)

    changes = plan_new_patterns(
        [new_pattern([supports(2), supports(3)])],
        shown([new], [earlier, older]),
        {},
        USER_ID,
        NOW,
    )

    assert len(changes.new_patterns) == 1


def test_a_new_moment_and_an_old_observation_start_a_pattern() -> None:
    new = moment("when her twin forgot her birthday", uuid4())
    old = observation(days_ago=20, conversation_id=uuid4())

    changes = plan_new_patterns(
        [new_pattern([supports(1), supports(2)])],
        shown([new], [old]),
        {},
        USER_ID,
        NOW,
    )

    assert len(changes.new_patterns) == 1


def same(observation_number: Any, same_as: Any) -> dict[str, Any]:
    """Build one same-moment answer, as the Pattern model writes it."""
    return {"observation": observation_number, "same_as": same_as}


def test_a_new_observation_telling_a_shown_moment_again_is_read() -> None:
    new, also_new, earlier = observation(), observation(), observation(3)
    numbered = shown([new, also_new], [earlier])

    assert plan_same_occasions([same(1, 3), same(2, 1)], numbered) == {
        new.id: earlier.id,
        also_new.id: new.id,
    }


@pytest.mark.parametrize(
    "entry",
    [
        "not an object",
        same(1, 1),
        same(3, 1),
        same(1, 9),
        same(9, 1),
        same(1, None),
        same(True, 3),
        {"observation": 1},
    ],
)
def test_a_bad_same_moment_answer_is_skipped(entry: Any) -> None:
    numbered = shown([observation(), observation()], [observation(3)])

    assert plan_same_occasions([entry], numbered) == {}


@pytest.mark.parametrize("missing", ["name", "description", "situation", "response"])
def test_a_pattern_with_a_missing_part_is_skipped(missing: str) -> None:
    entry = new_pattern([supports(1), supports(2)], **{missing: " "})

    changes = plan_new_patterns(
        [entry, "not an object"],
        shown([observation()], [observation(3)]),
        {},
        USER_ID,
        NOW,
    )

    assert changes.new_patterns == []


def link(**changes: Any) -> dict[str, Any]:
    """Build a link from Observation 1 to Pattern 1, as the model writes it."""
    return {
        "observation": 1,
        "pattern": 1,
        "stance": "supports",
        "reasoning": "Same ask, same yes.",
        **changes,
    }


def plan_one_link(
    entry: Any, already_linked: set[tuple[UUID, UUID]] | None = None
) -> list[Any]:
    """Plan links for one new Observation against one stored Pattern."""
    return plan_links(
        [entry] if not isinstance(entry, list) else entry,
        shown([observation()], []),
        {1: pattern()},
        already_linked or set(),
        NOW,
    )


@pytest.mark.parametrize("stance", list(EvidenceStance))
def test_a_link_keeps_its_stance_and_reasoning(stance: EvidenceStance) -> None:
    [evidence] = plan_one_link(link(stance=stance.value))

    assert evidence.pattern_id == PATTERN_ID
    assert evidence.stance == stance
    assert evidence.reasoning == "Same ask, same yes."
    assert evidence.created_at == NOW


@pytest.mark.parametrize(
    "bad_link",
    [
        "not an object",
        link(observation=2),
        link(observation=None),
        link(pattern=2),
        link(pattern="1"),
        link(stance="proves"),
        link(stance=None),
        link(reasoning=""),
    ],
)
def test_a_link_with_a_bad_field_is_skipped(bad_link: Any) -> None:
    assert plan_one_link(bad_link) == []


def test_a_pair_is_linked_only_once() -> None:
    assert len(plan_one_link([link(), link(stance="contradicts")])) == 1


def test_a_pair_linked_before_is_not_linked_again() -> None:
    new = observation()

    planned = plan_links(
        [link()], shown([new], []), {1: pattern()}, {(PATTERN_ID, new.id)}, NOW
    )

    assert planned == []


def test_the_answer_is_read_with_any_list_left_out() -> None:
    answer = read_pattern_answer('Here you go: {"links": [{"observation": 1}]}')

    assert answer is not None
    assert answer.links == [{"observation": 1}]
    assert answer.new_patterns == []
    assert answer.same_occasions == []


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "nothing",
        "{broken",
        "[]",
        '{"links": 3}',
        '{"new_patterns": {}}',
        '{"same_occasions": "1 and 2"}',
    ],
)
def test_an_unreadable_answer_is_none(answer: str) -> None:
    assert read_pattern_answer(answer) is None
