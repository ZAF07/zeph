from collections.abc import Iterable, Mapping, Sequence, Set
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.condition_coverage import (
    VALUES_TO_LEARN,
    condition_value,
    coverage_of,
    is_clear,
    missing_condition,
)
from companion.core.memory_retrieval import format_day
from companion.core.models import (
    AgendaChanges,
    AimKind,
    Audience,
    CatalogPattern,
    CatalogPatternType,
    Condition,
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    Directness,
    Exploration,
    ExplorationApproach,
    ExplorationKind,
    ExplorationNeed,
    ExplorationState,
    ExplorationTry,
    Feature,
    Observation,
    ObservationDirection,
    Pattern,
    PatternArea,
    PatternState,
    PatternType,
    PlatformSettings,
    Power,
    Relationship,
    Setting,
    SituationSetting,
    Stakes,
    Stance,
    ThoughtExperiment,
    ThreadReaction,
    TryOutcome,
    UserSnapshot,
)
from companion.core.pattern_catalog import PatternCatalogService
from companion.core.pattern_scoring import (
    PatternScore,
    observations_by_pattern_type,
    score_observations,
    scoring_numbers,
    sign_strengths_of,
    without_narrowing,
)
from companion.core.platform_settings import (
    AGENDA_SIZE,
    CONDITION_ONE_SIDED_STORIES,
    EXPLORATION_REST_AFTER_TRIES,
    EXPLORATION_REST_AFTER_TRIES_DIRECT,
    EXPLORATION_REST_AFTER_TRIES_GENTLE,
    EXPLORATION_WAIT,
    EXPLORATION_WAIT_DIRECT,
    EXPLORATION_WAIT_GENTLE,
    THOUGHT_EXPERIMENTS_PER_PATTERN_PER_WEEK,
)
from companion.core.ports import Clock, Repositories
from companion.core.starter_thought_experiments import put_as_starters
from companion.core.thought_experiments import (
    pick_thought_experiment,
    put_to_user,
    thought_experiment_question,
    thought_experiments_this_week,
)
from companion.core.timing import users_today

APPROACHES = (
    ExplorationApproach.STORY_FOLLOW_UP,
    ExplorationApproach.WOULD_IT_DIFFER,
    ExplorationApproach.THOUGHT_EXPERIMENT,
    ExplorationApproach.NOTICE_THIS_WEEK,
)
CONDITION_APPROACHES = (
    ExplorationApproach.STORY_FOLLOW_UP,
    ExplorationApproach.WOULD_IT_DIFFER,
    ExplorationApproach.NOTICE_THIS_WEEK,
)
STATE_APPROACHES = (
    ExplorationApproach.STORY_FOLLOW_UP,
    ExplorationApproach.NOTICE_THIS_WEEK,
)
SECOND_SITUATION_APPROACHES = (
    ExplorationApproach.STORY_FOLLOW_UP,
    ExplorationApproach.NOTICE_THIS_WEEK,
)
FREE_PLACE_APPROACHES = SECOND_SITUATION_APPROACHES
FREE_PLACE_NEEDS = frozenset(
    {ExplorationNeed.PART_OF_LIFE, ExplorationNeed.UNMATCHED_SITUATION}
)
FREE_PLACE_KINDS = frozenset({ExplorationKind.PART_OF_LIFE, ExplorationKind.UNMATCHED})
OUT_OF_PLAY = frozenset({ExplorationState.RESTING, ExplorationState.STOPPED})
EXPLORABLE_STATES = frozenset({PatternState.SUSPECTED, PatternState.NOTICED})
AREA_WORDS: Mapping[PatternArea, str] = {
    PatternArea.CONFLICT: "a disagreement or clash with someone",
    PatternArea.APPROVAL: (
        "wanting someone's approval, or caring what others think of them"
    ),
    PatternArea.CONTROL: (
        "trying to keep things in hand, or things slipping out of their hands"
    ),
    PatternArea.ACHIEVEMENT: "working toward something, doing well or falling short",
    PatternArea.RELATIONSHIPS: "someone close to them",
}
AT_AN_OPENING = (
    "Take it from an opening in what they're already telling you, even "
    "something practical, and never jump topics to ask it."
)
NO_HINT = "Never hint at anything Zeph wonders about how they act."
PATTERN_AIMS = frozenset({AimKind.NOTICED, AimKind.SUSPECTED})
AIM_WORDS = {
    AimKind.NOTICED: "noticed Pattern",
    AimKind.SUSPECTED: "suspected Pattern",
    AimKind.PART_OF_LIFE: "part of life",
    AimKind.UNMATCHED: "unmatched Pattern",
}
APPROACH_ORDER_BY_DIRECTNESS: Mapping[Directness, tuple[ExplorationApproach, ...]] = {
    Directness.GENTLE: (
        ExplorationApproach.STORY_FOLLOW_UP,
        ExplorationApproach.THOUGHT_EXPERIMENT,
        ExplorationApproach.NOTICE_THIS_WEEK,
    ),
    Directness.BALANCED: APPROACHES,
    Directness.DIRECT: (
        ExplorationApproach.WOULD_IT_DIFFER,
        ExplorationApproach.STORY_FOLLOW_UP,
        ExplorationApproach.THOUGHT_EXPERIMENT,
        ExplorationApproach.NOTICE_THIS_WEEK,
    ),
}
EXPLORATION_WAIT_BY_DIRECTNESS: Mapping[Directness, Setting[timedelta]] = {
    Directness.GENTLE: EXPLORATION_WAIT_GENTLE,
    Directness.BALANCED: EXPLORATION_WAIT,
    Directness.DIRECT: EXPLORATION_WAIT_DIRECT,
}
EXPLORATION_REST_AFTER_TRIES_BY_DIRECTNESS: Mapping[Directness, Setting[int]] = {
    Directness.GENTLE: EXPLORATION_REST_AFTER_TRIES_GENTLE,
    Directness.BALANCED: EXPLORATION_REST_AFTER_TRIES,
    Directness.DIRECT: EXPLORATION_REST_AFTER_TRIES_DIRECT,
}
NOTHING_USEFUL = frozenset({TryOutcome.VAGUE, TryOutcome.BRUSHED_OFF})
CONDITION_WORDS: Mapping[tuple[Condition, str], tuple[str, str]] = {
    (Condition.AUDIENCE, Audience.ONE_TO_ONE.value): (
        "one-to-one, with just one other person",
        "it had been just the two of them",
    ),
    (Condition.AUDIENCE, Audience.GROUP.value): (
        "in a group",
        "it had been in a group",
    ),
    (Condition.AUDIENCE, Audience.IN_FRONT_OF_OTHERS.value): (
        "with other people watching",
        "other people had been watching",
    ),
    (Condition.STAKES, Stakes.LOW.value): (
        "with little riding on it",
        "less had been riding on it",
    ),
    (Condition.STAKES, Stakes.HIGH.value): (
        "with a lot riding on it",
        "more had been riding on it",
    ),
    (Condition.RELATIONSHIP, Relationship.FRIEND.value): (
        "with a friend",
        "it had been with a friend",
    ),
    (Condition.RELATIONSHIP, Relationship.COLLEAGUE.value): (
        "with a colleague",
        "it had been with a colleague",
    ),
    (Condition.RELATIONSHIP, Relationship.FAMILY.value): (
        "with family",
        "it had been with family",
    ),
    (Condition.RELATIONSHIP, Relationship.PARTNER.value): (
        "with a partner",
        "it had been with a partner",
    ),
    (Condition.POWER, Power.ABOVE.value): (
        "with someone above them",
        "it had been with someone above them",
    ),
    (Condition.POWER, Power.EQUAL.value): (
        "with someone on their own level",
        "it had been with someone on their own level",
    ),
    (Condition.POWER, Power.BELOW.value): (
        "with someone who looks up to them or answers to them",
        "it had been with someone who looks up to them or answers to them",
    ),
    (Condition.STANCE, Stance.SUPPORTIVE.value): (
        "with the other person on their side",
        "the other person had been on their side",
    ),
    (Condition.STANCE, Stance.NEUTRAL.value): (
        "with the other person neither for nor against them",
        "the other person had been neither for nor against them",
    ),
    (Condition.STANCE, Stance.HOSTILE.value): (
        "with the other person against them",
        "the other person had been against them",
    ),
    (Condition.SETTING, SituationSetting.HOME.value): (
        "at home",
        "it had happened at home",
    ),
    (Condition.SETTING, SituationSetting.WORK.value): (
        "at work",
        "it had happened at work",
    ),
    (Condition.SETTING, SituationSetting.SOCIAL.value): (
        "out with friends",
        "it had happened out with friends",
    ),
}
STATE_OPENLY = (
    "Ask openly, and name no mood or state yourself: let them say how they were."
)
OWN_WORDS = (
    "Ask it in your own words, out of interest in them: never link it to that "
    'story as a pattern or say they "tend to" do this.'
)
OTHER_PEOPLE = (
    (Relationship.FRIEND, "a friend"),
    (Relationship.COLLEAGUE, "a colleague"),
    (Relationship.FAMILY, "family"),
    (Relationship.PARTNER, "a partner"),
)
APPROACH_WORDS = {
    ExplorationApproach.STORY_FOLLOW_UP: "story follow-up",
    ExplorationApproach.WOULD_IT_DIFFER: "would it have gone differently",
    ExplorationApproach.THOUGHT_EXPERIMENT: "a Thought Experiment",
    ExplorationApproach.NOTICE_THIS_WEEK: "notice this week",
}
OUTCOME_WORDS = {
    TryOutcome.USEFUL: "useful",
    TryOutcome.VAGUE: "vague",
    TryOutcome.BRUSHED_OFF: "brushed off",
}


@dataclass(frozen=True)
class OpenNeed:
    """Something an Exploration still needs to learn, and what it aims at.

    Attributes:
        need: The kind of need.
        observation: The Observation it is about: the unclear one, or the
            story a counter-test, a second situation or a missing Condition
            starts from; None otherwise, and always None for the state going
            in.
        condition: The Condition whose stories are one-sided; None otherwise.
        value: The value of it not seen yet, which is what to learn; None
            otherwise.
        pattern_area: The part of life to hear about, for a part-of-life
            need; None otherwise.
        situation: The kind of situation to hear about, for an unmatched
            Pattern's need; None otherwise.
    """

    need: ExplorationNeed
    observation: Observation | None = None
    condition: Condition | None = None
    value: str | None = None
    pattern_area: PatternArea | None = None
    situation: str | None = None


