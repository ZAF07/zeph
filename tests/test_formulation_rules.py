import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from companion.core.formulation_rules import (
    NO_EVIDENCE,
    EvidenceCounts,
    FormulationLimits,
    FormulationWork,
    admit,
    count_evidence,
    formulation_status,
    list_work,
    pick_work,
    plan_statuses,
    ready_to_share,
    shows_newer_knowledge,
    with_status_from_evidence,
)
from companion.core.formulations import (
    NOT_ASSESSED_REASONING,
    FormulationAnswer,
    FormulationCall,
    pick_observations_to_show,
    plan_changes,
    read_formulation_answer,
)
from companion.core.models import (
    AssessedObservation,
    EvidenceStance,
    Formulation,
    FormulationStatus,
    KnowledgeEntry,
    KnowledgeType,
    Observation,
    ObservationType,
    Pattern,
    PatternObservation,
    PatternStatus,
)

USER_ID = uuid4()
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
LIMITS = FormulationLimits(open_per_pattern=2)
HYPOTHESISED = FormulationStatus.HYPOTHESISED
EXPLORING = FormulationStatus.EXPLORING
SUPPORTED = FormulationStatus.SUPPORTED_AND_RELEVANT
SET_ASIDE = FormulationStatus.SET_ASIDE
SUPPORTS = EvidenceStance.SUPPORTS
CONTRADICTS = EvidenceStance.CONTRADICTS
UNCLEAR = EvidenceStance.UNCLEAR


def pattern(**changes: Any) -> Pattern:
    """Build an Emerging Pattern."""
    values: dict[str, Any] = {
        "id": uuid4(),
        "user_id": USER_ID,
        "name": "Goes along, says nothing",
        "description": "They take on what is asked and keep quiet.",
        "situation": "Someone asks more of them than they want to give",
        "response": "They go along with it and say nothing",
        "status": PatternStatus.EMERGING,
        "first_observed_at": NOW - timedelta(days=10),
        "last_observed_at": NOW - timedelta(days=1),
        "created_at": NOW - timedelta(days=5),
        "updated_at": NOW - timedelta(days=1),
    }
    return Pattern(**{**values, **changes})


def formulation(
    pattern_id: UUID | None = None,
    status: FormulationStatus = HYPOTHESISED,
    **changes: Any,
) -> Formulation:
    """Build a Formulation of a Pattern."""
    values: dict[str, Any] = {
        "id": uuid4(),
        "user_id": USER_ID,
        "pattern_id": pattern_id or uuid4(),
        "observation_id": None,
        "knowledge_version_id": uuid4(),
        "hypothesis": "They may keep quiet to keep the peace.",
        "reasoning": "Each time, they named the other person's wish first.",
        "missing_evidence": ("What they fear would happen if they said no",),
        "exploration_questions": ("What goes through your mind just before?",),
        "status": status,
        "created_at": NOW - timedelta(days=3),
        "updated_at": NOW - timedelta(days=3),
    }
    return Formulation(**{**values, **changes})


def counts(
    supporting: int = 0,
    contradicting: int = 0,
    newest_supporting_days_ago: int = 2,
    newest_contradicting_days_ago: int = 5,
) -> EvidenceCounts:
    """Build a Formulation's evidence, added up."""
    return EvidenceCounts(
        supporting=supporting,
        contradicting=contradicting,
        newest_supporting_at=(
            NOW - timedelta(days=newest_supporting_days_ago) if supporting else None
        ),
        newest_contradicting_at=(
            NOW - timedelta(days=newest_contradicting_days_ago)
            if contradicting
            else None
        ),
    )


def linked(
    pattern_id: UUID, days_ago: int = 1, linked_days_ago: int | None = None
) -> PatternObservation:
    """Build an Observation linked to a Pattern as supporting it."""
    said_at = NOW - timedelta(days=days_ago)
    return PatternObservation(
        pattern_id=pattern_id,
        stance=SUPPORTS,
        linked_at=NOW - timedelta(days=linked_days_ago or days_ago),
        observation=Observation(
            id=uuid4(),
            user_id=USER_ID,
            message_id=uuid4(),
            type=ObservationType.BEHAVIOUR,
            description="They said yes to extra work.",
            source_excerpt="I said yes again",
            occurred_at=said_at,
            created_at=said_at,
        ),
    )


def assessed(
    formulation_id: UUID, observation: PatternObservation, stance: EvidenceStance
) -> AssessedObservation:
    """Build an Observation assessed for a Formulation."""
    return AssessedObservation(
        formulation_id=formulation_id,
        observation_id=observation.observation.id,
        stance=stance,
        occurred_at=observation.observation.occurred_at,
    )


