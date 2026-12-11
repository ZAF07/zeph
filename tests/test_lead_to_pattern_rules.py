"""The plain rules that carry a Lead to a Journey (moment-to-journey issue 06)."""

from dataclasses import replace
from typing import Any
from uuid import uuid4

from companion.core.direction_rules import DueFacts, ListingFacts, journeys_to_list
from companion.core.direction_rules import due_journey as pick_due_journey
from companion.core.formulation_rules import FormulationWork, pick_work
from companion.core.leads import (
    LeadOutcome,
    OpenLead,
    lead_curiosity_after,
    moment_parts,
    open_leads,
    settle_raised_lead,
)
from companion.core.models import (
    CuriosityOutcome,
    CuriosityState,
    EvidenceStance,
    JourneyStage,
    LeadChoice,
    LearningAimStatus,
    Observation,
    PatternStatus,
    ThreadReaction,
    Tier,
)
from companion.core.patterns import (
    describe_open_leads,
    lead_curiosity_changes,
    lead_pattern_changes,
    plan_lead_patterns,
    plan_new_patterns,
    read_pattern_answer,
    without_patterns_a_lead_made,
)
from tests.test_due_journey_rules import NOW as DUE_NOW
from tests.test_due_journey_rules import ROOMY, journey
from tests.test_formulation_rules import formulation, recheck
from tests.test_formulation_rules import pattern as stored_pattern
from tests.test_lead_rules import MOMENT, lead_aim, lead_curiosity, plan
from tests.test_pattern_rules import NOW, USER_ID, moment, new_pattern, shown

SITUATION = "when she needed support, her daughter and twin weren't there"
CHAT = uuid4()


def named(*numbers: int, lead: int = 1, **fields: Any) -> dict[str, Any]:
    """A Lead's Occasions as the Pattern model writes them."""
    return {
        "lead": lead,
        "observations": [
            {"observation": number, "reasoning": "Gave and got nothing back."}
            for number in numbers
        ],
        **fields,
    }


def outcome_of(
    lead: OpenLead, new: list[Observation], entries: list[Any], **more: Any
) -> LeadOutcome:
    """What the Pattern step finds for one Lead shown some new Observations."""
    [outcome] = plan_lead_patterns(
        entries,
        {1: lead},
        shown(new, more.get("earlier", [])),
        more.get("same_occasions", {}),
        USER_ID,
        NOW,
    )
    return outcome


def test_a_moment_splits_into_its_situation_and_response() -> None:
    assert moment_parts(MOMENT) == (SITUATION, "gives up")
    assert moment_parts("boss took credit -> smiled") == ("boss took credit", "smiled")


def test_a_moment_with_no_arrow_is_both_parts() -> None:
    assert moment_parts(" giving up on family ") == (
        "giving up on family",
        "giving up on family",
    )
    assert moment_parts("→ gives up") == ("→ gives up", "→ gives up")


def test_the_chats_own_lead_and_saved_leads_are_open() -> None:
    older = lead_curiosity(created_at=NOW.replace(year=2025))
    raised = lead_curiosity(state=CuriosityState.RAISED, times_raised=1)

    leads = open_leads([plan(lead_aim(), LeadChoice.ASK)], [raised, older])

    assert leads == [
        OpenLead(moment=MOMENT, curiosity=older),
        OpenLead(moment=MOMENT, curiosity=raised),
        OpenLead(moment=MOMENT),
    ]


def test_a_lead_its_aim_marked_learned_is_still_open_for_code_to_count() -> None:
    learned = lead_aim(status=LearningAimStatus.LEARNED)

    assert open_leads([plan(learned, LeadChoice.REFLECT)], []) == [
        OpenLead(moment=MOMENT)
    ]


def test_a_brushed_off_or_closed_lead_is_not_open() -> None:
    brushed_off = lead_curiosity(
        state=CuriosityState.RAISED, reaction=ThreadReaction.BRUSHED_OFF
    )
    closed = lead_curiosity(state=CuriosityState.CLOSED)
    chat = [
        plan(lead_aim(), LeadChoice.ASK),
        plan(lead_aim(), LeadChoice.ASKED_TO_STOP),
    ]

    assert open_leads(chat, [brushed_off, closed]) == []