@dataclass(frozen=True)
class AgendaNumbers:
    """The Admin-set numbers the Agenda is kept with.

    Attributes:
        size: The most Explorations active at once.
        wait: How long to wait after a try with nothing.
        rest_after_tries: Tries with nothing in a row before resting.
        thought_experiments_per_week: The most Thought Experiments asked for
            one Pattern in 7 days.
        one_sided_stories: Clear stories for a Pattern sharing one value of
            a Condition before another value is worth asking about.
    """

    size: int
    wait: timedelta
    rest_after_tries: int
    thought_experiments_per_week: int
    one_sided_stories: int


@dataclass(frozen=True)
class AgendaInput:
    """Everything the Agenda is kept from, for one User.

    Attributes:
        user_id: The User.
        patterns: Their Patterns of Pattern Types.
        observations: All their Observations.
        scores: Each Pattern's score now, by Pattern Type ID.
        pattern_types: The Pattern Types in the catalog now, by ID.
        explorations: Their Explorations.
        tries: Every try of theirs.
        aimed: Every aimed Curiosity of theirs, in any state.
        conversation_id: The Conversation that just ended.
        now: When the Agenda is kept.
        time_zone: The User's IANA time zone.
        directness: How direct they want the Companion to be, which sets
            the order of Approaches.
        thought_experiments: Every Thought Experiment, archived ones too.
        starters_put: The Thought Experiments already put to them as
            starters, or waiting to be.
        areas: The parts of life free places may aim at: the catalog's
            Pattern Areas, in their fixed order.
        unmatched: Their unmatched Patterns, each with its evidence.
        pattern_guesses: Their Pattern guesses that are waiting or were
            raised in the Conversation that just ended.
    """

    user_id: UUID
    patterns: Sequence[CatalogPattern]
    observations: Sequence[Observation]
    scores: Mapping[str, PatternScore]
    pattern_types: Mapping[str, PatternType]
    explorations: Sequence[Exploration]
    tries: Sequence[ExplorationTry]
    aimed: Sequence[Curiosity]
    conversation_id: UUID
    now: datetime
    time_zone: str | None
    directness: Directness
    thought_experiments: Sequence[ThoughtExperiment] = ()
    starters_put: Set[UUID] = frozenset()
    areas: Sequence[PatternArea] = ()
    unmatched: Sequence[Pattern] = ()
    pattern_guesses: Sequence[Curiosity] = ()


def observations_of(
    pattern_type_id: str, observations: Sequence[Observation]
) -> list[Observation]:
    """Keep the Observations that count toward one Pattern Type.

    Args:
        pattern_type_id: The Pattern Type's ID.
        observations: The User's Observations.

    Returns:
        Those naming it, first or second.
    """
    return [
        observation
        for observation in observations
        if pattern_type_id
        in (observation.pattern_type_id, observation.second_pattern_type_id)
    ]


def observations_in_area(
    area: PatternArea,
    observations: Sequence[Observation],
    pattern_types: Mapping[str, PatternType],
) -> list[Observation]:
    """Keep the Observations from one part of life.

    Args:
        area: The part of life.
        observations: The User's Observations.
        pattern_types: The Pattern Types in the catalog, by ID.

    Returns:
        Those naming, first or second, a Pattern Type of that area.
    """
    ids_in_area = {
        pattern_type.id
        for pattern_type in pattern_types.values()
        if pattern_type.area == area
    }
    return [
        observation
        for observation in observations
        if observation.pattern_type_id in ids_in_area
        or observation.second_pattern_type_id in ids_in_area
    ]


def newest_first(observations: Sequence[Observation]) -> list[Observation]:
    """Order Observations by the day they were said, newest first.

    Args:
        observations: The Observations.

    Returns:
        Them, newest day first, then newest tagged.
    """
    return sorted(
        observations,
        key=lambda observation: (observation.day, observation.tagged_at),
        reverse=True,
    )


def counter_tested(
    observations: Sequence[Observation], tries: Sequence[ExplorationTry]
) -> bool:
    """Say whether a Pattern was tested against itself.

    Args:
        observations: The Observations of the Pattern.
        tries: The tries of its Exploration.

    Returns:
        True when an Observation against came, or a counter-test try came
        back useful.
    """
    return any(
        observation.direction == ObservationDirection.AGAINST
        for observation in observations
    ) or any(
        attempt.need == ExplorationNeed.COUNTER_TEST
        and attempt.outcome == TryOutcome.USEFUL
        for attempt in tries
    )


def closed_condition_values(
    tries: Sequence[ExplorationTry],
) -> set[tuple[Condition, str]]:
    """Name the Condition values an Exploration already learned about.

    Args:
        tries: Its tries.

    Returns:
        Each Condition and value a missing-Condition try came back useful
        for. Such a value is never asked about again. The state going in
        is asked about with one open question whatever the value, so a
        useful try closes every value of it.
    """
    closed: set[tuple[Condition, str]] = set()
    for attempt in tries:
        if (
            attempt.need != ExplorationNeed.MISSING_CONDITION
            or attempt.outcome != TryOutcome.USEFUL
            or attempt.condition is None
            or attempt.condition_value is None
        ):
            continue
        if attempt.condition == Condition.STATE_GOING_IN:
            closed.update(
                (attempt.condition, value)
                for value in VALUES_TO_LEARN[attempt.condition]
            )
        closed.add((attempt.condition, attempt.condition_value))
    return closed


def missing_condition_need(
    observations: Sequence[Observation],
    tries: Sequence[ExplorationTry],
    one_sided_stories: int,
) -> OpenNeed | None:
    """Work out the one Condition value an Exploration should ask about.

    Args:
        observations: The Observations of its Pattern.
        tries: Its tries.
        one_sided_stories: The Admin-set number of stories to be one-sided.

    Returns:
        The need, with the newest clear story for the Pattern that says the
        Condition to start from (none for the state going in, which is
        never asked about from a story that already says it); None when no
        Condition is one-sided with a value left to learn.
    """
    missing = missing_condition(
        coverage_of(observations), one_sided_stories, closed_condition_values(tries)
    )
    if missing is None:
        return None
    stories = [
        observation
        for observation in newest_first(observations)
        if is_clear(observation)
        and observation.direction == ObservationDirection.FOR
        and condition_value(observation, missing.condition) is not None
    ]
    return OpenNeed(
        ExplorationNeed.MISSING_CONDITION,
        observation=(
            None if missing.condition == Condition.STATE_GOING_IN else stories[0]
        ),
        condition=missing.condition,
        value=missing.value,
    )


def second_situation_need(observations: Sequence[Observation]) -> OpenNeed:
    """Ask for a story from another part of life than the one heard so far.

    Args:
        observations: The Observations of a noticed Pattern.

    Returns:
        The need, starting from the newest story for the Pattern, or the
        newest story of any kind when none is for it.
    """
    stories = newest_first(observations)
    stories_for_it = [
        observation
        for observation in stories
        if observation.direction == ObservationDirection.FOR
    ]
    candidates = stories_for_it or stories
    return OpenNeed(
        ExplorationNeed.SECOND_SITUATION,
        observation=candidates[0] if candidates else None,
    )


def open_needs(
    observations: Sequence[Observation],
    tries: Sequence[ExplorationTry],
    one_sided_stories: int,
    pattern_state: PatternState,
) -> list[OpenNeed]:
    """Work out what an Exploration still needs to learn from its Observations.

    For a noticed Pattern, a second situation comes first: a story from
    another part of their life. For a suspected one, unclear stories come
    first, newest first, then a counter-test, open until an Observation
    against comes or a counter-test try was useful. For both, a missing
    Condition comes last: one value not seen yet of the Condition the
    stories so far are most one-sided on.

    Args:
        observations: The Observations of its Pattern.
        tries: Its tries.
        one_sided_stories: The Admin-set number of stories to be one-sided.
        pattern_state: The state of its Pattern.

    Returns:
        The open needs, in the order they are worked on.
    """
    missing = missing_condition_need(observations, tries, one_sided_stories)
    if pattern_state == PatternState.NOTICED:
        return [second_situation_need(observations), *([missing] if missing else [])]
    needs = [
        OpenNeed(ExplorationNeed.UNCLEAR, observation=observation)
        for observation in newest_first(observations)
        if observation.unclear
    ]
    if not counter_tested(observations, tries):
        stories = [
            observation
            for observation in newest_first(observations)
            if not observation.unclear
        ]
        needs.append(
            OpenNeed(
                ExplorationNeed.COUNTER_TEST,
                observation=stories[0] if stories else None,
            )
        )
    if missing is not None:
        needs.append(missing)
    return needs


def aims_at(attempt: ExplorationTry, need: OpenNeed) -> bool:
    """Say whether a try aimed at this very need.

    A counter-test is one need whichever story it starts from, and so are a
    second situation, a missing Condition's value, a part of life and an
    unmatched Pattern's situation.

    Args:
        attempt: The try.
        need: The open need.

    Returns:
        True when it has the same kind and the same unclear Observation, or
        the same Condition and value.
    """
    if attempt.need != need.need:
        return False
    if need.need in (
        ExplorationNeed.COUNTER_TEST,
        ExplorationNeed.SECOND_SITUATION,
        *FREE_PLACE_NEEDS,
    ):
        return True
    if need.need == ExplorationNeed.MISSING_CONDITION:
        return (attempt.condition, attempt.condition_value) == (
            need.condition,
            need.value,
        )
    return attempt.observation_id == (need.observation.id if need.observation else None)


def tries_of(
    exploration: Exploration, tries: Sequence[ExplorationTry]
) -> list[ExplorationTry]:
    """Keep one Exploration's tries.

    Args:
        exploration: The Exploration.
        tries: Every try.

    Returns:
        Its tries, in the order given.
    """
    return [attempt for attempt in tries if attempt.exploration_id == exploration.id]


def asked_in_order(
    tries: Iterable[ExplorationTry], asked_at: Mapping[UUID, datetime]
) -> list[ExplorationTry]:
    """Keep the tries that were asked, in the order they were asked.

    Args:
        tries: The tries.
        asked_at: When each asked try's Curiosity was asked, by Curiosity ID.

    Returns:
        The asked ones, first asked first.
    """
    return sorted(
        (attempt for attempt in tries if attempt.curiosity_id in asked_at),
        key=lambda attempt: asked_at[attempt.curiosity_id],
    )