def knowledge_entry(name: str) -> KnowledgeEntry:
    """Build a published knowledge entry."""
    return KnowledgeEntry(
        version_id=uuid4(),
        slug=name.lower().replace(" ", "-"),
        name=name,
        type=KnowledgeType.MECHANISM,
        version=1,
        framework=None,
        definition=f"What {name} is.",
        explanation=f"More about {name}.",
        mechanism=None,
    )


def proposal(
    knowledge: int | None = 1,
    evidence: dict[int, str] | None = None,
    **changes: Any,
) -> dict[str, Any]:
    """Build a Formulation as the model writes it."""
    return {
        "knowledge": knowledge,
        "hypothesis": "They may keep quiet to keep the peace.",
        "reasoning": "They name the other person's wish before their own.",
        "evidence": [
            {"observation": number, "stance": stance, "reasoning": "Their words."}
            for number, stance in (evidence or {1: "supports", 2: "supports"}).items()
        ],
        "missing_evidence": ["What they fear would happen"],
        "exploration_questions": ["What goes through your mind just before?"],
        **changes,
    }


def call_for(
    work: FormulationWork,
    shown: list[PatternObservation],
    entries: list[KnowledgeEntry],
    formulations: list[Formulation] | None = None,
    counts_by_id: dict[UUID, EvidenceCounts] | None = None,
    new_observation_ids: frozenset[UUID] | None = None,
    limits: FormulationLimits = LIMITS,
) -> FormulationCall:
    """Build what one Formulation call was shown."""
    return FormulationCall(
        work=work,
        observations_by_number=dict(enumerate(shown, start=1)),
        new_observation_ids=(
            frozenset(observation.observation.id for observation in shown)
            if new_observation_ids is None
            else new_observation_ids
        ),
        knowledge_by_number=dict(enumerate(entries, start=1)),
        formulations=formulations or [],
        counts_by_id=counts_by_id or {},
        limits=limits,
    )


def test_evidence_is_counted_by_stance_with_the_newest_of_each() -> None:
    older, newer = NOW - timedelta(days=9), NOW - timedelta(days=2)

    counted = count_evidence(
        [(SUPPORTS, older), (SUPPORTS, newer), (CONTRADICTS, older), (UNCLEAR, newer)]
    )

    assert counted == EvidenceCounts(
        supporting=2,
        contradicting=1,
        newest_supporting_at=newer,
        newest_contradicting_at=older,
    )
    assert count_evidence([]) == NO_EVIDENCE


@pytest.mark.parametrize(
    ("stored", "evidence", "expected"),
    [
        (formulation(), counts(supporting=2), HYPOTHESISED),
        (formulation(), counts(supporting=2, contradicting=2), HYPOTHESISED),
        (formulation(), counts(supporting=2, contradicting=3), SET_ASIDE),
        (formulation(shared_at=NOW), counts(supporting=2), EXPLORING),
        (
            formulation(status=EXPLORING, shared_at=NOW),
            counts(supporting=1, contradicting=2),
            SET_ASIDE,
        ),
        (
            formulation(status=EXPLORING, shared_at=NOW, recognised_at=NOW),
            counts(supporting=3),
            SUPPORTED,
        ),
        (
            formulation(status=EXPLORING, shared_at=NOW, recognised_at=NOW),
            counts(supporting=1),
            SUPPORTED,
        ),
        (formulation(recognised_at=None), counts(supporting=9), HYPOTHESISED),
        (
            formulation(status=SUPPORTED, shared_at=NOW, recognised_at=NOW),
            counts(supporting=3, contradicting=4),
            SET_ASIDE,
        ),
        (
            formulation(status=EXPLORING, shared_at=NOW, rejected_at=NOW),
            counts(supporting=9),
            SET_ASIDE,
        ),
    ],
)
def test_status_follows_the_evidence_and_the_users_reactions(
    stored: Formulation, evidence: EvidenceCounts, expected: FormulationStatus
) -> None:
    assert formulation_status(stored, evidence) == expected


def test_set_aside_by_evidence_reopens_as_hypothesised_on_new_support() -> None:
    set_aside = formulation(status=SET_ASIDE, shared_at=NOW - timedelta(days=20))

    still_outnumbered = with_status_from_evidence(
        set_aside, counts(supporting=2, contradicting=3), NOW
    )
    reopened = with_status_from_evidence(
        set_aside, counts(supporting=3, contradicting=3), NOW
    )

    assert still_outnumbered == set_aside
    assert reopened.status == HYPOTHESISED
    assert reopened.shared_at is None
    assert reopened.updated_at == NOW