def test_a_carried_leads_aim_is_not_a_second_lead() -> None:
    carried = lead_curiosity(state=CuriosityState.RAISED, times_raised=1)
    aim = replace(lead_aim(), curiosity_id=carried.id)

    assert open_leads([plan(aim, LeadChoice.ASK)], [carried]) == [
        OpenLead(moment=MOMENT, curiosity=carried)
    ]


def test_two_occasions_in_one_chat_make_the_pattern_from_the_lead() -> None:
    daughter = moment("when she was in hospital in March", CHAT)
    friends = moment("at her birthday last week", CHAT)

    outcome = outcome_of(OpenLead(MOMENT), [daughter, friends], [named(1, 2)])

    made = outcome.pattern
    assert made is not None
    assert (made.situation, made.response) == (SITUATION, "gives up")
    assert (made.name, made.description) == ("Gives up", MOMENT)
    assert (made.status, made.from_lead) == (PatternStatus.EMERGING, True)
    evidence = lead_pattern_changes([outcome], NOW).evidence
    assert {link.observation_id for link in evidence} == {daughter.id, friends.id}
    assert {link.stance for link in evidence} == {EvidenceStance.SUPPORTS}
    assert {link.pattern_id for link in evidence} == {made.id}


def test_the_models_name_and_description_are_used_when_given() -> None:
    new = [moment("in March", CHAT), moment("last week", CHAT)]
    entry = named(1, 2, name="Gives, gets nothing back", description="They give.")

    made = outcome_of(OpenLead(MOMENT), new, [entry]).pattern

    assert made is not None
    assert (made.name, made.description) == ("Gives, gets nothing back", "They give.")


def test_one_occasion_makes_no_pattern_and_is_kept_for_the_lead() -> None:
    daughter = moment("when she was in hospital in March", CHAT)

    outcome = outcome_of(OpenLead(MOMENT), [daughter], [named(1)])

    assert outcome.pattern is None
    assert outcome.occasion_ids == (daughter.id,)


def test_the_same_moment_told_twice_or_a_belief_is_not_a_second_occasion() -> None:
    daughter = moment("when she was in hospital in March", CHAT)
    told_again = moment("that time in hospital", CHAT)
    belief = moment(None, CHAT)

    outcome = outcome_of(
        OpenLead(MOMENT),
        [daughter, told_again, belief],
        [named(1, 2, 3)],
        same_occasions={told_again.id: daughter.id},
    )

    assert outcome.pattern is None
    assert set(outcome.occasion_ids) == {daughter.id, told_again.id, belief.id}


def test_an_occasion_from_an_earlier_chat_counts_with_a_new_one() -> None:
    first_chat = moment("when she was in hospital in March", uuid4())
    carried = lead_curiosity(occasion_ids=(first_chat.id,))
    in_a_long_story = moment("when her friends skipped her birthday", CHAT)

    outcome = outcome_of(
        OpenLead(MOMENT, carried),
        [in_a_long_story],
        [named(1)],
        earlier=[first_chat],
    )

    assert outcome.pattern is not None
    assert set(outcome.occasion_ids) == {first_chat.id, in_a_long_story.id}


def test_an_observation_found_before_that_was_deleted_no_longer_counts() -> None:
    carried = lead_curiosity(occasion_ids=(uuid4(),))

    outcome = outcome_of(
        OpenLead(MOMENT, carried), [moment("last week", CHAT)], [named(1)]
    )

    assert outcome.pattern is None


def test_a_lead_the_model_says_nothing_about_keeps_what_it_had() -> None:
    first_chat = moment("in March", uuid4())
    carried = lead_curiosity(occasion_ids=(first_chat.id,))

    outcome = outcome_of(
        OpenLead(MOMENT, carried),
        [moment("unrelated", CHAT)],
        [named(1, lead=7), "not an entry"],
        earlier=[first_chat],
    )

    assert (outcome.pattern, outcome.occasion_ids) == (None, (first_chat.id,))


def test_the_models_own_new_pattern_for_a_leads_moment_is_dropped() -> None:
    new = [moment("in March", CHAT), moment("last week", CHAT), moment("May", CHAT)]
    observations = shown(new, [])
    from_leads = lead_pattern_changes(
        plan_lead_patterns(
            [named(1, 2)], {1: OpenLead(MOMENT)}, observations, {}, USER_ID, NOW
        ),
        NOW,
    )
    rests_on = [
        {"observation": 1, "reasoning": "r"},
        {"observation": 2, "reasoning": "r"},
    ]
    another = [*rests_on, {"observation": 3, "reasoning": "r"}]
    from_model = plan_new_patterns(
        [
            new_pattern(rests_on, name="Same as the Lead"),
            new_pattern(another, name="Wider"),
        ],
        observations,
        {},
        USER_ID,
        NOW,
    )

    kept = without_patterns_a_lead_made(from_model, from_leads)

    assert [made.name for made in kept.new_patterns] == ["Wider"]
    assert len(kept.evidence) == 3