def approaches_for(
    need: OpenNeed, directness: Directness
) -> tuple[ExplorationApproach, ...]:
    """Name the Approaches a need may be asked by, in the order to try them.

    Args:
        need: The open need.
        directness: How direct the User wants the Companion to be.

    Returns:
        The Approaches in the order of that directness: least pushy first
        for gentle and balanced, "would it have gone differently if" first
        for direct, and never that one for gentle. A missing Condition never
        gets a Thought Experiment, and the state going in never a "would it
        have gone differently if" either, whatever the directness, since
        that would name a state before the User has. A second situation is
        asked for only by story follow-up and "notice", since an answer to
        "what if" never counts as a situation, and so are a part of life
        and an unmatched Pattern's situation.
    """
    allowed: tuple[ExplorationApproach, ...]
    if need.need == ExplorationNeed.SECOND_SITUATION:
        allowed = SECOND_SITUATION_APPROACHES
    elif need.need in FREE_PLACE_NEEDS:
        allowed = FREE_PLACE_APPROACHES
    elif need.need != ExplorationNeed.MISSING_CONDITION:
        allowed = APPROACHES
    elif need.condition == Condition.STATE_GOING_IN:
        allowed = STATE_APPROACHES
    else:
        allowed = CONDITION_APPROACHES
    return tuple(
        approach
        for approach in APPROACH_ORDER_BY_DIRECTNESS[directness]
        if approach in allowed
    )


def approach_after(
    approach: ExplorationApproach, need: OpenNeed, directness: Directness
) -> ExplorationApproach:
    """Name the Approach that comes after another, round again after the last.

    Args:
        approach: The Approach.
        need: The need it asks about.
        directness: How direct the User wants the Companion to be.

    Returns:
        The next Approach the need may be asked by, in the order of that
        directness. For an Approach that directness never uses (a try from
        before the User changed it), the first allowed one that comes after
        it in the balanced order.
    """
    allowed = approaches_for(need, directness)
    if approach in allowed:
        return allowed[(allowed.index(approach) + 1) % len(allowed)]
    later = APPROACHES[APPROACHES.index(approach) + 1 :]
    return next((other for other in later if other in allowed), allowed[0])


def next_approach(
    need: OpenNeed,
    tries: Sequence[ExplorationTry],
    asked_at: Mapping[UUID, datetime],
    directness: Directness,
) -> ExplorationApproach:
    """Pick how to ask about a need next, in the order of the User's directness.

    A try at the same need that came back with nothing moves on to the
    next Approach, round again after the last, so the next try is a
    different Approach; after a useful one the same Approach is used again,
    unless their directness no longer uses it.

    Args:
        need: The open need.
        tries: The Exploration's tries.
        asked_at: When each asked try's Curiosity was asked, by Curiosity ID.
        directness: How direct the User wants the Companion to be.

    Returns:
        The Approach to use next; the first if none was tried at this need.
    """
    allowed = approaches_for(need, directness)
    asked = [
        attempt for attempt in asked_in_order(tries, asked_at) if aims_at(attempt, need)
    ]
    if not asked:
        return allowed[0]
    last = asked[-1]
    if last.outcome not in NOTHING_USEFUL and last.approach in allowed:
        return last.approach
    return approach_after(last.approach, need, directness)


def try_outcome(
    reaction: ThreadReaction | None, settled: bool, new_evidence: bool
) -> TryOutcome:
    """Decide how a try came back from how the User took it.

    Args:
        reaction: How the User took the aimed Curiosity; None if not known.
        settled: Whether the unclear Observation it aimed at is now clear.
        new_evidence: Whether the Conversation it was asked in brought a new
            Observation for its Pattern.

    Returns:
        Brushed off when brushed off or asked to drop; useful when it
        settled the unclear story, or when engaged and it brought new
        evidence; vague otherwise.
    """
    if reaction in (ThreadReaction.BRUSHED_OFF, ThreadReaction.ASKED_TO_DROP):
        return TryOutcome.BRUSHED_OFF
    if settled or (reaction == ThreadReaction.ENGAGED and new_evidence):
        return TryOutcome.USEFUL
    return TryOutcome.VAGUE


def tries_with_nothing(
    exploration: Exploration,
    tries: Sequence[ExplorationTry],
    asked_at: Mapping[UUID, datetime],
) -> int:
    """Count the tries in a row with nothing useful, newest back.

    Tries asked before the Exploration last woke don't count.

    Args:
        exploration: The Exploration.
        tries: Its judged tries.
        asked_at: When each asked try's Curiosity was asked, by Curiosity ID.

    Returns:
        How many of its newest tries in a row came back vague or brushed off.
    """
    judged = [
        attempt
        for attempt in asked_in_order(tries, asked_at)
        if attempt.outcome is not None
        and (
            exploration.woke_at is None
            or asked_at[attempt.curiosity_id] > exploration.woke_at
        )
    ]
    count = 0
    for attempt in reversed(judged):
        if attempt.outcome not in NOTHING_USEFUL:
            break
        count += 1
    return count


def suspected_pattern_ids(patterns: Iterable[CatalogPattern]) -> set[UUID]:
    """Name the suspected Patterns, which rank first for a place on the Agenda.

    Args:
        patterns: A User's Patterns of Pattern Types.

    Returns:
        The IDs of those that are suspected.
    """
    return {
        pattern.id for pattern in patterns if pattern.state == PatternState.SUSPECTED
    }


def rank_explorations(
    explorations: Sequence[Exploration],
    scores: Mapping[str, PatternScore],
    suspected_pattern_ids: Set[UUID],
) -> list[Exploration]:
    """Rank Explorations for a place on the Agenda.

    Args:
        explorations: The Explorations that may have a place.
        scores: Each Pattern's score, by Pattern Type ID.
        suspected_pattern_ids: The IDs of the User's suspected Patterns.

    Returns:
        Them, those of suspected Patterns before those of noticed ones, then
        highest score first, then oldest first.
    """
    return sorted(
        explorations,
        key=lambda exploration: (
            exploration.pattern_id not in suspected_pattern_ids,
            -scores[exploration.pattern_type_id].points
            if exploration.pattern_type_id is not None
            and exploration.pattern_type_id in scores
            else 0.0,
            exploration.created_at,
        ),
    )


def lowered(text: str) -> str:
    """Start a phrase with a small letter, to sit inside a sentence.

    Args:
        text: The phrase, e.g. "Disagreement with a valued other".

    Returns:
        It with its first letter small.
    """
    return text[:1].lower() + text[1:]


def other_person(observation: Observation) -> str:
    """Pick someone else in their life to ask about, unlike the one in a story.

    Args:
        observation: The story.

    Returns:
        E.g. "a colleague", never who the story was with.
    """
    return next(
        words
        for relationship, words in OTHER_PEOPLE
        if relationship != observation.tags.relationship
    )


def describe_story(observation: Observation) -> str:
    """Point at a story the User told, without their words or a Pattern name.

    Args:
        observation: The Observation.

    Returns:
        E.g. "what they told you about their sister on 3 Nov 2026 (Mei asked
        for help moving; they said yes though worn out)".
    """
    day = f"{observation.day.day} {observation.day:%b %Y}"
    return (
        f"what they told you about {observation.about} on {day} ({observation.context})"
    )


def condition_question(
    need: OpenNeed, approach: ExplorationApproach, moment: str
) -> tuple[str, str]:
    """Write the question and why for a missing Condition's value.

    The state going in is asked about openly: no state is ever named.

    Args:
        need: The missing-Condition need.
        approach: Its Approach.
        moment: The Pattern Type's situation, as "a moment like this: …".

    Returns:
        The question, as a plain instruction, and why Zeph wonders.
    """
    if need.condition is None or need.value is None:
        raise ValueError("A missing-Condition need names a Condition and a value")
    if need.condition == Condition.STATE_GOING_IN:
        why = "Zeph doesn't know yet how they are doing going into these moments."
        if approach == ExplorationApproach.NOTICE_THIS_WEEK:
            return (
                f"Ask them, lightly, to notice this week, in {moment}, how they "
                f"were doing going into it. {STATE_OPENLY}",
                why,
            )
        return (
            f"Ask about a recent time, {moment}, and how they were doing going "
            f"into it. {STATE_OPENLY}",
            why,
        )
    where, if_it_had = CONDITION_WORDS[(need.condition, need.value)]
    why = f"Zeph hasn't heard how this goes for them {where} yet."
    if approach == ExplorationApproach.STORY_FOLLOW_UP:
        return (
            f"Ask about a recent time {where}, {moment}. What happened, and "
            "what did they do?",
            why,
        )
    if approach == ExplorationApproach.WOULD_IT_DIFFER and need.observation:
        return (
            f"Go back to {describe_story(need.observation)}. Ask whether it "
            f"would have gone differently if {if_it_had}.",
            why,
        )
    return (
        f"Ask them, lightly, to notice this week whether it's the same {where}, "
        f"in {moment}, and what they do then.",
        why,
    )


def away_from_story(need: OpenNeed) -> str:
    """Point away from the story a second-situation need starts from.

    Args:
        need: The second-situation need.

    Returns:
        E.g. " than what they told you about their sister on 3 Nov 2026 (…)";
        "" when it starts from no story.
    """
    return f" than {describe_story(need.observation)}" if need.observation else ""


def second_situation_question(
    need: OpenNeed, approach: ExplorationApproach, moment: str
) -> tuple[str, str]:
    """Write the question and why for another story, from another part of life.

    Args:
        need: The second-situation need.
        approach: Its Approach: story follow-up or "notice".
        moment: The Pattern Type's situation, as "a moment like this: …".

    Returns:
        The question, as a plain instruction, and why Zeph wonders. It asks
        in Zeph's own words, never as something they tend to do.
    """
    why = "Zeph has heard about this once and wonders how it goes elsewhere."
    away_from = away_from_story(need)
    if approach == ExplorationApproach.NOTICE_THIS_WEEK:
        return (
            f"Ask them, lightly, to notice this week {moment}, in another part "
            f"of their life{away_from}, and what they do then. {OWN_WORDS}",
            why,
        )
    return (
        f"Ask about a time from another part of their life{away_from}, "
        f"{moment}. What happened, and what did they do? {OWN_WORDS}",
        why,
    )