def test_a_rejected_formulation_never_reopens_whatever_the_support() -> None:
    rejected = formulation(status=SET_ASIDE, rejected_at=NOW - timedelta(days=30))

    after_more_support = with_status_from_evidence(rejected, counts(supporting=12), NOW)

    assert after_more_support == rejected
    assert (
        plan_statuses([rejected], {rejected.id: counts(supporting=12)}, LIMITS, NOW)
        == []
    )


def test_an_unchanged_status_leaves_the_formulation_as_it_was() -> None:
    stored = formulation()

    assert with_status_from_evidence(stored, counts(supporting=2), NOW) is stored


def test_statuses_are_planned_for_every_formulation_that_changes() -> None:
    contradicted = formulation()
    steady = formulation()
    to_reopen = formulation(status=SET_ASIDE)

    changed = plan_statuses(
        [contradicted, steady, to_reopen],
        {
            contradicted.id: counts(supporting=1, contradicting=2),
            steady.id: counts(supporting=2),
            to_reopen.id: counts(supporting=2, contradicting=1),
        },
        LIMITS,
        NOW,
    )

    assert {(changed_one.id, changed_one.status) for changed_one in changed} == {
        (contradicted.id, SET_ASIDE),
        (to_reopen.id, HYPOTHESISED),
    }


def test_a_set_aside_formulation_stays_set_aside_while_its_pattern_is_full() -> None:
    pattern_id = uuid4()
    open_ones = [formulation(pattern_id), formulation(pattern_id)]
    to_reopen = formulation(pattern_id, status=SET_ASIDE)
    evidence = {
        **{open_one.id: counts(supporting=2) for open_one in open_ones},
        to_reopen.id: counts(supporting=3),
    }

    assert plan_statuses([*open_ones, to_reopen], evidence, LIMITS, NOW) == []


def test_a_set_aside_formulation_reopens_however_many_the_user_has_open() -> None:
    open_ones = [formulation() for _ in range(9)]
    to_reopen = formulation(status=SET_ASIDE)
    evidence = {
        **{open_one.id: counts(supporting=2) for open_one in open_ones},
        to_reopen.id: counts(supporting=3),
    }

    [reopened] = plan_statuses([*open_ones, to_reopen], evidence, LIMITS, NOW)

    assert (reopened.id, reopened.status) == (to_reopen.id, HYPOTHESISED)


def test_setting_one_aside_makes_room_for_another_to_reopen() -> None:
    pattern_id = uuid4()
    contradicted, steady = formulation(pattern_id), formulation(pattern_id)
    to_reopen = formulation(pattern_id, status=SET_ASIDE)

    changed = plan_statuses(
        [contradicted, steady, to_reopen],
        {
            contradicted.id: counts(supporting=1, contradicting=3),
            steady.id: counts(supporting=2),
            to_reopen.id: counts(supporting=3),
        },
        LIMITS,
        NOW,
    )

    assert {(changed_one.id, changed_one.status) for changed_one in changed} == {
        (contradicted.id, SET_ASIDE),
        (to_reopen.id, HYPOTHESISED),
    }


def test_a_new_formulation_is_admitted_while_its_pattern_has_room() -> None:
    pattern_id = uuid4()
    open_ones = [formulation(pattern_id), formulation(), formulation()]

    admission = admit(pattern_id, 1, open_ones, {}, LIMITS)

    assert admission.admitted
    assert admission.replaced is None


def test_set_aside_formulations_take_no_room() -> None:
    pattern_id = uuid4()
    open_ones = [formulation(pattern_id)]

    assert admit(pattern_id, 1, open_ones, {}, LIMITS).admitted


def test_a_user_with_many_open_formulations_still_gets_a_new_one() -> None:
    open_ones = [formulation() for _ in range(9)]

    assert admit(uuid4(), 0, open_ones, {}, LIMITS).admitted


def test_a_stronger_third_replaces_the_patterns_weakest_hypothesised_one() -> None:
    pattern_id = uuid4()
    weak, strong = formulation(pattern_id), formulation(pattern_id)
    evidence = {weak.id: counts(supporting=2), strong.id: counts(supporting=4)}

    admission = admit(pattern_id, 3, [weak, strong], evidence, LIMITS)

    assert admission.admitted
    assert admission.replaced == weak


