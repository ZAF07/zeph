from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from companion.adapters.pattern_catalog_seed import read_pattern_catalog_seed
from companion.core.agenda import (
    AgendaInput,
    AgendaNumbers,
    OpenNeed,
    agenda_numbers,
    aimed_question,
    approaches_for,
    describe_need,
    next_approach,
    open_needs,
    plan_agenda,
    rank_explorations,
    tries_with_nothing,
    try_outcome,
)
from companion.core.condition_coverage import VALUES_TO_LEARN
from companion.core.models import (
    AgendaChanges,
    Audience,
    CatalogPattern,
    Condition,
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    Directness,
    EvidenceKind,
    Exploration,
    ExplorationApproach,
    ExplorationKind,
    ExplorationNeed,
    ExplorationState,
    ExplorationTry,
    Observation,
    ObservationDirection,
    Pattern,
    PatternArea,
    PatternEvidence,
    PatternState,
    PlatformSettings,
    Relationship,
    SituationSetting,
    SituationTags,
    Stakes,
    StateGoingIn,
    ThoughtExperiment,
    ThoughtExperimentDetails,
    ThreadReaction,
    TryOutcome,
)
from companion.core.pattern_catalog import read_pattern_types
from companion.core.pattern_scoring import PatternScore
from tests.conftest import PATTERN_CATALOG_DIR

NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
TODAY = date(2026, 11, 24)
USER_ID = uuid4()
ENDED = uuid4()
EARLIER = uuid4()
BELONG = "CONF.AVOID.BELONG"
WORTH = "ACH.WORTH.PERF"
PLAN = "CTRL.UNCERT.PLAN"
PATTERN_TYPES = {
    pattern_type.id: pattern_type
    for pattern_type in read_pattern_types(
        read_pattern_catalog_seed(PATTERN_CATALOG_DIR)
    )
}
NUMBERS = AgendaNumbers(
    size=3,
    wait=timedelta(days=3),
    rest_after_tries=4,
    thought_experiments_per_week=1,
    one_sided_stories=2,
)


def observation(
    setting: SituationSetting | None = SituationSetting.HOME,
    direction: ObservationDirection = ObservationDirection.FOR,
    second: str | None = None,
    days_ago: int = 0,
    pattern_type: str = BELONG,
    conversation_id: UUID = EARLIER,
    tagged_at: datetime = NOW - timedelta(days=10),
    relationship: Relationship | None = Relationship.FAMILY,
    audience: Audience | None = None,
    stakes: Stakes | None = None,
    state_going_in: StateGoingIn | None = None,
    situational: bool = False,
    excluded: bool = False,
) -> Observation:
    """A clear real story for CONF.AVOID.BELONG at home, unless changed."""
    return Observation(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=conversation_id,
        pattern_type_id=pattern_type,
        pattern_type_version="0.2.0",
        sign_id="I2",
        direction=direction,
        quote="I said yes again",
        context="Mei asked for help moving; they said yes though worn out",
        day=TODAY - timedelta(days=days_ago),
        thread_id=None,
        about="their sister",
        tags=SituationTags(
            relationship=relationship,
            power=None,
            setting=setting,
            stance=None,
            audience=audience,
            stakes=stakes,
            state_going_in=state_going_in,
        ),
        evidence_kind=EvidenceKind.REAL_STORY,
        second_pattern_type_id=second,
        second_pattern_type_version="0.1.0" if second else None,
        situational=situational,
        tagged_at=tagged_at,
        excluded=excluded,
    )


def pattern(
    state: PatternState = PatternState.SUSPECTED, pattern_type: str = BELONG
) -> CatalogPattern:
    """A User's Pattern of a Pattern Type, in a state."""
    return CatalogPattern(
        id=uuid4(),
        user_id=USER_ID,
        pattern_type_id=pattern_type,
        state=state,
        started_at=NOW - timedelta(days=30),
        updated_at=NOW - timedelta(days=30),
    )


def exploration(
    of: CatalogPattern,
    state: ExplorationState = ExplorationState.ACTIVE,
    days_old: int = 20,
    rested_at: datetime | None = None,
    woke_at: datetime | None = None,
) -> Exploration:
    """An Exploration of a Pattern."""
    return Exploration(
        id=uuid4(),
        user_id=USER_ID,
        pattern_id=of.id,
        pattern_type_id=of.pattern_type_id,
        state=state,
        created_at=NOW - timedelta(days=days_old),
        updated_at=NOW - timedelta(days=days_old),
        rested_at=rested_at,
        woke_at=woke_at,
    )


def asked(
    of: Exploration,
    need: ExplorationNeed = ExplorationNeed.COUNTER_TEST,
    approach: ExplorationApproach = ExplorationApproach.STORY_FOLLOW_UP,
    days_ago: int = 5,
    conversation_id: UUID = EARLIER,
    reaction: ThreadReaction | None = ThreadReaction.ENGAGED,
    outcome: TryOutcome | None = TryOutcome.VAGUE,
    aimed_at: Observation | None = None,
    condition: Condition | None = None,
    condition_value: str | None = None,
    state: CuriosityState = CuriosityState.RAISED,
    thought_experiment: ThoughtExperiment | None = None,
) -> tuple[Curiosity, ExplorationTry]:
    """An aimed Curiosity of an Exploration and its try, asked some days ago."""
    raised_at = (
        NOW - timedelta(days=days_ago) if state == CuriosityState.RAISED else None
    )
    curiosity = Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question="Ask about it.",
        why="To learn.",
        not_before=None,
        sensitivity=CuriositySensitivity.MEDIUM,
        state=state,
        created_at=NOW - timedelta(days=days_ago + 1),
        aim=CuriosityAim.EXPLORATION,
        raised_at=raised_at,
        raised_conversation_id=conversation_id if raised_at else None,
        reaction=reaction if raised_at else None,
        exploration_id=of.id,
    )
    return curiosity, ExplorationTry(
        curiosity_id=curiosity.id,
        exploration_id=of.id,
        user_id=USER_ID,
        need=need,
        approach=approach,
        created_at=curiosity.created_at,
        observation_id=aimed_at.id if aimed_at else None,
        condition=condition,
        condition_value=condition_value,
        outcome=outcome if raised_at else None,
        thought_experiment_id=thought_experiment.id if thought_experiment else None,
    )


def thought_experiment(
    pair: tuple[str, str] = (BELONG, WORTH),
    on: bool = True,
    archived: bool = False,
) -> ThoughtExperiment:
    """A Thought Experiment telling two Pattern Types apart, low sensitivity."""
    return ThoughtExperiment(
        id=uuid4(),
        details=ThoughtExperimentDetails(
            wording="A close friend reads your work and says one part fails. What "
            "stays with you more?",
            pattern_type_id=pair[0],
            other_pattern_type_id=pair[1],
            sensitivity=CuriositySensitivity.LOW,
            starter=False,
            on=on,
        ),
        created_at=NOW - timedelta(days=60),
        updated_at=NOW - timedelta(days=60),
        archived_at=NOW if archived else None,
    )


def keep(
    patterns: list[CatalogPattern],
    observations: list[Observation],
    explorations: list[Exploration] | None = None,
    tried: list[tuple[Curiosity, ExplorationTry]] | None = None,
    scores: dict[str, PatternScore] | None = None,
    numbers: AgendaNumbers = NUMBERS,
    thought_experiments: list[ThoughtExperiment] | None = None,
    directness: Directness = Directness.BALANCED,
    areas: tuple[PatternArea, ...] = (),
    unmatched: list[Pattern] | None = None,
    pattern_guesses: list[Curiosity] | None = None,
) -> AgendaChanges:
    """Keep the Agenda at the end of the Conversation ENDED.

    No part of life is aimed at unless `areas` are given.
    """
    tried = tried or []
    return plan_agenda(
        AgendaInput(
            user_id=USER_ID,
            patterns=patterns,
            observations=observations,
            scores=scores or {},
            pattern_types=PATTERN_TYPES,
            explorations=explorations or [],
            tries=[attempt for _, attempt in tried],
            aimed=[curiosity for curiosity, _ in tried],
            conversation_id=ENDED,
            now=NOW,
            time_zone="Asia/Singapore",
            thought_experiments=thought_experiments or [],
            directness=directness,
            areas=areas,
            unmatched=unmatched or [],
            pattern_guesses=pattern_guesses or [],
        ),
        numbers,
    )


def needs_of(
    observations: list[Observation],
    tries: list[ExplorationTry] | None = None,
    one_sided_stories: int = 2,
    state: PatternState = PatternState.SUSPECTED,
) -> list[OpenNeed]:
    """The open needs of a Pattern in a state with these Observations and tries."""
    return open_needs(observations, tries or [], one_sided_stories, state)


def group_story(days_ago: int = 0, **changes: Any) -> Observation:
    """A clear story for the Pattern in a group, with nothing else tagged."""
    return observation(
        **{
            "setting": None,
            "relationship": None,
            "audience": Audience.GROUP,
            "days_ago": days_ago,
            **changes,
        }
    )