def part_of_life_question(
    need: OpenNeed, approach: ExplorationApproach
) -> tuple[str, str]:
    """Write the question and why for a story from a part of life.

    Args:
        need: The part-of-life need.
        approach: Its Approach: story follow-up or "notice".

    Returns:
        The question, as a plain instruction, and why Zeph wonders. It asks
        about the User's own part in something real, from an opening.
    """
    if need.pattern_area is None:
        raise ValueError("A part-of-life need names a Pattern Area")
    about = AREA_WORDS[need.pattern_area]
    why = "Zeph has heard little yet about how they are in this part of life."
    if approach == ExplorationApproach.NOTICE_THIS_WEEK:
        return (
            f"Ask them, lightly, to notice this week a moment to do with {about}: "
            f"what happened, what they did and how it felt. {AT_AN_OPENING}",
            why,
        )
    return (
        "Ask about their own part in something real that happened, ideally "
        f"to do with {about}: what happened, who was there, what they did and "
        f"how it felt. {AT_AN_OPENING}",
        why,
    )


def unmatched_question(
    need: OpenNeed, approach: ExplorationApproach
) -> tuple[str, str]:
    """Write the question and why for a story of an unmatched Pattern's situation.

    Args:
        need: The unmatched Pattern's need.
        approach: Its Approach: story follow-up or "notice".

    Returns:
        The question, as a plain instruction, and why Zeph wonders. It asks
        about the kind of situation only, never what Zeph thinks they do.
    """
    if need.situation is None:
        raise ValueError("An unmatched Pattern's need names a situation")
    why = "Zeph wonders how moments like this go for them."
    if approach == ExplorationApproach.NOTICE_THIS_WEEK:
        return (
            f"Ask them, lightly, to notice this week {need.situation}, and what "
            f"they do then. {AT_AN_OPENING} {NO_HINT}",
            why,
        )
    return (
        f"Ask about a real time that shows {need.situation}: what happened, who "
        f"was there, what they did and how it felt. {AT_AN_OPENING} {NO_HINT}",
        why,
    )


def aimed_question(
    need: OpenNeed, approach: ExplorationApproach, pattern_type: PatternType | None
) -> tuple[str, str]:
    """Write an aimed Curiosity's question and why, for the model to word.

    Args:
        need: The need it aims at.
        approach: Its Approach: how it asks.
        pattern_type: The Pattern's Pattern Type, for its situation; None
            for a part of life or an unmatched Pattern.

    Returns:
        The question, as a plain instruction, and why Zeph wonders. Neither
        names the Pattern.

    Raises:
        ValueError: If a Pattern's need comes with no Pattern Type.
    """
    if need.need == ExplorationNeed.PART_OF_LIFE:
        return part_of_life_question(need, approach)
    if need.need == ExplorationNeed.UNMATCHED_SITUATION:
        return unmatched_question(need, approach)
    if pattern_type is None:
        raise ValueError("A Pattern's need comes with its Pattern Type")
    moment = f"a moment like this: {lowered(pattern_type.if_situation)}"
    story = describe_story(need.observation) if need.observation else ""
    if need.need == ExplorationNeed.UNCLEAR and need.observation is not None:
        why = "What drove it isn't clear yet, and how they answer would tell."
        if approach == ExplorationApproach.STORY_FOLLOW_UP:
            return (
                f"Go back to {story}. Ask what they did next, and what they "
                "were most hoping would or wouldn't happen then.",
                why,
            )
        if approach == ExplorationApproach.WOULD_IT_DIFFER:
            return (
                f"Go back to {story}. Ask whether it would have gone differently "
                f"with someone else, like {other_person(need.observation)}.",
                why,
            )
        return (
            f"Ask them, lightly, to notice this week {moment}: what goes "
            "through their mind first, and what they do.",
            why,
        )
    if need.need == ExplorationNeed.MISSING_CONDITION:
        return condition_question(need, approach, moment)
    if need.need == ExplorationNeed.SECOND_SITUATION:
        return second_situation_question(need, approach, moment)
    why = "To learn when it doesn't happen, not only when it does."
    if approach == ExplorationApproach.STORY_FOLLOW_UP:
        if need.observation is not None:
            return (
                f"Go back to {story}. Ask whether there was a time in a similar "
                "spot when they did something different, and what was "
                "different then.",
                why,
            )
        return (
            f"Ask about a time, {moment}, when they did something different "
            "from usual.",
            why,
        )
    if approach == ExplorationApproach.WOULD_IT_DIFFER:
        if need.observation is not None:
            return (
                f"Go back to {story}. Ask whether they would have done the same "
                f"with someone else, like {other_person(need.observation)}.",
                why,
            )
        return (
            f"Ask whether there is someone in their life with whom, in {moment}, "
            "they act differently.",
            why,
        )
    return (
        f"Ask them, lightly, to notice this week a time, {moment}, when they "
        "don't do what they usually do.",
        why,
    )


def held_by_a_pattern_guess(exploration: Exploration, agenda: AgendaInput) -> bool:
    """Check whether a Pattern guess about an Exploration's Pattern Type holds it back.

    A Pattern guess counts toward the pace of its Pattern's Exploration, so
    Zeph doesn't ask a Curiosity and an Agenda question about the same
    Pattern at once.

    Args:
        exploration: The Exploration.
        agenda: What the Agenda is kept from, with the Pattern guesses.

    Returns:
        True when a Pattern guess about its Pattern Type is waiting or was
        raised in the Conversation that just ended.
    """
    return exploration.pattern_type_id is not None and any(
        guess.pattern_type_id == exploration.pattern_type_id
        and (
            guess.state == CuriosityState.WAITING
            or guess.raised_conversation_id == agenda.conversation_id
        )
        for guess in agenda.pattern_guesses
    )


def not_before_after(
    tries: Sequence[ExplorationTry],
    asked_at: Mapping[UUID, datetime],
    wait: timedelta,
    time_zone: str | None,
) -> date | None:
    """Work out the first day an Exploration may be tried again.

    Args:
        tries: Its tries.
        asked_at: When each asked try's Curiosity was asked, by Curiosity ID.
        wait: How long to wait after a try with nothing.
        time_zone: The User's IANA time zone.

    Returns:
        The day of its last try plus the wait, when that try came back with
        nothing; None otherwise.
    """
    asked = asked_in_order(tries, asked_at)
    if not asked or asked[-1].outcome not in NOTHING_USEFUL:
        return None
    return users_today(time_zone, asked_at[asked[-1].curiosity_id]) + wait


def new_exploration(pattern: CatalogPattern, now: datetime) -> Exploration:
    """Start an Exploration for a noticed or suspected Pattern.

    Args:
        pattern: The Pattern.
        now: When it starts.

    Returns:
        The Exploration, waiting for a place.
    """
    return Exploration(
        id=uuid4(),
        user_id=pattern.user_id,
        pattern_id=pattern.id,
        pattern_type_id=pattern.pattern_type_id,
        state=ExplorationState.WAITING,
        created_at=now,
        updated_at=now,
    )


def aim_observations(
    exploration: Exploration,
    observations: Sequence[Observation],
    pattern_types: Mapping[str, PatternType],
) -> list[Observation]:
    """Keep the Observations that answer an Exploration's aim.

    Args:
        exploration: The Exploration.
        observations: The User's Observations.
        pattern_types: The Pattern Types in the catalog, by ID.

    Returns:
        For a Pattern, those of its Pattern Type; for a part of life, those
        of that area; none for an unmatched Pattern, whose answer counts
        only as evidence Pattern keeping adds to it.
    """
    if exploration.kind == ExplorationKind.PART_OF_LIFE:
        if exploration.pattern_area is None:
            return []
        return observations_in_area(
            exploration.pattern_area, observations, pattern_types
        )
    if exploration.kind == ExplorationKind.UNMATCHED:
        return []
    if exploration.pattern_type_id is None:
        return []
    return observations_of(exploration.pattern_type_id, observations)


def unmatched_of(
    exploration: Exploration, unmatched: Sequence[Pattern]
) -> Pattern | None:
    """Find the unmatched Pattern an Exploration aims at.

    Args:
        exploration: The Exploration.
        unmatched: The User's unmatched Patterns.

    Returns:
        The Pattern, if the Exploration is of an unmatched one still there.
    """
    if exploration.kind != ExplorationKind.UNMATCHED:
        return None
    return next(
        (pattern for pattern in unmatched if pattern.id == exploration.pattern_id),
        None,
    )


def gained_evidence_since(
    exploration: Exploration, unmatched: Sequence[Pattern], since: datetime
) -> bool:
    """Say whether an unmatched Pattern an Exploration aims at changed since then.

    Args:
        exploration: The Exploration.
        unmatched: The User's unmatched Patterns.
        since: The time.

    Returns:
        True when it is of an unmatched Pattern last changed after that,
        which Pattern keeping does when it adds evidence.
    """
    pattern = unmatched_of(exploration, unmatched)
    return pattern is not None and pattern.updated_at > since


def judge_tries(
    tries: Sequence[ExplorationTry],
    aimed: Mapping[UUID, Curiosity],
    explorations: Mapping[UUID, Exploration],
    agenda: AgendaInput,
) -> list[ExplorationTry]:
    """Work out how each asked, not yet judged try came back.

    New evidence is a new Observation for the aim from the Conversation it
    was asked in or, for an unmatched Pattern, evidence Pattern keeping
    added to it after it was asked.

    Args:
        tries: Every try.
        aimed: Every aimed Curiosity, by ID.
        explorations: Each Exploration, by its ID.
        agenda: What the Agenda is kept from.

    Returns:
        The tries just judged, with their outcome.
    """
    by_id = {observation.id: observation for observation in agenda.observations}
    judged: list[ExplorationTry] = []
    for attempt in tries:
        curiosity = aimed.get(attempt.curiosity_id)
        exploration = explorations.get(attempt.exploration_id)
        if (
            attempt.outcome is not None
            or curiosity is None
            or curiosity.raised_at is None
            or exploration is None
        ):
            continue
        aimed_at = by_id.get(attempt.observation_id) if attempt.observation_id else None
        settled = (
            attempt.need == ExplorationNeed.UNCLEAR
            and aimed_at is not None
            and not aimed_at.unclear
        )
        new_evidence = (
            curiosity.raised_conversation_id is not None
            and any(
                observation.conversation_id == curiosity.raised_conversation_id
                and observation.id != attempt.observation_id
                for observation in aim_observations(
                    exploration, agenda.observations, agenda.pattern_types
                )
            )
        ) or gained_evidence_since(exploration, agenda.unmatched, curiosity.raised_at)
        judged.append(
            replace(
                attempt,
                outcome=try_outcome(curiosity.reaction, settled, new_evidence),
            )
        )
    return judged