def test_a_waiting_lead_that_became_a_pattern_closes_as_learned() -> None:
    carried = lead_curiosity()
    found = outcome_of(
        OpenLead(MOMENT, carried),
        [moment("in March", CHAT), moment("last week", CHAT)],
        [named(1, 2)],
    )

    after = lead_curiosity_after(found)

    assert after is not None
    assert (after.state, after.outcome) == (
        CuriosityState.CLOSED,
        CuriosityOutcome.LEARNED,
    )
    changes = lead_curiosity_changes([found])
    assert (changes.updated, changes.judged) == ([after], [])


def test_a_raised_lead_with_one_occasion_keeps_it_and_stays_as_it_is() -> None:
    raised = lead_curiosity(state=CuriosityState.RAISED, times_raised=1)
    daughter = moment("in March", CHAT)
    found = outcome_of(OpenLead(MOMENT, raised), [daughter], [named(1)])

    changes = lead_curiosity_changes([found])

    assert changes.updated == []
    assert changes.judged == [replace(raised, occasion_ids=(daughter.id,))]


def test_a_promised_lead_that_became_a_pattern_stays_a_plain_promised_topic() -> None:
    promised = lead_curiosity(promised=True)
    found = outcome_of(
        OpenLead(MOMENT, promised),
        [moment("in March", CHAT), moment("last week", CHAT)],
        [named(1, 2)],
    )

    after = lead_curiosity_after(found)

    assert after is not None
    assert (after.state, after.promised) == (CuriosityState.WAITING, True)
    assert (after.purpose, after.moment, after.occasion_ids) == (None, None, ())


def test_nothing_is_saved_for_a_lead_with_nothing_new_or_no_curiosity() -> None:
    untouched = outcome_of(OpenLead(MOMENT, lead_curiosity()), [moment("x", CHAT)], [])
    own = outcome_of(OpenLead(MOMENT), [moment("in March", CHAT)], [named(1)])

    changes = lead_curiosity_changes([untouched, own])

    assert (changes.added, changes.updated, changes.judged) == ([], [], [])


def test_learned_does_not_close_a_lead_code_counted_too_few_occasions_for() -> None:
    judged_learned = lead_curiosity(
        state=CuriosityState.CLOSED, outcome=CuriosityOutcome.LEARNED, times_raised=1
    )

    kept = settle_raised_lead(judged_learned, ThreadReaction.ENGAGED, True)
    closed = settle_raised_lead(judged_learned, ThreadReaction.ENGAGED)

    assert (kept.state, kept.outcome) == (CuriosityState.WAITING, None)
    assert closed.state == CuriosityState.CLOSED


def test_a_lead_with_too_few_occasions_is_still_dropped_after_two_chats() -> None:
    judged_learned = lead_curiosity(
        state=CuriosityState.CLOSED, outcome=CuriosityOutcome.LEARNED, times_raised=2
    )

    dropped = settle_raised_lead(judged_learned, None, True)

    assert (dropped.state, dropped.outcome) == (CuriosityState.CLOSED, None)


def test_a_lead_whose_pattern_was_saved_before_gets_no_second_pattern() -> None:
    carried = lead_curiosity()
    new = [moment("in March", CHAT), moment("last week", CHAT)]
    observations = shown(new, [])
    leads = {1: OpenLead(MOMENT, carried)}
    [first] = plan_lead_patterns([named(1, 2)], leads, observations, {}, USER_ID, NOW)
    assert first.pattern is not None

    [again] = plan_lead_patterns(
        [named(1, 2)], leads, observations, {}, USER_ID, NOW, [first.pattern]
    )

    assert again.pattern == first.pattern
    changes = lead_pattern_changes([again], NOW, {first.pattern.id})
    assert changes.new_patterns == []
    assert {link.pattern_id for link in changes.evidence} == {first.pattern.id}
    after = lead_curiosity_after(again)
    assert after is not None
    assert after.state == CuriosityState.CLOSED


