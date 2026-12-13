from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from companion.core.models import (
    AssessedObservation,
    EvidenceStance,
    Formulation,
    FormulationReaction,
    FormulationStatus,
    KnowledgeEntry,
    Pattern,
    PatternObservation,
    PatternStatus,
    PlatformSettings,
)
from companion.core.platform_settings import (
    FORMULATIONS_OPEN_PER_PATTERN,
)

FEWEST_SUPPORTING_TO_SHARE = 2
FEWEST_BRUSH_OFFS_TO_HOLD_BACK = 2


@dataclass(frozen=True)
class EvidenceCounts:
    """How a Formulation's assessed Observations add up.

    Attributes:
        supporting: How many support it.
        contradicting: How many go against it.
        newest_supporting_at: When the newest supporting one was said; None
            with none.
        newest_contradicting_at: When the newest contradicting one was
            said; None with none.
    """

    supporting: int = 0
    contradicting: int = 0
    newest_supporting_at: datetime | None = None
    newest_contradicting_at: datetime | None = None


NO_EVIDENCE = EvidenceCounts()


@dataclass(frozen=True)
class FormulationLimits:
    """The Admin-set limits on a User's Formulations.

    A User may have any number of open Formulations; only started Journeys
    are limited (`journeys_active_at_once`).

    Attributes:
        open_per_pattern: The most open Formulations one Pattern can have.
    """

    open_per_pattern: int


@dataclass(frozen=True)
class Admission:
    """Whether a new Formulation may be started, and what it replaces.

    Attributes:
        admitted: Whether it may be started.
        replaced: The weaker Hypothesised Formulation it takes the place
            of; None if there was room.
    """

    admitted: bool
    replaced: Formulation | None = None


@dataclass(frozen=True)
class FormulationWork:
    """One Formulation call to make: a Formulation to update, or a Pattern to explain.

    Attributes:
        pattern: The Pattern it is about.
        formulation: The Formulation to update; None to look for a first
            one for the Pattern.
        new_evidence: How many of the Pattern's Observations it hasn't
            looked at yet.
    """

    pattern: Pattern
    formulation: Formulation | None
    new_evidence: int

    @property
    def knowledge_recheck(self) -> bool:
        """Say whether it is due only because knowledge was published since.

        Returns:
            True for a Pattern looked at before, with no Formulation and no
            Observations since.
        """
        return self.formulation is None and self.new_evidence == 0


def count_evidence(
    stances: Sequence[tuple[EvidenceStance, datetime]],
) -> EvidenceCounts:
    """Add up the stances of one Formulation's assessed Observations.

    Args:
        stances: Each Observation's stance and when the User said it.

    Returns:
        How many support and contradict it, and when the newest of each
        was said. Unclear ones count for neither.
    """
    supporting = [
        said_at for stance, said_at in stances if stance == EvidenceStance.SUPPORTS
    ]
    contradicting = [
        said_at for stance, said_at in stances if stance == EvidenceStance.CONTRADICTS
    ]
    return EvidenceCounts(
        supporting=len(supporting),
        contradicting=len(contradicting),
        newest_supporting_at=max(supporting, default=None),
        newest_contradicting_at=max(contradicting, default=None),
    )


def count_evidence_by_formulation(
    assessed: Sequence[AssessedObservation],
) -> dict[UUID, EvidenceCounts]:
    """Add up the assessed Observations of each Formulation.

    Args:
        assessed: The assessed Observations of some Formulations.

    Returns:
        Each Formulation's counts, by its ID; one with no evidence is left
        out.
    """
    stances: dict[UUID, list[tuple[EvidenceStance, datetime]]] = {}
    for observation in assessed:
        stances.setdefault(observation.formulation_id, []).append(
            (observation.stance, observation.occurred_at)
        )
    return {
        formulation_id: count_evidence(of_formulation)
        for formulation_id, of_formulation in stances.items()
    }


def counts_for(
    formulation: Formulation, counts_by_id: Mapping[UUID, EvidenceCounts]
) -> EvidenceCounts:
    """Find one Formulation's evidence, added up.

    Args:
        formulation: The Formulation.
        counts_by_id: Evidence, added up, by Formulation ID.

    Returns:
        Its evidence; none when it has no assessed Observations.
    """
    return counts_by_id.get(formulation.id, NO_EVIDENCE)