def woken_by_a_new_story(exploration: Exploration, agenda: AgendaInput) -> bool:
    """Say whether a new story came for a resting Exploration's aim since it rested.

    Args:
        exploration: The resting Exploration.
        agenda: What the Agenda is kept from.

    Returns:
        For a Pattern, a new Observation of its Pattern Type; for a part of
        life, a new Observation of that area; for an unmatched Pattern, new
        evidence added to it. False if it never rested.
    """
    rested_at = exploration.rested_at
    if rested_at is None:
        return False
    if exploration.kind == ExplorationKind.UNMATCHED:
        return gained_evidence_since(exploration, agenda.unmatched, rested_at)
    return any(
        observation.tagged_at > rested_at
        for observation in aim_observations(
            exploration, agenda.observations, agenda.pattern_types
        )
    )


def next_state(
    exploration: Exploration,
    aim_there: bool,
    tries: Sequence[ExplorationTry],
    asked_at: Mapping[UUID, datetime],
    woken: bool,
    asked_to_drop: bool,
    numbers: AgendaNumbers,
    now: datetime,
) -> Exploration:
    """Rest, wake or stop an Exploration, before places on the Agenda are given.

    A resting one wakes when a new story came for its aim since it rested.
    One that isn't resting rests after the Admin-set tries with nothing in
    a row, or at once when the User asked to drop it. A part-of-life or
    unmatched one they asked to drop stops for good instead, and a stopped
    one never changes.

    Args:
        exploration: The Exploration.
        aim_there: Whether what it aims at is still there.
        tries: Its tries, judged.
        asked_at: When each asked try's Curiosity was asked, by Curiosity ID.
        woken: Whether a new story came for its aim since it rested.
        asked_to_drop: Whether the User asked to drop its latest try.
        numbers: The Admin-set numbers.
        now: When the Agenda is kept.

    Returns:
        It resting, woken (waiting for a place), stopped or as it was.
    """
    if exploration.state == ExplorationState.STOPPED:
        return exploration
    if exploration.state == ExplorationState.RESTING:
        if not woken:
            return exploration
        return replace(
            exploration, state=ExplorationState.WAITING, woke_at=now, updated_at=now
        )
    if not aim_there:
        return exploration
    if asked_to_drop and exploration.kind in FREE_PLACE_KINDS:
        return replace(exploration, state=ExplorationState.STOPPED, updated_at=now)
    if asked_to_drop or (
        tries_with_nothing(exploration, tries, asked_at) >= numbers.rest_after_tries
    ):
        return replace(
            exploration, state=ExplorationState.RESTING, rested_at=now, updated_at=now
        )
    return exploration


def aimed_curiosity(
    exploration: Exploration,
    need: OpenNeed,
    approach: ExplorationApproach,
    pattern_type: PatternType | None,
    not_before: date | None,
    user_id: UUID,
    now: datetime,
    thought_experiment: ThoughtExperiment | None = None,
) -> tuple[Curiosity, ExplorationTry]:
    """Write the aimed Curiosity for an Exploration's top need, with its try.

    Args:
        exploration: The Exploration.
        need: Its top open need.
        approach: Its Approach: how to ask.
        pattern_type: Its Pattern's Pattern Type; None for a part of life
            or an unmatched Pattern.
        not_before: The first day it may be asked; None for any day.
        user_id: The User.
        now: When it is written.
        thought_experiment: The Thought Experiment it puts to the User, for
            that Approach; None otherwise. Its wording and sensitivity are
            used.

    Returns:
        The Curiosity, waiting, and its try, not yet asked.
    """
    question, why = (
        thought_experiment_question(thought_experiment)
        if thought_experiment
        else aimed_question(need, approach, pattern_type)
    )
    curiosity = Curiosity(
        id=uuid4(),
        user_id=user_id,
        question=question,
        why=why,
        not_before=not_before,
        sensitivity=(
            thought_experiment.details.sensitivity
            if thought_experiment
            else CuriositySensitivity.MEDIUM
        ),
        state=CuriosityState.WAITING,
        created_at=now,
        aim=(
            CuriosityAim.OPENING
            if exploration.kind in FREE_PLACE_KINDS
            else CuriosityAim.EXPLORATION
        ),
        exploration_id=exploration.id,
        source_observation_id=need.observation.id if need.observation else None,
    )
    return curiosity, ExplorationTry(
        curiosity_id=curiosity.id,
        exploration_id=exploration.id,
        user_id=user_id,
        need=need.need,
        approach=approach,
        created_at=now,
        observation_id=need.observation.id if need.observation else None,
        condition=need.condition,
        condition_value=need.value,
        thought_experiment_id=thought_experiment.id if thought_experiment else None,
    )


def with_place(exploration: Exploration, on_agenda: bool, now: datetime) -> Exploration:
    """Give an Exploration its place on the Agenda, or take it away.

    Args:
        exploration: The Exploration, rested or woken already.
        on_agenda: Whether it ranked high enough for a place.
        now: When the Agenda is kept.

    Returns:
        It active or waiting; a resting or stopped one, or one already in
        the right state, as it was.
    """
    state = ExplorationState.ACTIVE if on_agenda else ExplorationState.WAITING
    if exploration.state in OUT_OF_PLAY or exploration.state == state:
        return exploration
    return replace(exploration, state=state, updated_at=now)


def new_free_place(
    kind: ExplorationKind,
    user_id: UUID,
    now: datetime,
    pattern_area: PatternArea | None = None,
    pattern_id: UUID | None = None,
) -> Exploration:
    """Start a part-of-life or unmatched Exploration, for a free place.

    Args:
        kind: Part of life or unmatched.
        user_id: The User.
        now: When it starts.
        pattern_area: The part of life, for that kind.
        pattern_id: The unmatched Pattern, for that kind.

    Returns:
        The Exploration, waiting for a place.
    """
    return Exploration(
        id=uuid4(),
        user_id=user_id,
        pattern_id=pattern_id,
        pattern_type_id=None,
        state=ExplorationState.WAITING,
        created_at=now,
        updated_at=now,
        kind=kind,
        pattern_area=pattern_area,
    )


def askable_unmatched(pattern: Pattern) -> bool:
    """Say whether an unmatched Pattern may aim a question.

    Args:
        pattern: The Pattern.

    Returns:
        True when it is unmatched and has its situation written.
    """
    return pattern.state == PatternState.UNMATCHED and bool(pattern.situation)


def free_place_candidates(
    agenda: AgendaInput, explorations: Sequence[Exploration]
) -> list[Exploration]:
    """Start an Exploration for each part of life and unmatched Pattern with none.

    Args:
        agenda: What the Agenda is kept from.
        explorations: The User's Explorations so far.

    Returns:
        The new ones, waiting. Only those that get a place are kept.
    """
    areas_explored = {
        exploration.pattern_area
        for exploration in explorations
        if exploration.kind == ExplorationKind.PART_OF_LIFE
    }
    patterns_explored = {exploration.pattern_id for exploration in explorations}
    return [
        *(
            new_free_place(
                ExplorationKind.PART_OF_LIFE, agenda.user_id, agenda.now, area
            )
            for area in agenda.areas
            if area not in areas_explored
        ),
        *(
            new_free_place(
                ExplorationKind.UNMATCHED,
                agenda.user_id,
                agenda.now,
                pattern_id=pattern.id,
            )
            for pattern in agenda.unmatched
            if askable_unmatched(pattern) and pattern.id not in patterns_explored
        ),
    ]


def pattern_of(
    exploration: Exploration, patterns: Mapping[UUID, CatalogPattern]
) -> CatalogPattern | None:
    """Find the Pattern of a Pattern Type an Exploration explores.

    Args:
        exploration: The Exploration.
        patterns: The User's Patterns of Pattern Types, by ID.

    Returns:
        The Pattern; None if it is gone or the Exploration has none.
    """
    if exploration.kind != ExplorationKind.PATTERN or exploration.pattern_id is None:
        return None
    return patterns.get(exploration.pattern_id)


def aim_is_there(
    exploration: Exploration,
    agenda: AgendaInput,
    patterns: Mapping[UUID, CatalogPattern],
) -> bool:
    """Say whether what an Exploration aims at is still there.

    Args:
        exploration: The Exploration.
        agenda: What the Agenda is kept from.
        patterns: The User's Patterns of Pattern Types, by ID.

    Returns:
        For a Pattern, whether it is still kept; for a part of life,
        whether the catalog still has it; for an unmatched Pattern, whether
        it is still kept and may aim a question.
    """
    if exploration.kind == ExplorationKind.PART_OF_LIFE:
        return exploration.pattern_area in agenda.areas
    if exploration.kind == ExplorationKind.UNMATCHED:
        pattern = unmatched_of(exploration, agenda.unmatched)
        return pattern is not None and askable_unmatched(pattern)
    return pattern_of(exploration, patterns) is not None


def may_have_a_place(
    exploration: Exploration,
    agenda: AgendaInput,
    patterns: Mapping[UUID, CatalogPattern],
) -> bool:
    """Say whether an Exploration may be given a place on the Agenda.

    Args:
        exploration: The Exploration, rested, woken or stopped already.
        agenda: What the Agenda is kept from.
        patterns: The User's Patterns of Pattern Types, by ID.

    Returns:
        True when it is neither resting nor stopped and its aim is there:
        for a Pattern, one that is noticed or suspected.
    """
    if exploration.state in OUT_OF_PLAY:
        return False
    if exploration.kind != ExplorationKind.PATTERN:
        return aim_is_there(exploration, agenda, patterns)
    pattern = pattern_of(exploration, patterns)
    return pattern is not None and pattern.state in EXPLORABLE_STATES