def test_unclear_stories_come_first_then_a_counter_test_then_a_condition() -> None:
    older_unclear = observation(second=WORTH, days_ago=9, setting=None)
    newer_unclear = observation(second=WORTH, days_ago=2, setting=None)
    older_at_home = observation(days_ago=6)
    newer_at_home = observation(days_ago=4)

    needs = needs_of([older_unclear, older_at_home, newer_unclear, newer_at_home])

    assert needs == [
        OpenNeed(ExplorationNeed.UNCLEAR, observation=newer_unclear),
        OpenNeed(ExplorationNeed.UNCLEAR, observation=older_unclear),
        OpenNeed(ExplorationNeed.COUNTER_TEST, observation=newer_at_home),
        OpenNeed(
            ExplorationNeed.MISSING_CONDITION,
            observation=newer_at_home,
            condition=Condition.RELATIONSHIP,
            value="friend",
        ),
    ]


def missing(needs: list[OpenNeed]) -> list[tuple[Condition | None, str | None]]:
    """The Condition and value of each missing-Condition need."""
    return [
        (need.condition, need.value)
        for need in needs
        if need.need == ExplorationNeed.MISSING_CONDITION
    ]


def test_one_story_alone_is_not_one_sided() -> None:
    assert missing(needs_of([group_story()])) == []


def test_two_stories_sharing_a_value_open_a_need_for_a_value_not_seen() -> None:
    assert missing(needs_of([group_story(1), group_story(2)])) == [
        (Condition.AUDIENCE, "one-to-one")
    ]


def test_the_admin_set_number_of_stories_makes_a_condition_one_sided() -> None:
    stories = [group_story(1), group_story(2)]

    assert missing(needs_of(stories, one_sided_stories=3)) == []
    assert missing(needs_of([*stories, group_story(3)], one_sided_stories=3)) == [
        (Condition.AUDIENCE, "one-to-one")
    ]


def test_two_stories_with_different_values_are_not_one_sided() -> None:
    stories = [group_story(1), group_story(2, audience=Audience.ONE_TO_ONE)]

    assert missing(needs_of(stories)) == []


def test_a_value_already_seen_against_is_not_what_to_learn() -> None:
    stories = [
        group_story(1),
        group_story(2),
        group_story(
            3, audience=Audience.ONE_TO_ONE, direction=ObservationDirection.AGAINST
        ),
    ]

    assert missing(needs_of(stories)) == [(Condition.AUDIENCE, "in front of others")]


def test_a_condition_with_every_value_seen_is_no_need() -> None:
    stories = [
        group_story(1, audience=None, stakes=Stakes.HIGH),
        group_story(2, audience=None, stakes=Stakes.HIGH),
        group_story(
            3,
            audience=None,
            stakes=Stakes.LOW,
            direction=ObservationDirection.AGAINST,
        ),
    ]

    assert missing(needs_of(stories)) == []


def test_of_two_one_sided_conditions_only_the_one_with_most_stories_is_a_need() -> None:
    stories = [
        group_story(1, stakes=Stakes.HIGH),
        group_story(2, audience=None, stakes=Stakes.HIGH),
        group_story(3, stakes=Stakes.HIGH),
    ]

    assert missing(needs_of(stories)) == [(Condition.STAKES, "low")]


def test_a_tie_between_one_sided_conditions_goes_by_a_fixed_order() -> None:
    stories = [
        group_story(1, stakes=Stakes.HIGH, setting=SituationSetting.WORK),
        group_story(2, stakes=Stakes.HIGH, setting=SituationSetting.WORK),
    ]

    assert missing(needs_of(stories)) == [(Condition.AUDIENCE, "one-to-one")]


def test_home_work_and_social_are_asked_about_by_the_same_rule() -> None:
    at_home = [
        observation(days_ago=1, relationship=None),
        observation(days_ago=2, relationship=None),
    ]
    seen_apart = [
        observation(setting=SituationSetting.HOME, relationship=None),
        observation(setting=SituationSetting.WORK, relationship=None),
    ]

    assert missing(needs_of(at_home)) == [(Condition.SETTING, "work")]
    assert missing(needs_of(seen_apart)) == []
    assert missing(needs_of([observation(relationship=None)])) == []


def test_unclear_situational_and_excluded_stories_never_make_it_one_sided() -> None:
    clear = group_story(1)
    not_clear = [
        group_story(2, second=WORTH),
        group_story(3, situational=True),
        group_story(4, excluded=True),
    ]

    assert missing(needs_of([clear, *not_clear])) == []


def test_a_useful_try_closes_that_value_for_good_and_the_next_one_opens() -> None:
    its = exploration(pattern())
    stories = [group_story(1), group_story(2)]
    _, useful = asked(
        its,
        need=ExplorationNeed.MISSING_CONDITION,
        condition=Condition.AUDIENCE,
        condition_value="one-to-one",
        outcome=TryOutcome.USEFUL,
    )
    _, vague = asked(
        its,
        need=ExplorationNeed.MISSING_CONDITION,
        condition=Condition.AUDIENCE,
        condition_value="one-to-one",
        outcome=TryOutcome.VAGUE,
    )

    assert missing(needs_of(stories, [vague])) == [(Condition.AUDIENCE, "one-to-one")]
    assert missing(needs_of(stories, [useful])) == [
        (Condition.AUDIENCE, "in front of others")
    ]


def test_a_useful_try_at_the_state_going_in_closes_every_state() -> None:
    its = exploration(pattern())
    worn_out = [
        group_story(1, audience=None, state_going_in=StateGoingIn.WORN_OUT),
        group_story(2, audience=None, state_going_in=StateGoingIn.WORN_OUT),
    ]
    _, useful = asked(
        its,
        need=ExplorationNeed.MISSING_CONDITION,
        condition=Condition.STATE_GOING_IN,
        condition_value="steady",
        outcome=TryOutcome.USEFUL,
    )

    assert missing(needs_of(worn_out)) == [(Condition.STATE_GOING_IN, "steady")]
    assert missing(needs_of(worn_out, [useful])) == []


def test_a_state_need_starts_from_no_story() -> None:
    worn_out = [
        group_story(1, audience=None, state_going_in=StateGoingIn.WORN_OUT),
        group_story(2, audience=None, state_going_in=StateGoingIn.WORN_OUT),
    ]

    [_, need] = needs_of(worn_out)

    assert (need.condition, need.observation) == (Condition.STATE_GOING_IN, None)


def test_the_counter_test_closes_with_evidence_against_or_a_useful_counter_test() -> (
    None
):
    story = observation(setting=None)
    against = observation(setting=None, direction=ObservationDirection.AGAINST)
    its = exploration(pattern())
    _, useful = asked(its, outcome=TryOutcome.USEFUL)
    _, vague = asked(its, outcome=TryOutcome.VAGUE)

    assert needs_of([story, against]) == []
    assert needs_of([story], [useful]) == []
    assert needs_of([story], [vague]) == [
        OpenNeed(ExplorationNeed.COUNTER_TEST, observation=story)
    ]


def test_each_try_at_a_need_moves_to_a_different_approach_least_pushy_first() -> None:
    its = exploration(pattern())
    need = OpenNeed(ExplorationNeed.COUNTER_TEST)
    first = asked(its, approach=ExplorationApproach.STORY_FOLLOW_UP, days_ago=9)
    second = asked(its, approach=ExplorationApproach.WOULD_IT_DIFFER, days_ago=5)
    third = asked(its, approach=ExplorationApproach.THOUGHT_EXPERIMENT, days_ago=4)
    fourth = asked(its, approach=ExplorationApproach.NOTICE_THIS_WEEK, days_ago=2)

    def approach_after(*tried: tuple[Curiosity, ExplorationTry]) -> ExplorationApproach:
        return next_approach(
            need,
            [attempt for _, attempt in tried],
            {c.id: c.raised_at for c, _ in tried if c.raised_at},
            Directness.BALANCED,
        )

    assert approach_after() == ExplorationApproach.STORY_FOLLOW_UP
    assert approach_after(first) == ExplorationApproach.WOULD_IT_DIFFER
    assert approach_after(first, second) == ExplorationApproach.THOUGHT_EXPERIMENT
    assert approach_after(first, second, third) == ExplorationApproach.NOTICE_THIS_WEEK
    assert (
        approach_after(first, second, third, fourth)
        == ExplorationApproach.STORY_FOLLOW_UP
    )


def test_after_a_useful_try_the_same_approach_is_used_again() -> None:
    its = exploration(pattern())
    curiosity, useful = asked(
        its, approach=ExplorationApproach.WOULD_IT_DIFFER, outcome=TryOutcome.USEFUL
    )

    approach = next_approach(
        OpenNeed(ExplorationNeed.COUNTER_TEST),
        [useful],
        {curiosity.id: NOW},
        Directness.BALANCED,
    )

    assert approach == ExplorationApproach.WOULD_IT_DIFFER