def strength_of(counts: EvidenceCounts) -> int:
    """Say how strong a Formulation's evidence is.

    Args:
        counts: Its evidence, added up.

    Returns:
        Its supporting Observations minus its contradicting ones.
    """
    return counts.supporting - counts.contradicting


def is_recognised(formulation: Formulation) -> bool:
    """Say whether a Formulation is recognised: Supported and relevant.

    Args:
        formulation: The Formulation.

    Returns:
        True when all three Recognition points are met and 3 or more
        Observations support it.
    """
    return formulation.status == FormulationStatus.SUPPORTED_AND_RELEVANT


def is_open(formulation: Formulation) -> bool:
    """Say whether a Formulation is open.

    Args:
        formulation: The Formulation.

    Returns:
        True unless it is Set aside.
    """
    return formulation.status != FormulationStatus.SET_ASIDE


def hypothesis_with_scope(formulation: Formulation) -> str:
    """Write a Formulation's hypothesis with its Scope, as a model reads it.

    Args:
        formulation: The Formulation.

    Returns:
        Its hypothesis, then where in their life it applies when a Scope
        is written.
    """
    if not formulation.scope:
        return formulation.hypothesis
    return f"{formulation.hypothesis} (Where in their life: {formulation.scope})"


def formulation_status(
    formulation: Formulation, counts: EvidenceCounts
) -> FormulationStatus:
    """Work out a Formulation's status from its evidence and the User's reactions.

    Args:
        formulation: The Formulation as stored.
        counts: Its evidence, added up.

    Returns:
        Set aside when the User rejected it or it was merged into another,
        for good; when it was Set aside
        as revised and no supporting Observation is newer than that; or
        when its contradicting Observations outnumber its supporting ones.
        A Formulation set aside otherwise reopens as Hypothesised. Else
        Supported and relevant once the User became aware of it (no
        Observation floor, ADR-0051), Exploring when it was shared, and
        Hypothesised otherwise.
    """
    if formulation.rejected_at is not None or formulation.merged_into_id is not None:
        return FormulationStatus.SET_ASIDE
    if formulation.set_aside_revised_at is not None and (
        counts.newest_supporting_at is None
        or counts.newest_supporting_at <= formulation.set_aside_revised_at
    ):
        return FormulationStatus.SET_ASIDE
    if counts.contradicting > counts.supporting:
        return FormulationStatus.SET_ASIDE
    if formulation.status == FormulationStatus.SET_ASIDE:
        return FormulationStatus.HYPOTHESISED
    if formulation.recognised_at is not None:
        return FormulationStatus.SUPPORTED_AND_RELEVANT
    if formulation.shared_at is not None:
        return FormulationStatus.EXPLORING
    return FormulationStatus.HYPOTHESISED


def with_status_from_evidence(
    formulation: Formulation, counts: EvidenceCounts, now: datetime
) -> Formulation:
    """Give a Formulation the status its evidence and reactions say it has.

    A Formulation that reopens comes back fresh: it is no longer shared and
    the User's reactions to it are cleared, so it can be shared again once
    it is ready.

    Args:
        formulation: The Formulation as stored.
        counts: Its evidence, added up.
        now: The current time.

    Returns:
        The Formulation with its status worked out again and `updated_at`
        set to `now`; the Formulation as it was if nothing changed.
    """
    status = formulation_status(formulation, counts)
    if status == formulation.status:
        return formulation
    if formulation.status != FormulationStatus.SET_ASIDE:
        return replace(formulation, status=status, updated_at=now)
    return replace(
        formulation,
        status=status,
        shared_at=None,
        recognised_at=None,
        reacted_at=None,
        brush_offs=0,
        brushed_off_at=None,
        set_aside_revised_at=None,
        updated_at=now,
    )


def has_room(
    pattern_id: UUID | None,
    open_formulations: Collection[Formulation],
    limits: FormulationLimits,
) -> bool:
    """Say whether a Pattern has room for one more open Formulation.

    Args:
        pattern_id: The Pattern the Formulation explains; None if it
            explains one Observation.
        open_formulations: The User's open Formulations.
        limits: The Admin-set limits.

    Returns:
        True if the Pattern is under its limit; always True for a
        Formulation of one Observation.
    """
    of_pattern = [
        formulation
        for formulation in open_formulations
        if pattern_id is not None and formulation.pattern_id == pattern_id
    ]
    return len(of_pattern) < limits.open_per_pattern