def area_rank(area: PatternArea | None, areas: Sequence[PatternArea]) -> int:
    """Give a part of life's place in the fixed order of areas.

    Args:
        area: The part of life.
        areas: The parts of life, in their order.

    Returns:
        Its place, from 0; after them all when it isn't there.
    """
    if area is None or area not in areas:
        return len(areas)
    return list(areas).index(area)


def rank_free_places(
    explorations: Sequence[Exploration],
    observations: Sequence[Observation],
    pattern_types: Mapping[str, PatternType],
    areas: Sequence[PatternArea],
    unmatched: Sequence[Pattern],
) -> list[Exploration]:
    """Rank part-of-life and unmatched Explorations for the places left free.

    Args:
        explorations: Those that may have a place.
        observations: The User's Observations.
        pattern_types: The Pattern Types in the catalog, by ID.
        areas: The parts of life free places may aim at, in their order.
        unmatched: The User's unmatched Patterns.

    Returns:
        The part of life with the fewest Observations first (a tie goes by
        the areas' order), then unmatched Patterns, most evidence first and
        then oldest, then the other parts of life the same way.
    """
    parts = sorted(
        (
            exploration
            for exploration in explorations
            if exploration.kind == ExplorationKind.PART_OF_LIFE
            and exploration.pattern_area is not None
        ),
        key=lambda exploration: (
            len(aim_observations(exploration, observations, pattern_types)),
            area_rank(exploration.pattern_area, areas),
        ),
    )
    by_evidence = sorted(
        (
            (exploration, pattern)
            for exploration in explorations
            if (pattern := unmatched_of(exploration, unmatched)) is not None
        ),
        key=lambda pair: (-len(pair[1].evidence), pair[1].started_at),
    )
    return [
        *parts[:1],
        *(exploration for exploration, _ in by_evidence),
        *parts[1:],
    ]


def rank_agenda(
    explorations: Sequence[Exploration],
    scores: Mapping[str, PatternScore],
    patterns: Iterable[CatalogPattern],
    observations: Sequence[Observation],
    pattern_types: Mapping[str, PatternType],
    areas: Sequence[PatternArea],
    unmatched: Sequence[Pattern],
) -> list[Exploration]:
    """Rank Explorations for places on the Agenda, Patterns before free places.

    Args:
        explorations: Those that may have a place.
        scores: Each Pattern's score, by Pattern Type ID.
        patterns: The User's Patterns of Pattern Types.
        observations: The User's Observations.
        pattern_types: The Pattern Types in the catalog, by ID.
        areas: The parts of life free places may aim at, in their order.
        unmatched: The User's unmatched Patterns.

    Returns:
        Patterns' Explorations as `rank_explorations` ranks them, then
        part-of-life and unmatched ones as `rank_free_places` does.
    """
    return [
        *rank_explorations(
            [
                exploration
                for exploration in explorations
                if exploration.kind == ExplorationKind.PATTERN
            ],
            scores,
            suspected_pattern_ids(patterns),
        ),
        *rank_free_places(
            [
                exploration
                for exploration in explorations
                if exploration.kind in FREE_PLACE_KINDS
            ],
            observations,
            pattern_types,
            areas,
            unmatched,
        ),
    ]


def areas_of(pattern_types: Iterable[PatternType]) -> list[PatternArea]:
    """Name the parts of life the catalog covers, in the areas' fixed order.

    Args:
        pattern_types: The Pattern Types in the catalog.

    Returns:
        Each Pattern Area that has a Pattern Type.
    """
    covered = {pattern_type.area for pattern_type in pattern_types}
    return [area for area in PatternArea if area in covered]


def pattern_guesses_of(
    repositories: Repositories, user_id: UUID, conversation_id: UUID
) -> list[Curiosity]:
    """List a User's Pattern guesses that may hold back an Exploration.

    Args:
        repositories: Where Curiosities are stored.
        user_id: The User.
        conversation_id: The Conversation that just ended.

    Returns:
        Their waiting Curiosities, and those raised in that Conversation,
        that are tied to a Pattern Type.
    """
    curiosities = repositories.curiosities
    return [
        curiosity
        for curiosity in [
            *curiosities.list_waiting(user_id),
            *curiosities.list_raised_in(conversation_id),
        ]
        if curiosity.pattern_type_id is not None
    ]


def unmatched_patterns(repositories: Repositories, user_id: UUID) -> list[Pattern]:
    """Read a User's unmatched Patterns.

    Args:
        repositories: Where Patterns are stored.
        user_id: The User's ID.

    Returns:
        Their Patterns with no Pattern Type that are unmatched.
    """
    return [
        pattern
        for pattern in repositories.patterns.list_for_user(user_id)
        if pattern.state == PatternState.UNMATCHED
    ]


def needs_for(
    exploration: Exploration,
    its_tries: Sequence[ExplorationTry],
    observations: Sequence[Observation],
    pattern: CatalogPattern | None,
    unmatched: Pattern | None,
    one_sided_stories: int,
) -> list[OpenNeed]:
    """Work out what any Exploration still needs to learn.

    Args:
        exploration: The Exploration.
        its_tries: Its tries.
        observations: All the User's Observations.
        pattern: Its Pattern of a Pattern Type; None if it has none or it
            is gone.
        unmatched: Its unmatched Pattern; None if it has none or it is gone.
        one_sided_stories: The Admin-set number of stories to be one-sided.

    Returns:
        A Pattern's open needs; for a part of life, a story from it; for an
        unmatched Pattern with its situation written, a story of that
        situation; none otherwise.
    """
    if exploration.kind == ExplorationKind.PART_OF_LIFE:
        if exploration.pattern_area is None:
            return []
        return [
            OpenNeed(
                ExplorationNeed.PART_OF_LIFE, pattern_area=exploration.pattern_area
            )
        ]
    if exploration.kind == ExplorationKind.UNMATCHED:
        if unmatched is None or not unmatched.situation:
            return []
        return [
            OpenNeed(ExplorationNeed.UNMATCHED_SITUATION, situation=unmatched.situation)
        ]
    if pattern is None:
        return []
    return open_needs(
        observations_of(pattern.pattern_type_id, observations),
        its_tries,
        one_sided_stories,
        pattern.state,
    )


def explorations_with_a_place(
    ranked: Sequence[Exploration], size: int
) -> list[Exploration]:
    """Pick the Explorations that get a place on the Agenda.

    Args:
        ranked: The Explorations that may have a place, in rank order.
        size: The Admin-set Agenda size.

    Returns:
        The highest-ranked part of life, in a place kept for it besides the
        Agenda size, then the highest-ranked others, up to the size.
    """
    kept_part_of_life = next(
        (
            exploration
            for exploration in ranked
            if exploration.kind == ExplorationKind.PART_OF_LIFE
        ),
        None,
    )
    others = [
        exploration for exploration in ranked if exploration is not kept_part_of_life
    ]
    return [*([kept_part_of_life] if kept_part_of_life else []), *others[:size]]


def plan_agenda(agenda: AgendaInput, numbers: AgendaNumbers) -> AgendaChanges:
    """Keep a User's Agenda when a Conversation ends, and write what to ask next.

    Judges the tries asked, gives each noticed or suspected Pattern an
    Exploration, rests, wakes and stops Explorations, keeps one place for
    the highest-ranked part of life besides the Agenda size,
    gives the highest-ranked others a place (suspected before noticed),
    fills the places left free with unmatched Patterns and other parts of
    life (ADR-0035), closes the waiting aimed Curiosities no longer wanted, and
    writes the next aimed Curiosity for each active Exploration with none
    waiting that wasn't tried in this Conversation. New aimed Curiosities
    are written in rank order, so they are offered in that order. A new
    part-of-life or unmatched Exploration is kept only when it gets a place.

    Args:
        agenda: What the Agenda is kept from.
        numbers: The Admin-set numbers.

    Returns:
        What changes.
    """
    now = agenda.now
    patterns = {pattern.id: pattern for pattern in agenda.patterns}
    aimed = {curiosity.id: curiosity for curiosity in agenda.aimed}
    asked_at = {
        curiosity.id: curiosity.raised_at
        for curiosity in agenda.aimed
        if curiosity.raised_at is not None
    }
    explored = {
        exploration.pattern_id
        for exploration in agenda.explorations
        if exploration.kind == ExplorationKind.PATTERN
    }
    added = [
        new_exploration(pattern, now)
        for pattern in agenda.patterns
        if pattern.state in EXPLORABLE_STATES and pattern.id not in explored
    ]
    explorations = [
        *agenda.explorations,
        *added,
        *free_place_candidates(agenda, agenda.explorations),
    ]
    judged = judge_tries(
        agenda.tries,
        aimed,
        {exploration.id: exploration for exploration in explorations},
        agenda,
    )
    judged_by_id = {attempt.curiosity_id: attempt for attempt in judged}
    tries = [
        judged_by_id.get(attempt.curiosity_id, attempt) for attempt in agenda.tries
    ]
    dropped = {
        attempt.exploration_id
        for attempt in judged
        if aimed[attempt.curiosity_id].reaction == ThreadReaction.ASKED_TO_DROP
    }
    stepped = [
        next_state(
            exploration,
            aim_is_there(exploration, agenda, patterns),
            tries_of(exploration, tries),
            asked_at,
            woken_by_a_new_story(exploration, agenda),
            exploration.id in dropped,
            numbers,
            now,
        )
        for exploration in explorations
    ]
    placeable = [
        exploration
        for exploration in stepped
        if may_have_a_place(exploration, agenda, patterns)
    ]
    ranked = rank_agenda(
        placeable,
        agenda.scores,
        agenda.patterns,
        agenda.observations,
        agenda.pattern_types,
        agenda.areas,
        agenda.unmatched,
    )
    rank_by_id = {exploration.id: rank for rank, exploration in enumerate(ranked)}
    active_ids = {
        exploration.id
        for exploration in explorations_with_a_place(ranked, numbers.size)
    }
    placed = [
        with_place(exploration, exploration.id in active_ids, now)
        for exploration in stepped
    ]
    before = {exploration.id: exploration for exploration in agenda.explorations}
    next_tries = [
        next_try_for(
            exploration,
            pattern_of(exploration, patterns),
            tries_of(exploration, tries),
            asked_at,
            agenda,
            numbers,
        )
        for exploration in sorted(
            placed,
            key=lambda exploration: rank_by_id.get(exploration.id, len(ranked)),
        )
    ]
    return AgendaChanges(
        added=[
            exploration
            for exploration in placed
            if exploration.id not in before
            and (
                exploration.kind == ExplorationKind.PATTERN
                or exploration.state == ExplorationState.ACTIVE
            )
        ],
        changed=[
            exploration
            for exploration in placed
            if exploration.id in before and exploration != before[exploration.id]
        ],
        judged=judged,
        closed_curiosity_ids=[
            curiosity_id for closed, _ in next_tries for curiosity_id in closed
        ],
        new_curiosities=[written[0] for _, written in next_tries if written],
        new_tries=[written[1] for _, written in next_tries if written],
    )