def test_a_try_at_another_need_does_not_move_this_ones_approach() -> None:
    its = exploration(pattern())
    story = observation(second=WORTH)
    curiosity, at_work = asked(
        its,
        need=ExplorationNeed.MISSING_CONDITION,
        condition=Condition.SETTING,
        condition_value="work",
    )

    approach = next_approach(
        OpenNeed(ExplorationNeed.UNCLEAR, observation=story),
        [at_work],
        {curiosity.id: NOW},
        Directness.BALANCED,
    )

    assert approach == ExplorationApproach.STORY_FOLLOW_UP


@pytest.mark.parametrize(
    ("reaction", "settled", "new_evidence", "outcome"),
    [
        (ThreadReaction.BRUSHED_OFF, True, True, TryOutcome.BRUSHED_OFF),
        (ThreadReaction.ASKED_TO_DROP, False, True, TryOutcome.BRUSHED_OFF),
        (ThreadReaction.ENGAGED, True, False, TryOutcome.USEFUL),
        (ThreadReaction.ENGAGED, False, True, TryOutcome.USEFUL),
        (ThreadReaction.ENGAGED, False, False, TryOutcome.VAGUE),
        (None, False, True, TryOutcome.VAGUE),
        (None, True, False, TryOutcome.USEFUL),
    ],
)
def test_code_decides_how_a_try_came_back(
    reaction: ThreadReaction | None,
    settled: bool,
    new_evidence: bool,
    outcome: TryOutcome,
) -> None:
    assert try_outcome(reaction, settled, new_evidence) == outcome


def test_tries_with_nothing_count_in_a_row_since_the_last_useful_or_waking() -> None:
    its = exploration(pattern())
    tried = [
        asked(its, outcome=TryOutcome.VAGUE, days_ago=12),
        asked(its, outcome=TryOutcome.USEFUL, days_ago=9),
        asked(its, outcome=TryOutcome.VAGUE, days_ago=6),
        asked(its, outcome=TryOutcome.BRUSHED_OFF, days_ago=3),
    ]
    asked_at = {c.id: c.raised_at for c, _ in tried if c.raised_at}
    tries = [attempt for _, attempt in tried]

    assert tries_with_nothing(its, tries, asked_at) == 2
    woken = replace(its, woke_at=NOW - timedelta(days=4))
    assert tries_with_nothing(woken, tries, asked_at) == 1


def test_explorations_rank_by_score_then_oldest() -> None:
    low = exploration(pattern(pattern_type=PLAN), days_old=30)
    high_new = exploration(pattern(pattern_type=BELONG), days_old=2)
    high_old = exploration(pattern(pattern_type=WORTH), days_old=9)
    scores = {
        PLAN: PatternScore(points=120, situations=2),
        BELONG: PatternScore(points=300, situations=2),
        WORTH: PatternScore(points=300, situations=3),
    }

    suspected_ids = {low.pattern_id, high_new.pattern_id, high_old.pattern_id}

    assert rank_explorations([low, high_new, high_old], scores, suspected_ids) == [
        high_old,
        high_new,
        low,
    ]


def test_a_suspected_pattern_gets_an_exploration_and_an_aimed_curiosity() -> None:
    suspected = pattern()
    story = observation(second=WORTH, days_ago=3)

    planned = keep([suspected], [story])

    [added] = planned.added
    assert (added.pattern_id, added.state) == (suspected.id, ExplorationState.ACTIVE)
    [curiosity] = planned.new_curiosities
    assert curiosity.aim == CuriosityAim.EXPLORATION
    assert curiosity.exploration_id == added.id
    assert curiosity.source_observation_id == story.id
    assert curiosity.state == CuriosityState.WAITING
    assert curiosity.not_before is None
    assert "Go back to what they told you about their sister on 21 Nov 2026" in (
        curiosity.question
    )
    assert "Conflict" not in curiosity.question + curiosity.why
    [attempt] = planned.new_tries
    assert (attempt.need, attempt.approach, attempt.observation_id) == (
        ExplorationNeed.UNCLEAR,
        ExplorationApproach.STORY_FOLLOW_UP,
        story.id,
    )


def test_only_the_admin_set_number_are_active_highest_score_first() -> None:
    patterns = [pattern(pattern_type=kind) for kind in (BELONG, WORTH, PLAN)]
    scores = {
        BELONG: PatternScore(points=150, situations=2),
        WORTH: PatternScore(points=400, situations=2),
        PLAN: PatternScore(points=250, situations=2),
    }
    observations = [observation(pattern_type=kind) for kind in (BELONG, WORTH, PLAN)]

    planned = keep(
        patterns,
        observations,
        scores=scores,
        numbers=replace(NUMBERS, size=2),
    )

    states = {item.pattern_type_id: item.state for item in planned.added}
    assert states == {
        WORTH: ExplorationState.ACTIVE,
        PLAN: ExplorationState.ACTIVE,
        BELONG: ExplorationState.WAITING,
    }
    assert {c.exploration_id for c in planned.new_curiosities} == {
        item.id for item in planned.added if item.state == ExplorationState.ACTIVE
    }


def test_a_try_asked_in_this_conversation_is_judged_and_none_is_written_now() -> None:
    suspected = pattern()
    story = observation(second=WORTH, days_ago=3)
    its = exploration(suspected)
    curiosity, attempt = asked(
        its,
        need=ExplorationNeed.UNCLEAR,
        aimed_at=story,
        days_ago=0,
        conversation_id=ENDED,
        outcome=None,
    )

    planned = keep([suspected], [story], [its], [(curiosity, attempt)])

    [judged] = planned.judged
    assert judged.outcome == TryOutcome.VAGUE
    assert planned.new_curiosities == []


def test_a_settled_unclear_story_is_a_useful_try() -> None:
    suspected = pattern()
    settled = observation(days_ago=3)
    its = exploration(suspected)
    tried = asked(
        its,
        need=ExplorationNeed.UNCLEAR,
        aimed_at=settled,
        days_ago=0,
        conversation_id=ENDED,
        outcome=None,
    )

    [judged] = keep([suspected], [settled], [its], [tried]).judged

    assert judged.outcome == TryOutcome.USEFUL


def test_new_evidence_from_the_conversation_makes_a_try_useful() -> None:
    suspected = pattern()
    its = exploration(suspected)
    new = observation(setting=SituationSetting.WORK, conversation_id=ENDED)
    tried = asked(its, days_ago=0, conversation_id=ENDED, outcome=None)

    [judged] = keep([suspected], [observation(), new], [its], [tried]).judged

    assert judged.outcome == TryOutcome.USEFUL


def test_after_a_try_with_nothing_the_next_is_a_different_approach_after_the_wait() -> (
    None
):
    suspected = pattern()
    story = observation(second=WORTH, days_ago=6)
    its = exploration(suspected)
    tried = asked(
        its,
        need=ExplorationNeed.UNCLEAR,
        aimed_at=story,
        days_ago=1,
        outcome=TryOutcome.BRUSHED_OFF,
    )

    planned = keep([suspected], [story], [its], [tried])

    [curiosity] = planned.new_curiosities
    assert curiosity.not_before == date(2026, 11, 26)
    [attempt] = planned.new_tries
    assert (attempt.need, attempt.approach) == (
        ExplorationNeed.UNCLEAR,
        ExplorationApproach.WOULD_IT_DIFFER,
    )


def test_after_a_useful_try_the_next_has_no_wait() -> None:
    suspected = pattern()
    its = exploration(suspected)
    tried = asked(
        its,
        outcome=TryOutcome.USEFUL,
        days_ago=1,
    )

    stories = [group_story(2), group_story(3)]

    [curiosity] = keep([suspected], stories, [its], [tried]).new_curiosities

    assert curiosity.not_before is None


def test_a_waiting_aimed_curiosity_for_the_top_need_is_left_alone() -> None:
    suspected = pattern()
    its = exploration(suspected)
    waiting = asked(
        its,
        state=CuriosityState.WAITING,
    )

    planned = keep([suspected], [observation()], [its], [waiting])

    assert planned.new_curiosities == []
    assert planned.closed_curiosity_ids == []


def test_a_waiting_aimed_curiosity_no_longer_aimed_at_the_top_need_is_replaced() -> (
    None
):
    suspected = pattern()
    its = exploration(suspected)
    unclear = observation(second=WORTH)
    waiting = asked(
        its,
        state=CuriosityState.WAITING,
    )

    planned = keep([suspected], [observation(), unclear], [its], [waiting])

    assert planned.closed_curiosity_ids == [waiting[0].id]
    [attempt] = planned.new_tries
    assert attempt.observation_id == unclear.id


