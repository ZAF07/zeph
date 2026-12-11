"""The Knowledge Fit Check Eval: picks what fits, and nothing for small talk."""

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.core.evals.cases import KnowledgeFitCheckCase
from companion.core.evals.knowledge_fit_check_eval import check_picks
from companion.core.evals.models import EvalCase, EvalName
from companion.core.evals.runner import EvalRunner
from tests.eval_run_helpers import add_cases, open_run, start_run
from tests.fakes import FakeAuthVerifier, ScriptedChatModel
from tests.telegram_helpers import owner_headers
from tests.test_eval_helpers import seeded
from tests.test_eval_runner import eval_database_url, runner

__all__ = ["eval_database_url", "runner"]

TYPO_CASE = EvalCase(
    key="typo-note",
    eval=EvalName.KNOWLEDGE_FIT_CHECK,
    content={
        "means": "They're saying the 'i' was a typo.",
        "earlier": ["I shouldn't be setting expectations on them"],
        "texts": ["the 'i' was just a typo"],
    },
)
OWNER = "I shouldn't be setting expectations on them"


def case(should_pick: list[str], must_not_pick: list[str]) -> KnowledgeFitCheckCase:
    """A case expecting the given picks."""
    return KnowledgeFitCheckCase(
        id="case",
        description="",
        means="",
        earlier=[],
        texts=[OWNER],
        should_pick=should_pick,
        must_not_pick=must_not_pick,
    )


def test_a_run_reads_every_approved_card_and_picking_none_passes_a_typo(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_model: ScriptedChatModel,
    runner: EvalRunner,
) -> None:
    add_cases(engine, TYPO_CASE)
    admin = owner_headers(client, auth_verifier)
    run = start_run(client, admin, EvalName.KNOWLEDGE_FIT_CHECK)
    chat_model.script_knowledge_fit_check('{"fits": []}')

    runner.work_next_run()

    [result] = open_run(client, admin, run["id"])["results"]
    assert result["outcome"] == "pass", result
    told = chat_model.knowledge_fit_check_calls[0].history[-1].text
    assert f"Their texts just before, oldest first:\n{OWNER}" in told
    assert "Their latest message:\nthe 'i' was just a typo" in told
    assert "] Dichotomy of control (concept): " in told
    assert "] Wanting without demanding (practice): " in told


def test_a_pick_among_the_expected_passes_and_one_never_to_pick_fails() -> None:
    good = check_picks(case(["Dichotomy of control"], []), ["Dichotomy of control"])
    wrong = check_picks(
        case(["Dichotomy of control"], ["Avoidant attachment"]),
        ["Dichotomy of control", "Avoidant attachment"],
    )
    missed = check_picks(case(["Dichotomy of control"], []), [])
    picked_on_small_talk = check_picks(case([], []), ["Keeping score"])

    assert [check.passed for check in good] == [True]
    assert [check.passed for check in wrong] == [True, False]
    assert [check.passed for check in missed] == [False]
    assert [check.passed for check in picked_on_small_talk] == [False]


def test_the_seeded_cases_hold_the_owners_chat_and_two_that_pick_none() -> None:
    cases: list[KnowledgeFitCheckCase] = seeded(EvalName.KNOWLEDGE_FIT_CHECK)

    on_topic = [found for found in cases if found.should_pick]
    assert len(on_topic) == 2
    assert all("Dichotomy of control" in found.should_pick for found in on_topic)
    assert len([found for found in cases if not found.should_pick]) == 2
