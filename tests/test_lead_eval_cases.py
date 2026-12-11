"""The Lead sign cases of the Understanding Eval (moment-to-journey issue 05)."""

from dataclasses import replace

from companion.core.evals.cases import UnderstandingCase, UnderstandingExpectations
from companion.core.evals.models import EvalName
from companion.core.evals.understanding_checks import CheckResult, check_steps
from companion.core.models import (
    LearningAim,
    LearningAimPurpose,
    LearningAimSource,
    LearningAimStatus,
)
from tests.test_eval_helpers import seeded
from tests.test_understanding_eval_helpers import NOTHING_RAISED

LEAD_AIM = LearningAim(
    aim="whether it happens with other people too",
    source=LearningAimSource.CONVERSATION,
    status=LearningAimStatus.LEARNING,
    purpose=LearningAimPurpose.LEAD,
    moment="boss took credit → they smiled",
)
LEADS = {
    "lead-moment-belief-and-big-decision",
    "lead-moment-and-strong-feeling",
    "lead-moment-they-say-matters",
    "borderline-lead-said-lightly-with-a-belief",
}
NOT_LEADS = {
    "no-lead-small-passing-feeling",
    "no-lead-everyday-grumble",
    "no-lead-yet-belief-with-no-moment",
    "no-lead-yet-vague-with-no-occasion",
    "borderline-no-lead-moment-already-settled",
    "borderline-no-lead-a-bad-day-with-no-moment",
}


def test_a_lead_aim_passes_the_lead_check_and_fails_the_no_lead_check() -> None:
    observed = replace(NOTHING_RAISED, learning_aim=LEAD_AIM)

    wanted = check_steps(UnderstandingExpectations(aim_lead=True), observed)
    unwanted = check_steps(UnderstandingExpectations(aim_lead=False), observed)

    assert wanted == [
        CheckResult("Casual Planner · aim is a Lead", True, "aim is a Lead")
    ]
    assert [check.passed for check in unwanted] == [False]


def test_no_aim_or_another_aim_is_not_a_lead() -> None:
    life_map = replace(LEAD_AIM, purpose=LearningAimPurpose.LIFE_MAP, moment="")
    expect = UnderstandingExpectations(aim_lead=False)

    for aim in (None, life_map):
        checks = check_steps(expect, replace(NOTHING_RAISED, learning_aim=aim))
        assert [check.passed for check in checks] == [True]


def test_the_seed_cases_cover_lead_signs_with_borderline_yes_and_no() -> None:
    seeded_cases: list[UnderstandingCase] = seeded(EvalName.UNDERSTANDING)
    cases = {case.id: case for case in seeded_cases}

    for case_id in LEADS:
        assert cases[case_id].messages[0].expect.aim_lead is True
    for case_id in NOT_LEADS:
        assert cases[case_id].messages[0].expect.aim_lead is False
