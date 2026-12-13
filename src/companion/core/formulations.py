import json
import logging
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from companion.core.formulation_rules import (
    EvidenceCounts,
    FormulationLimits,
    FormulationWork,
    admit,
    count_evidence,
    count_evidence_by_formulation,
    hypothesis_with_scope,
    is_open,
    limits_from,
    list_work,
    pick_work,
    plan_statuses,
    shows_newer_knowledge,
    strength_of,
)
from companion.core.gap_notes import describe_gap_notes_for
from companion.core.journey_evidence import WITH_CONTEXT
from companion.core.journey_rules import (
    missing_understand_journeys,
    plain_name_from,
    plain_name_of,
)
from companion.core.knowledge_retrieval import format_knowledge_entry, fuse_rankings
from companion.core.life_threads import describe_thread, read_text
from companion.core.memory_retrieval import format_calendar_day, format_day
from companion.core.models import (
    ChatLine,
    ChatRole,
    DaySummary,
    EvidenceStance,
    Formulation,
    FormulationChanges,
    FormulationEvidence,
    FormulationStatus,
    KnowledgeEntry,
    KnowledgeType,
    LifeThread,
    MemoryCategory,
    MemoryItem,
    ModelStep,
    Pattern,
    PatternObservation,
    Tier,
    UserSnapshot,
)
from companion.core.observations import describe_observation
from companion.core.past_day import PastDayTool
from companion.core.patterns import STANCE_WORDS, STANCES, describe_pattern, read_number
from companion.core.platform_settings import (
    FORMULATION_CALLS_PER_CONVERSATION_END,
    FORMULATION_KNOWLEDGE_ENTRIES,
    FORMULATION_MODEL,
    FORMULATION_PROMPT,
    FORMULATION_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

FORMULATION_KNOWLEDGE_TYPES = (KnowledgeType.CONSTRUCT, KnowledgeType.MECHANISM)
MOST_OBSERVATIONS_SHOWN = 20
MOST_LINES_PER_LIST = 5
CLOSEST_LIFE_THREADS = 5
CLOSEST_DAY_SUMMARIES = 5
MOST_GAP_NOTES_SHOWN = 10
GAP_NOTES_ON_FORMULATION = (
    "Gap notes on this Formulation: their words in casual chat that filled its "
    f"missing evidence or exploration questions, {WITH_CONTEXT}"
)
REVISE_SECTION = (
    "They said this possible reason doesn't fit as it stands. Rewrite the "
    "Formulation to update so it fits what they said. Keep its knowledge "
    "entry if that still explains it, and change only what doesn't fit; link "
    "another entry only if a different explanation fits better. What they "
    "said, in their own words, with what it shows and the exchange it was "
    "said in:"
)
NOT_ASSESSED_REASONING = "The Formulation step gave no assessment of it."
SCOPE_NOT_WRITTEN = "not written yet"
OPEN_ELSEWHERE_HEADING = (
    "Their open Formulations of other Patterns, numbered (add to one with the "
    "same theme and scope instead of writing a new one):"
)
STATUS_WORDS = {
    FormulationStatus.HYPOTHESISED: "hypothesised, not shared yet",
    FormulationStatus.EXPLORING: "shared, being explored",
    FormulationStatus.SUPPORTED_AND_RELEVANT: "supported, they recognised it",
    FormulationStatus.SET_ASIDE: "set aside",
}


@dataclass(frozen=True)
class FormulationAnswer:
    """What the Formulation model said in one call.

    Attributes:
        formulation: The Formulation it wrote or updated, as the model
            wrote it; None when it says no knowledge entry fits.
        competing: The strong competing explanations, as the model wrote
            them; each is checked before it is used.
        adds_to: The number of the open Formulation of another Pattern it
            says has the same theme and scope, to add to instead of making
            a new one; None when it names none.
    """

    formulation: dict[str, Any] | None
    competing: list[Any]
    adds_to: int | None = None


@dataclass(frozen=True)
class Proposal:
    """One Formulation as the model wrote it, read but not yet checked.

    Attributes:
        knowledge: The knowledge entry it links; None if it named none.
        names_unshown_knowledge: Whether it named an entry it wasn't shown.
        hypothesis: Why the Pattern might happen; None if not given.
        plain_name: Its short name in the User's terms; None if not given.
        scope: Where in the User's life it applies; None if not given.
        reasoning: How the evidence and knowledge lead there; None if not
            given.
        missing_evidence: What isn't known yet.
        exploration_questions: What Zeph could ask.
        assessments: Its stance and reasoning on each shown Observation it
            assessed, by Observation ID.
    """

    knowledge: KnowledgeEntry | None
    names_unshown_knowledge: bool
    hypothesis: str | None
    plain_name: str | None
    scope: str | None
    reasoning: str | None
    missing_evidence: tuple[str, ...]
    exploration_questions: tuple[str, ...]
    assessments: dict[UUID, tuple[EvidenceStance, str]]


@dataclass(frozen=True)
class RememberedFacts:
    """A User's Memory Items, read once for all of a run's Formulation calls.

    Attributes:
        memory_items: Their Memory Items.
        categories: Every Memory Category, to name each item's.
    """

    memory_items: Sequence[MemoryItem]
    categories: Sequence[MemoryCategory]


@dataclass(frozen=True)
class PersonalEvidence:
    """What Zeph knows about a User beyond a Pattern's own Observations.

    Attributes:
        memory_items: Their Memory Items.
        categories: Every Memory Category, to name each item's.
        life_threads: Their Life Threads closest in meaning to the Pattern.
        day_summaries: Their Day Summaries closest in meaning to it.
    """

    memory_items: Sequence[MemoryItem]
    categories: Sequence[MemoryCategory]
    life_threads: Sequence[LifeThread]
    day_summaries: Sequence[DaySummary]


@dataclass(frozen=True)
class FormulationRevision:
    """A Formulation rewritten because the User said it doesn't fit.

    Attributes:
        formulation: The same Formulation rewritten, or a new one.
        evidence: The evidence links to add to it.
        same_knowledge: Whether it keeps the same knowledge entry, so the
            same Formulation was rewritten.
    """

    formulation: Formulation
    evidence: tuple[FormulationEvidence, ...]
    same_knowledge: bool


@dataclass(frozen=True)
class FormulationCall:
    """Everything one Formulation call is shown, and is checked against.

    Attributes:
        work: The Formulation to update, or the Pattern to explain.
        observations_by_number: The Pattern's Observations shown, by
            number.
        new_observation_ids: The shown Observations not yet assessed for
            the Formulation; all of them for a first Formulation.
        knowledge_by_number: The knowledge entries shown, by number. Only
            these may be linked.
        formulations: All of the User's Formulations.
        counts_by_id: Their evidence, added up, by Formulation ID.
        limits: The Admin-set limits.
        open_elsewhere_by_number: The User's open Formulations of other
            Patterns (or of no Pattern) shown, by number. A first
            Formulation may be added to one of these instead.
    """

    work: FormulationWork
    observations_by_number: dict[int, PatternObservation]
    new_observation_ids: frozenset[UUID]
    knowledge_by_number: dict[int, KnowledgeEntry]
    formulations: Sequence[Formulation]
    counts_by_id: Mapping[UUID, EvidenceCounts]
    limits: FormulationLimits
    open_elsewhere_by_number: Mapping[int, Formulation] = field(default_factory=dict)


def read_formulation_answer(answer: str) -> FormulationAnswer | None:
    """Read the Formulation model's JSON answer.

    Text around the JSON object, such as a code fence, is ignored.

    Args:
        answer: The model's answer.

    Returns:
        The Formulation, the competing explanations and the Formulation to
        add to it wrote; None if it can't be read.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict) or "formulation" not in parsed:
        return None
    formulation, competing = parsed["formulation"], parsed.get("competing", [])
    if formulation is not None and not isinstance(formulation, dict):
        return None
    if not isinstance(competing, list):
        return None
    return FormulationAnswer(
        formulation=formulation,
        competing=competing,
        adds_to=read_number(parsed, "adds_to"),
    )


def read_text_list(entry: dict[str, Any], key: str) -> tuple[str, ...]:
    """Read a short list of texts from one entry a model wrote.

    Args:
        entry: The entry, as the model wrote it.
        key: The field's name.

    Returns:
        Its non-empty texts, at most 5; none if it isn't a list.
    """
    values = entry.get(key)
    if not isinstance(values, list):
        return ()
    texts = [value.strip() for value in values if isinstance(value, str)]
    return tuple(text for text in texts if text)[:MOST_LINES_PER_LIST]


def read_assessments(
    entry: dict[str, Any], observations_by_number: Mapping[int, PatternObservation]
) -> dict[UUID, tuple[EvidenceStance, str]]:
    """Read the model's assessment of each Observation it was shown.

    An assessment is skipped when it names an unknown Observation, has an
    unknown stance or no reasoning. The first one of an Observation counts.

    Args:
        entry: The Formulation, as the model wrote it.
        observations_by_number: The Observations it was shown, by number.

    Returns:
        Each assessed Observation's stance and reasoning, by Observation
        ID.
    """
    assessments: dict[UUID, tuple[EvidenceStance, str]] = {}
    evidence = entry.get("evidence")
    for item in evidence if isinstance(evidence, list) else []:
        if not isinstance(item, dict):
            continue
        shown = observations_by_number.get(read_number(item, "observation") or 0)
        stance, reasoning = item.get("stance"), read_text(item, "reasoning")
        if shown is None or stance not in STANCES or reasoning is None:
            continue
        assessments.setdefault(
            shown.observation.id, (EvidenceStance(stance), reasoning)
        )
    return assessments


def read_proposal(
    entry: dict[str, Any],
    knowledge_by_number: Mapping[int, KnowledgeEntry],
    observations_by_number: Mapping[int, PatternObservation],
) -> Proposal:
    """Read one Formulation the model wrote.

    Args:
        entry: The Formulation, as the model wrote it.
        knowledge_by_number: The knowledge entries it was shown, by number.
        observations_by_number: The Observations it was shown, by number.

    Returns:
        What it wrote; whether it named a knowledge entry it wasn't shown
        is noted, not fixed.
    """
    named = entry.get("knowledge")
    knowledge = knowledge_by_number.get(read_number(entry, "knowledge") or 0)
    return Proposal(
        knowledge=knowledge,
        names_unshown_knowledge=named is not None and knowledge is None,
        hypothesis=read_text(entry, "hypothesis"),
        plain_name=read_text(entry, "plain_name"),
        scope=read_text(entry, "scope"),
        reasoning=read_text(entry, "reasoning"),
        missing_evidence=read_text_list(entry, "missing_evidence"),
        exploration_questions=read_text_list(entry, "exploration_questions"),
        assessments=read_assessments(entry, observations_by_number),
    )


def count_assessments(
    assessments: Mapping[UUID, tuple[EvidenceStance, str]],
    observations_by_number: Mapping[int, PatternObservation],
) -> EvidenceCounts:
    """Add up the model's assessments of the Observations it was shown.

    Args:
        assessments: Each assessed Observation's stance and reasoning.
        observations_by_number: The Observations it was shown, by number.

    Returns:
        How many support and contradict, and when the newest of each was
        said.
    """
    said_at = {
        shown.observation.id: shown.observation.occurred_at
        for shown in observations_by_number.values()
    }
    return count_evidence(
        [
            (stance, said_at[observation_id])
            for observation_id, (stance, _) in assessments.items()
        ]
    )


def to_evidence(
    formulation_id: UUID,
    assessments: Mapping[UUID, tuple[EvidenceStance, str]],
    now: datetime,
) -> list[FormulationEvidence]:
    """Turn the model's assessments into evidence links for one Formulation.

    Args:
        formulation_id: The Formulation they are evidence for.
        assessments: Each assessed Observation's stance and reasoning.
        now: When the links are made.

    Returns:
        One link per assessed Observation.
    """
    return [
        FormulationEvidence(
            id=uuid4(),
            formulation_id=formulation_id,
            observation_id=observation_id,
            stance=stance,
            reasoning=reasoning,
            created_at=now,
        )
        for observation_id, (stance, reasoning) in assessments.items()
    ]


def with_unassessed_as_unclear(
    assessments: Mapping[UUID, tuple[EvidenceStance, str]],
    observation_ids: Collection[UUID],
) -> dict[UUID, tuple[EvidenceStance, str]]:
    """Give every Observation a stance, so none is asked about again.

    Args:
        assessments: The model's stance and reasoning on the Observations
            it assessed.
        observation_ids: The Observations that need a stance.

    Returns:
        Each of those Observations with the model's assessment, or unclear
        where it gave none.
    """
    return {
        observation_id: assessments.get(
            observation_id, (EvidenceStance.UNCLEAR, NOT_ASSESSED_REASONING)
        )
        for observation_id in observation_ids
    }


def plan_new_formulation(
    proposal: Proposal, pattern: Pattern, now: datetime
) -> Formulation | None:
    """Turn a Formulation the model wrote into a new one that is safe to save.

    Args:
        proposal: The Formulation, as read from the model's answer.
        pattern: The Pattern it explains.
        now: When it is written.

    Returns:
        The new Formulation, Hypothesised, named by the model or else by
        code from its hypothesis; None when it links no knowledge
        entry or one the model wasn't shown, has no hypothesis or
        reasoning, has no supporting Observation, or more Observations
        contradict it than support it.
    """
    stances = [stance for stance, _ in proposal.assessments.values()]
    supporting = stances.count(EvidenceStance.SUPPORTS)
    if (
        proposal.knowledge is None
        or proposal.hypothesis is None
        or proposal.reasoning is None
        or supporting == 0
        or stances.count(EvidenceStance.CONTRADICTS) > supporting
    ):
        return None
    return Formulation(
        id=uuid4(),
        user_id=pattern.user_id,
        pattern_id=pattern.id,
        observation_id=None,
        knowledge_version_id=proposal.knowledge.version_id,
        hypothesis=proposal.hypothesis,
        reasoning=proposal.reasoning,
        missing_evidence=proposal.missing_evidence,
        exploration_questions=proposal.exploration_questions,
        status=FormulationStatus.HYPOTHESISED,
        created_at=now,
        updated_at=now,
        plain_name=proposal.plain_name or plain_name_from(proposal.hypothesis),
        scope=proposal.scope or "",
    )


def plan_update(
    formulation: Formulation,
    proposal: Proposal | None,
    new_observation_ids: Collection[UUID],
    now: datetime,
) -> tuple[Formulation, list[FormulationEvidence]]:
    """Turn the model's update of a Formulation into changes safe to save.

    The knowledge link, hypothesis, plain name, scope and reasoning stay as
    they were where the model gave none. Only Observations not assessed before get an
    evidence link; one the model was shown and didn't assess is stored as
    unclear, so the same call isn't made again at every Conversation end.

    Args:
        formulation: The Formulation as stored.
        proposal: Its update, as read from the model's answer; None when
            the update is refused or the model said no entry fits, so the
            Formulation stays as it is.
        new_observation_ids: The shown Observations not assessed before.
        now: When the update is made.

    Returns:
        The Formulation as it should be stored, and its new evidence links.
    """
    if proposal is None:
        return formulation, to_evidence(
            formulation.id, with_unassessed_as_unclear({}, new_observation_ids), now
        )
    updated = replace(
        formulation,
        knowledge_version_id=(
            proposal.knowledge.version_id
            if proposal.knowledge is not None
            else formulation.knowledge_version_id
        ),
        hypothesis=proposal.hypothesis or formulation.hypothesis,
        plain_name=proposal.plain_name or formulation.plain_name,
        scope=proposal.scope or formulation.scope,
        reasoning=proposal.reasoning or formulation.reasoning,
        missing_evidence=proposal.missing_evidence,
        exploration_questions=proposal.exploration_questions,
        updated_at=now,
    )
    assessments = with_unassessed_as_unclear(proposal.assessments, new_observation_ids)
    return updated, to_evidence(formulation.id, assessments, now)


def read_accepted_proposal(
    answer: FormulationAnswer, call: FormulationCall
) -> Proposal | None:
    """Read the Formulation the model wrote, unless code refuses it.

    Args:
        answer: What the model said.
        call: What it was shown.

    Returns:
        The Formulation it wrote; None when it said no knowledge entry
        fits, or named an entry it wasn't shown, which is refused.
    """
    if answer.formulation is None:
        return None
    proposal = read_proposal(
        answer.formulation, call.knowledge_by_number, call.observations_by_number
    )
    if proposal.names_unshown_knowledge:
        logger.warning("Refused a Formulation linking knowledge it wasn't shown")
        return None
    return proposal


def plan_new_formulations(
    proposals: Sequence[Proposal],
    call: FormulationCall,
    standing: Mapping[UUID, Formulation],
    now: datetime,
) -> FormulationChanges:
    """Turn the new Formulations the model wrote into ones safe to start.

    Each must link a shown entry no other Formulation of the Pattern
    links, and is started only within the limits. A stronger one replaces
    the Pattern's weakest Hypothesised one, also one started a moment
    before in the same call. A shown Observation it didn't assess is
    stored as unclear.

    Args:
        proposals: The Formulations, as read from the model's answer.
        call: What the model was shown, and the User's limits.
        standing: The User's Formulations as they stand after any update,
            by ID.
        now: When they are written.

    Returns:
        The Formulations to start with their evidence, and the stored ones
        they replace.
    """
    pattern = call.work.pattern
    shown_ids = [shown.observation.id for shown in call.observations_by_number.values()]
    standing = dict(standing)
    counts_by_id = dict(call.counts_by_id)
    added: dict[UUID, Formulation] = {}
    evidence: dict[UUID, list[FormulationEvidence]] = {}
    removed_ids: list[UUID] = []
    for proposal in proposals:
        new = plan_new_formulation(proposal, pattern, now)
        linked_versions = {
            formulation.knowledge_version_id
            for formulation in standing.values()
            if formulation.pattern_id == pattern.id
        }
        if new is None or new.knowledge_version_id in linked_versions:
            continue
        counts = count_assessments(proposal.assessments, call.observations_by_number)
        admission = admit(
            pattern.id,
            strength_of(counts),
            [formulation for formulation in standing.values() if is_open(formulation)],
            counts_by_id,
            call.limits,
        )
        if not admission.admitted:
            continue
        if admission.replaced is not None:
            del standing[admission.replaced.id]
            if admission.replaced.id in added:
                del added[admission.replaced.id]
                del evidence[admission.replaced.id]
            else:
                removed_ids.append(admission.replaced.id)
        added[new.id] = standing[new.id] = new
        counts_by_id[new.id] = counts
        evidence[new.id] = to_evidence(
            new.id, with_unassessed_as_unclear(proposal.assessments, shown_ids), now
        )
    return FormulationChanges(
        added=tuple(added.values()),
        evidence=tuple(link for links in evidence.values() for link in links),
        removed_ids=tuple(removed_ids),
    )


def plan_addition(
    added_to: Formulation, proposal: Proposal, call: FormulationCall, now: datetime
) -> FormulationChanges:
    """Add a first Formulation the model wrote to an open one with the same theme.

    Nothing new is made. The open one keeps its knowledge entry; its
    wording, scope, missing evidence and questions change only where the
    model wrote them, and each shown Observation becomes its evidence,
    unclear where not assessed. A link it already has for an Observation
    is kept as it was.

    Args:
        added_to: The open Formulation of another Pattern the model named.
        proposal: What the model wrote, as read from its answer.
        call: What the model was shown.
        now: When the changes are made.

    Returns:
        The open Formulation to write again and its new evidence links.
    """
    shown_ids = [shown.observation.id for shown in call.observations_by_number.values()]
    updated, links = plan_update(
        added_to, replace(proposal, knowledge=None), shown_ids, now
    )
    updated = replace(
        updated,
        missing_evidence=proposal.missing_evidence or added_to.missing_evidence,
        exploration_questions=(
            proposal.exploration_questions or added_to.exploration_questions
        ),
    )
    return FormulationChanges(updated=(updated,), evidence=tuple(links))


def plan_changes(
    answer: FormulationAnswer, call: FormulationCall, now: datetime
) -> FormulationChanges:
    """Turn one Formulation call's answer into changes that are safe to save.

    When the model says no knowledge entry fits, or the Formulation it
    wrote names an entry it wasn't shown, no Formulation is started or
    rewritten. A first Formulation the model says adds to an open one of
    another Pattern it was shown is added to that one instead
    (`plan_addition`). In an update the new Observations are then stored as
    unclear, so the same call isn't made again at every Conversation end.
    Otherwise the Formulation is updated, or started with any strong
    competing explanations, within the limits.

    Args:
        answer: What the model said.
        call: What it was shown, and the User's Formulations and limits.
        now: When the changes are made.

    Returns:
        The Formulations to start, write again and remove, and the
        evidence links to add.
    """
    accepted = read_accepted_proposal(answer, call)
    stored = call.work.formulation
    if stored is None and accepted is None:
        return FormulationChanges()
    added_to = call.open_elsewhere_by_number.get(answer.adds_to or 0)
    if stored is None and accepted is not None and added_to is not None:
        return plan_addition(added_to, accepted, call, now)
    competing = [
        read_proposal(entry, call.knowledge_by_number, call.observations_by_number)
        for entry in answer.competing
        if isinstance(entry, dict) and accepted is not None
    ]
    standing = {formulation.id: formulation for formulation in call.formulations}
    if stored is None:
        return plan_new_formulations(
            [proposal for proposal in (accepted, *competing) if proposal is not None],
            call,
            standing,
            now,
        )
    updated, new_links = plan_update(stored, accepted, call.new_observation_ids, now)
    started = plan_new_formulations(
        competing, call, {**standing, stored.id: updated}, now
    )
    return FormulationChanges(
        added=started.added,
        updated=(updated,) if updated != stored else (),
        evidence=(*new_links, *started.evidence),
        removed_ids=started.removed_ids,
    )


def pick_observations_to_show(
    linked: Sequence[PatternObservation], assessed_ids: Collection[UUID], limit: int
) -> list[PatternObservation]:
    """Pick which of a Pattern's Observations a Formulation call is shown.

    Args:
        linked: The Observations linked to the Pattern.
        assessed_ids: The ones already assessed for the Formulation.
        limit: The most to show.

    Returns:
        The newest not yet assessed first of all, then the newest assessed
        ones while there is room; shown oldest first.
    """
    newest_first = sorted(
        linked, key=lambda shown: shown.observation.occurred_at, reverse=True
    )
    not_assessed = [
        shown for shown in newest_first if shown.observation.id not in assessed_ids
    ]
    assessed = [shown for shown in newest_first if shown.observation.id in assessed_ids]
    picked = [*not_assessed, *assessed][: max(limit, 0)]
    return sorted(picked, key=lambda shown: shown.observation.occurred_at)


def describe_lines(lines: Sequence[str]) -> str:
    """Write a list as lines for a model.

    Args:
        lines: The lines.

    Returns:
        One "- " line each; "None." with none.
    """
    return "\n".join(f"- {line}" for line in lines) or "None."


def describe_formulation(
    formulation: Formulation, knowledge_by_number: Mapping[int, KnowledgeEntry]
) -> str:
    """Write the Formulation a call updates, as the model reads it.

    Args:
        formulation: The Formulation as stored.
        knowledge_by_number: The knowledge entries shown, by number.

    Returns:
        Its status, linked entry, hypothesis, scope, reasoning, missing
        evidence and exploration questions.
    """
    linked = [
        f"[{number}]"
        for number, entry in knowledge_by_number.items()
        if entry.version_id == formulation.knowledge_version_id
    ]
    link = linked[0] if linked else "an entry that is no longer published"
    return (
        f"Status: {STATUS_WORDS[formulation.status]}.\n"
        f"Linked knowledge entry: {link}.\n"
        f"Hypothesis: {formulation.hypothesis}\n"
        f"Scope: {formulation.scope or SCOPE_NOT_WRITTEN}\n"
        f"Reasoning: {formulation.reasoning}\n"
        f"Missing evidence:\n{describe_lines(formulation.missing_evidence)}\n"
        f"Exploration questions:\n{describe_lines(formulation.exploration_questions)}"
    )


def describe_other_formulations(
    work: FormulationWork, formulations: Sequence[Formulation]
) -> str:
    """Write the Pattern's other Formulations, so the model doesn't repeat them.

    Args:
        work: The Formulation being updated, or the Pattern being explained.
        formulations: All of the User's Formulations.

    Returns:
        One line per other Formulation of the Pattern, with its status and
        whether the User rejected it; "None." with none.
    """
    lines = []
    for formulation in formulations:
        is_the_one_updated = (
            work.formulation is not None and formulation.id == work.formulation.id
        )
        if formulation.pattern_id != work.pattern.id or is_the_one_updated:
            continue
        status = STATUS_WORDS[formulation.status]
        if formulation.rejected_at is not None:
            status += "; they said it isn't them"
        lines.append(f"({status}) {hypothesis_with_scope(formulation)}")
    return describe_lines(lines)


def describe_open_elsewhere(call: FormulationCall) -> str:
    """Write the User's open Formulations of other Patterns, numbered.

    Args:
        call: What the call is shown.

    Returns:
        One line per Formulation: its number, plain name, hypothesis and
        scope; "None." with none.
    """
    lines = [
        f"[{number}] {plain_name_of(formulation)}: {formulation.hypothesis} "
        f"Scope: {formulation.scope or SCOPE_NOT_WRITTEN}"
        for number, formulation in call.open_elsewhere_by_number.items()
    ]
    return "\n".join(lines) or "None."


def describe_observations(
    call: FormulationCall,
    stances_by_observation: Mapping[UUID, EvidenceStance],
    time_zone: str | None,
) -> str:
    """Write the Pattern's Observations a call is shown, numbered.

    Args:
        call: What the call is shown.
        stances_by_observation: The stance each Observation already has
            for the Formulation being updated, by Observation ID.
        time_zone: The User's IANA time zone, for the days.

    Returns:
        One line per Observation: its day, what it says about the Pattern,
        whether it is new or how it was assessed before, and their words.
    """
    lines = []
    for number, shown in call.observations_by_number.items():
        observation = shown.observation
        notes = [f"{STANCE_WORDS[shown.stance]} the Pattern"]
        if call.work.formulation is not None:
            stance = stances_by_observation.get(observation.id)
            notes.append(
                "new, not assessed yet"
                if stance is None
                else f"assessed before: {STANCE_WORDS[stance]} the Formulation"
            )
        lines.append(
            f"[{number}] {format_day(observation.occurred_at, time_zone)} "
            f"({'; '.join(notes)}): {describe_observation(observation)} "
            f'Their words: "{observation.source_excerpt}"'
        )
    return "\n".join(lines)


def describe_personal_evidence(
    personal: PersonalEvidence, time_zone: str | None
) -> str:
    """Write what else Zeph knows about the User, as the model reads it.

    Args:
        personal: Their Memory Items, and the Life Threads and Day
            Summaries closest in meaning to the Pattern.
        time_zone: The User's IANA time zone, for the days.

    Returns:
        The three lists, each "None." when empty.
    """
    category_names = {category.id: category.name for category in personal.categories}
    memory_lines = [
        f"({category_names.get(item.category_id, 'Other')}) {item.content}"
        for item in personal.memory_items
    ]
    thread_lines = [
        describe_thread(thread, time_zone) for thread in personal.life_threads
    ]
    summary_lines = [
        f"{format_calendar_day(summary.day)}: {summary.summary} Mood: {summary.mood}"
        for summary in personal.day_summaries
    ]
    return (
        f"What Zeph remembers about them:\n{describe_lines(memory_lines)}\n\n"
        f"Their Life Threads closest to this Pattern:\n"
        f"{describe_lines(thread_lines)}\n\n"
        f"Their Day Summaries closest to this Pattern:\n"
        f"{describe_lines(summary_lines)}"
    )


def describe_frameworks(entries: Sequence[KnowledgeEntry]) -> str:
    """Write the frameworks some knowledge entries come from, each one once.

    Args:
        entries: The knowledge entries shown.

    Returns:
        Each framework's name with what it proposes, what Zeph can
        understand through it and its limitations, leaving out what isn't
        written; "None." when no entry has a framework with any of them.
    """
    described: dict[str, str] = {}
    for entry in entries:
        if entry.framework is None or entry.framework in described:
            continue
        named_parts = {
            "What it proposes": entry.framework_description,
            "What Zeph can understand through it": entry.framework_purpose,
            "What it can't explain, and what not to assume": (
                entry.framework_limitations
            ),
        }
        parts = [f"{name}: {text}" for name, text in named_parts.items() if text]
        if parts:
            described[entry.framework] = "\n".join([entry.framework, *parts])
    return "\n\n".join(described.values()) or "None."


def describe_formulation_call(
    call: FormulationCall,
    stances_by_observation: Mapping[UUID, EvidenceStance],
    personal: PersonalEvidence,
    time_zone: str | None,
    tier: Tier,
    gap_notes: str = "",
) -> str:
    """Write what the Formulation model is given for one call.

    The knowledge entries carry only the base fields: Formulations are the
    Understand stage.

    Args:
        call: The Formulation or Pattern, its Observations and the
            knowledge entries shown.
        stances_by_observation: The stance each Observation already has
            for the Formulation being updated.
        personal: What else Zeph knows about the User.
        time_zone: The User's IANA time zone, for the days.
        tier: The User's Tier.
        gap_notes: The Gap notes on the Formulation's Journeys, written
            out; "" for none.

    Returns:
        The Pattern, its Observations, the Formulation so far (or that
        there is none), the Pattern's other Formulations, the User's open
        Formulations of other Patterns, numbered, the knowledge
        entries that may be linked, the frameworks they come from, each
        once, the personal evidence and any Gap notes.
    """
    work = call.work
    so_far = (
        "The Formulation to update:\n"
        + describe_formulation(work.formulation, call.knowledge_by_number)
        if work.formulation is not None
        else "This Pattern has no Formulation yet. Write its first one, if an "
        "entry fits."
    )
    knowledge = "\n\n".join(
        f"[{number}] {format_knowledge_entry(entry, tier, step_reads=Tier.UNDERSTAND)}"
        for number, entry in call.knowledge_by_number.items()
    )
    gaps_section = f"\n\n{gap_notes}" if gap_notes else ""
    return (
        f"The Pattern:\n{describe_pattern(work.pattern)}\n\n"
        f"Their Observations linked to this Pattern:\n"
        f"{describe_observations(call, stances_by_observation, time_zone)}\n\n"
        f"{so_far}\n\n"
        f"Other Formulations of this Pattern:\n"
        f"{describe_other_formulations(work, call.formulations)}\n\n"
        f"{OPEN_ELSEWHERE_HEADING}\n{describe_open_elsewhere(call)}\n\n"
        f"Knowledge entries you may link (only these):\n{knowledge or 'None.'}\n\n"
        f"The frameworks these entries come from:\n"
        f"{describe_frameworks(list(call.knowledge_by_number.values()))}\n\n"
        f"{describe_personal_evidence(personal, time_zone)}"
        f"{gaps_section}"
    )


def describe_pattern_for_search(
    pattern: Pattern, shown: Sequence[PatternObservation]
) -> str:
    """Write a Pattern and its Observations as the text knowledge is searched with.

    Args:
        pattern: The Pattern.
        shown: Its Observations the call is shown.

    Returns:
        The Pattern's name, description, situation and response, then each
        Observation's description.
    """
    return "\n".join(
        [
            f"{pattern.name}. {pattern.description} Situation: {pattern.situation} "
            f"Response: {pattern.response}",
            *[linked.observation.description for linked in shown],
        ]
    )


class FormulationKeeper:
    """Keeps a User's Formulations when a Conversation ends.

    Code loads each Formulation, gathers the User's own evidence and finds
    the published knowledge entries closest to the Pattern. One model call
    per Formulation then weighs competing explanations, assesses each
    Observation and updates the hypothesis, what is missing and what to
    ask. Code refuses a link to an entry the model wasn't shown, sets
    every status and limit, and makes each new Formulation's Understand
    Journey (ADR-0045).
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        past_day_tool: PastDayTool,
        clock: Clock,
    ) -> None:
        """Set up the keeper.

        Args:
            repositories: Where Patterns, Formulations and knowledge are
                stored.
            chat_model: Writes each Formulation and records the tokens used.
            embedder: Embeds a Pattern to search knowledge and memory with.
            past_day_tool: Lets the model read a past day's messages.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._embedder = embedder
        self._past_day_tool = past_day_tool
        self._clock = clock

    def keep_for(self, snapshot: UserSnapshot) -> None:
        """Write and update the User's Formulations after an ended Conversation.

        At most the Admin-set number of calls are made: the knowledge
        re-check that has waited longest, then the ones with the most new
        evidence; the rest wait for the next Conversation end. A call that
        fails is logged and the others still run. Every Formulation's
        status is then set from its evidence.

        Args:
            snapshot: The User whose Conversation it was.
        """
        self._keep(
            snapshot, snapshot.settings.get(FORMULATION_CALLS_PER_CONVERSATION_END)
        )

    def keep_all_for(self, snapshot: UserSnapshot) -> None:
        """Make every Formulation call the User's evidence asks for, with no cap.

        Used once at the end of a User's Intelligence backfill, so their
        Formulations are written from all their past Conversations at once.

        Args:
            snapshot: The User whose backfill is done.
        """
        self._keep(snapshot, None)

    def _keep(self, snapshot: UserSnapshot, most_calls: int | None) -> None:
        """Make the Formulation calls asked for, then set every status.

        A knowledge re-check is made only when its Pattern would be shown
        knowledge published since it was last looked at. A call that fails
        is logged and the others still run. Each open Formulation with no
        Understand Journey then gets one.

        Args:
            snapshot: The User whose Formulations to keep.
            most_calls: The most calls to make, picked by `pick_work`;
                None makes every one.
        """
        user_id = snapshot.user.id
        patterns, formulations = (
            self._repositories.patterns,
            self._repositories.formulations,
        )
        linked = patterns.list_observations(user_id)
        stored = formulations.list_for_user(user_id)
        all_work = list_work(
            patterns.list_for_user(user_id),
            stored,
            linked,
            formulations.list_assessed(user_id),
            self._repositories.knowledge_base.last_published_at(),
        )
        due_work = self._mark_rechecks_with_nothing_new_checked(
            snapshot, all_work, linked, stored
        )
        work = pick_work(due_work, len(due_work) if most_calls is None else most_calls)
        remembered = RememberedFacts(
            memory_items=self._repositories.user_memory.list_items(user_id),
            categories=self._repositories.memory_categories.list_all(),
        )
        for item in work:
            try:
                self._work_on(
                    snapshot,
                    item,
                    [shown for shown in linked if shown.pattern_id == item.pattern.id],
                    remembered,
                )
            except Exception:
                logger.exception("A Formulation call failed")
        self._set_statuses(snapshot)
        self._make_understand_journeys(snapshot)

    def _mark_rechecks_with_nothing_new_checked(
        self,
        snapshot: UserSnapshot,
        all_work: Sequence[FormulationWork],
        linked: Sequence[PatternObservation],
        formulations: Sequence[Formulation],
    ) -> list[FormulationWork]:
        """Mark checked the knowledge re-checks that would be shown nothing new.

        Each re-check runs the knowledge search its call would run. One that
        would be shown knowledge published since its Pattern was last looked
        at is due; one that wouldn't is marked checked with no call.

        Args:
            snapshot: The User whose Formulations to keep.
            all_work: Every call the User's evidence asks for.
            linked: The Observations linked to their Patterns.
            formulations: All of the User's Formulations.

        Returns:
            The work with only the due re-checks left.
        """
        due: list[FormulationWork] = []
        nothing_new: list[UUID] = []
        for item in all_work:
            checked_at = item.pattern.formulation_checked_at
            if not item.knowledge_recheck or checked_at is None:
                due.append(item)
                continue
            of_pattern = [
                shown for shown in linked if shown.pattern_id == item.pattern.id
            ]
            _, entries = self._search_knowledge(
                snapshot,
                item,
                pick_observations_to_show(of_pattern, (), MOST_OBSERVATIONS_SHOWN),
                formulations,
            )
            if shows_newer_knowledge(entries, checked_at):
                due.append(item)
            else:
                nothing_new.append(item.pattern.id)
        if nothing_new:
            self._repositories.patterns.mark_formulation_checked(
                nothing_new, self._clock.now()
            )
        return due

    def _search_knowledge(
        self,
        snapshot: UserSnapshot,
        work: FormulationWork,
        shown: Sequence[PatternObservation],
        formulations: Sequence[Formulation],
    ) -> tuple[list[float], list[KnowledgeEntry]]:
        """Run the knowledge search one Formulation call is shown.

        Args:
            snapshot: The User whose Pattern it is.
            work: The Formulation to update, or the Pattern to explain.
            shown: The Pattern's Observations the call is shown.
            formulations: All of the User's Formulations.

        Returns:
            The Pattern and its Observations embedded, and the entries the
            call is shown.
        """
        search_text = describe_pattern_for_search(work.pattern, shown)
        embedding = self._embedder.embed_query(search_text)
        return embedding, self._find_knowledge(
            snapshot, work, formulations, search_text, embedding
        )

    def _work_on(
        self,
        snapshot: UserSnapshot,
        work: FormulationWork,
        linked: Sequence[PatternObservation],
        remembered: RememberedFacts,
    ) -> None:
        """Make one Formulation call and save what is safe.

        An unreadable answer is asked again once; if it is still
        unreadable nothing changes, and the call is made again at a later
        Conversation end.

        Args:
            snapshot: The User whose Conversation it was.
            work: The Formulation to update, or the Pattern to explain.
            linked: The Observations linked to the Pattern.
            remembered: The User's Memory Items and their categories.
        """
        call, description = self._prepare_call(snapshot, work, linked, remembered)
        answer = self._ask(snapshot, description)
        if answer is None:
            logger.warning("The Formulation step gave no readable answer")
            return
        now = self._clock.now()
        self._repositories.formulations.save_changes(plan_changes(answer, call, now))
        if work.formulation is None:
            self._repositories.patterns.mark_formulation_checked([work.pattern.id], now)

    def revise(
        self, snapshot: UserSnapshot, formulation: Formulation, doesnt_fit: str
    ) -> FormulationRevision | None:
        """Rewrite a Formulation the User said doesn't fit, mid-Conversation.

        The Formulation call is made at once, shown what doesn't fit in
        their own words with its context. Keeping the same knowledge entry
        rewrites the same Formulation; linking another writes a new one.
        Nothing is saved here: the Step Check saves it with the Journey.

        Args:
            snapshot: The User whose Formulation it is.
            formulation: The Formulation, of a Pattern.
            doesnt_fit: What doesn't fit, in their words with the exchange
                and note, as written for a model.

        Returns:
            The rewritten or new Formulation with an evidence link for every
            Observation shown (so a rewritten one's evidence is reassessed,
            not only its new Observations); None when it explains no
            Pattern, the call failed, or its answer gave no usable
            Formulation.
        """
        user_id = snapshot.user.id
        pattern = next(
            (
                pattern
                for pattern in self._repositories.patterns.list_for_user(user_id)
                if pattern.id == formulation.pattern_id
            ),
            None,
        )
        if pattern is None:
            return None
        linked = [
            shown
            for shown in self._repositories.patterns.list_observations(user_id)
            if shown.pattern_id == pattern.id
        ]
        remembered = RememberedFacts(
            memory_items=self._repositories.user_memory.list_items(user_id),
            categories=self._repositories.memory_categories.list_all(),
        )
        call, description = self._prepare_call(
            snapshot,
            FormulationWork(pattern=pattern, formulation=formulation, new_evidence=0),
            linked,
            remembered,
        )
        try:
            answer = self._ask(
                snapshot,
                f"{description}\n\n{REVISE_SECTION}\n{doesnt_fit}",
            )
        except Exception:
            logger.exception("The Formulation call to revise failed")
            return None
        accepted = read_accepted_proposal(answer, call) if answer else None
        if accepted is None or accepted.hypothesis is None:
            return None
        now = self._clock.now()
        shown_ids = [
            shown.observation.id for shown in call.observations_by_number.values()
        ]
        if (
            accepted.knowledge is None
            or accepted.knowledge.version_id == formulation.knowledge_version_id
        ):
            updated, _ = plan_update(formulation, accepted, (), now)
            links = to_evidence(
                formulation.id,
                with_unassessed_as_unclear(accepted.assessments, shown_ids),
                now,
            )
            return FormulationRevision(updated, tuple(links), same_knowledge=True)
        new = plan_new_formulation(accepted, pattern, now)
        if new is None:
            return None
        links = to_evidence(
            new.id, with_unassessed_as_unclear(accepted.assessments, shown_ids), now
        )
        return FormulationRevision(new, tuple(links), same_knowledge=False)

    def _prepare_call(
        self,
        snapshot: UserSnapshot,
        work: FormulationWork,
        linked: Sequence[PatternObservation],
        remembered: RememberedFacts,
    ) -> tuple[FormulationCall, str]:
        """Gather what one Formulation call is shown, and write it.

        Args:
            snapshot: The User whose Formulation it is.
            work: The Formulation to update, or the Pattern to explain.
            linked: The Observations linked to the Pattern.
            remembered: The User's Memory Items and their categories.

        Returns:
            The call, to check the answer against, and what the model is
            given.
        """
        user_id = snapshot.user.id
        formulations = self._repositories.formulations.list_for_user(user_id)
        assessed = self._repositories.formulations.list_assessed(user_id)
        stances_by_observation = {
            observation.observation_id: observation.stance
            for observation in assessed
            if work.formulation is not None
            and observation.formulation_id == work.formulation.id
        }
        shown = pick_observations_to_show(
            linked, stances_by_observation.keys(), MOST_OBSERVATIONS_SHOWN
        )
        embedding, entries = self._search_knowledge(snapshot, work, shown, formulations)
        call = FormulationCall(
            work=work,
            observations_by_number=dict(enumerate(shown, start=1)),
            new_observation_ids=frozenset(
                linked_observation.observation.id
                for linked_observation in shown
                if linked_observation.observation.id not in stances_by_observation
            ),
            knowledge_by_number=dict(enumerate(entries, start=1)),
            formulations=formulations,
            counts_by_id=count_evidence_by_formulation(assessed),
            limits=limits_from(snapshot.settings),
            open_elsewhere_by_number=dict(
                enumerate(
                    [
                        formulation
                        for formulation in formulations
                        if is_open(formulation)
                        and formulation.pattern_id != work.pattern.id
                    ],
                    start=1,
                )
            ),
        )
        return call, describe_formulation_call(
            call,
            stances_by_observation,
            self._gather_personal_evidence(user_id, remembered, embedding),
            snapshot.user.time_zone,
            snapshot.tier,
            self._describe_gap_notes(snapshot, work.formulation),
        )

    def _describe_gap_notes(
        self, snapshot: UserSnapshot, formulation: Formulation | None
    ) -> str:
        """Write the newest Gap notes on a Formulation's Journeys.

        Args:
            snapshot: The User whose Formulation it is.
            formulation: The Formulation being updated; None for a first one.

        Returns:
            Up to `MOST_GAP_NOTES_SHOWN` of the newest notes, oldest first,
            each with its context; "" for none.
        """
        if formulation is None:
            return ""
        repositories = self._repositories
        journey_ids = [
            journey.id
            for journey in repositories.journeys.list_for_user(snapshot.user.id)
            if journey.formulation_id == formulation.id
        ]
        notes = repositories.gap_notes.list_for_journeys(journey_ids)
        return describe_gap_notes_for(
            repositories,
            snapshot.user.id,
            GAP_NOTES_ON_FORMULATION,
            notes[-MOST_GAP_NOTES_SHOWN:],
        )

    def _find_knowledge(
        self,
        snapshot: UserSnapshot,
        work: FormulationWork,
        formulations: Sequence[Formulation],
        search_text: str,
        embedding: list[float],
    ) -> list[KnowledgeEntry]:
        """Find the published knowledge entries one call may link.

        Published constructs and mechanisms are matched by meaning and by
        the words they share with the Pattern, and the two lists are merged:
        a Formulation says what a person is like or why, so a concept or a
        practice is never offered, however close it is. Entries
        another Formulation of the Pattern already links are left out, so
        an explanation is never written twice. The entry the Formulation
        being updated links comes first, while it is still published,
        whatever its type (one linked before types were read is kept).

        Args:
            snapshot: The User whose Conversation it was.
            work: The Formulation to update, or the Pattern to explain.
            formulations: All of the User's Formulations.
            search_text: The Pattern and its Observations, in words.
            embedding: That text, embedded.

        Returns:
            At most the Admin-set number of entries, best match first,
            after the Formulation's own.
        """
        knowledge_base = self._repositories.knowledge_base
        taken = {
            formulation.knowledge_version_id
            for formulation in formulations
            if formulation.pattern_id == work.pattern.id
        }
        limit = snapshot.settings.get(FORMULATION_KNOWLEDGE_ENTRIES)
        search_size = limit + len(taken)
        found = fuse_rankings(
            [
                knowledge_base.closest_in_meaning(
                    embedding,
                    min_closeness=0.0,
                    limit=search_size,
                    types=FORMULATION_KNOWLEDGE_TYPES,
                ),
                knowledge_base.matching_words(
                    search_text, limit=search_size, types=FORMULATION_KNOWLEDGE_TYPES
                ),
            ],
            search_size,
        )
        own = (
            knowledge_base.published([work.formulation.knowledge_version_id])
            if work.formulation is not None
            else []
        )
        others = [entry for entry in found if entry.version_id not in taken]
        return [*own, *others[: max(limit, 0)]]

    def _gather_personal_evidence(
        self, user_id: UUID, remembered: RememberedFacts, embedding: list[float]
    ) -> PersonalEvidence:
        """Gather what else Zeph knows about the User, for one call.

        Args:
            user_id: The User's ID.
            remembered: The User's Memory Items and their categories.
            embedding: The Pattern and its Observations, embedded.

        Returns:
            Their Memory Items, and the Life Threads and Day Summaries
            closest in meaning to the Pattern.
        """
        user_memory = self._repositories.user_memory
        return PersonalEvidence(
            memory_items=remembered.memory_items,
            categories=remembered.categories,
            life_threads=self._repositories.life_threads.find_closest(
                user_id, embedding, leave_out=[], limit=CLOSEST_LIFE_THREADS
            ),
            day_summaries=user_memory.find_summaries_by_meaning(
                user_id,
                [embedding],
                min_closeness=0.0,
                limit=CLOSEST_DAY_SUMMARIES,
                leave_out=[],
            ),
        )

    def _set_statuses(self, snapshot: UserSnapshot) -> None:
        """Set each of the User's Formulations' status from its evidence.

        Args:
            snapshot: The User whose Formulations they are.
        """
        formulations = self._repositories.formulations
        user_id = snapshot.user.id
        changed = plan_statuses(
            formulations.list_for_user(user_id),
            count_evidence_by_formulation(formulations.list_assessed(user_id)),
            limits_from(snapshot.settings),
            self._clock.now(),
        )
        if changed:
            formulations.update_statuses(changed)

    def _make_understand_journeys(self, snapshot: UserSnapshot) -> None:
        """Make the Understand Journey of each open Formulation that has none.

        Args:
            snapshot: The User whose Formulations they are.
        """
        user_id = snapshot.user.id
        journeys = self._repositories.journeys
        for journey in missing_understand_journeys(
            self._repositories.formulations.list_for_user(user_id),
            journeys.list_for_user(user_id),
            self._clock.now(),
        ):
            journeys.save(journey)

    def _ask(
        self, snapshot: UserSnapshot, description: str
    ) -> FormulationAnswer | None:
        """Ask the model about one Formulation, once more if it can't be read.

        The model may read a past day's messages with the past-day tool.

        Args:
            snapshot: The User whose Conversation it was.
            description: The Pattern, evidence and knowledge, as the model
                reads them.

        Returns:
            Its answer, or None if both answers were unreadable.
        """
        settings = snapshot.settings
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.FORMULATIONS,
                model=settings.get(FORMULATION_MODEL),
                thinking=thinking_to_use(
                    settings, FORMULATION_MODEL, FORMULATION_THINKING
                ),
                instructions=settings.get(FORMULATION_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
                tools=[self._past_day_tool.tool_for(snapshot, lambda _: None)],
            )
            formulation_answer = read_formulation_answer(answer)
            if formulation_answer is not None:
                return formulation_answer
        return None