def test_a_third_that_is_no_stronger_is_not_admitted() -> None:
    pattern_id = uuid4()
    weak, strong = formulation(pattern_id), formulation(pattern_id)
    evidence = {weak.id: counts(supporting=2), strong.id: counts(supporting=4)}

    assert not admit(pattern_id, 2, [weak, strong], evidence, LIMITS).admitted


def test_a_shared_formulation_is_never_replaced() -> None:
    pattern_id = uuid4()
    exploring = formulation(pattern_id, status=EXPLORING, shared_at=NOW)
    supported = formulation(pattern_id, status=SUPPORTED)
    evidence = {exploring.id: counts(supporting=2), supported.id: counts(supporting=3)}

    assert not admit(pattern_id, 9, [exploring, supported], evidence, LIMITS).admitted


def test_a_user_with_many_open_still_swaps_the_weaker_of_a_full_pattern() -> None:
    pattern_id = uuid4()
    weak, strong = formulation(pattern_id), formulation(pattern_id)
    others = [formulation() for _ in range(3)]
    evidence = {weak.id: counts(supporting=1), strong.id: counts(supporting=4)}

    admission = admit(pattern_id, 3, [weak, strong, *others], evidence, LIMITS)

    assert admission.replaced == weak


def test_the_open_limits_are_admin_set() -> None:
    pattern_id = uuid4()
    wider = replace(LIMITS, open_per_pattern=3)
    open_ones = [formulation(pattern_id), formulation(pattern_id)]

    assert admit(pattern_id, 0, open_ones, {}, wider).admitted
    assert not admit(pattern_id, 0, open_ones, {}, LIMITS).admitted


def share_ready(
    stored: Formulation, evidence: EvidenceCounts, published: bool = True
) -> bool:
    """Ask whether a Formulation is ready to share."""
    return ready_to_share(
        stored, evidence, {stored.knowledge_version_id} if published else set()
    )


def test_a_hypothesised_formulation_with_two_supporting_is_ready_to_share() -> None:
    assert share_ready(formulation(), counts(supporting=2))


def test_one_supporting_observation_is_not_enough_to_share() -> None:
    assert not share_ready(formulation(), counts(supporting=1))


def test_a_formulation_whose_knowledge_is_no_longer_published_is_not_shared() -> None:
    assert not share_ready(formulation(), counts(supporting=2), published=False)


def test_a_contradiction_newer_than_the_newest_support_holds_the_share() -> None:
    newer_contradiction = counts(
        supporting=3,
        contradicting=1,
        newest_supporting_days_ago=4,
        newest_contradicting_days_ago=1,
    )
    older_contradiction = counts(
        supporting=3,
        contradicting=1,
        newest_supporting_days_ago=1,
        newest_contradicting_days_ago=4,
    )

    assert not share_ready(formulation(), newer_contradiction)
    assert share_ready(formulation(), older_contradiction)


def test_other_formulations_never_hold_a_share_back() -> None:
    """Share times, reactions and how many are Exploring are not read (GRILL Q6)."""
    ready = formulation()
    others = [
        formulation(status=EXPLORING, shared_at=NOW - timedelta(hours=1)),
        formulation(status=EXPLORING, shared_at=NOW - timedelta(days=2)),
        formulation(status=SUPPORTED, shared_at=NOW - timedelta(days=1)),
    ]

    assert ready_to_share(
        ready,
        counts(supporting=2),
        {ready.knowledge_version_id, *(other.knowledge_version_id for other in others)},
    )


@pytest.mark.parametrize("status", [EXPLORING, SUPPORTED, SET_ASIDE])
def test_only_a_hypothesised_formulation_is_ready_to_share(
    status: FormulationStatus,
) -> None:
    assert not share_ready(formulation(status=status), counts(supporting=5))


def test_a_pattern_with_no_formulation_is_work_with_all_its_observations_new() -> None:
    unexplained = pattern()
    observations = [linked(unexplained.id, 3), linked(unexplained.id, 1)]

    assert list_work([unexplained], [], observations, [], None) == [
        FormulationWork(unexplained, None, 2)
    ]


def test_a_formulation_is_work_when_its_pattern_has_unassessed_observations() -> None:
    explained = pattern()
    old, new = linked(explained.id, 5), linked(explained.id, 1)
    stored = formulation(explained.id)

    work = list_work(
        [explained], [stored], [old, new], [assessed(stored.id, old, SUPPORTS)], None
    )

    assert work == [FormulationWork(explained, stored, 1)]


def test_a_formulation_with_everything_assessed_is_no_work() -> None:
    explained = pattern()
    old = linked(explained.id, 5)
    stored = formulation(explained.id)

    assert (
        list_work(
            [explained], [stored], [old], [assessed(stored.id, old, SUPPORTS)], None
        )
        == []
    )


