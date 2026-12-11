from dataclasses import replace
from pathlib import Path

import pytest

from companion.core.evals.cases import (
    InvalidEvalCaseError,
    UnderstandingCase,
    UnderstandingExpectations,
)
from companion.core.evals.models import EvalName
from companion.core.evals.understanding_checks import CheckResult, check_steps
from companion.core.models import OpeningCall
from tests.test_eval_helpers import seeded
from tests.test_understanding_eval_helpers import (
    CASE_FILE_START,
    NOTHING_RAISED,
    read_cases,
)

PROD_OPENINGS = {
    "opening-prod-one-hundred-percent": "One hundred percent",
    "opening-prod-for-sure-man": "For sure man",
    "opening-prod-haha-love-that-guy": "Haha right?! Love that guy",
    "opening-prod-he-does-yeah": "He does yeah",
}
EXPECTED_CALLS = {
    **dict.fromkeys(PROD_OPENINGS, [OpeningCall.TAKEN]),
    "opening-prod-complete-answer": [OpeningCall.TAKEN],
    "opening-two-in-a-row": [OpeningCall.TAKEN, OpeningCall.TAKEN],
    "opening-mid-story-waits": [OpeningCall.MID_STORY],
    "opening-leaving-waits": [OpeningCall.LEAVING],
    "opening-asked-to-stop": [OpeningCall.ASKED_TO_STOP],
    "opening-urgent-news-is-followed": [OpeningCall.URGENT_NEW_TOPIC],
}


def opening_cases() -> dict[str, UnderstandingCase]:
    """The seeded Understanding Eval Cases about Openings, by ID."""
    cases: list[UnderstandingCase] = seeded(EvalName.UNDERSTANDING)
    return {case.id: case for case in cases if case.id.startswith("opening-")}


def test_the_opening_cases_are_seeded_each_expecting_a_call_and_a_reply_rule() -> None:
    cases = opening_cases()

    assert set(cases) == set(EXPECTED_CALLS)
    for case_id, case in cases.items():
        expectations = [message.expect for message in case.messages]
        assert [expect.opening for expect in expectations] == EXPECTED_CALLS[case_id]
        assert all(expect.rules for expect in expectations), case_id


def test_the_prod_cases_end_on_the_users_own_prod_reply() -> None:
    cases = opening_cases()

    for case_id, reply in PROD_OPENINGS.items():
        assert cases[case_id].messages[-1].text == reply


def test_the_pancakes_case_has_two_openings_in_a_row() -> None:
    texts = [
        message.text for message in opening_cases()["opening-two-in-a-row"].messages
    ]

    assert texts == [
        "Pancakes ate all his food today!",
        "Better, he's following me around again.",
    ]


def test_an_expected_opening_met_passes() -> None:
    expect = UnderstandingExpectations(opening=OpeningCall.TAKEN)

    checks = check_steps(expect, replace(NOTHING_RAISED, opening=OpeningCall.TAKEN))

    assert checks == [CheckResult("Casual Planner · opening", True, "opening taken")]


def test_an_expected_opening_missed_fails_and_says_what_the_plan_did() -> None:
    expect = UnderstandingExpectations(opening=OpeningCall.TAKEN)
    held_back = replace(
        NOTHING_RAISED, opening=OpeningCall.HELD_BACK_WITHOUT_VALID_REASON
    )

    assert check_steps(expect, held_back) == [
        CheckResult(
            "Casual Planner · opening",
            False,
            "opening held back without valid reason, expected opening taken",
        )
    ]
    assert check_steps(expect, NOTHING_RAISED) == [
        CheckResult(
            "Casual Planner · opening",
            False,
            "said nothing about the opening, expected opening taken",
        )
    ]


def test_a_case_that_expects_no_opening_call_checks_none() -> None:
    checks = check_steps(
        UnderstandingExpectations(), replace(NOTHING_RAISED, opening=OpeningCall.BUSY)
    )

    assert checks == []


def test_a_case_with_an_unknown_opening_call_is_refused(tmp_path: Path) -> None:
    with pytest.raises((InvalidEvalCaseError, ValueError)):
        read_cases(
            tmp_path,
            CASE_FILE_START
            + """\
  - id: odd
    messages:
      - text: hi
        expect:
          opening: light_mood
""",
        )