def test_it_rests_after_the_tries_with_nothing_and_frees_its_place() -> None:
    first, second = pattern(pattern_type=BELONG), pattern(pattern_type=WORTH)
    tired = exploration(first)
    next_in_line = exploration(second, state=ExplorationState.WAITING)
    tried = [
        asked(tired, days_ago=days, outcome=TryOutcome.VAGUE) for days in (9, 7, 5)
    ]
    tried.append(
        asked(tired, days_ago=0, conversation_id=ENDED, reaction=None, outcome=None)
    )
    waiting = asked(
        next_in_line,
        state=CuriosityState.WAITING,
    )

    planned = keep(
        [first, second],
        [observation(), observation(pattern_type=WORTH)],
        [tired, next_in_line],
        [*tried, waiting],
        scores={BELONG: PatternScore(points=500, situations=2)},
        numbers=replace(NUMBERS, size=1),
    )

    changed = {item.id: item for item in planned.changed}
    assert changed[tired.id].state == ExplorationState.RESTING
    assert changed[tired.id].rested_at == NOW
    assert changed[next_in_line.id].state == ExplorationState.ACTIVE
    assert planned.closed_curiosity_ids == []


def test_asked_to_drop_rests_it_at_once() -> None:
    suspected = pattern()
    its = exploration(suspected)
    tried = asked(
        its,
        days_ago=0,
        conversation_id=ENDED,
        reaction=ThreadReaction.ASKED_TO_DROP,
        outcome=None,
    )

    [changed] = keep([suspected], [observation()], [its], [tried]).changed

    assert changed.state == ExplorationState.RESTING


def test_a_resting_exploration_wakes_only_on_a_new_observation() -> None:
    suspected = pattern()
    resting = exploration(
        suspected, state=ExplorationState.RESTING, rested_at=NOW - timedelta(days=2)
    )
    old = observation(tagged_at=NOW - timedelta(days=5))
    new = observation(setting=SituationSetting.WORK, tagged_at=NOW - timedelta(hours=1))

    still = keep([suspected], [old], [resting])
    woken = keep([suspected], [old, new], [resting])

    assert still.changed == []
    assert still.new_curiosities == []
    [awake] = woken.changed
    assert (awake.state, awake.woke_at) == (ExplorationState.ACTIVE, NOW)
    assert len(woken.new_curiosities) == 1


def test_an_exploration_whose_pattern_is_closed_leaves_the_agenda() -> None:
    closed = pattern(PatternState.CLOSED)
    its = exploration(closed)
    waiting = asked(its, state=CuriosityState.WAITING)

    planned = keep([closed], [observation()], [its], [waiting])

    [changed] = planned.changed
    assert changed.state == ExplorationState.WAITING
    assert planned.closed_curiosity_ids == [waiting[0].id]
    assert planned.new_curiosities == []


CONDITION_NEEDS = [
    OpenNeed(
        ExplorationNeed.MISSING_CONDITION,
        observation=None if condition == Condition.STATE_GOING_IN else observation(),
        condition=condition,
        value=value,
    )
    for condition, values in VALUES_TO_LEARN.items()
    for value in values
]


@pytest.mark.parametrize(
    "open_need",
    [
        OpenNeed(ExplorationNeed.UNCLEAR, observation=observation()),
        OpenNeed(ExplorationNeed.COUNTER_TEST, observation=observation()),
        OpenNeed(ExplorationNeed.COUNTER_TEST),
        OpenNeed(ExplorationNeed.SECOND_SITUATION, observation=observation()),
        OpenNeed(ExplorationNeed.SECOND_SITUATION),
        *CONDITION_NEEDS,
    ],
)
def test_every_aimed_question_is_written_by_code_without_the_pattern(
    open_need: OpenNeed,
) -> None:
    belong = PATTERN_TYPES[BELONG]

    for approach in approaches_for(open_need, Directness.BALANCED):
        if approach == ExplorationApproach.THOUGHT_EXPERIMENT:
            continue
        question, why = aimed_question(open_need, approach, belong)

        assert question.startswith(("Ask", "Go back"))
        assert why
        assert belong.name not in question + why + describe_need(open_need)
        assert "I said yes again" not in question + why + describe_need(open_need)


def test_a_condition_is_asked_by_three_approaches_and_never_a_thought_experiment() -> (
    None
):
    its = exploration(pattern())
    need = OpenNeed(
        ExplorationNeed.MISSING_CONDITION,
        observation=observation(),
        condition=Condition.AUDIENCE,
        value="one-to-one",
    )
    tried = [
        asked(
            its,
            need=ExplorationNeed.MISSING_CONDITION,
            condition=Condition.AUDIENCE,
            condition_value="one-to-one",
            approach=approach,
            days_ago=days_ago,
        )
        for approach, days_ago in [
            (ExplorationApproach.STORY_FOLLOW_UP, 9),
            (ExplorationApproach.WOULD_IT_DIFFER, 6),
            (ExplorationApproach.NOTICE_THIS_WEEK, 3),
        ]
    ]

    def after(count: int) -> ExplorationApproach:
        return next_approach(
            need,
            [attempt for _, attempt in tried[:count]],
            {c.id: c.raised_at for c, _ in tried[:count] if c.raised_at},
            Directness.BALANCED,
        )

    assert [after(count) for count in range(4)] == [
        ExplorationApproach.STORY_FOLLOW_UP,
        ExplorationApproach.WOULD_IT_DIFFER,
        ExplorationApproach.NOTICE_THIS_WEEK,
        ExplorationApproach.STORY_FOLLOW_UP,
    ]


def test_the_would_it_differ_question_names_the_value_to_learn() -> None:
    need = OpenNeed(
        ExplorationNeed.MISSING_CONDITION,
        observation=observation(),
        condition=Condition.STAKES,
        value="low",
    )

    question, _ = aimed_question(
        need, ExplorationApproach.WOULD_IT_DIFFER, PATTERN_TYPES[BELONG]
    )

    assert question.endswith(
        "Ask whether it would have gone differently if less had been riding on it."
    )


def test_a_state_gap_is_asked_openly_never_by_would_it_differ_and_names_no_state() -> (
    None
):
    need = OpenNeed(
        ExplorationNeed.MISSING_CONDITION,
        condition=Condition.STATE_GOING_IN,
        value="steady",
    )
    state_words = [
        word for state in StateGoingIn for word in (state.value, "tired", "stress")
    ]

    for directness in Directness:
        assert approaches_for(need, directness) == (
            ExplorationApproach.STORY_FOLLOW_UP,
            ExplorationApproach.NOTICE_THIS_WEEK,
        )
    for approach in approaches_for(need, Directness.BALANCED):
        question, why = aimed_question(need, approach, PATTERN_TYPES[BELONG])
        written = (question + why + describe_need(need)).lower()
        assert "how they were doing going into it" in question
        assert not [word for word in state_words if word in written]


def test_a_one_sided_pattern_gets_an_aimed_question_once_it_was_counter_tested() -> (
    None
):
    suspected = pattern()
    its = exploration(suspected)
    counter_test = asked(its, outcome=TryOutcome.USEFUL, days_ago=6)
    newest = group_story(1)

    planned = keep([suspected], [newest, group_story(2)], [its], [counter_test])

    [curiosity] = planned.new_curiosities
    [attempt] = planned.new_tries
    assert (
        attempt.need,
        attempt.approach,
        attempt.condition,
        attempt.condition_value,
        attempt.observation_id,
    ) == (
        ExplorationNeed.MISSING_CONDITION,
        ExplorationApproach.STORY_FOLLOW_UP,
        Condition.AUDIENCE,
        "one-to-one",
        newest.id,
    )
    assert "one-to-one, with just one other person" in curiosity.question
    assert curiosity.not_before is None


def condition_try(its: Exploration, **changes: Any) -> tuple[Curiosity, ExplorationTry]:
    """A try at learning how it goes one-to-one, vague unless changed."""
    return asked(
        its,
        **{
            "need": ExplorationNeed.MISSING_CONDITION,
            "condition": Condition.AUDIENCE,
            "condition_value": "one-to-one",
            **changes,
        },
    )


def test_a_condition_try_with_nothing_leads_to_the_next_approach_after_the_wait() -> (
    None
):
    suspected = pattern()
    its = exploration(suspected)
    tried = [
        asked(its, outcome=TryOutcome.USEFUL, days_ago=9),
        condition_try(its, days_ago=1),
    ]

    planned = keep([suspected], [group_story(3), group_story(4)], [its], tried)

    [curiosity] = planned.new_curiosities
    [attempt] = planned.new_tries
    assert (attempt.approach, attempt.condition_value) == (
        ExplorationApproach.WOULD_IT_DIFFER,
        "one-to-one",
    )
    assert curiosity.not_before == TODAY + timedelta(days=2)


def test_a_condition_is_never_asked_about_two_conversations_in_a_row() -> None:
    suspected = pattern()
    its = exploration(suspected)
    tried = [
        asked(its, outcome=TryOutcome.USEFUL, days_ago=9),
        condition_try(its, days_ago=0, conversation_id=ENDED, outcome=None),
    ]

    planned = keep([suspected], [group_story(3), group_story(4)], [its], tried)

    assert planned.new_curiosities == []