def test_a_rejected_formulation_is_never_updated_and_its_pattern_is_asked_anew() -> (
    None
):
    explained = pattern()
    observations = [linked(explained.id, 5), linked(explained.id, 1)]
    rejected = formulation(explained.id, status=SET_ASIDE, rejected_at=NOW)

    assert list_work([explained], [rejected], observations, [], None) == [
        FormulationWork(explained, None, 2)
    ]


def test_a_pattern_nothing_fitted_waits_for_new_observations() -> None:
    checked = pattern(formulation_checked_at=NOW - timedelta(days=2))
    seen_before = [linked(checked.id, 5), linked(checked.id, 4)]
    seen_since = linked(checked.id, 1)

    assert list_work([checked], [], seen_before, [], None) == []
    assert list_work([checked], [], [*seen_before, seen_since], [], None) == [
        FormulationWork(checked, None, 1)
    ]


def test_a_pattern_nothing_fitted_is_asked_again_once_knowledge_is_published() -> None:
    checked = pattern(formulation_checked_at=NOW - timedelta(days=2))
    seen_before = [linked(checked.id, 5), linked(checked.id, 4)]

    older_knowledge = list_work([checked], [], seen_before, [], NOW - timedelta(days=3))
    newer_knowledge = list_work([checked], [], seen_before, [], NOW - timedelta(days=1))

    assert older_knowledge == []
    assert newer_knowledge == [FormulationWork(checked, None, 0)]


def test_a_pattern_with_new_observations_is_not_a_knowledge_recheck() -> None:
    checked = pattern(formulation_checked_at=NOW - timedelta(days=2))
    observations = [linked(checked.id, 5), linked(checked.id, 1)]

    work = list_work([checked], [], observations, [], NOW - timedelta(days=1))

    assert work == [FormulationWork(checked, None, 1)]


def recheck(checked_days_ago: int) -> FormulationWork:
    """Build a knowledge-only re-check of a Pattern checked some days ago."""
    checked = pattern(formulation_checked_at=NOW - timedelta(days=checked_days_ago))
    return FormulationWork(checked, None, 0)


def test_the_recheck_waiting_longest_gets_the_first_slot() -> None:
    newer, oldest = recheck(2), recheck(5)
    with_evidence = [FormulationWork(pattern(), None, count) for count in (4, 3, 2)]

    picked = pick_work([*with_evidence, newer, oldest], cap=3)

    assert picked == [oldest, with_evidence[0], with_evidence[1]]


def test_rechecks_fill_slots_new_evidence_leaves_empty() -> None:
    first, second, third = recheck(5), recheck(4), recheck(3)
    with_evidence = FormulationWork(pattern(), None, 2)

    picked = pick_work([third, with_evidence, second, first], cap=3)

    assert picked == [first, with_evidence, second]


def test_every_recheck_is_reached_while_new_evidence_keeps_coming() -> None:
    """Over several Conversation ends, each waiting re-check gets its turn."""
    waiting = [recheck(days_ago) for days_ago in (3, 9, 6, 4)]
    reached: list[FormulationWork] = []

    for _ in range(len(waiting)):
        fresh_evidence = [FormulationWork(pattern(), None, 5) for _ in range(3)]
        picked = pick_work([*fresh_evidence, *waiting], cap=3)
        [done] = [item for item in picked if item.knowledge_recheck]
        reached.append(done)
        waiting.remove(done)

    assert [item.pattern.formulation_checked_at for item in reached] == [
        NOW - timedelta(days=days_ago) for days_ago in (9, 6, 4, 3)
    ]


def test_rechecks_checked_together_go_older_pattern_first() -> None:
    checked_at = NOW - timedelta(days=5)
    newer = FormulationWork(
        pattern(formulation_checked_at=checked_at, created_at=NOW - timedelta(days=7)),
        None,
        0,
    )
    older = FormulationWork(
        pattern(formulation_checked_at=checked_at, created_at=NOW - timedelta(days=9)),
        None,
        0,
    )

    assert pick_work([newer, older], cap=1) == [older]


def test_only_knowledge_published_since_the_check_makes_a_recheck_due() -> None:
    checked_at = NOW - timedelta(days=2)
    before = replace(knowledge_entry("Avoidance"), fit_changed_at=checked_at)
    after = replace(knowledge_entry("Rumination"), fit_changed_at=NOW)
    never = knowledge_entry("Old seed")

    assert shows_newer_knowledge([before, after], checked_at)
    assert not shows_newer_knowledge([before, never], checked_at)
    assert not shows_newer_knowledge([], checked_at)


