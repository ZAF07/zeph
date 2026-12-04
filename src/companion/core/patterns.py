import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from companion.core.life_threads import read_text
from companion.core.memory_retrieval import format_day
from companion.core.models import (
    ChatLine,
    ChatRole,
    EvidenceStance,
    ModelStep,
    Observation,
    Pattern,
    PatternEvidence,
    PatternStatus,
    PatternToSave,
    SupportingObservation,
    UserSnapshot,
)
from companion.core.observations import describe_observation
from companion.core.platform_settings import (
    PATTERN_FADE,
    PATTERN_MODEL,
    PATTERN_PROMPT,
    PATTERN_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

FEWEST_OBSERVATIONS_FOR_A_PATTERN = 2
FEWEST_OBSERVATIONS_FOR_ESTABLISHED = 4
FEWEST_SITUATIONS_FOR_ESTABLISHED = 2
CLOSEST_EARLIER_PER_OBSERVATION = 3
MOST_EARLIER_OBSERVATIONS = 12
STANCES = {stance.value for stance in EvidenceStance}
STANCE_WORDS = {
    EvidenceStance.SUPPORTS: "supports",
    EvidenceStance.CONTRADICTS: "contradicts",
    EvidenceStance.UNCLEAR: "is unclear for",
}


@dataclass(frozen=True)
class PatternAnswer:
    """What the Pattern model said about a Conversation's new Observations.

    Attributes:
        links: The links from Observations to known Patterns, as the model
            wrote them; each is checked before it is used.
        new_patterns: The Patterns it wants to start, as the model wrote
            them; each is checked before it is used.
    """

    links: list[Any]
    new_patterns: list[Any]


@dataclass(frozen=True)
class PatternChanges:
    """The new Patterns and evidence links that are safe to save.

    Attributes:
        new_patterns: The Patterns to start.
        evidence: The links to add, to new and known Patterns.
    """

    new_patterns: list[Pattern]
    evidence: list[PatternEvidence]


@dataclass(frozen=True)
class ShownObservations:
    """The Observations the Pattern model is shown, numbered.

    Attributes:
        by_number: Every Observation shown, new ones first, by number.
        new_ids: The IDs of the ones from the Conversation that just ended.
    """

    by_number: dict[int, Observation]
    new_ids: frozenset[UUID]


def count_situations(supporting: Sequence[SupportingObservation]) -> int:
    """Count the different situations some supporting Observations came from.

    Two situations are the same when their words are, ignoring case and
    spacing. An Observation with no situation adds none.

    Args:
        supporting: The supporting Observations of one Pattern.

    Returns:
        How many different situations they name.
    """
    return len(
        {
            " ".join(observation.situation.lower().split())
            for observation in supporting
            if observation.situation and observation.situation.strip()
        }
    )


def pattern_status(
    supporting: Sequence[SupportingObservation], now: datetime, fade_after: timedelta
) -> PatternStatus:
    """Work out a Pattern's status from its supporting Observations.

    Args:
        supporting: The Observations that support the Pattern.
        now: The current time.
        fade_after: How long without a new supporting Observation before it
            is Faded.

    Returns:
        Faded when its newest supporting Observation is older than
        `fade_after`; else Established with 4 or more supporting
        Observations from at least 2 different situations; else Emerging.
    """
    if supporting:
        newest = max(observation.occurred_at for observation in supporting)
        if newest < now - fade_after:
            return PatternStatus.FADED
    if (
        len(supporting) >= FEWEST_OBSERVATIONS_FOR_ESTABLISHED
        and count_situations(supporting) >= FEWEST_SITUATIONS_FOR_ESTABLISHED
    ):
        return PatternStatus.ESTABLISHED
    return PatternStatus.EMERGING


def shown_status(
    pattern: Pattern, now: datetime, fade_after: timedelta
) -> PatternStatus:
    """Work out the status to show for a Pattern between Conversation ends.

    A Pattern's stored status is set when one of the User's Conversations
    ends, so a User who has gone quiet still sees it fade on time.

    Args:
        pattern: The Pattern as stored.
        now: The current time.
        fade_after: How long without new support before it is Faded.

    Returns:
        Faded when its newest supporting Observation is older than
        `fade_after`; else its stored status.
    """
    if pattern.last_observed_at < now - fade_after:
        return PatternStatus.FADED
    return pattern.status


def with_status_from_evidence(
    pattern: Pattern,
    supporting: Sequence[SupportingObservation],
    now: datetime,
    fade_after: timedelta,
) -> Pattern:
    """Give a Pattern the status and observed times its evidence says it has.

    Args:
        pattern: The Pattern as stored.
        supporting: The Observations that support it.
        now: The current time.
        fade_after: How long without new support before it is Faded.

    Returns:
        The Pattern with its status and first and last observed times
        worked out again; `updated_at` is `now` if any of them changed,
        else the Pattern is returned as it was.
    """
    times = [observation.occurred_at for observation in supporting]
    changed = replace(
        pattern,
        status=pattern_status(supporting, now, fade_after),
        first_observed_at=min(times, default=pattern.first_observed_at),
        last_observed_at=max(times, default=pattern.last_observed_at),
    )
    return pattern if changed == pattern else replace(changed, updated_at=now)


def read_pattern_answer(answer: str) -> PatternAnswer | None:
    """Read the Pattern model's JSON answer.

    Text around the JSON object, such as a code fence, is ignored.

    Args:
        answer: The model's answer.

    Returns:
        The links and new Patterns it wrote; None if it can't be read.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    links, new_patterns = parsed.get("links", []), parsed.get("new_patterns", [])
    if not isinstance(links, list) or not isinstance(new_patterns, list):
        return None
    return PatternAnswer(links=links, new_patterns=new_patterns)


def read_number(entry: dict[str, Any], key: str) -> int | None:
    """Read a whole number from one entry a model wrote.

    Args:
        entry: The entry, as the model wrote it.
        key: The field's name.

    Returns:
        The number, or None if it is missing or not a whole number.
    """
    value = entry.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        return None
    return value


def plan_links(
    links: list[Any],
    shown: ShownObservations,
    patterns_by_number: dict[int, Pattern],
    already_linked: set[tuple[UUID, UUID]],
    now: datetime,
) -> list[PatternEvidence]:
    """Turn the links the model wrote into evidence that is safe to save.

    A link is skipped when it names an unknown Observation or Pattern, has
    an unknown stance or no reasoning, or links a pair that is linked
    already.

    Args:
        links: The links, as the model wrote them.
        shown: The Observations the model was shown.
        patterns_by_number: The Patterns it was shown, by number.
        already_linked: The (Pattern, Observation) pairs linked before.
        now: When the links are made.

    Returns:
        The evidence to add.
    """
    planned: list[PatternEvidence] = []
    linked = set(already_linked)
    for link in links:
        if not isinstance(link, dict):
            continue
        observation = shown.by_number.get(read_number(link, "observation") or 0)
        pattern = patterns_by_number.get(read_number(link, "pattern") or 0)
        stance, reasoning = link.get("stance"), read_text(link, "reasoning")
        if (
            observation is None
            or pattern is None
            or stance not in STANCES
            or reasoning is None
            or (pattern.id, observation.id) in linked
        ):
            continue
        linked.add((pattern.id, observation.id))
        planned.append(
            PatternEvidence(
                id=uuid4(),
                pattern_id=pattern.id,
                observation_id=observation.id,
                stance=EvidenceStance(stance),
                reasoning=reasoning,
                created_at=now,
            )
        )
    return planned


def read_supporting_observations(
    entry: dict[str, Any], shown: ShownObservations
) -> dict[UUID, tuple[Observation, str]]:
    """Read the Observations a new Pattern rests on, each with its reasoning.

    Args:
        entry: The new Pattern, as the model wrote it.
        shown: The Observations the model was shown.

    Returns:
        Each known Observation it names with reasoning, once, by ID.
    """
    supporting: dict[UUID, tuple[Observation, str]] = {}
    named = entry.get("observations")
    for item in named if isinstance(named, list) else []:
        if not isinstance(item, dict):
            continue
        observation = shown.by_number.get(read_number(item, "observation") or 0)
        reasoning = read_text(item, "reasoning")
        if observation is not None and reasoning is not None:
            supporting.setdefault(observation.id, (observation, reasoning))
    return supporting


def plan_new_patterns(
    entries: list[Any], shown: ShownObservations, user_id: UUID, now: datetime
) -> PatternChanges:
    """Turn the new Patterns the model wrote into ones that are safe to save.

    A Pattern is skipped when it has no name, description, situation or
    response, when fewer than 2 known Observations support it, or when they
    are not from both the Conversation that just ended and an earlier one,
    so one story told once never makes a Pattern.

    Args:
        entries: The new Patterns, as the model wrote them.
        shown: The Observations the model was shown.
        user_id: The User whose Patterns they are.
        now: When they are written.

    Returns:
        The Patterns to start, each Emerging, and their supporting evidence.
    """
    patterns: list[Pattern] = []
    evidence: list[PatternEvidence] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        name, description = read_text(entry, "name"), read_text(entry, "description")
        situation, response = (
            read_text(entry, "situation"),
            read_text(entry, "response"),
        )
        supporting = read_supporting_observations(entry, shown)
        if (
            name is None
            or description is None
            or situation is None
            or response is None
            or len(supporting) < FEWEST_OBSERVATIONS_FOR_A_PATTERN
            or not shown.new_ids & supporting.keys()
            or not supporting.keys() - shown.new_ids
        ):
            continue
        times = [observation.occurred_at for observation, _ in supporting.values()]
        pattern = Pattern(
            id=uuid4(),
            user_id=user_id,
            name=name,
            description=description,
            situation=situation,
            response=response,
            status=PatternStatus.EMERGING,
            first_observed_at=min(times),
            last_observed_at=max(times),
            created_at=now,
            updated_at=now,
            reported_outcome=read_text(entry, "reported_outcome"),
        )
        patterns.append(pattern)
        evidence.extend(
            PatternEvidence(
                id=uuid4(),
                pattern_id=pattern.id,
                observation_id=observation.id,
                stance=EvidenceStance.SUPPORTS,
                reasoning=reasoning,
                created_at=now,
            )
            for observation, reasoning in supporting.values()
        )
    return PatternChanges(new_patterns=patterns, evidence=evidence)


def pattern_embedding_text(pattern: Pattern) -> str:
    """Write the text a Pattern is embedded from, to be found by meaning.

    Args:
        pattern: The Pattern.

    Returns:
        Its name, situation and response, e.g. "Says yes then resents it.
        Situation: ... Response: ..."
    """
    return (
        f"{pattern.name}. Situation: {pattern.situation} Response: {pattern.response}"
    )


def describe_pattern(pattern: Pattern) -> str:
    """Write a Pattern on one line, for a model.

    Args:
        pattern: The Pattern.

    Returns:
        E.g. "Says yes then resents it (emerging): ... Situation: ...
        Response: ..."
    """
    return (
        f"{pattern.name} ({pattern.status.value}): {pattern.description} "
        f"Situation: {pattern.situation} Response: {pattern.response}"
    )


def describe_patterns_to_keep(
    shown: ShownObservations,
    patterns_by_number: dict[int, Pattern],
    evidence: Sequence[PatternEvidence],
    time_zone: str | None,
) -> str:
    """Write what the Pattern model is given.

    Args:
        shown: The Observations to show, new ones first.
        patterns_by_number: The User's Patterns, by number.
        evidence: The links the shown Observations already have.
        time_zone: The User's IANA time zone, for the days.

    Returns:
        The new Observations, the earlier ones closest in meaning with the
        links they already have, and the User's Patterns.
    """
    pattern_numbers = {
        pattern.id: number for number, pattern in patterns_by_number.items()
    }
    links_by_observation: dict[UUID, list[str]] = {}
    for link in evidence:
        if link.pattern_id in pattern_numbers:
            links_by_observation.setdefault(link.observation_id, []).append(
                f"{STANCE_WORDS[link.stance]} Pattern "
                f"[{pattern_numbers[link.pattern_id]}]"
            )
    new_lines: list[str] = []
    earlier_lines: list[str] = []
    for number, observation in shown.by_number.items():
        line = (
            f"[{number}] {format_day(observation.occurred_at, time_zone)}: "
            f"{describe_observation(observation)} "
            f'Their words: "{observation.source_excerpt}"'
        )
        if links := links_by_observation.get(observation.id):
            line += f" Already linked: {', '.join(links)}."
        (new_lines if observation.id in shown.new_ids else earlier_lines).append(line)
    pattern_lines = [
        f"[{number}] {describe_pattern(pattern)}"
        for number, pattern in patterns_by_number.items()
    ]
    return (
        "New Observations, from the Conversation that just ended:\n"
        + "\n".join(new_lines)
        + "\n\nEarlier Observations closest in meaning:\n"
        + ("\n".join(earlier_lines) or "None.")
        + "\n\nTheir Patterns so far:\n"
        + ("\n".join(pattern_lines) or "None yet.")
    )


class PatternKeeper:
    """Keeps a User's Patterns when a Conversation ends.

    When the Conversation gave new Observations, one model call links them
    to the User's Patterns and may start a Pattern from at least 2 similar
    Observations. Code then sets every Pattern's status. With no new
    Observations there is no model call; statuses are still set, so a
    Pattern fades on time.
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
            repositories: Where Observations and Patterns are stored.
            chat_model: Links the Observations and records the tokens used.
            embedder: Embeds each new Pattern.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._embedder = embedder
        self._clock = clock

    def keep_from(
        self, snapshot: UserSnapshot, new_observations: Sequence[Observation]
    ) -> None:
        """Update the User's Patterns after an ended Conversation.

        Args:
            snapshot: The User whose Conversation it was.
            new_observations: The Observations the Conversation gave; with
                none, the model isn't called.

        Raises:
            Exception: Whatever the chat model or the embedder raises;
                nothing is saved then.
        """
        if new_observations:
            self._link(snapshot, new_observations)
        self._set_statuses(snapshot)

    def _link(
        self, snapshot: UserSnapshot, new_observations: Sequence[Observation]
    ) -> None:
        """Ask the model to link the new Observations, and save what is safe.

        An unreadable answer is asked again once; if it is still unreadable
        nothing changes.

        Args:
            snapshot: The User whose Conversation it was.
            new_observations: The Observations the Conversation gave.
        """
        user_id = snapshot.user.id
        new_ids = [observation.id for observation in new_observations]
        earlier = self._repositories.observations.list_closest_earlier(
            user_id,
            new_ids,
            limit_each=CLOSEST_EARLIER_PER_OBSERVATION,
            limit=MOST_EARLIER_OBSERVATIONS,
        )
        shown = ShownObservations(
            by_number=dict(enumerate([*new_observations, *earlier], start=1)),
            new_ids=frozenset(new_ids),
        )
        patterns = self._repositories.patterns
        patterns_by_number = dict(enumerate(patterns.list_for_user(user_id), start=1))
        evidence = patterns.list_evidence_for(
            [observation.id for observation in shown.by_number.values()]
        )
        answer = self._ask(
            snapshot,
            describe_patterns_to_keep(
                shown, patterns_by_number, evidence, snapshot.user.time_zone
            ),
        )
        if answer is None:
            logger.warning("The Pattern step gave no readable answer")
            return
        now = self._clock.now()
        links = plan_links(
            answer.links,
            shown,
            patterns_by_number,
            {(link.pattern_id, link.observation_id) for link in evidence},
            now,
        )
        changes = plan_new_patterns(answer.new_patterns, shown, user_id, now)
        if not links and not changes.new_patterns:
            return
        embeddings = (
            self._embedder.embed_passages(
                [pattern_embedding_text(pattern) for pattern in changes.new_patterns]
            )
            if changes.new_patterns
            else []
        )
        patterns.save_changes(
            added=[
                PatternToSave(pattern=pattern, embedding=embedding)
                for pattern, embedding in zip(
                    changes.new_patterns, embeddings, strict=True
                )
            ],
            evidence=[*links, *changes.evidence],
        )

    def _set_statuses(self, snapshot: UserSnapshot) -> None:
        """Set each of the User's Patterns' status from its supporting evidence.

        Args:
            snapshot: The User whose Patterns they are.
        """
        user_id = snapshot.user.id
        patterns = self._repositories.patterns
        supporting_by_pattern: dict[UUID, list[SupportingObservation]] = {}
        for observation in patterns.list_supporting(user_id):
            supporting_by_pattern.setdefault(observation.pattern_id, []).append(
                observation
            )
        now, fade_after = self._clock.now(), snapshot.settings.get(PATTERN_FADE)
        changed = [
            updated
            for pattern in patterns.list_for_user(user_id)
            if (
                updated := with_status_from_evidence(
                    pattern, supporting_by_pattern.get(pattern.id, []), now, fade_after
                )
            )
            != pattern
        ]
        if changed:
            patterns.update_statuses(changed)

    def _ask(self, snapshot: UserSnapshot, description: str) -> PatternAnswer | None:
        """Ask the model about the Observations, once more if it can't be read.

        Args:
            snapshot: The User whose Conversation it was.
            description: The Observations and Patterns, as the model reads
                them.

        Returns:
            Its answer, or None if both answers were unreadable.
        """
        settings = snapshot.settings
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.PATTERNS,
                model=settings.get(PATTERN_MODEL),
                thinking=thinking_to_use(settings, PATTERN_MODEL, PATTERN_THINKING),
                instructions=settings.get(PATTERN_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
            pattern_answer = read_pattern_answer(answer)
            if pattern_answer is not None:
                return pattern_answer
        return None