def test_condition_tries_with_nothing_rest_the_exploration() -> None:
    suspected = pattern()
    its = exploration(suspected)
    tried = [
        asked(its, outcome=TryOutcome.USEFUL, days_ago=20),
        *[condition_try(its, days_ago=days_ago) for days_ago in (12, 9, 6, 3)],
    ]

    planned = keep([suspected], [group_story(13), group_story(14)], [its], tried)

    [changed] = planned.changed
    assert changed.state == ExplorationState.RESTING
    assert planned.new_curiosities == []


def unclear_story_tried_twice(
    its: Exploration, story: Observation
) -> list[tuple[Curiosity, ExplorationTry]]:
    """Two tries with nothing at an unclear story, 10 and 8 days ago."""
    return [
        asked(
            its,
            need=ExplorationNeed.UNCLEAR,
            aimed_at=story,
            approach=ExplorationApproach.STORY_FOLLOW_UP,
            days_ago=10,
        ),
        asked(
            its,
            need=ExplorationNeed.UNCLEAR,
            aimed_at=story,
            approach=ExplorationApproach.WOULD_IT_DIFFER,
            days_ago=8,
        ),
    ]


def test_after_another_person_an_unclear_story_gets_a_thought_experiment() -> None:
    suspected = pattern()
    story = observation(second=WORTH, days_ago=12)
    its = exploration(suspected)
    worth_one = thought_experiment()

    planned = keep(
        [suspected],
        [story],
        [its],
        unclear_story_tried_twice(its, story),
        thought_experiments=[thought_experiment((BELONG, PLAN)), worth_one],
    )

    [attempt] = planned.new_tries
    assert (attempt.need, attempt.approach, attempt.thought_experiment_id) == (
        ExplorationNeed.UNCLEAR,
        ExplorationApproach.THOUGHT_EXPERIMENT,
        worth_one.id,
    )
    [curiosity] = planned.new_curiosities
    assert worth_one.details.wording in curiosity.question
    assert "keeping its words" in curiosity.question
    assert curiosity.sensitivity == CuriositySensitivity.LOW
    assert PATTERN_TYPES[BELONG].name not in curiosity.question + curiosity.why


def test_with_none_to_ask_the_next_approach_is_used() -> None:
    suspected = pattern()
    story = observation(second=WORTH, days_ago=12)
    its = exploration(suspected)

    planned = keep(
        [suspected],
        [story],
        [its],
        unclear_story_tried_twice(its, story),
        thought_experiments=[
            thought_experiment(on=False),
            thought_experiment(archived=True),
            thought_experiment((BELONG, PLAN)),
        ],
    )

    [attempt] = planned.new_tries
    assert (attempt.approach, attempt.thought_experiment_id) == (
        ExplorationApproach.NOTICE_THIS_WEEK,
        None,
    )


def test_never_more_than_the_admin_set_number_a_week_for_a_pattern() -> None:
    suspected = pattern()
    story = observation(second=WORTH, days_ago=12)
    its = exploration(suspected)
    asked_one = thought_experiment()
    tried = [
        asked(
            its,
            need=ExplorationNeed.UNCLEAR,
            aimed_at=story,
            approach=ExplorationApproach.WOULD_IT_DIFFER,
            days_ago=10,
        ),
        asked(
            its,
            need=ExplorationNeed.UNCLEAR,
            aimed_at=story,
            approach=ExplorationApproach.THOUGHT_EXPERIMENT,
            days_ago=4,
            outcome=TryOutcome.USEFUL,
            thought_experiment=asked_one,
        ),
    ]
    options = [asked_one, thought_experiment()]

    limited = keep([suspected], [story], [its], tried, thought_experiments=options)
    raised = keep(
        [suspected],
        [story],
        [its],
        tried,
        numbers=replace(NUMBERS, thought_experiments_per_week=2),
        thought_experiments=options,
    )

    assert limited.new_tries[0].approach == ExplorationApproach.NOTICE_THIS_WEEK
    assert raised.new_tries[0].approach == ExplorationApproach.THOUGHT_EXPERIMENT
    assert raised.new_tries[0].thought_experiment_id == options[1].id


def test_a_counter_test_never_gets_a_thought_experiment() -> None:
    suspected = pattern()
    its = exploration(suspected)
    tried = [
        asked(its, approach=ExplorationApproach.STORY_FOLLOW_UP, days_ago=10),
        asked(its, approach=ExplorationApproach.WOULD_IT_DIFFER, days_ago=8),
    ]

    planned = keep(
        [suspected],
        [observation(setting=None)],
        [its],
        tried,
        thought_experiments=[thought_experiment()],
    )

    [attempt] = planned.new_tries
    assert (attempt.need, attempt.approach) == (
        ExplorationNeed.COUNTER_TEST,
        ExplorationApproach.NOTICE_THIS_WEEK,
    )


def test_a_waiting_thought_experiment_switched_off_or_archived_is_closed() -> None:
    suspected = pattern()
    story = observation(second=WORTH, days_ago=12)
    its = exploration(suspected)
    archived = thought_experiment(archived=True)
    waiting = asked(
        its,
        need=ExplorationNeed.UNCLEAR,
        aimed_at=story,
        approach=ExplorationApproach.THOUGHT_EXPERIMENT,
        state=CuriosityState.WAITING,
        thought_experiment=archived,
    )

    planned = keep(
        [suspected], [story], [its], [waiting], thought_experiments=[archived]
    )

    assert planned.closed_curiosity_ids == [waiting[0].id]
    [attempt] = planned.new_tries
    assert attempt.thought_experiment_id is None


STORY = ExplorationApproach.STORY_FOLLOW_UP
WOULD = ExplorationApproach.WOULD_IT_DIFFER
EXPERIMENT = ExplorationApproach.THOUGHT_EXPERIMENT
NOTICE = ExplorationApproach.NOTICE_THIS_WEEK
A_CONDITION_NEED = OpenNeed(
    ExplorationNeed.MISSING_CONDITION,
    observation=observation(),
    condition=Condition.AUDIENCE,
    value="one_to_one",
)


@pytest.mark.parametrize(
    ("directness", "open_need", "approaches"),
    [
        (
            Directness.GENTLE,
            OpenNeed(ExplorationNeed.UNCLEAR),
            (STORY, EXPERIMENT, NOTICE),
        ),
        (
            Directness.BALANCED,
            OpenNeed(ExplorationNeed.UNCLEAR),
            (STORY, WOULD, EXPERIMENT, NOTICE),
        ),
        (
            Directness.DIRECT,
            OpenNeed(ExplorationNeed.UNCLEAR),
            (WOULD, STORY, EXPERIMENT, NOTICE),
        ),
        (
            Directness.GENTLE,
            OpenNeed(ExplorationNeed.COUNTER_TEST),
            (STORY, EXPERIMENT, NOTICE),
        ),
        (
            Directness.DIRECT,
            OpenNeed(ExplorationNeed.COUNTER_TEST),
            (WOULD, STORY, EXPERIMENT, NOTICE),
        ),
        (Directness.GENTLE, A_CONDITION_NEED, (STORY, NOTICE)),
        (Directness.BALANCED, A_CONDITION_NEED, (STORY, WOULD, NOTICE)),
        (Directness.DIRECT, A_CONDITION_NEED, (WOULD, STORY, NOTICE)),
    ],
)
def test_directness_sets_the_order_of_approaches_for_every_need(
    directness: Directness,
    open_need: OpenNeed,
    approaches: tuple[ExplorationApproach, ...],
) -> None:
    assert approaches_for(open_need, directness) == approaches


@pytest.mark.parametrize(
    ("directness", "first"),
    [
        (Directness.GENTLE, STORY),
        (Directness.BALANCED, STORY),
        (Directness.DIRECT, WOULD),
    ],
)
def test_directness_sets_the_first_approach_of_an_exploration(
    directness: Directness, first: ExplorationApproach
) -> None:
    suspected = pattern()

    planned = keep([suspected], [observation()], directness=directness)

    [attempt] = planned.new_tries
    assert (attempt.need, attempt.approach) == (ExplorationNeed.COUNTER_TEST, first)


def test_a_gentle_user_is_never_asked_would_it_differ() -> None:
    its = exploration(pattern())
    need = OpenNeed(ExplorationNeed.COUNTER_TEST)
    tried = [
        asked(its, approach=approach, days_ago=days_ago)
        for approach, days_ago in [(STORY, 9), (EXPERIMENT, 6), (NOTICE, 3)]
    ]

    def after(count: int) -> ExplorationApproach:
        return next_approach(
            need,
            [attempt for _, attempt in tried[:count]],
            {c.id: c.raised_at for c, _ in tried[:count] if c.raised_at},
            Directness.GENTLE,
        )

    assert [after(count) for count in range(4)] == [STORY, EXPERIMENT, NOTICE, STORY]


def test_a_gentle_users_unclear_story_gets_a_thought_experiment_second() -> None:
    suspected = pattern()
    story = observation(second=WORTH, days_ago=6)
    its = exploration(suspected)
    followed_up = asked(
        its, need=ExplorationNeed.UNCLEAR, aimed_at=story, approach=STORY, days_ago=4
    )
    experiment = thought_experiment()

    planned = keep(
        [suspected],
        [story],
        [its],
        [followed_up],
        thought_experiments=[experiment],
        directness=Directness.GENTLE,
    )

    [attempt] = planned.new_tries
    assert (attempt.approach, attempt.thought_experiment_id) == (
        EXPERIMENT,
        experiment.id,
    )