def test_a_faded_pattern_gets_no_first_formulation() -> None:
    faded = pattern(status=PatternStatus.FADED)

    assert list_work([faded], [], [linked(faded.id, 100)], [], None) == []


def test_the_call_cap_takes_the_most_new_evidence_first_and_the_rest_wait() -> None:
    patterns = [pattern() for _ in range(5)]
    work = [
        FormulationWork(patterns[0], None, 1),
        FormulationWork(patterns[1], formulation(patterns[1].id), 4),
        FormulationWork(patterns[2], None, 2),
        FormulationWork(patterns[3], formulation(patterns[3].id), 2),
        FormulationWork(patterns[4], None, 3),
    ]

    picked = pick_work(work, cap=3)

    assert [item.new_evidence for item in picked] == [4, 3, 2]
    assert picked[2].formulation is not None
    assert pick_work(work, cap=0) == []
    assert len(pick_work(work, cap=20)) == 5


def test_unassessed_observations_are_shown_before_assessed_ones() -> None:
    pattern_id = uuid4()
    observations = [linked(pattern_id, days_ago) for days_ago in (9, 7, 5, 3, 1)]
    assessed_ids = {observations[3].observation.id, observations[4].observation.id}

    shown = pick_observations_to_show(observations, assessed_ids, limit=4)
    fewer = pick_observations_to_show(observations, assessed_ids, limit=2)

    assert shown == [observations[0], observations[1], observations[2], observations[4]]
    assert fewer == [observations[1], observations[2]]


@pytest.mark.parametrize(
    "answer",
    [
        "not json",
        "[]",
        json.dumps({"competing": []}),
        json.dumps({"formulation": "a text"}),
        json.dumps({"formulation": None, "competing": "none"}),
    ],
)
def test_an_answer_that_is_not_the_asked_shape_is_unreadable(answer: str) -> None:
    assert read_formulation_answer(answer) is None


def test_an_answer_is_read_from_inside_a_code_fence() -> None:
    answer = "```json\n" + json.dumps({"formulation": None}) + "\n```"

    assert read_formulation_answer(answer) == FormulationAnswer(None, [])


def test_a_first_formulation_links_a_shown_entry_and_keeps_its_evidence() -> None:
    unexplained = pattern()
    shown = [linked(unexplained.id, 3), linked(unexplained.id, 1)]
    entries = [knowledge_entry("Perfectionism"), knowledge_entry("People-pleasing")]
    call = call_for(FormulationWork(unexplained, None, 2), shown, entries)

    changes = plan_changes(
        FormulationAnswer(
            proposal(knowledge=2, evidence={1: "supports", 2: "unclear"}), []
        ),
        call,
        NOW,
    )

    [added] = changes.added
    assert added.knowledge_version_id == entries[1].version_id
    assert added.status == HYPOTHESISED
    assert added.pattern_id == unexplained.id
    assert added.missing_evidence == ("What they fear would happen",)
    assert added.exploration_questions == ("What goes through your mind just before?",)
    assert {(link.observation_id, link.stance) for link in changes.evidence} == {
        (shown[0].observation.id, SUPPORTS),
        (shown[1].observation.id, UNCLEAR),
    }
    assert {link.formulation_id for link in changes.evidence} == {added.id}


@pytest.mark.parametrize("named", [3, 0, -1, "People-pleasing", 1.5, True])
def test_a_link_to_a_knowledge_entry_that_was_not_shown_is_refused(named: Any) -> None:
    unexplained = pattern()
    shown = [linked(unexplained.id, 3), linked(unexplained.id, 1)]
    entries = [knowledge_entry("Perfectionism"), knowledge_entry("People-pleasing")]
    call = call_for(FormulationWork(unexplained, None, 2), shown, entries)

    changes = plan_changes(
        FormulationAnswer(proposal(knowledge=named), [proposal(knowledge=1)]),
        call,
        NOW,
    )

    assert changes.added == ()
    assert changes.evidence == ()


def test_none_fits_creates_nothing() -> None:
    unexplained = pattern()
    shown = [linked(unexplained.id, 3), linked(unexplained.id, 1)]
    call = call_for(
        FormulationWork(unexplained, None, 2), shown, [knowledge_entry("Avoidance")]
    )

    changes = plan_changes(FormulationAnswer(None, [proposal(knowledge=1)]), call, NOW)

    assert changes.added == ()
    assert changes.evidence == ()


