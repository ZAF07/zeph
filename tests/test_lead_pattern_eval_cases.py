"""The Lead cases of the Observation Eval (moment-to-journey issue 06).

A case with an open Lead also runs the Pattern step, which links the
Conversation's Observations to the Lead; code makes the Pattern at 2
separate Occasions.
"""

import pytest

from companion.core.evals.cases import (
    InvalidEvalCaseError,
    ObservationCase,
    read_observation_case,
)
from companion.core.evals.models import EvalName
from companion.core.evals.observation_eval import check_lead_pattern
from tests.test_eval_helpers import seeded
from tests.test_formulation_rules import pattern

PATTERN_MADE = {
    "lead-two-occasions-in-one-chat",
    "lead-second-occasion-inside-a-long-story",
    "lead-borderline-same-person-on-another-date",
}
PATTERN_NOT_MADE = {
    "lead-same-moment-told-twice-is-not-enough",
    "lead-a-belief-is-not-a-second-occasion",
    "lead-a-different-response-is-not-an-occasion-of-it",
    "lead-what-they-did-after-a-moment-is-the-same-occasion",
}
MESSAGES = [{"who": "person", "expect": "experience", "text": "She didn't come."}]


def test_the_seed_cases_cover_linking_occasions_to_a_lead_both_ways() -> None:
    cases: dict[str, ObservationCase] = {
        case.id: case for case in seeded(EvalName.OBSERVATION)
    }

    for case_id in PATTERN_MADE:
        assert cases[case_id].expects_lead_pattern is True
    for case_id in PATTERN_NOT_MADE:
        assert cases[case_id].expects_lead_pattern is False
    for case_id in PATTERN_MADE | PATTERN_NOT_MADE:
        assert "→" in (cases[case_id].lead or "")


def test_a_case_without_a_lead_checks_no_pattern() -> None:
    case = read_observation_case("plain", {"messages": MESSAGES})

    assert (case.lead, case.expects_lead_pattern) == (None, None)


def test_a_lead_may_be_given_without_checking_its_pattern() -> None:
    case = read_observation_case(
        "lead", {"messages": MESSAGES, "lead": " a → b ", "lead_pattern": "any"}
    )

    assert (case.lead, case.expects_lead_pattern) == ("a → b", None)


def test_checking_the_leads_pattern_needs_a_lead() -> None:
    with pytest.raises(InvalidEvalCaseError) as refused:
        read_observation_case(
            "no-lead", {"messages": MESSAGES, "lead": "", "lead_pattern": "not_made"}
        )

    assert "lead_pattern" in refused.value.problems


def test_only_a_pattern_made_from_a_lead_counts_as_the_leads_pattern() -> None:
    ordinary, from_lead = pattern(), pattern(from_lead=True)

    assert not check_lead_pattern(True, [ordinary]).passed
    assert check_lead_pattern(True, [ordinary, from_lead]).passed
    assert check_lead_pattern(False, [ordinary]).passed
    assert not check_lead_pattern(False, [from_lead]).passed