@pytest.mark.parametrize("outcome", [TryOutcome.USEFUL, TryOutcome.VAGUE])
def test_a_would_it_differ_try_from_before_they_chose_gentle_is_not_repeated(
    outcome: TryOutcome,
) -> None:
    its = exploration(pattern())
    curiosity, earlier = asked(its, approach=WOULD, outcome=outcome)

    chosen = next_approach(
        OpenNeed(ExplorationNeed.COUNTER_TEST),
        [earlier],
        {curiosity.id: NOW},
        Directness.GENTLE,
    )

    assert chosen == EXPERIMENT


def test_a_waiting_aimed_curiosity_stays_when_the_user_changes_directness() -> None:
    suspected = pattern()
    its = exploration(suspected)
    waiting = asked(its, approach=STORY, state=CuriosityState.WAITING)

    planned = keep(
        [suspected], [observation()], [its], [waiting], directness=Directness.DIRECT
    )

    assert planned.closed_curiosity_ids == []
    assert planned.new_curiosities == []


def settings_with_directness_numbers() -> PlatformSettings:
    """Platform Settings holding the Agenda's numbers, each per directness."""
    return PlatformSettings(
        {
            "agenda_size": 3,
            "exploration_wait_days_gentle": 5,
            "exploration_wait_days": 3,
            "exploration_wait_days_direct": 2,
            "exploration_rest_after_tries_gentle": 3,
            "exploration_rest_after_tries": 4,
            "exploration_rest_after_tries_direct": 5,
            "thought_experiments_per_pattern_per_week": 1,
            "condition_one_sided_stories": 2,
        }
    )


@pytest.mark.parametrize(
    ("directness", "wait_days", "rest_after_tries"),
    [
        (Directness.GENTLE, 5, 3),
        (Directness.BALANCED, 3, 4),
        (Directness.DIRECT, 2, 5),
    ],
)
def test_directness_sets_the_wait_and_the_tries_before_resting(
    directness: Directness, wait_days: int, rest_after_tries: int
) -> None:
    numbers = agenda_numbers(settings_with_directness_numbers(), directness)

    assert numbers.wait == timedelta(days=wait_days)
    assert numbers.rest_after_tries == rest_after_tries


@pytest.mark.parametrize(
    ("directness", "not_before"),
    [
        (Directness.GENTLE, date(2026, 11, 28)),
        (Directness.BALANCED, date(2026, 11, 26)),
        (Directness.DIRECT, date(2026, 11, 25)),
    ],
)
def test_the_next_try_waits_as_long_as_their_directness_says(
    directness: Directness, not_before: date
) -> None:
    numbers = agenda_numbers(settings_with_directness_numbers(), directness)
    suspected = pattern()
    its = exploration(suspected)

    planned = keep(
        [suspected],
        [observation()],
        [its],
        [asked(its, days_ago=1)],
        numbers=numbers,
        directness=directness,
    )

    assert [curiosity.not_before for curiosity in planned.new_curiosities] == [
        not_before
    ]


@pytest.mark.parametrize(
    ("directness", "tries_before_resting"),
    [(Directness.GENTLE, 3), (Directness.BALANCED, 4), (Directness.DIRECT, 5)],
)
def test_it_rests_after_as_many_tries_with_nothing_as_their_directness_says(
    directness: Directness, tries_before_resting: int
) -> None:
    numbers = agenda_numbers(settings_with_directness_numbers(), directness)
    suspected = pattern()
    its = exploration(suspected)
    tries = [
        asked(its, days_ago=days_ago) for days_ago in range(tries_before_resting, 0, -1)
    ]

    def states_after(tried: list[tuple[Curiosity, ExplorationTry]]) -> list[str]:
        planned = keep(
            [suspected],
            [observation()],
            [its],
            tried,
            numbers=numbers,
            directness=directness,
        )
        return [changed.state for changed in planned.changed]

    assert states_after(tries[1:]) == []
    assert states_after(tries) == [ExplorationState.RESTING]


@pytest.mark.parametrize("directness", list(Directness))
def test_no_directness_is_asked_two_conversations_in_a_row(
    directness: Directness,
) -> None:
    suspected = pattern()
    its = exploration(suspected)
    just_asked = asked(its, conversation_id=ENDED, days_ago=0, outcome=None)

    planned = keep(
        [suspected], [observation()], [its], [just_asked], directness=directness
    )

    assert planned.new_curiosities == []


def test_after_they_turn_direct_the_next_try_steps_on_in_the_direct_order() -> None:
    suspected = pattern()
    its = exploration(suspected)
    as_balanced = asked(its, approach=STORY, days_ago=4)

    planned = keep(
        [suspected],
        [observation()],
        [its],
        [as_balanced],
        thought_experiments=[thought_experiment()],
        directness=Directness.DIRECT,
    )

    [attempt] = planned.new_tries
    assert attempt.approach == NOTICE


def test_asked_to_drop_rests_it_at_once_whatever_the_directness() -> None:
    numbers = agenda_numbers(settings_with_directness_numbers(), Directness.DIRECT)
    suspected = pattern()
    its = exploration(suspected)
    dropped = asked(
        its,
        conversation_id=ENDED,
        days_ago=0,
        reaction=ThreadReaction.ASKED_TO_DROP,
        outcome=None,
    )

    planned = keep(
        [suspected],
        [observation()],
        [its],
        [dropped],
        numbers=numbers,
        directness=Directness.DIRECT,
    )

    assert [changed.state for changed in planned.changed] == [ExplorationState.RESTING]


SECOND_SITUATION = OpenNeed(ExplorationNeed.SECOND_SITUATION)


def test_a_noticed_patterns_first_need_is_a_second_situation() -> None:
    older = observation(days_ago=6, second=WORTH)
    newer = observation(days_ago=2)

    needs = needs_of([older, newer], state=PatternState.NOTICED)

    assert needs[0] == OpenNeed(ExplorationNeed.SECOND_SITUATION, observation=newer)
    assert ExplorationNeed.UNCLEAR not in [need.need for need in needs]
    assert ExplorationNeed.COUNTER_TEST not in [need.need for need in needs]


def test_a_missing_condition_is_a_need_for_noticed_and_suspected_patterns() -> None:
    stories = [group_story(1), group_story(2)]

    noticed = needs_of(stories, state=PatternState.NOTICED)
    suspected = needs_of(stories, state=PatternState.SUSPECTED)

    assert [need.need for need in noticed] == [
        ExplorationNeed.SECOND_SITUATION,
        ExplorationNeed.MISSING_CONDITION,
    ]
    assert (
        missing(noticed) == missing(suspected) == [(Condition.AUDIENCE, "one-to-one")]
    )


def test_a_suspected_pattern_is_never_asked_for_a_second_situation() -> None:
    needs = needs_of([observation()], state=PatternState.SUSPECTED)

    assert ExplorationNeed.SECOND_SITUATION not in [need.need for need in needs]


@pytest.mark.parametrize("directness", list(Directness))
def test_a_second_situation_is_asked_for_by_a_real_story_never_a_what_if(
    directness: Directness,
) -> None:
    assert approaches_for(SECOND_SITUATION, directness) == (STORY, NOTICE)


def test_a_noticed_pattern_gets_an_exploration_asking_for_another_story() -> None:
    noticed = pattern(PatternState.NOTICED)
    story = observation(days_ago=3)

    planned = keep([noticed], [story])

    [added] = planned.added
    assert (added.pattern_id, added.state) == (noticed.id, ExplorationState.ACTIVE)
    [curiosity] = planned.new_curiosities
    assert curiosity.aim == CuriosityAim.EXPLORATION
    assert curiosity.source_observation_id == story.id
    assert "another part of their life" in curiosity.question
    assert "their sister on 21 Nov 2026" in curiosity.question
    belong = PATTERN_TYPES[BELONG]
    assert belong.name not in curiosity.question + curiosity.why
    assert "I said yes again" not in curiosity.question + curiosity.why
    [attempt] = planned.new_tries
    assert (attempt.need, attempt.approach, attempt.observation_id) == (
        ExplorationNeed.SECOND_SITUATION,
        ExplorationApproach.STORY_FOLLOW_UP,
        story.id,
    )


def test_suspected_patterns_rank_before_noticed_ones_whatever_the_score() -> None:
    noticed_high = exploration(pattern(PatternState.NOTICED, BELONG), days_old=40)
    suspected_low = exploration(pattern(pattern_type=PLAN), days_old=2)
    suspected_high = exploration(pattern(pattern_type=WORTH), days_old=2)
    scores = {
        BELONG: PatternScore(points=90, situations=1),
        PLAN: PatternScore(points=100, situations=2),
        WORTH: PatternScore(points=300, situations=2),
    }
    suspected_ids = {suspected_low.pattern_id, suspected_high.pattern_id}

    ranked = rank_explorations(
        [noticed_high, suspected_low, suspected_high], scores, suspected_ids
    )

    assert ranked == [suspected_high, suspected_low, noticed_high]