def next_try_for(
    exploration: Exploration,
    pattern: CatalogPattern | None,
    its_tries: Sequence[ExplorationTry],
    asked_at: Mapping[UUID, datetime],
    agenda: AgendaInput,
    numbers: AgendaNumbers,
) -> tuple[list[UUID], tuple[Curiosity, ExplorationTry] | None]:
    """Work out an Exploration's aimed Curiosities to close, and its next one.

    A waiting one is closed when the Exploration isn't active, no longer
    aims at its top need, or a Pattern guess about its Pattern Type is
    waiting or was raised in this Conversation; then none is written
    either. A new one is written only for an active Exploration with none
    waiting, not tried in this Conversation, so it is never worked on two
    Conversations in a row.

    Args:
        exploration: The Exploration, in its new state.
        pattern: Its Pattern of a Pattern Type; None if it has none or it
            is gone.
        its_tries: Its tries, judged.
        asked_at: When each asked try's Curiosity was asked, by Curiosity ID.
        agenda: What the Agenda is kept from.
        numbers: The Admin-set numbers.

    Returns:
        The IDs of its waiting aimed Curiosities to close, and its new aimed
        Curiosity with its try; None when none is written.
    """
    waiting_ids = {
        curiosity.id
        for curiosity in agenda.aimed
        if curiosity.state == CuriosityState.WAITING
    }
    waiting = [attempt for attempt in its_tries if attempt.curiosity_id in waiting_ids]
    pattern_type = (
        agenda.pattern_types.get(exploration.pattern_type_id)
        if exploration.pattern_type_id is not None
        else None
    )
    needs = needs_for(
        exploration,
        its_tries,
        agenda.observations,
        pattern,
        unmatched_of(exploration, agenda.unmatched),
        numbers.one_sided_stories,
    )
    top = needs[0] if needs else None
    if (
        exploration.state != ExplorationState.ACTIVE
        or top is None
        or (exploration.kind == ExplorationKind.PATTERN and pattern_type is None)
        or held_by_a_pattern_guess(exploration, agenda)
    ):
        return [attempt.curiosity_id for attempt in waiting], None
    askable = {
        thought_experiment.id
        for thought_experiment in agenda.thought_experiments
        if thought_experiment.askable
    }
    closed = [
        attempt.curiosity_id
        for attempt in waiting
        if not aims_at(attempt, top)
        or (
            attempt.thought_experiment_id is not None
            and attempt.thought_experiment_id not in askable
        )
    ]
    tried_here = any(
        curiosity.raised_conversation_id == agenda.conversation_id
        for curiosity in agenda.aimed
        if curiosity.exploration_id == exploration.id
    )
    if len(closed) < len(waiting) or tried_here:
        return closed, None
    approach = next_approach(top, its_tries, asked_at, agenda.directness)
    thought_experiment = (
        thought_experiment_for(exploration, top, its_tries, agenda, numbers)
        if approach == ExplorationApproach.THOUGHT_EXPERIMENT
        else None
    )
    if (
        approach == ExplorationApproach.THOUGHT_EXPERIMENT
        and thought_experiment is None
    ):
        approach = approach_after(approach, top, agenda.directness)
    return closed, aimed_curiosity(
        exploration,
        top,
        approach,
        pattern_type,
        not_before_after(its_tries, asked_at, numbers.wait, agenda.time_zone),
        agenda.user_id,
        agenda.now,
        thought_experiment,
    )


def thought_experiment_for(
    exploration: Exploration,
    need: OpenNeed,
    its_tries: Sequence[ExplorationTry],
    agenda: AgendaInput,
    numbers: AgendaNumbers,
) -> ThoughtExperiment | None:
    """Pick the Thought Experiment an Exploration's next try puts to the User.

    Only an unclear need is tried by this Approach, since a Thought Experiment tells
    two look-alike Pattern Types apart, and only while fewer than the
    Admin-set number were asked for its Pattern in the last 7 days.

    Args:
        exploration: The Exploration.
        need: Its top open need.
        its_tries: Its tries.
        agenda: What the Agenda is kept from.
        numbers: The Admin-set numbers.

    Returns:
        The Thought Experiment for the look-alike pair with the most unclear
        evidence, never one already put to them, as a starter either; None
        when the need isn't unclear, the week's are used up or none is left
        to ask.
    """
    aimed = {curiosity.id: curiosity for curiosity in agenda.aimed}
    if (
        need.need != ExplorationNeed.UNCLEAR
        or exploration.pattern_type_id is None
        or thought_experiments_this_week(its_tries, aimed, agenda.now)
        >= numbers.thought_experiments_per_week
    ):
        return None
    return pick_thought_experiment(
        exploration.pattern_type_id,
        observations_of(exploration.pattern_type_id, agenda.observations),
        agenda.thought_experiments,
        put_to_user(agenda.tries, aimed) | agenda.starters_put,
    )


def pattern_scores(
    observations: Sequence[Observation],
    catalog: Sequence[CatalogPatternType],
    settings: PlatformSettings,
    today: date,
) -> dict[str, PatternScore]:
    """Work out each of a User's Patterns' scores, as scoring does.

    Args:
        observations: All their Observations.
        catalog: The Pattern Catalog now.
        settings: The platform settings, for the scoring numbers.
        today: The User's day now, for fading.

    Returns:
        Each score, by Pattern Type ID.
    """
    sign_strengths = sign_strengths_of(entry.pattern_type for entry in catalog)
    numbers = scoring_numbers(settings)
    return {
        pattern_type_id: score_observations(
            without_narrowing(its_observations, numbers),
            sign_strengths,
            numbers,
            today,
        )
        for pattern_type_id, its_observations in observations_by_pattern_type(
            observations
        ).items()
    }


def agenda_numbers(settings: PlatformSettings, directness: Directness) -> AgendaNumbers:
    """Read the Admin-set numbers a User's Agenda is kept with.

    Args:
        settings: The platform settings.
        directness: How direct the User wants the Companion to be, which
            picks the wait and the tries before resting.

    Returns:
        The numbers.
    """
    return AgendaNumbers(
        size=settings.get(AGENDA_SIZE),
        wait=settings.get(EXPLORATION_WAIT_BY_DIRECTNESS[directness]),
        rest_after_tries=settings.get(
            EXPLORATION_REST_AFTER_TRIES_BY_DIRECTNESS[directness]
        ),
        thought_experiments_per_week=settings.get(
            THOUGHT_EXPERIMENTS_PER_PATTERN_PER_WEEK
        ),
        one_sided_stories=settings.get(CONDITION_ONE_SIDED_STORIES),
    )