def plan_statuses(
    formulations: Sequence[Formulation],
    counts_by_id: Mapping[UUID, EvidenceCounts],
    limits: FormulationLimits,
    now: datetime,
) -> list[Formulation]:
    """Work out which of a User's Formulations change status.

    Formulations are set aside first, which makes room. A Set aside one
    then reopens only while its Pattern has room for it.

    Args:
        formulations: All of the User's Formulations, the first written
            first.
        counts_by_id: Each Formulation's evidence, added up, by its ID.
        limits: The Admin-set limits.
        now: The current time.

    Returns:
        The Formulations whose status changed, as they should be stored.
    """
    changed: list[Formulation] = []
    open_by_id: dict[UUID, Formulation] = {}
    for formulation in formulations:
        if not is_open(formulation):
            continue
        updated = with_status_from_evidence(
            formulation, counts_for(formulation, counts_by_id), now
        )
        if updated != formulation:
            changed.append(updated)
        if is_open(updated):
            open_by_id[updated.id] = updated
    for formulation in formulations:
        if is_open(formulation):
            continue
        reopened = with_status_from_evidence(
            formulation, counts_for(formulation, counts_by_id), now
        )
        if is_open(reopened) and has_room(
            reopened.pattern_id, open_by_id.values(), limits
        ):
            changed.append(reopened)
            open_by_id[reopened.id] = reopened
    return changed


def admit(
    pattern_id: UUID,
    strength: int,
    open_formulations: Collection[Formulation],
    counts_by_id: Mapping[UUID, EvidenceCounts],
    limits: FormulationLimits,
) -> Admission:
    """Decide whether a new Formulation for a Pattern may be started.

    Args:
        pattern_id: The Pattern it explains.
        strength: How strong its evidence is, from `strength_of`.
        open_formulations: The User's open Formulations.
        counts_by_id: Their evidence, added up, by Formulation ID.
        limits: The Admin-set limits.

    Returns:
        Admitted when the Pattern has room, however many the User has open.
        When the Pattern is full, admitted only if it is stronger than the
        Pattern's weakest Hypothesised Formulation, which it then replaces.
    """
    if has_room(pattern_id, open_formulations, limits):
        return Admission(admitted=True)
    of_pattern = [
        formulation
        for formulation in open_formulations
        if formulation.pattern_id == pattern_id
    ]
    hypothesised = [
        formulation
        for formulation in of_pattern
        if formulation.status == FormulationStatus.HYPOTHESISED
    ]
    if not hypothesised:
        return Admission(admitted=False)
    weakest = min(
        hypothesised,
        key=lambda formulation: (
            strength_of(counts_for(formulation, counts_by_id)),
            formulation.created_at,
        ),
    )
    if strength > strength_of(counts_for(weakest, counts_by_id)):
        return Admission(admitted=True, replaced=weakest)
    return Admission(admitted=False)


def ready_to_share(
    formulation: Formulation,
    counts: EvidenceCounts,
    published_version_ids: Collection[UUID],
) -> bool:
    """Say whether a Formulation is ready to be shared with its User.

    Other Formulations never hold it back: there is no limit on how many
    are shared, or how close together.

    Args:
        formulation: The Formulation.
        counts: Its evidence, added up.
        published_version_ids: The knowledge versions that are published
            now.

    Returns:
        True when it is Hypothesised, its knowledge version is published,
        at least 2 Observations support it and no contradicting Observation
        is newer than its newest supporting one.
    """
    if formulation.status != FormulationStatus.HYPOTHESISED:
        return False
    if formulation.knowledge_version_id not in published_version_ids:
        return False
    if (
        counts.supporting < FEWEST_SUPPORTING_TO_SHARE
        or counts.newest_supporting_at is None
    ):
        return False
    return (
        counts.newest_contradicting_at is None
        or counts.newest_contradicting_at <= counts.newest_supporting_at
    )