def test_a_noticed_pattern_gets_a_place_only_when_one_is_free() -> None:
    suspected = [pattern(pattern_type=kind) for kind in (WORTH, PLAN)]
    noticed = pattern(PatternState.NOTICED, BELONG)
    scores = {
        BELONG: PatternScore(points=90, situations=1),
        WORTH: PatternScore(points=100, situations=2),
        PLAN: PatternScore(points=100, situations=2),
    }
    observations = [observation(pattern_type=kind) for kind in (BELONG, WORTH, PLAN)]

    full = keep(
        [*suspected, noticed],
        observations,
        scores=scores,
        numbers=replace(NUMBERS, size=2),
    )
    free = keep([*suspected, noticed], observations, scores=scores)

    def state_of(planned: AgendaChanges) -> ExplorationState:
        return next(
            item.state for item in planned.added if item.pattern_id == noticed.id
        )

    assert state_of(full) == ExplorationState.WAITING
    assert state_of(free) == ExplorationState.ACTIVE


def test_a_pattern_back_to_noticed_swaps_its_waiting_question_for_another_story() -> (
    None
):
    noticed = pattern(PatternState.NOTICED)
    its = exploration(noticed)
    waiting = asked(its, state=CuriosityState.WAITING)

    planned = keep([noticed], [observation()], [its], [waiting])

    assert planned.closed_curiosity_ids == [waiting[0].id]
    [attempt] = planned.new_tries
    assert attempt.need == ExplorationNeed.SECOND_SITUATION


def test_a_second_situation_try_with_nothing_moves_to_notice_after_the_wait() -> None:
    noticed = pattern(PatternState.NOTICED)
    its = exploration(noticed)
    story = observation(days_ago=10)
    vague = asked(
        its, need=ExplorationNeed.SECOND_SITUATION, aimed_at=story, days_ago=2
    )

    planned = keep([noticed], [story], [its], [vague])

    [attempt] = planned.new_tries
    assert attempt.approach == ExplorationApproach.NOTICE_THIS_WEEK
    [curiosity] = planned.new_curiosities
    assert curiosity.not_before == date(2026, 11, 25)
    assert "notice this week" in curiosity.question


def test_new_evidence_makes_a_second_situation_try_useful() -> None:
    noticed = pattern(PatternState.NOTICED)
    its = exploration(noticed)
    story = observation(days_ago=10)
    another = observation(conversation_id=ENDED)
    tried = asked(
        its,
        need=ExplorationNeed.SECOND_SITUATION,
        aimed_at=story,
        conversation_id=ENDED,
        days_ago=0,
        outcome=None,
    )

    planned = keep([noticed], [story, another], [its], [tried])

    [judged] = planned.judged
    assert judged.outcome == TryOutcome.USEFUL


def test_new_aimed_curiosities_are_written_in_agenda_rank_order() -> None:
    noticed = pattern(PatternState.NOTICED, WORTH)
    suspected = pattern(pattern_type=BELONG)
    scores = {
        WORTH: PatternScore(points=90, situations=1),
        BELONG: PatternScore(points=100, situations=2),
    }
    observations = [observation(pattern_type=kind) for kind in (WORTH, BELONG)]

    planned = keep([noticed, suspected], observations, scores=scores)

    exploration_of = {item.id: item.pattern_type_id for item in planned.added}
    assert [
        exploration_of[curiosity.exploration_id]
        for curiosity in planned.new_curiosities
        if curiosity.exploration_id is not None
    ] == [BELONG, WORTH]


ALL_AREAS = tuple(PatternArea)


def test_a_free_place_gets_a_part_of_life_aim_for_the_area_with_fewest_stories() -> (
    None
):
    suspected = pattern(pattern_type=BELONG)
    observations = [
        observation(pattern_type=BELONG),
        observation(pattern_type=BELONG),
        observation(pattern_type=WORTH),
        observation(pattern_type="APPR.GIVE.NEEDED"),
        observation(pattern_type="REL.MOOD.FIX"),
        observation(pattern_type="REL.MOOD.FIX"),
    ]

    planned = keep(
        [suspected],
        observations,
        numbers=replace(NUMBERS, size=1),
        areas=ALL_AREAS,
    )

    [_, free] = planned.added
    assert (free.kind, free.pattern_area, free.state) == (
        ExplorationKind.PART_OF_LIFE,
        PatternArea.CONTROL,
        ExplorationState.ACTIVE,
    )
    assert (free.pattern_id, free.pattern_type_id) == (None, None)
    curiosity = next(
        item for item in planned.new_curiosities if item.exploration_id == free.id
    )
    assert curiosity.aim == CuriosityAim.OPENING
    assert "their own part" in curiosity.question
    assert "never jump topics" in curiosity.question
    [attempt] = [item for item in planned.new_tries if item.exploration_id == free.id]
    assert (attempt.need, attempt.approach) == (
        ExplorationNeed.PART_OF_LIFE,
        ExplorationApproach.STORY_FOLLOW_UP,
    )


def unmatched_pattern(
    situation: str | None = "how they choose when there's an easy way and a hard way",
    evidence_count: int = 2,
    updated_at: datetime = NOW - timedelta(days=20),
) -> Pattern:
    """An unmatched Pattern of the User's, with its situation written."""
    return Pattern(
        id=uuid4(),
        user_id=USER_ID,
        pattern="Chooses the hardest version of things",
        state=PatternState.UNMATCHED,
        evidence=tuple(
            PatternEvidence(
                id=uuid4(),
                day=TODAY - timedelta(days=30 + number),
                thread_id=uuid4(),
                thread_title="Van build",
                line="Wired the van by hand instead of buying a kit",
            )
            for number in range(evidence_count)
        ),
        started_at=NOW - timedelta(days=40),
        updated_at=updated_at,
        situation=situation,
    )


def free_place(
    kind: ExplorationKind = ExplorationKind.PART_OF_LIFE,
    area: PatternArea | None = PatternArea.CONTROL,
    of: Pattern | None = None,
    state: ExplorationState = ExplorationState.ACTIVE,
    rested_at: datetime | None = None,
) -> Exploration:
    """A part-of-life Exploration, or an unmatched one when `of` is given."""
    return Exploration(
        id=uuid4(),
        user_id=USER_ID,
        pattern_id=of.id if of else None,
        pattern_type_id=None,
        state=state,
        created_at=NOW - timedelta(days=20),
        updated_at=NOW - timedelta(days=20),
        rested_at=rested_at,
        kind=ExplorationKind.UNMATCHED if of else kind,
        pattern_area=None if of else area,
    )


def test_with_every_place_taken_by_patterns_a_part_of_life_keeps_its_own_place() -> (
    None
):
    patterns = [pattern(pattern_type=kind) for kind in (BELONG, WORTH, PLAN)]

    planned = keep(
        patterns,
        [observation(pattern_type=kind) for kind in (BELONG, WORTH, PLAN)],
        areas=ALL_AREAS,
        unmatched=[unmatched_pattern()],
    )

    assert [(item.kind, item.state) for item in planned.added] == [
        *[(ExplorationKind.PATTERN, ExplorationState.ACTIVE)] * 3,
        (ExplorationKind.PART_OF_LIFE, ExplorationState.ACTIVE),
    ]
    assert planned.added[-1].pattern_area == PatternArea.APPROVAL
    assert len(planned.new_curiosities) == 4


def test_with_no_part_of_life_to_ask_the_kept_place_stays_empty() -> None:
    patterns = [pattern(pattern_type=kind) for kind in (BELONG, WORTH, PLAN)]
    stopped = [
        free_place(area=area, state=ExplorationState.STOPPED) for area in ALL_AREAS
    ]

    planned = keep(
        patterns,
        [observation(pattern_type=kind) for kind in (BELONG, WORTH, PLAN)],
        stopped,
        areas=ALL_AREAS,
    )

    assert {item.kind for item in planned.added} == {ExplorationKind.PATTERN}
    assert planned.changed == []
    assert len(planned.new_curiosities) == 3


def test_a_part_of_life_keeps_a_place_and_free_ones_go_to_unmatched_then_parts() -> (
    None
):
    hard_way = unmatched_pattern()

    planned = keep([], [], areas=ALL_AREAS, unmatched=[hard_way])

    assert [(item.kind, item.pattern_area) for item in planned.added] == [
        (ExplorationKind.PART_OF_LIFE, PatternArea.CONFLICT),
        (ExplorationKind.PART_OF_LIFE, PatternArea.APPROVAL),
        (ExplorationKind.PART_OF_LIFE, PatternArea.CONTROL),
        (ExplorationKind.UNMATCHED, None),
    ]
    exploration_of = {item.id: item for item in planned.added}
    assert [
        exploration_of[item.exploration_id].kind
        for item in planned.new_curiosities
        if item.exploration_id is not None
    ] == [
        ExplorationKind.PART_OF_LIFE,
        ExplorationKind.UNMATCHED,
        ExplorationKind.PART_OF_LIFE,
        ExplorationKind.PART_OF_LIFE,
    ]