def test_the_pattern_model_is_shown_each_open_lead_with_what_was_found() -> None:
    found_before = moment("in March", uuid4())
    carried = lead_curiosity(occasion_ids=(found_before.id, uuid4()))

    described = describe_open_leads(
        {1: OpenLead(MOMENT, carried), 2: OpenLead("boss took credit → smiled")},
        {found_before.id: 4},
    )

    assert f"[1] {MOMENT}. Found so far: [4]." in described
    assert "[2] boss took credit → smiled. Found so far: none." in described
    assert describe_open_leads({}, {}) == ""


def test_an_answer_without_leads_reads_as_none_and_a_bad_list_is_unreadable() -> None:
    answer = read_pattern_answer('{"links": [], "new_patterns": []}')

    assert answer is not None
    assert answer.leads == []
    assert read_pattern_answer('{"leads": {"lead": 1}}') is None


def test_a_lead_pattern_is_checked_before_three_with_more_new_evidence() -> None:
    from_lead = FormulationWork(stored_pattern(from_lead=True), None, 2)
    others = [FormulationWork(stored_pattern(), None, count) for count in (9, 8, 7)]

    picked = pick_work([*others, from_lead], cap=3)

    assert picked == [from_lead, others[0], others[1]]


def test_the_longest_waiting_recheck_keeps_the_slot_after_the_lead_pattern() -> None:
    from_lead = FormulationWork(stored_pattern(from_lead=True), None, 2)
    others = [FormulationWork(stored_pattern(), None, count) for count in (9, 8)]
    newer, oldest = recheck(2), recheck(5)

    picked = pick_work([*others, newer, from_lead, oldest], cap=3)

    assert picked == [from_lead, oldest, others[0]]


def test_a_lead_patterns_recheck_takes_the_recheck_slot_and_its_update_waits() -> None:
    explained = stored_pattern(from_lead=True)
    update = FormulationWork(explained, formulation(explained.id), 1)
    lead_recheck = replace(
        recheck(1), pattern=replace(recheck(1).pattern, from_lead=True)
    )
    most_evidence = FormulationWork(stored_pattern(), None, 9)
    oldest = recheck(5)

    picked = pick_work([update, lead_recheck, most_evidence, oldest], cap=4)

    assert picked == [lead_recheck, most_evidence, update, oldest]


def test_the_window_starts_promised_then_lead_born_then_most_evidence() -> None:
    most_evidence = journey(JourneyStage.UNDERSTAND, made_days_ago=9)
    lead_born = journey(JourneyStage.UNDERSTAND, made_days_ago=1)
    promised = journey(JourneyStage.UNDERSTAND, made_days_ago=2)
    waiting = [most_evidence, lead_born, promised]

    def next_to_start(**facts: Any) -> Any:
        """The Understand Journey that starts when a slot is free."""
        listed = journeys_to_list(
            waiting, ListingFacts(names={}), Tier.ACT, DUE_NOW, False, None
        )
        return pick_due_journey(
            waiting,
            listed,
            DueFacts(
                {most_evidence.id: 9, lead_born.id: 2, promised.id: 2}, ROOMY, **facts
            ),
            DUE_NOW,
        )

    lead_ids = frozenset({lead_born.id})
    assert next_to_start() == most_evidence.id
    assert next_to_start(lead_born_journey_ids=lead_ids) == lead_born.id
    assert (
        next_to_start(
            lead_born_journey_ids=lead_ids,
            promised_journey_ids=frozenset({promised.id}),
        )
        == promised.id
    )
    assert (
        next_to_start(lead_born_journey_ids=lead_ids, faded_journey_ids=lead_ids)
        == most_evidence.id
    )


def test_two_leads_resting_on_the_same_observations_share_one_pattern() -> None:
    new = [moment("in March", CHAT), moment("last week", CHAT)]
    leads = {1: OpenLead(MOMENT, lead_curiosity()), 2: OpenLead("gave → got nothing")}

    outcomes = plan_lead_patterns(
        [named(1, 2), named(1, 2, lead=2)], leads, shown(new, []), {}, USER_ID, NOW
    )

    assert outcomes[0].pattern is not None
    assert outcomes[1].pattern == outcomes[0].pattern
    changes = lead_pattern_changes(outcomes, NOW)
    assert changes.new_patterns == [outcomes[0].pattern]
    assert len(changes.evidence) == 2