@pytest.mark.parametrize(
    "written",
    [
        proposal(knowledge=None),
        proposal(hypothesis="  "),
        proposal(reasoning=None),
        proposal(evidence={1: "unclear", 2: "unclear"}),
        proposal(evidence={1: "contradicts", 2: "contradicts", 3: "supports"}),
        proposal(evidence={9: "supports"}),
        proposal(evidence={1: "proves"}),
    ],
)
def test_a_first_formulation_without_what_it_needs_is_dropped(
    written: dict[str, Any],
) -> None:
    unexplained = pattern()
    shown = [linked(unexplained.id, days_ago) for days_ago in (5, 3, 1)]
    call = call_for(
        FormulationWork(unexplained, None, 3), shown, [knowledge_entry("Avoidance")]
    )

    assert plan_changes(FormulationAnswer(written, []), call, NOW).added == ()


def test_an_update_assesses_the_new_observations_and_rewrites_the_hypothesis() -> None:
    explained = pattern()
    old, new, unmentioned = (linked(explained.id, days_ago) for days_ago in (5, 2, 1))
    entries = [knowledge_entry("People-pleasing"), knowledge_entry("Avoidance")]
    stored = formulation(explained.id, knowledge_version_id=entries[0].version_id)
    call = call_for(
        FormulationWork(explained, stored, 2),
        [old, new, unmentioned],
        entries,
        formulations=[stored],
        new_observation_ids=frozenset({new.observation.id, unmentioned.observation.id}),
    )

    changes = plan_changes(
        FormulationAnswer(
            proposal(
                knowledge=2,
                hypothesis="They may avoid the discomfort of a refusal.",
                evidence={1: "contradicts", 2: "supports"},
            ),
            [],
        ),
        call,
        NOW,
    )

    [updated] = changes.updated
    assert updated.id == stored.id
    assert updated.hypothesis == "They may avoid the discomfort of a refusal."
    assert updated.knowledge_version_id == entries[1].version_id
    assert updated.updated_at == NOW
    assert updated.status == stored.status
    assert {
        (link.observation_id, link.stance, link.reasoning) for link in changes.evidence
    } == {
        (new.observation.id, SUPPORTS, "Their words."),
        (unmentioned.observation.id, UNCLEAR, NOT_ASSESSED_REASONING),
    }


def test_an_update_naming_no_entry_keeps_the_pinned_knowledge_version() -> None:
    explained = pattern()
    new = linked(explained.id, 1)
    stored = formulation(explained.id)
    call = call_for(
        FormulationWork(explained, stored, 1),
        [new],
        [knowledge_entry("Avoidance")],
        formulations=[stored],
    )

    changes = plan_changes(
        FormulationAnswer(proposal(knowledge=None, evidence={1: "supports"}), []),
        call,
        NOW,
    )

    assert changes.updated[0].knowledge_version_id == stored.knowledge_version_id


@pytest.mark.parametrize(
    "written", [proposal(knowledge=7, evidence={1: "supports"}), None]
)
def test_a_refused_or_none_fits_update_keeps_the_formulation_and_isnt_asked_again(
    written: dict[str, Any] | None,
) -> None:
    explained = pattern()
    new = linked(explained.id, 1)
    stored = formulation(explained.id)
    call = call_for(
        FormulationWork(explained, stored, 1),
        [new],
        [knowledge_entry("Avoidance"), knowledge_entry("Perfectionism")],
        formulations=[stored],
    )

    changes = plan_changes(
        FormulationAnswer(written, [proposal(knowledge=2)]), call, NOW
    )

    assert changes.updated == ()
    assert changes.added == ()
    assert [
        (link.formulation_id, link.observation_id, link.stance, link.reasoning)
        for link in changes.evidence
    ] == [(stored.id, new.observation.id, UNCLEAR, NOT_ASSESSED_REASONING)]


def test_a_new_formulation_stores_an_observation_it_did_not_assess_as_unclear() -> None:
    unexplained = pattern()
    shown = [linked(unexplained.id, days_ago) for days_ago in (5, 3, 1)]
    call = call_for(
        FormulationWork(unexplained, None, 3), shown, [knowledge_entry("Avoidance")]
    )

    changes = plan_changes(
        FormulationAnswer(proposal(evidence={1: "supports", 2: "contradicts"}), []),
        call,
        NOW,
    )

    assert {(link.observation_id, link.stance) for link in changes.evidence} == {
        (shown[0].observation.id, SUPPORTS),
        (shown[1].observation.id, CONTRADICTS),
        (shown[2].observation.id, UNCLEAR),
    }