class AgendaKeeper:
    """Keeps a User's Agenda when a Conversation ends, and writes what to ask next.

    No model call: code judges the tries, rests and wakes Explorations, ranks
    them and writes each active one's next aimed Curiosity.
    """

    def __init__(
        self,
        repositories: Repositories,
        pattern_catalog: PatternCatalogService,
        clock: Clock,
    ) -> None:
        """Set up the keeper.

        Args:
            repositories: Where Patterns, Observations, Explorations and
                Curiosities are stored.
            pattern_catalog: Reads the Pattern Types in the catalog now.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._pattern_catalog = pattern_catalog
        self._clock = clock

    def keep(self, snapshot: UserSnapshot, conversation_id: UUID) -> None:
        """Keep the User's Agenda after their Patterns were scored.

        Runs only while Pattern exploring and Curiosities work for them,
        since an aimed Curiosity can be asked only then. The User is locked
        while it reads and saves, like scoring, so an Observation deleted
        meanwhile is never aimed at.

        Args:
            snapshot: The User whose Conversation it was.
            conversation_id: The ended Conversation.
        """
        if not (
            snapshot.works(Feature.PATTERN_EXPLORING)
            and snapshot.works(Feature.CURIOSITIES)
        ):
            return
        with self._repositories.transaction() as transaction:
            transaction.lock_user(snapshot.user.id)
            self._keep_locked(transaction.repositories, snapshot, conversation_id)

    def _keep_locked(
        self,
        repositories: Repositories,
        snapshot: UserSnapshot,
        conversation_id: UUID,
    ) -> None:
        """Keep the User's Agenda while they are locked.

        Args:
            repositories: The repositories, inside the locking transaction.
            snapshot: The User whose Conversation it was.
            conversation_id: The ended Conversation.
        """
        user = snapshot.user
        patterns = repositories.patterns.list_of_pattern_types(user.id)
        explorations = repositories.explorations.list_for_user(user.id)
        observations = repositories.observations.list_for_user(user.id)
        catalog = self._pattern_catalog.catalog()
        now = self._clock.now()
        scores = pattern_scores(
            observations, catalog, snapshot.settings, users_today(user.time_zone, now)
        )
        repositories.explorations.save_agenda(
            plan_agenda(
                AgendaInput(
                    user_id=user.id,
                    patterns=patterns,
                    observations=observations,
                    scores=scores,
                    pattern_types={
                        entry.pattern_type.id: entry.pattern_type for entry in catalog
                    },
                    explorations=explorations,
                    tries=repositories.explorations.list_tries(user.id),
                    aimed=repositories.curiosities.list_aimed(user.id),
                    conversation_id=conversation_id,
                    now=now,
                    time_zone=user.time_zone,
                    thought_experiments=repositories.thought_experiments.list_all(),
                    starters_put=put_as_starters(
                        repositories.curiosities.list_starters(user.id)
                    ),
                    directness=user.directness,
                    areas=areas_of(entry.pattern_type for entry in catalog),
                    unmatched=unmatched_patterns(repositories, user.id),
                    pattern_guesses=pattern_guesses_of(
                        repositories, user.id, conversation_id
                    ),
                ),
                agenda_numbers(snapshot.settings, user.directness),
            )
        )


@dataclass(frozen=True)
class AskedTry:
    """A try that was asked, as the Reply Plan reads it.

    Attributes:
        curiosity: The aimed Curiosity.
        attempt: Its try.
    """

    curiosity: Curiosity
    attempt: ExplorationTry


@dataclass(frozen=True)
class AgendaEntry:
    """One active Exploration, as the Reply Plan is given it.

    Attributes:
        kind: Its kind of aim.
        heading: What it aims at, in plain words: a Pattern Type's name and
            situation, a part of life, or an unmatched Pattern's situation.
        open_needs: What it still needs to learn, in order.
        earlier_tries: Its tries already asked, oldest first.
    """

    kind: AimKind
    heading: str
    open_needs: tuple[OpenNeed, ...]
    earlier_tries: tuple[AskedTry, ...]


def aim_kind(exploration: Exploration, pattern: CatalogPattern | None) -> AimKind:
    """Name an Exploration's kind of aim, as Admins read it.

    Args:
        exploration: The Exploration.
        pattern: Its Pattern of a Pattern Type; None if it has none.

    Returns:
        Part of life or unmatched by its kind; for a Pattern, suspected
        when it is, and noticed otherwise.
    """
    if exploration.kind == ExplorationKind.PART_OF_LIFE:
        return AimKind.PART_OF_LIFE
    if exploration.kind == ExplorationKind.UNMATCHED:
        return AimKind.UNMATCHED
    if pattern is not None and pattern.state == PatternState.SUSPECTED:
        return AimKind.SUSPECTED
    return AimKind.NOTICED


def pattern_heading(pattern_type: PatternType) -> str:
    """Write what a Pattern's Exploration aims at.

    Args:
        pattern_type: The Pattern's Pattern Type.

    Returns:
        E.g. "Softening disagreement…: if disagreement…, then …."
    """
    return (
        f"{pattern_type.name}: if {lowered(pattern_type.if_situation)}, "
        f"then {lowered(pattern_type.then_behaviour)}."
    )


def free_place_heading(exploration: Exploration, unmatched: Pattern | None) -> str:
    """Write what a part-of-life or unmatched Exploration aims at.

    Args:
        exploration: The Exploration.
        unmatched: Its unmatched Pattern; None for a part of life.

    Returns:
        E.g. "Their own part in moments to do with someone close to them.",
        or "Moments that show how they choose when …"; never an unmatched
        Pattern's own words.
    """
    if unmatched is not None and unmatched.situation:
        return f"Moments that show {unmatched.situation}."
    if exploration.pattern_area is None:
        return "Their own part in what happens to them."
    return (
        f"Their own part in moments to do with {AREA_WORDS[exploration.pattern_area]}."
    )


def describe_need(need: OpenNeed) -> str:
    """Write an open need in plain words, naming no Pattern.

    Args:
        need: The open need.

    Returns:
        E.g. "how it goes for them at work, not heard yet". The state going
        in is put openly, with no state named.
    """
    if need.need == ExplorationNeed.UNCLEAR and need.observation is not None:
        return f"what drove {describe_story(need.observation)}, still unclear"
    if need.need == ExplorationNeed.SECOND_SITUATION:
        return (
            f"a story from another part of their life{away_from_story(need)}, "
            "not heard yet"
        )
    if need.need == ExplorationNeed.PART_OF_LIFE and need.pattern_area is not None:
        return (
            "a story about their own part in something real to do with "
            f"{AREA_WORDS[need.pattern_area]} (what happened, who was there, what "
            "they did, how it felt), from an opening in what they're telling "
            "you, never by jumping topics"
        )
    if need.need == ExplorationNeed.UNMATCHED_SITUATION and need.situation:
        return (
            f"a real story that shows {need.situation}, never hinting at "
            "anything Zeph wonders about how they act"
        )
    if need.condition == Condition.STATE_GOING_IN:
        return (
            "how they were doing going into it, asked openly and never naming "
            "a mood or state yourself"
        )
    if need.condition is not None and need.value is not None:
        where, _ = CONDITION_WORDS[(need.condition, need.value)]
        return f"how it goes for them {where}, not heard yet"
    return "a time it didn't happen, when it might have"


def outcome_words(outcome: TryOutcome | None) -> str:
    """Write how a try came back.

    Args:
        outcome: How it came back; None before its Conversation ends.

    Returns:
        E.g. "vague"; "not known yet" with none.
    """
    return OUTCOME_WORDS[outcome] if outcome else "not known yet"


def describe_agenda(entries: Sequence[AgendaEntry], time_zone: str | None) -> str:
    """Write the Agenda as the Reply Plan model reads it.

    Args:
        entries: The active Explorations.
        time_zone: The User's IANA time zone, for days.

    Returns:
        One numbered block per Exploration with what it aims at, its kind
        of aim, what it still needs and its earlier tries, then a line on
        aiming Get curious; "" when the Agenda is empty.
    """
    if not entries:
        return ""
    blocks = []
    for number, entry in enumerate(entries, start=1):
        needs = (
            "; ".join(describe_need(need) for need in entry.open_needs)
            or "nothing open now"
        )
        tries = "\n".join(
            f"  - {format_day(asked.curiosity.raised_at, time_zone)}, "
            f"{APPROACH_WORDS[asked.attempt.approach]}: {asked.curiosity.question} "
            f"({outcome_words(asked.attempt.outcome)})"
            for asked in entry.earlier_tries
            if asked.curiosity.raised_at is not None
        )
        blocks.append(
            f"[{number}] {entry.heading}\n"
            f"  Kind of aim: {AIM_WORDS[entry.kind]}.\n"
            f"  Still to learn: {needs}.\n"
            f"  Tried before:\n{tries or '  - Nothing yet.'}"
        )
    return (
        "\n\nWhat you are exploring about them (the Agenda), most worth "
        "learning first. These are only suspicions, or parts of their life you "
        "want to hear more about: never name them, never say you are "
        "exploring, and never claim any of them. When an aimed "
        "Curiosity's day has come, it is first among the Curiosities above:\n"
        + "\n".join(blocks)
        + "\nIf you pick a Move that asks a question, such as Get curious, aim it "
        "at something still to learn above when it fits what they just said."
    )


def describe_open_needs_for_reply(entries: Sequence[AgendaEntry]) -> str:
    """Write the Agenda's open needs for a reply whose Move asks a question.

    Args:
        entries: The active Explorations.

    Returns:
        A line naming what Zeph wants to learn, naming no Pattern; "" when
        nothing is open.
    """
    needs = [describe_need(need) for entry in entries for need in entry.open_needs]
    if not needs:
        return ""
    return (
        "If your question can aim at something you want to learn about them, "
        "and it fits what they just said, aim it at one of these: "
        + "; ".join(needs)
        + "."
    )


class AgendaReader:
    """Reads a User's Agenda for the Reply Plan, on every reply.

    No model call. Empty while Pattern exploring doesn't work for the User
    or they are struggling.
    """

    def __init__(
        self,
        repositories: Repositories,
        pattern_catalog: PatternCatalogService,
        clock: Clock,
    ) -> None:
        """Set up the reader.

        Args:
            repositories: Where Explorations, Observations and Curiosities
                are stored.
            pattern_catalog: Reads the Pattern Types in the catalog now.
            clock: Tells the current time, for the scores.
        """
        self._repositories = repositories
        self._pattern_catalog = pattern_catalog
        self._clock = clock

    def read(self, snapshot: UserSnapshot, struggling: bool) -> list[AgendaEntry]:
        """Read the User's active Explorations with their needs and tries.

        Args:
            snapshot: The User being answered.
            struggling: Whether the Understanding found them struggling.

        Returns:
            The active Explorations in rank order; none while Pattern
            exploring doesn't work for them or they are struggling.
        """
        if struggling or not snapshot.works(Feature.PATTERN_EXPLORING):
            return []
        user_id = snapshot.user.id
        active = [
            exploration
            for exploration in self._repositories.explorations.list_for_user(user_id)
            if exploration.state == ExplorationState.ACTIVE
        ]
        if not active:
            return []
        catalog = self._pattern_catalog.catalog()
        pattern_types = {entry.pattern_type.id: entry.pattern_type for entry in catalog}
        patterns = {
            pattern.id: pattern
            for pattern in self._repositories.patterns.list_of_pattern_types(user_id)
        }
        observations = self._repositories.observations.list_for_user(user_id)
        tries = self._repositories.explorations.list_tries(user_id)
        aimed = {
            curiosity.id: curiosity
            for curiosity in self._repositories.curiosities.list_aimed(user_id)
        }
        asked_at = {
            curiosity_id: curiosity.raised_at
            for curiosity_id, curiosity in aimed.items()
            if curiosity.raised_at is not None
        }
        scores = pattern_scores(
            observations,
            catalog,
            snapshot.settings,
            users_today(snapshot.user.time_zone, self._clock.now()),
        )
        unmatched = unmatched_patterns(self._repositories, user_id)
        ranked = rank_agenda(
            [
                exploration
                for exploration in active
                if exploration.kind != ExplorationKind.PATTERN
                or exploration.pattern_type_id in pattern_types
            ],
            scores,
            patterns.values(),
            observations,
            pattern_types,
            areas_of(pattern_types.values()),
            unmatched,
        )
        entries = []
        for exploration in ranked:
            pattern = pattern_of(exploration, patterns)
            its_unmatched = unmatched_of(exploration, unmatched)
            entries.append(
                AgendaEntry(
                    kind=aim_kind(exploration, pattern),
                    heading=(
                        pattern_heading(pattern_types[exploration.pattern_type_id])
                        if exploration.pattern_type_id is not None
                        else free_place_heading(exploration, its_unmatched)
                    ),
                    open_needs=tuple(
                        needs_for(
                            exploration,
                            tries_of(exploration, tries),
                            observations,
                            pattern,
                            its_unmatched,
                            snapshot.settings.get(CONDITION_ONE_SIDED_STORIES),
                        )
                    ),
                    earlier_tries=tuple(
                        AskedTry(aimed[attempt.curiosity_id], attempt)
                        for attempt in asked_in_order(
                            tries_of(exploration, tries), asked_at
                        )
                    ),
                )
            )
        return entries