def support_since_last_brush_off(
    formulation: Formulation, counts: EvidenceCounts
) -> bool:
    """Say whether support for a Formulation came after its last brush-off.

    Args:
        formulation: The Formulation.
        counts: Its evidence, added up.

    Returns:
        True when it was brushed off and its newest supporting Observation
        was said after that.
    """
    return (
        formulation.brushed_off_at is not None
        and counts.newest_supporting_at is not None
        and counts.newest_supporting_at > formulation.brushed_off_at
    )


def is_held_back(formulation: Formulation, counts: EvidenceCounts) -> bool:
    """Say whether brush-offs hold a Formulation back from being brought up.

    Args:
        formulation: The Formulation.
        counts: Its evidence, added up.

    Returns:
        True when the User brushed it off at least 2 times since its
        newest support and no Observation that supports it was said after
        the last brush-off.
    """
    if formulation.brush_offs < FEWEST_BRUSH_OFFS_TO_HOLD_BACK:
        return False
    return not support_since_last_brush_off(formulation, counts)


def apply_reaction(
    formulation: Formulation,
    reaction: FormulationReaction,
    counts: EvidenceCounts,
    now: datetime,
) -> Formulation:
    """Record how the User took a Formulation Zeph brought up.

    The status is worked out afterwards, by `plan_statuses`.

    Args:
        formulation: The Formulation as stored.
        reaction: How they took it.
        counts: Its evidence, added up.
        now: The current time.

    Returns:
        It with the reaction recorded: rejected sets `rejected_at` (Set
        aside for good), and every reaction sets `reacted_at`. A bare
        "recognised" never sets `recognised_at`: only the three Recognition
        points do (ADR-0045). A brush-off is not a
        reaction: it counts one more brush-off since the newest support,
        starting again from one when support came after the last one.
    """
    if reaction == FormulationReaction.BRUSHED_OFF:
        brush_offs = (
            1
            if support_since_last_brush_off(formulation, counts)
            else formulation.brush_offs + 1
        )
        return replace(
            formulation, brush_offs=brush_offs, brushed_off_at=now, updated_at=now
        )
    reacted = replace(formulation, reacted_at=now, updated_at=now)
    if reaction == FormulationReaction.REJECTED:
        return replace(reacted, rejected_at=formulation.rejected_at or now)
    return reacted


def list_work(
    patterns: Sequence[Pattern],
    formulations: Sequence[Formulation],
    pattern_observations: Sequence[PatternObservation],
    assessed: Sequence[AssessedObservation],
    knowledge_published_at: datetime | None,
) -> list[FormulationWork]:
    """List every Formulation call a User's evidence asks for.

    A Formulation the User didn't reject, and not merged into another, is
    updated when its Pattern has
    Observations it hasn't assessed. A Pattern with no such Formulation,
    and not Faded, is looked at for a first one when it has never been
    looked at, when it got Observations since, or when knowledge was
    published since.

    Args:
        patterns: The User's Patterns.
        formulations: The User's Formulations.
        pattern_observations: The Observations linked to their Patterns.
        assessed: The Observations assessed for their Formulations.
        knowledge_published_at: When knowledge was last published; None if
            none is.

    Returns:
        The calls to make, in no order.
    """
    linked_by_pattern: dict[UUID, list[PatternObservation]] = {}
    for linked in pattern_observations:
        linked_by_pattern.setdefault(linked.pattern_id, []).append(linked)
    assessed_by_formulation: dict[UUID, set[UUID]] = {}
    for observation in assessed:
        assessed_by_formulation.setdefault(observation.formulation_id, set()).add(
            observation.observation_id
        )
    work: list[FormulationWork] = []
    for pattern in patterns:
        linked_to_pattern = linked_by_pattern.get(pattern.id, [])
        to_update = [
            formulation
            for formulation in formulations
            if formulation.pattern_id == pattern.id
            and formulation.rejected_at is None
            and formulation.merged_into_id is None
        ]
        for formulation in to_update:
            seen = assessed_by_formulation.get(formulation.id, set())
            new_evidence = sum(
                linked.observation.id not in seen for linked in linked_to_pattern
            )
            if new_evidence:
                work.append(FormulationWork(pattern, formulation, new_evidence))
        if to_update or pattern.status == PatternStatus.FADED or not linked_to_pattern:
            continue
        checked_at = pattern.formulation_checked_at
        new_evidence = sum(
            checked_at is None or linked.linked_at > checked_at
            for linked in linked_to_pattern
        )
        knowledge_is_newer = (
            checked_at is not None
            and knowledge_published_at is not None
            and knowledge_published_at > checked_at
        )
        if new_evidence or knowledge_is_newer:
            work.append(FormulationWork(pattern, None, new_evidence))
    return work


