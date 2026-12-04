from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from companion.core.models import (
    EvidenceStance,
    Observation,
    ObservationType,
    Pattern,
    PatternStatus,
    SupportingObservation,
)
from companion.core.patterns import (
    ShownObservations,
    count_situations,
    pattern_status,
    plan_links,
    plan_new_patterns,
    read_pattern_answer,
    shown_status,
    with_status_from_evidence,
)

USER_ID = uuid4()
PATTERN_ID = uuid4()
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
FADE_AFTER = timedelta(days=90)


def supporting(
    count: int, situations: list[str | None], days_ago: int = 1
) -> list[SupportingObservation]:
    """Build supporting Observations, taking situations in turn."""
    return [
        SupportingObservation(
            pattern_id=PATTERN_ID,
            situation=situations[index % len(situations)],
            occurred_at=NOW - timedelta(days=days_ago + index),
        )
        for index in range(count)
    ]


def observation(days_ago: int = 0) -> Observation:
    """Build an Observation said some days ago."""
    return Observation(
        id=uuid4(),
        user_id=USER_ID,
        message_id=uuid4(),
        type=ObservationType.BEHAVIOUR,
        description="They said yes to extra work.",
        source_excerpt="I said yes again",
        occurred_at=NOW - timedelta(days=days_ago),
        created_at=NOW - timedelta(days=days_ago),
    )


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
    ("count", "situations", "status"),
    [
        (0, ["work"], PatternStatus.EMERGING),
        (1, ["work"], PatternStatus.EMERGING),
        (2, ["work", "family"], PatternStatus.EMERGING),
        (3, ["work", "family"], PatternStatus.EMERGING),
        (4, ["work"], PatternStatus.EMERGING),
        (4, [None], PatternStatus.EMERGING),
        (4, ["work", None], PatternStatus.EMERGING),
        (4, ["Work", " work "], PatternStatus.EMERGING),
        (4, ["work", "family"], PatternStatus.ESTABLISHED),
        (9, ["work", "family", "friends"], PatternStatus.ESTABLISHED),
    ],
)
def test_status_by_how_many_support_it_and_from_how_many_situations(
    count: int, situations: list[str | None], status: PatternStatus
) -> None:
    assert pattern_status(supporting(count, situations), NOW, FADE_AFTER) == status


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


def test_situations_are_counted_ignoring_case_spacing_and_missing_ones() -> None:
    evidence = supporting(5, ["At work", "at  work", None, "", "With family"])

    assert count_situations(evidence) == 2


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
        SupportingObservation(PATTERN_ID, "work", stored.first_observed_at),
        SupportingObservation(PATTERN_ID, "work", stored.last_observed_at),
    ]

    assert with_status_from_evidence(stored, evidence, NOW, FADE_AFTER) is stored


def test_two_observations_one_new_start_an_emerging_pattern_both_supporting() -> None:
    new, earlier = observation(), observation(days_ago=3)

    changes = plan_new_patterns(
        [new_pattern([supports(1), supports(2)], reported_outcome="They burn out")],
        shown([new], [earlier]),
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
        [supports(2), supports(3)],
        [supports(1), supports(True)],
        [supports(1), supports(4)],
        "1, 2",
    ],
)
def test_a_pattern_needs_known_observations_both_new_and_earlier(
    observations: Any,
) -> None:
    new, earlier, older = observation(), observation(3), observation(9)

    also_new = observation()
    numbered = ShownObservations(
        by_number={1: new, 2: earlier, 3: older, 4: also_new},
        new_ids=frozenset({new.id, also_new.id}),
    )

    changes = plan_new_patterns([new_pattern(observations)], numbered, USER_ID, NOW)

    assert changes.new_patterns == []
    assert changes.evidence == []


@pytest.mark.parametrize("missing", ["name", "description", "situation", "response"])
def test_a_pattern_with_a_missing_part_is_skipped(missing: str) -> None:
    entry = new_pattern([supports(1), supports(2)], **{missing: " "})

    changes = plan_new_patterns(
        [entry, "not an object"],
        shown([observation()], [observation(3)]),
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


def test_the_answer_is_read_with_either_list_left_out() -> None:
    answer = read_pattern_answer('Here you go: {"links": [{"observation": 1}]}')

    assert answer is not None
    assert answer.links == [{"observation": 1}]
    assert answer.new_patterns == []


@pytest.mark.parametrize(
    "answer", ["", "nothing", "{broken", "[]", '{"links": 3}', '{"new_patterns": {}}']
)
def test_an_unreadable_answer_is_none(answer: str) -> None:
    assert read_pattern_answer(answer) is None
