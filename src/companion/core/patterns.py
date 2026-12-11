import json
import logging
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from companion.core.leads import (
    LeadOutcome,
    OpenLead,
    lead_curiosity_after,
    moment_parts,
    open_leads,
)
from companion.core.life_threads import read_text
from companion.core.memory_retrieval import format_day
from companion.core.models import (
    ChatLine,
    ChatRole,
    Curiosity,
    CuriosityChanges,
    CuriosityState,
    EvidenceStance,
    ModelStep,
    Observation,
    OccasionFacts,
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
FEWEST_OCCASIONS_FOR_A_PATTERN = 2
FEWEST_OBSERVATIONS_FOR_ESTABLISHED = 4
FEWEST_OCCASIONS_FOR_ESTABLISHED = 2
CLOSEST_EARLIER_PER_OBSERVATION = 3
MOST_EARLIER_OBSERVATIONS = 12
STANCES = {stance.value for stance in EvidenceStance}
LEADS_HEADER = (
    "Their open Leads (a moment they shared; Zeph is looking for one more "
    "separate time it happened):"
)
LEAD_OCCASION_REASONING = "An Occasion of the Lead it was found for."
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
        same_occasions: The new Observations it says tell a moment another
            Observation told, as the model wrote them; each is checked
            before it is used.
        leads: The Observations it says are Occasions of each open Lead,
            as the model wrote them; each is checked before it is used.
    """

    links: list[Any]
    new_patterns: list[Any]
    same_occasions: list[Any]
    leads: list[Any]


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


def occasion_facts(
    observation: Observation, same_as: UUID | None = None
) -> OccasionFacts:
    """Take what counting Occasions needs from an Observation.

    Args:
        observation: The Observation.
        same_as: The Observation whose moment it tells again, when the
            Pattern step just said so; None keeps the stored one.

    Returns:
        Its Occasion facts.
    """
    return OccasionFacts(
        observation_id=observation.id,
        occurred_at=observation.occurred_at,
        occasion=observation.occasion,
        occasion_judged=observation.occasion_judged,
        conversation_id=observation.conversation_id,
        same_occasion_as=same_as or observation.same_occasion_as,
    )


def counts_as_occasion(observation: OccasionFacts) -> bool:
    """Say whether an Observation tells an Occasion.

    Args:
        observation: The Observation.

    Returns:
        True when it has an Occasion, or was never judged for one (kept
        before Occasions); False for a belief or a vague line.
    """
    return observation.occasion is not None or not observation.occasion_judged


def count_occasions(observations: Sequence[OccasionFacts]) -> int:
    """Count the separate Occasions some Observations tell.

    An Observation telling the moment another one told (as the Pattern
    step said) is the same Occasion. One never judged for an Occasion (kept
    before Occasions) is one Occasion per Conversation, or per day when its
    Conversation isn't known. A belief or a vague line is none. Wording is
    never compared.

    Args:
        observations: The Observations, e.g. the ones supporting a Pattern.

    Returns:
        How many separate Occasions they tell.
    """
    telling = [item for item in observations if counts_as_occasion(item)]
    joined_to = {item.observation_id: item.observation_id for item in telling}

    def occasion_of(observation_id: UUID) -> UUID:
        """Find the Observation that stands for an Observation's Occasion.

        Args:
            observation_id: The Observation.

        Returns:
            The first Observation of its group.
        """
        while joined_to[observation_id] != observation_id:
            observation_id = joined_to[observation_id]
        return observation_id

    def join(first: UUID, second: UUID) -> None:
        """Put two Observations' groups together, as one Occasion.

        Args:
            first: One Observation.
            second: The other.
        """
        joined_to[occasion_of(first)] = occasion_of(second)

    first_by_conversation: dict[UUID | date, UUID] = {}
    for item in telling:
        if item.same_occasion_as in joined_to:
            join(item.observation_id, item.same_occasion_as)
        if not item.occasion_judged:
            conversation = item.conversation_id or item.occurred_at.date()
            first = first_by_conversation.setdefault(conversation, item.observation_id)
            join(item.observation_id, first)
    return len({occasion_of(item.observation_id) for item in telling})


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
        Observations from at least 2 separate Occasions; else Emerging.
    """
    told = [item.observation for item in supporting]
    if told:
        newest = max(observation.occurred_at for observation in told)
        if newest < now - fade_after:
            return PatternStatus.FADED
    if (
        len(told) >= FEWEST_OBSERVATIONS_FOR_ESTABLISHED
        and count_occasions(told) >= FEWEST_OCCASIONS_FOR_ESTABLISHED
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
    times = [item.observation.occurred_at for item in supporting]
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
        The links, new Patterns, same moments and Leads' Occasions it
        wrote; None if it can't be read.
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
    same_occasions, leads = parsed.get("same_occasions", []), parsed.get("leads", [])
    if not all(
        isinstance(item, list) for item in (links, new_patterns, same_occasions, leads)
    ):
        return None
    return PatternAnswer(
        links=links,
        new_patterns=new_patterns,
        same_occasions=same_occasions,
        leads=leads,
    )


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


def plan_same_occasions(
    entries: list[Any], shown: ShownObservations
) -> dict[UUID, UUID]:
    """Turn the same moments the model wrote into ones that are safe to save.

    An entry is skipped unless it names a new Observation and another
    shown Observation whose moment it tells again.

    Args:
        entries: The same moments, as the model wrote them.
        shown: The Observations the model was shown.

    Returns:
        Each new Observation's ID, with the ID of the one whose moment it
        tells again; the first entry for an Observation wins.
    """
    planned: dict[UUID, UUID] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        observation = shown.by_number.get(read_number(entry, "observation") or 0)
        same_as = shown.by_number.get(read_number(entry, "same_as") or 0)
        if (
            observation is None
            or same_as is None
            or observation.id == same_as.id
            or observation.id not in shown.new_ids
        ):
            continue
        planned.setdefault(observation.id, same_as.id)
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
    entries: list[Any],
    shown: ShownObservations,
    same_occasions: Mapping[UUID, UUID],
    user_id: UUID,
    now: datetime,
) -> PatternChanges:
    """Turn the new Patterns the model wrote into ones that are safe to save.

    A Pattern is skipped when it has no name, description, situation or
    response, when fewer than 2 known Observations support it, or when
    they tell fewer than 2 separate Occasions, so one moment told once (or
    twice) never makes a Pattern. The Occasions may be from any
    Conversations, one included.

    Args:
        entries: The new Patterns, as the model wrote them.
        shown: The Observations the model was shown.
        same_occasions: The new Observations the model said tell a moment
            again, with the Observation that told it, by ID.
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
            or count_occasions(
                [
                    occasion_facts(observation, same_occasions.get(observation.id))
                    for observation, _ in supporting.values()
                ]
            )
            < FEWEST_OCCASIONS_FOR_A_PATTERN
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


def name_from_response(response: str) -> str:
    """Write a Pattern's name from a Lead's response, when the model gave none.

    Args:
        response: The response part of the Lead's moment.

    Returns:
        The response, starting with a capital letter.
    """
    return response[:1].upper() + response[1:]


def plan_lead_patterns(
    entries: list[Any],
    leads_by_number: Mapping[int, OpenLead],
    shown: ShownObservations,
    same_occasions: Mapping[UUID, UUID],
    user_id: UUID,
    now: datetime,
    stored_patterns: Sequence[Pattern] = (),
) -> list[LeadOutcome]:
    """Count each open Lead's Occasions and make its Pattern once it has 2.

    A Lead's Observations are the ones found for it before that are still
    kept, and the shown ones the model names now. Code counts their
    separate Occasions (`count_occasions`), so a belief, a vague line or a
    moment told twice never makes the second one. With 2 or more, the
    Pattern is made from the Lead's own situation → response, whatever
    links its Observations have to other Patterns.

    Args:
        entries: The Leads' Occasions, as the model wrote them.
        leads_by_number: The open Leads it was shown, by number.
        shown: The Observations it was shown, a Lead's earlier ones
            included.
        same_occasions: The new Observations the model said tell a moment
            again, with the Observation that told it, by ID.
        user_id: The User whose Leads they are.
        now: When the Patterns are written.
        stored_patterns: The User's Patterns so far. One already made
            from the same Lead (the same situation and response, e.g. when
            an earlier Conversation end saved the Pattern and then failed
            before it closed the Lead) is the Lead's Pattern: no second
            one is made. Nor is one made for a second open Lead resting on
            exactly the Observations of a Lead before it: both Leads share
            the one Pattern.

    Returns:
        One outcome per open Lead, in their order: its Observations so
        far, and its Pattern (Emerging, marked as made from a Lead) when
        they tell at least 2 separate Occasions. The first entry for a
        Lead wins; an entry for an unknown Lead is skipped.
    """
    made_before = {
        (pattern.situation, pattern.response): pattern
        for pattern in stored_patterns
        if pattern.from_lead
    }
    made_now: dict[frozenset[UUID], Pattern] = {}
    shown_by_id = {
        observation.id: observation for observation in shown.by_number.values()
    }
    entry_by_lead: dict[int, dict[str, Any]] = {}
    for entry in entries:
        if isinstance(entry, dict):
            entry_by_lead.setdefault(read_number(entry, "lead") or 0, entry)
    outcomes: list[LeadOutcome] = []
    for number, lead in leads_by_number.items():
        entry = entry_by_lead.get(number, {})
        found = {
            observation_id: (shown_by_id[observation_id], LEAD_OCCASION_REASONING)
            for observation_id in lead.occasion_ids
            if observation_id in shown_by_id
        }
        for observation_id, named in read_supporting_observations(entry, shown).items():
            found.setdefault(observation_id, named)
        occasions = count_occasions(
            [
                occasion_facts(observation, same_occasions.get(observation.id))
                for observation, _ in found.values()
            ]
        )
        if occasions < FEWEST_OCCASIONS_FOR_A_PATTERN:
            outcomes.append(LeadOutcome(lead=lead, observations=found))
            continue
        situation, response = moment_parts(lead.moment)
        times = [observation.occurred_at for observation, _ in found.values()]
        shared = made_now.get(frozenset(found))
        pattern = (
            shared
            or made_before.get((situation, response))
            or Pattern(
                id=uuid4(),
                user_id=user_id,
                name=read_text(entry, "name") or name_from_response(response),
                description=read_text(entry, "description") or lead.moment,
                situation=situation,
                response=response,
                status=PatternStatus.EMERGING,
                first_observed_at=min(times),
                last_observed_at=max(times),
                created_at=now,
                updated_at=now,
                from_lead=True,
            )
        )
        made_now[frozenset(found)] = pattern
        outcomes.append(LeadOutcome(lead=lead, observations=found, pattern=pattern))
    return outcomes


def lead_pattern_changes(
    outcomes: Sequence[LeadOutcome],
    now: datetime,
    stored_pattern_ids: Collection[UUID] = (),
) -> PatternChanges:
    """List the Patterns made from Leads, with their supporting evidence.

    Args:
        outcomes: What the Pattern step found for each open Lead.
        now: When the evidence links are made.
        stored_pattern_ids: The Patterns stored already; a Lead's Pattern
            among them is not added again, only given its evidence.

    Returns:
        Each Lead's new Pattern, once, and for every Lead's Pattern each
        Observation found for the Lead as supporting evidence.
    """
    patterns: list[Pattern] = []
    evidence: list[PatternEvidence] = []
    listed: set[UUID] = set()
    for outcome in outcomes:
        if outcome.pattern is None or outcome.pattern.id in listed:
            continue
        listed.add(outcome.pattern.id)
        if outcome.pattern.id not in stored_pattern_ids:
            patterns.append(outcome.pattern)
        evidence.extend(
            PatternEvidence(
                id=uuid4(),
                pattern_id=outcome.pattern.id,
                observation_id=observation.id,
                stance=EvidenceStance.SUPPORTS,
                reasoning=reasoning,
                created_at=now,
            )
            for observation, reasoning in outcome.observations.values()
        )
    return PatternChanges(new_patterns=patterns, evidence=evidence)


def without_patterns_a_lead_made(
    changes: PatternChanges, from_leads: PatternChanges
) -> PatternChanges:
    """Drop the model's new Patterns that only repeat a Lead's Pattern.

    Args:
        changes: The new Patterns the model wrote, with their evidence.
        from_leads: The Patterns code made from Leads, with their evidence.

    Returns:
        The model's Patterns without any that rests only on Observations a
        Lead's Pattern already rests on, and without its evidence.
    """
    lead_observation_ids = {link.observation_id for link in from_leads.evidence}
    repeated = {
        pattern.id
        for pattern in changes.new_patterns
        if all(
            link.observation_id in lead_observation_ids
            for link in changes.evidence
            if link.pattern_id == pattern.id
        )
    }
    return PatternChanges(
        new_patterns=[
            pattern for pattern in changes.new_patterns if pattern.id not in repeated
        ],
        evidence=[link for link in changes.evidence if link.pattern_id not in repeated],
    )


def lead_curiosity_changes(outcomes: Sequence[LeadOutcome]) -> CuriosityChanges:
    """List the Lead Curiosities to bring up to date after the Pattern step.

    Args:
        outcomes: What the Pattern step found for each open Lead.

    Returns:
        Each Lead's Curiosity as `lead_curiosity_after` leaves it, when
        that differs from how it is stored: a waiting one as an update, a
        raised one as judged.
    """
    changed: list[Curiosity] = []
    for outcome in outcomes:
        after = lead_curiosity_after(outcome)
        if after is not None and after != outcome.lead.curiosity:
            changed.append(after)
    was_raised = {
        outcome.lead.curiosity.id
        for outcome in outcomes
        if outcome.lead.curiosity is not None
        and outcome.lead.curiosity.state == CuriosityState.RAISED
    }
    return CuriosityChanges(
        added=[],
        updated=[item for item in changed if item.id not in was_raised],
        reactions={},
        judged=[item for item in changed if item.id in was_raised],
    )


def describe_open_leads(
    leads_by_number: Mapping[int, OpenLead], observation_numbers: Mapping[UUID, int]
) -> str:
    """Write the open Leads, for the Pattern model.

    Args:
        leads_by_number: The open Leads, by number.
        observation_numbers: The shown Observations' numbers, by ID.

    Returns:
        The header and one line per Lead with the Observations found for
        it before, e.g. "[1] when she needed support, her daughter and
        twin weren't there → she is giving up on them. Found so far: [3].",
        after a blank line; "" with no open Lead.
    """
    if not leads_by_number:
        return ""
    lines: list[str] = []
    for number, lead in leads_by_number.items():
        found = [
            f"[{observation_numbers[observation_id]}]"
            for observation_id in lead.occasion_ids
            if observation_id in observation_numbers
        ]
        lines.append(
            f"[{number}] {lead.moment}. Found so far: {', '.join(found) or 'none'}."
        )
    return f"\n\n{LEADS_HEADER}\n" + "\n".join(lines)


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


def describe_occasion(
    observation: Observation, observation_numbers: Mapping[UUID, int]
) -> str:
    """Write an Observation's Occasion, for the Pattern model.

    Args:
        observation: The Observation.
        observation_numbers: The shown Observations' numbers, by ID.

    Returns:
        E.g. "Occasion: when she was sick in March. Same moment as [3].";
        a belief or a vague line has none, and one kept before Occasions
        were noted says so.
    """
    if observation.occasion is not None:
        described = f"Occasion: {observation.occasion}."
    elif observation.occasion_judged:
        described = "Occasion: none (a belief or a vague line)."
    else:
        described = "Occasion: not noted (kept before Occasions were)."
    same_as = observation.same_occasion_as
    if same_as is not None and same_as in observation_numbers:
        described += f" Same moment as [{observation_numbers[same_as]}]."
    return described


def describe_patterns_to_keep(
    shown: ShownObservations,
    patterns_by_number: dict[int, Pattern],
    evidence: Sequence[PatternEvidence],
    time_zone: str | None,
    leads_by_number: Mapping[int, OpenLead] | None = None,
) -> str:
    """Write what the Pattern model is given.

    Args:
        shown: The Observations to show, new ones first.
        patterns_by_number: The User's Patterns, by number.
        evidence: The links the shown Observations already have.
        time_zone: The User's IANA time zone, for the days.
        leads_by_number: The User's open Leads, by number; None for none.

    Returns:
        The new Observations, the earlier ones closest in meaning with the
        links they already have, the User's Patterns and their open Leads.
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
    observation_numbers = {
        observation.id: number for number, observation in shown.by_number.items()
    }
    for number, observation in shown.by_number.items():
        line = (
            f"[{number}] {format_day(observation.occurred_at, time_zone)}: "
            f"{describe_observation(observation)} "
            f'Their words: "{observation.source_excerpt}" '
            f"{describe_occasion(observation, observation_numbers)}"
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
        + describe_open_leads(leads_by_number or {}, observation_numbers)
    )


class PatternKeeper:
    """Keeps a User's Patterns when a Conversation ends.

    When the Conversation gave new Observations, one model call links them
    to the User's Patterns, says which tell a moment told before, and may
    start a Pattern from Observations of at least 2 separate Occasions,
    from any Conversations. Code then sets every Pattern's status. With no new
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
        self,
        snapshot: UserSnapshot,
        new_observations: Sequence[Observation],
        conversation_id: UUID | None = None,
    ) -> list[LeadOutcome]:
        """Update the User's Patterns after an ended Conversation.

        Args:
            snapshot: The User whose Conversation it was.
            new_observations: The Observations the Conversation gave; with
                none, the model isn't called.
            conversation_id: The ended Conversation, whose open Leads the
                model is shown; None shows it no Leads (a backfill).

        Returns:
            What the step found for each open Lead. When the model wasn't
            called or gave no readable answer, each open Lead with only
            what was found for it before, so code's count of Occasions
            still decides whether the Lead is kept.

        Raises:
            Exception: Whatever the chat model or the embedder raises;
                nothing is saved then.
        """
        outcomes = (
            self._link(snapshot, new_observations, conversation_id)
            if new_observations
            else self._leads_with_nothing_new(snapshot.user.id, conversation_id)
        )
        self._set_statuses(snapshot)
        return outcomes

    def _leads_with_nothing_new(
        self, user_id: UUID, conversation_id: UUID | None
    ) -> list[LeadOutcome]:
        """Say where the open Leads stand when the model found nothing for them.

        Args:
            user_id: The User whose Conversation ended.
            conversation_id: The ended Conversation; None for a backfill.

        Returns:
            One outcome per open Lead, with the Observations found for it
            at earlier Conversation ends and no Pattern. Nothing is saved.
        """
        leads = self._open_leads(user_id, conversation_id)
        return [
            LeadOutcome(
                lead=lead,
                observations={
                    observation.id: (observation, LEAD_OCCASION_REASONING)
                    for observation in self._found_before([lead], set())
                },
            )
            for lead in leads
        ]

    def _link(
        self,
        snapshot: UserSnapshot,
        new_observations: Sequence[Observation],
        conversation_id: UUID | None,
    ) -> list[LeadOutcome]:
        """Ask the model to link the new Observations, and save what is safe.

        An unreadable answer is asked again once; if it is still unreadable
        nothing changes. A Lead whose Observations tell 2 separate
        Occasions becomes a Pattern, and its Lead Curiosity is closed as
        learned; with fewer, its Lead Curiosity keeps what was found.

        Args:
            snapshot: The User whose Conversation it was.
            new_observations: The Observations the Conversation gave.
            conversation_id: The ended Conversation; None for a backfill.

        Returns:
            What was found for each open Lead.
        """
        user_id = snapshot.user.id
        new_ids = [observation.id for observation in new_observations]
        earlier = self._repositories.observations.list_closest_earlier(
            user_id,
            new_ids,
            limit_each=CLOSEST_EARLIER_PER_OBSERVATION,
            limit=MOST_EARLIER_OBSERVATIONS,
        )
        leads_by_number = dict(
            enumerate(self._open_leads(user_id, conversation_id), start=1)
        )
        found_before = self._found_before(
            leads_by_number.values(),
            {observation.id for observation in [*new_observations, *earlier]},
        )
        shown = ShownObservations(
            by_number=dict(
                enumerate([*new_observations, *earlier, *found_before], start=1)
            ),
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
                shown,
                patterns_by_number,
                evidence,
                snapshot.user.time_zone,
                leads_by_number,
            ),
        )
        if answer is None:
            logger.warning("The Pattern step gave no readable answer")
            return self._leads_with_nothing_new(user_id, conversation_id)
        now = self._clock.now()
        links = plan_links(
            answer.links,
            shown,
            patterns_by_number,
            {(link.pattern_id, link.observation_id) for link in evidence},
            now,
        )
        same_occasions = plan_same_occasions(answer.same_occasions, shown)
        if same_occasions:
            self._repositories.observations.mark_same_occasions(same_occasions)
        stored_patterns = list(patterns_by_number.values())
        outcomes = plan_lead_patterns(
            answer.leads,
            leads_by_number,
            shown,
            same_occasions,
            user_id,
            now,
            stored_patterns,
        )
        from_leads = lead_pattern_changes(
            outcomes, now, {pattern.id for pattern in stored_patterns}
        )
        from_model = without_patterns_a_lead_made(
            plan_new_patterns(answer.new_patterns, shown, same_occasions, user_id, now),
            from_leads,
        )
        new_patterns = [*from_leads.new_patterns, *from_model.new_patterns]
        if links or new_patterns:
            embeddings = (
                self._embedder.embed_passages(
                    [pattern_embedding_text(pattern) for pattern in new_patterns]
                )
                if new_patterns
                else []
            )
            patterns.save_changes(
                added=[
                    PatternToSave(pattern=pattern, embedding=embedding)
                    for pattern, embedding in zip(new_patterns, embeddings, strict=True)
                ],
                evidence=[*links, *from_leads.evidence, *from_model.evidence],
            )
        if from_leads.new_patterns:
            logger.info(
                "Made %d Pattern(s) from a Lead for User %s",
                len(from_leads.new_patterns),
                user_id,
            )
        self._repositories.curiosities.save_changes(lead_curiosity_changes(outcomes))
        return outcomes

    def _open_leads(
        self, user_id: UUID, conversation_id: UUID | None
    ) -> list[OpenLead]:
        """Find the Leads the model looks for Occasions of.

        Args:
            user_id: The User whose Conversation ended.
            conversation_id: The ended Conversation; None for a backfill.

        Returns:
            The User's open Leads (`open_leads`); none for a backfill.
        """
        if conversation_id is None:
            return []
        curiosities = self._repositories.curiosities
        by_id = {
            curiosity.id: curiosity
            for curiosity in [
                *curiosities.list_waiting(user_id),
                *curiosities.list_raised_in(conversation_id),
            ]
        }
        return open_leads(
            self._repositories.casual_plans.list_for_conversation(conversation_id),
            list(by_id.values()),
        )

    def _found_before(
        self, leads: Iterable[OpenLead], shown_ids: set[UUID]
    ) -> list[Observation]:
        """Load the Observations found for the open Leads at earlier ends.

        Args:
            leads: The open Leads.
            shown_ids: The Observations the model is shown already.

        Returns:
            Those still kept and not shown yet, each once, so the model
            can say a new Observation tells the same moment again.
        """
        wanted = dict.fromkeys(
            observation_id
            for lead in leads
            for observation_id in lead.occasion_ids
            if observation_id not in shown_ids
        )
        found = [
            self._repositories.observations.get(observation_id)
            for observation_id in wanted
        ]
        return [observation for observation in found if observation is not None]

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