def oldest_check_first(rechecks: Sequence[FormulationWork]) -> list[FormulationWork]:
    """Order knowledge re-checks by how long they have waited.

    Args:
        rechecks: Knowledge-only re-checks.

    Returns:
        Them, Patterns made from a Lead first, then the Pattern looked at
        longest ago; the older Pattern first when two were looked at
        together.
    """
    return sorted(
        rechecks,
        key=lambda item: (
            not item.pattern.from_lead,
            item.pattern.formulation_checked_at or item.pattern.created_at,
            item.pattern.created_at,
        ),
    )


def shows_newer_knowledge(
    entries: Sequence[KnowledgeEntry], checked_at: datetime
) -> bool:
    """Say whether a Pattern's knowledge search shows something new to it.

    A version that only added examples or look-alike questions shows
    nothing new: only a change to an item's fit (its definition,
    indicators, applicability or mechanism) counts.

    Args:
        entries: The knowledge entries its Formulation call would be shown.
        checked_at: When the Pattern was last looked at for a Formulation.

    Returns:
        True when one of them went live, or had its fit changed, after that.
    """
    return any(
        entry.fit_changed_at is not None and entry.fit_changed_at > checked_at
        for entry in entries
    )


def pick_work(work: Sequence[FormulationWork], cap: int) -> list[FormulationWork]:
    """Pick the Formulation calls to make at this Conversation end.

    A Pattern made from a Lead that has no Formulation yet goes first of
    all: Zeph went after that moment, so it must not wait behind Patterns
    with more evidence. Then the knowledge re-check that has waited
    longest, so new knowledge reaches old Patterns even while others keep
    getting new evidence.

    Args:
        work: Every call the User's evidence asks for.
        cap: The most calls to make.

    Returns:
        At most `cap` calls: first Formulations for Patterns made from a
        Lead, then the longest-waiting knowledge re-check, then the ones
        with the most new evidence first, then updates before first
        Formulations, then the oldest, then the other re-checks,
        longest-waiting first. The rest wait for the next Conversation end.
    """
    rechecks = oldest_check_first([item for item in work if item.knowledge_recheck])
    most_urgent_first = sorted(
        [item for item in work if not item.knowledge_recheck],
        key=lambda item: (
            -item.new_evidence,
            item.formulation is None,
            (item.formulation or item.pattern).created_at,
        ),
    )
    lead_first = [
        item for item in most_urgent_first if is_first_look_at_a_lead_pattern(item)
    ]
    the_rest = [
        item for item in most_urgent_first if not is_first_look_at_a_lead_pattern(item)
    ]
    return [*lead_first, *rechecks[:1], *the_rest, *rechecks[1:]][: max(cap, 0)]


def is_first_look_at_a_lead_pattern(work: FormulationWork) -> bool:
    """Say whether a call looks for the first Formulation of a Lead's Pattern.

    Args:
        work: The call.

    Returns:
        True for a Pattern made from a Lead, with no Formulation and
        Observations not looked at yet; a knowledge re-check is not one.
    """
    return (
        work.pattern.from_lead
        and work.formulation is None
        and not work.knowledge_recheck
    )


def limits_from(settings: PlatformSettings) -> FormulationLimits:
    """Read the Formulation limits from the Platform Settings.

    Args:
        settings: The Platform Settings.

    Returns:
        The limits.
    """
    return FormulationLimits(
        open_per_pattern=settings.get(FORMULATIONS_OPEN_PER_PATTERN),
    )


def mark_shared(formulation: Formulation, now: datetime) -> Formulation | None:
    """Mark a Formulation shared with its User, which makes it Exploring.

    Args:
        formulation: The Formulation just shared.
        now: When it was sent.

    Returns:
        It shared and Exploring; None unless it was still Hypothesised.
    """
    if formulation.status != FormulationStatus.HYPOTHESISED:
        return None
    return replace(
        formulation,
        status=FormulationStatus.EXPLORING,
        shared_at=now,
        updated_at=now,
    )
