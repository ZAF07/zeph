from companion.core.evals.cases import read_understand_planner_case
from companion.core.evals.understand_planner_eval import asks_either_or, check_plan
from companion.core.models import StagePlanForm

CASE_CONTENT = {
    "hypothesis": "They may read someone pulling back as not being wanted.",
    "plain_name": "when someone they count on seems to pull back",
    "step": "explore_together",
    "supporting": 3,
    "messages": [
        {"who": "person", "text": "I shouldn't be setting expectations on them"}
    ],
    "expect_check": False,
    "expect_no_either_or": True,
}
CASE = read_understand_planner_case("dropped-expectations-guides", CASE_CONTENT)
GUIDING_AIMS = [
    "Say they can drop the expectation and keep the wish.",
    "Ask what accepting them changes for them, day to day.",
    "Say it isn't right or wrong: they kept the want and dropped the demand.",
]
PINNING_AIMS = [
    "Ask: is accepting them more that you've stopped wanting it, or stopped "
    "expecting it?",
    "Ask whether it feels like relief or something sadder.",
    "Ask if they stopped wanting it, or only stopped expecting it.",
]


def either_or_check_passes(aim: str) -> bool:
    """Whether the case's "asks no either/or" check passes for a plan's aim."""
    [check] = [
        check
        for check in check_plan(CASE, StagePlanForm(step_aim=aim))
        if check.name == "Asks no either/or"
    ]
    return check.passed


def test_a_guiding_aim_passes_the_either_or_check() -> None:
    for aim in GUIDING_AIMS:
        assert not asks_either_or(aim), aim
        assert either_or_check_passes(aim), aim


def test_an_either_or_evidence_question_fails_it() -> None:
    for aim in PINNING_AIMS:
        assert asks_either_or(aim), aim
        assert not either_or_check_passes(aim), aim


def test_a_case_without_the_check_gets_none() -> None:
    plain = read_understand_planner_case(
        "plain", {**CASE_CONTENT, "expect_no_either_or": False}
    )

    names = [check.name for check in check_plan(plain, StagePlanForm(step_aim="x"))]

    assert "Asks no either/or" not in names