def test_an_unmatched_aim_asks_about_its_situation_never_the_pattern() -> None:
    hard_way = unmatched_pattern()

    planned = keep([], [], numbers=replace(NUMBERS, size=1), unmatched=[hard_way])

    [added] = planned.added
    assert (added.kind, added.pattern_id, added.pattern_type_id) == (
        ExplorationKind.UNMATCHED,
        hard_way.id,
        None,
    )
    [curiosity] = planned.new_curiosities
    assert curiosity.aim == CuriosityAim.OPENING
    assert "how they choose when there's an easy way and a hard way" in (
        curiosity.question
    )
    assert "hardest" not in curiosity.question + curiosity.why
    assert "never jump topics" in curiosity.question
    [attempt] = planned.new_tries
    assert attempt.need == ExplorationNeed.UNMATCHED_SITUATION


def test_an_unmatched_pattern_with_no_situation_yet_takes_no_place() -> None:
    planned = keep([], [], unmatched=[unmatched_pattern(situation=None)])

    assert planned.added == []
    assert planned.new_curiosities == []


def test_a_free_place_aim_with_no_place_is_not_kept() -> None:
    planned = keep([], [], numbers=replace(NUMBERS, size=1), areas=ALL_AREAS)

    assert [item.pattern_area for item in planned.added] == [
        PatternArea.CONFLICT,
        PatternArea.APPROVAL,
    ]


@pytest.mark.parametrize(
    "kind", [ExplorationKind.PART_OF_LIFE, ExplorationKind.UNMATCHED]
)
def test_a_brushed_off_free_place_aim_waits_then_tries_another_angle(
    kind: ExplorationKind,
) -> None:
    hard_way = unmatched_pattern()
    its = free_place(of=hard_way if kind == ExplorationKind.UNMATCHED else None)
    need = (
        ExplorationNeed.UNMATCHED_SITUATION
        if kind == ExplorationKind.UNMATCHED
        else ExplorationNeed.PART_OF_LIFE
    )
    brushed = asked(
        its,
        need=need,
        days_ago=2,
        reaction=ThreadReaction.BRUSHED_OFF,
        outcome=TryOutcome.BRUSHED_OFF,
    )

    planned = keep(
        [], [], [its], [brushed], areas=(PatternArea.CONTROL,), unmatched=[hard_way]
    )

    curiosity = next(
        item for item in planned.new_curiosities if item.exploration_id == its.id
    )
    assert curiosity.not_before == date(2026, 11, 25)
    [attempt] = [item for item in planned.new_tries if item.exploration_id == its.id]
    assert attempt.approach == ExplorationApproach.NOTICE_THIS_WEEK


@pytest.mark.parametrize(
    "kind", [ExplorationKind.PART_OF_LIFE, ExplorationKind.UNMATCHED]
)
def test_repeated_brush_offs_rest_a_free_place_aim(kind: ExplorationKind) -> None:
    hard_way = unmatched_pattern()
    its = free_place(of=hard_way if kind == ExplorationKind.UNMATCHED else None)
    tried = [
        asked(
            its,
            days_ago=days_ago,
            reaction=ThreadReaction.BRUSHED_OFF,
            outcome=TryOutcome.BRUSHED_OFF,
        )
        for days_ago in (20, 15, 10, 5)
    ]

    planned = keep(
        [], [], [its], tried, areas=(PatternArea.CONTROL,), unmatched=[hard_way]
    )

    [changed] = [item for item in planned.changed if item.id == its.id]
    assert changed.state == ExplorationState.RESTING
    assert not any(item.exploration_id == its.id for item in planned.new_curiosities)


def test_a_resting_part_of_life_aim_wakes_only_on_a_new_story_from_that_area() -> None:
    rested_at = NOW - timedelta(days=3)
    its = free_place(state=ExplorationState.RESTING, rested_at=rested_at)
    other_area = observation(pattern_type=BELONG, tagged_at=NOW)
    from_its_area = observation(pattern_type=PLAN, tagged_at=NOW)

    still = keep([], [other_area], [its], areas=(PatternArea.CONTROL,))
    woken = keep([], [other_area, from_its_area], [its], areas=(PatternArea.CONTROL,))

    assert not [item for item in still.changed if item.id == its.id]
    [changed] = [item for item in woken.changed if item.id == its.id]
    assert changed.state == ExplorationState.ACTIVE
    assert changed.woke_at == NOW


def test_a_resting_unmatched_aim_wakes_when_its_pattern_gains_evidence() -> None:
    rested_at = NOW - timedelta(days=3)
    unchanged = unmatched_pattern(updated_at=NOW - timedelta(days=5))
    gained = replace(unchanged, updated_at=NOW - timedelta(minutes=5))
    its = free_place(of=unchanged, state=ExplorationState.RESTING, rested_at=rested_at)

    still = keep([], [observation(tagged_at=NOW)], [its], unmatched=[unchanged])
    woken = keep([], [], [its], unmatched=[gained])

    assert not [item for item in still.changed if item.id == its.id]
    [changed] = [item for item in woken.changed if item.id == its.id]
    assert changed.state == ExplorationState.ACTIVE


@pytest.mark.parametrize(
    "kind", [ExplorationKind.PART_OF_LIFE, ExplorationKind.UNMATCHED]
)
def test_please_dont_ask_stops_a_free_place_aim_for_good(kind: ExplorationKind) -> None:
    hard_way = unmatched_pattern()
    its = free_place(of=hard_way if kind == ExplorationKind.UNMATCHED else None)
    dropped = asked(
        its,
        conversation_id=ENDED,
        days_ago=0,
        reaction=ThreadReaction.ASKED_TO_DROP,
        outcome=None,
    )

    planned = keep(
        [], [], [its], [dropped], areas=(PatternArea.CONTROL,), unmatched=[hard_way]
    )

    [stopped] = [item for item in planned.changed if item.id == its.id]
    assert stopped.state == ExplorationState.STOPPED
    assert not any(item.exploration_id == its.id for item in planned.new_curiosities)
    later = keep(
        [],
        [observation(pattern_type=PLAN, tagged_at=NOW)],
        [stopped],
        areas=(PatternArea.CONTROL,),
        unmatched=[replace(hard_way, updated_at=NOW)],
    )
    assert not [item for item in later.changed if item.id == its.id]
    assert not any(item.exploration_id == its.id for item in later.new_curiosities)


def test_asked_to_drop_still_only_rests_a_patterns_exploration() -> None:
    suspected = pattern()
    its = exploration(suspected)
    dropped = asked(
        its,
        conversation_id=ENDED,
        days_ago=0,
        reaction=ThreadReaction.ASKED_TO_DROP,
        outcome=None,
    )

    planned = keep([suspected], [observation()], [its], [dropped])

    [changed] = planned.changed
    assert changed.state == ExplorationState.RESTING


def test_a_story_from_the_area_makes_a_part_of_life_try_useful() -> None:
    its = free_place()
    tried = asked(
        its,
        need=ExplorationNeed.PART_OF_LIFE,
        conversation_id=ENDED,
        days_ago=0,
        outcome=None,
    )

    useful = keep(
        [],
        [observation(pattern_type=PLAN, conversation_id=ENDED)],
        [its],
        [tried],
        areas=ALL_AREAS,
    )
    vague = keep(
        [],
        [observation(pattern_type=BELONG, conversation_id=ENDED)],
        [its],
        [tried],
        areas=ALL_AREAS,
    )

    assert [item.outcome for item in useful.judged] == [TryOutcome.USEFUL]
    assert [item.outcome for item in vague.judged] == [TryOutcome.VAGUE]


def test_an_unmatched_try_is_useful_only_when_keeping_adds_evidence_to_it() -> None:
    hard_way = unmatched_pattern()
    its = free_place(of=hard_way)
    curiosity, attempt = asked(
        its,
        need=ExplorationNeed.UNMATCHED_SITUATION,
        conversation_id=ENDED,
        days_ago=0,
        outcome=None,
    )
    tried = (replace(curiosity, raised_at=NOW - timedelta(hours=1)), attempt)

    gained = keep([], [], [its], [tried], unmatched=[replace(hard_way, updated_at=NOW)])
    tagged = keep(
        [],
        [observation(pattern_type=WORTH, conversation_id=ENDED)],
        [its],
        [tried],
        unmatched=[hard_way],
    )
    nothing = keep([], [], [its], [tried], unmatched=[hard_way])

    assert [item.outcome for item in gained.judged] == [TryOutcome.USEFUL]
    assert [item.outcome for item in tagged.judged] == [TryOutcome.VAGUE]
    assert [item.outcome for item in nothing.judged] == [TryOutcome.VAGUE]