def test_a_pattern_never_ends_a_call_with_more_open_formulations_than_its_limit() -> (
    None
):
    unexplained = pattern()
    shown = [linked(unexplained.id, days_ago) for days_ago in (7, 5, 3, 1)]
    entries = [knowledge_entry(name) for name in ("One", "Two", "Three", "Four")]
    stored_elsewhere = formulation()
    call = call_for(
        FormulationWork(unexplained, None, 4),
        shown,
        entries,
        formulations=[stored_elsewhere],
    )
    one_support = {1: "supports"}
    two_supports = {1: "supports", 2: "supports"}
    four_supports = {1: "supports", 2: "supports", 3: "supports", 4: "supports"}

    changes = plan_changes(
        FormulationAnswer(
            proposal(knowledge=1, evidence=one_support),
            [
                proposal(knowledge=2, evidence=two_supports),
                proposal(knowledge=3, evidence=four_supports),
                proposal(knowledge=4, evidence=one_support),
            ],
        ),
        call,
        NOW,
    )

    assert [added.knowledge_version_id for added in changes.added] == [
        entries[1].version_id,
        entries[2].version_id,
    ]
    assert changes.removed_ids == ()
    assert {link.formulation_id for link in changes.evidence} == {
        added.id for added in changes.added
    }


def test_a_strong_competing_explanation_becomes_its_own_formulation() -> None:
    explained = pattern()
    shown = [linked(explained.id, 3), linked(explained.id, 1)]
    entries = [knowledge_entry("People-pleasing"), knowledge_entry("Avoidance")]
    stored = formulation(explained.id, knowledge_version_id=entries[0].version_id)
    call = call_for(
        FormulationWork(explained, stored, 2), shown, entries, formulations=[stored]
    )

    changes = plan_changes(
        FormulationAnswer(
            proposal(knowledge=1),
            [proposal(knowledge=2, hypothesis="They may avoid conflict.")],
        ),
        call,
        NOW,
    )

    [competing] = changes.added
    assert competing.hypothesis == "They may avoid conflict."
    assert competing.knowledge_version_id == entries[1].version_id
    assert changes.removed_ids == ()


def test_a_competing_explanation_on_the_same_knowledge_entry_is_dropped() -> None:
    explained = pattern()
    shown = [linked(explained.id, 3), linked(explained.id, 1)]
    entries = [knowledge_entry("People-pleasing"), knowledge_entry("Avoidance")]
    call = call_for(FormulationWork(explained, None, 2), shown, entries)

    changes = plan_changes(
        FormulationAnswer(
            proposal(knowledge=1), [proposal(knowledge=1), proposal(knowledge=9)]
        ),
        call,
        NOW,
    )

    assert len(changes.added) == 1


def test_a_stronger_competing_explanation_replaces_the_weakest_of_a_full_pattern() -> (
    None
):
    explained = pattern()
    shown = [linked(explained.id, days_ago) for days_ago in (5, 3, 1)]
    entries = [knowledge_entry(name) for name in ("One", "Two", "Three")]
    updated_one = formulation(explained.id, knowledge_version_id=entries[0].version_id)
    weak = formulation(explained.id, knowledge_version_id=entries[1].version_id)
    call = call_for(
        FormulationWork(explained, updated_one, 3),
        shown,
        entries,
        formulations=[updated_one, weak],
        counts_by_id={
            updated_one.id: counts(supporting=4),
            weak.id: counts(supporting=1),
        },
    )
    all_support = {1: "supports", 2: "supports", 3: "supports"}

    changes = plan_changes(
        FormulationAnswer(
            proposal(knowledge=1, evidence=all_support),
            [proposal(knowledge=3, evidence=all_support)],
        ),
        call,
        NOW,
    )

    assert changes.removed_ids == (weak.id,)
    assert [added.knowledge_version_id for added in changes.added] == [
        entries[2].version_id
    ]


def test_a_competing_explanation_is_kept_however_many_the_user_has_open() -> None:
    explained = pattern()
    shown = [linked(explained.id, 3), linked(explained.id, 1)]
    entries = [knowledge_entry("People-pleasing"), knowledge_entry("Avoidance")]
    stored = formulation(explained.id, knowledge_version_id=entries[0].version_id)
    others = [formulation() for _ in range(4)]
    call = call_for(
        FormulationWork(explained, stored, 2),
        shown,
        entries,
        formulations=[stored, *others],
    )

    changes = plan_changes(
        FormulationAnswer(proposal(knowledge=1), [proposal(knowledge=2)]), call, NOW
    )

    assert len(changes.added) == 1
    assert len(changes.updated) == 1
