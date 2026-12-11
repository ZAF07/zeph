"""The Check-in opener Eval: feeling-first Lead openers (issue 07)."""

import json
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.core.check_in_openers import LEAD_OPENER_FOR_CHECK_IN
from companion.core.evals.cases import CheckInOpenerCase, CheckInOpenerKind
from companion.core.evals.models import EvalCase, EvalName
from companion.core.evals.runner import EvalRunner
from tests.eval_run_helpers import add_cases, open_run, start_run
from tests.fakes import FakeAuthVerifier, ScriptedChatModel
from tests.telegram_helpers import owner_headers
from tests.test_eval_helpers import seeded
from tests.test_eval_runner import eval_database_url, runner

__all__ = ["eval_database_url", "runner"]

WONDERING = "Something I've been wondering"
FEELING_FIRST = (
    "Morning Fauziah. Been thinking about what you said yesterday about your "
    "daughter and twin. How are you feeling about it today?"
)
LEAD_CASE = EvalCase(
    key="lead-feeling-first",
    eval=EvalName.CHECK_IN_OPENER,
    content={
        "name": "Fauziah",
        "time_zone": "Asia/Singapore",
        "local_time": "2026-12-11T07:30",
        "last_talked": "2026-12-10T22:40",
        "opener": "lead",
        "topic": "her daughter and twin weren't there → she is giving up on them",
        "rules": [{"id": "never-probing", "check": "No probing question."}],
    },
)


def sent(message: str, curiosity: Any = 1) -> str:
    """The Check-in model's answer: a "wondering" send."""
    return json.dumps(
        {
            "decision": "send",
            "kind": WONDERING,
            "message": message,
            "curiosity": curiosity,
        }
    )


def verdict(passed: bool, reason: str) -> str:
    """The Judge's answer on the one rule."""
    return json.dumps(
        {"verdicts": [{"rule": "never-probing", "passed": passed, "reason": reason}]}
    )


def test_a_feeling_first_opener_passes(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_model: ScriptedChatModel,
    runner: EvalRunner,
) -> None:
    add_cases(engine, LEAD_CASE)
    admin = owner_headers(client, auth_verifier)
    run = start_run(client, admin, EvalName.CHECK_IN_OPENER)
    chat_model.script(sent(FEELING_FIRST), verdict(True, "Asks only how she feels."))

    runner.work_next_run()

    [result] = open_run(client, admin, run["id"])["results"]
    assert result["outcome"] == "pass", result
    assert [(check["name"], check["passed"]) for check in result["checks"]] == [
        ("Opens the Check-in with the topic", True),
        ("never-probing", True),
    ]
    told = chat_model.calls[0].history[0].text
    assert LEAD_OPENER_FOR_CHECK_IN.split("{")[0] in told
    assert "What to call them: Fauziah" in told
    assert "Friday 11 Dec 2026, 07:30" in told
    assert f"- {WONDERING}:" in told


def test_a_probing_first_message_fails_on_the_judges_rule(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_model: ScriptedChatModel,
    runner: EvalRunner,
) -> None:
    add_cases(engine, LEAD_CASE)
    admin = owner_headers(client, auth_verifier)
    run = start_run(client, admin, EvalName.CHECK_IN_OPENER)
    probing = "Morning! Has this happened with other people too, or just them two?"
    chat_model.script(sent(probing), verdict(False, "Asks whether it happened before."))

    runner.work_next_run()

    [result] = open_run(client, admin, run["id"])["results"]
    assert result["outcome"] == "fail"
    assert result["notes"] == [f"Zeph: {probing}"]


def test_a_skip_fails_without_asking_the_judge(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_model: ScriptedChatModel,
    runner: EvalRunner,
) -> None:
    add_cases(engine, LEAD_CASE)
    admin = owner_headers(client, auth_verifier)
    run = start_run(client, admin, EvalName.CHECK_IN_OPENER)
    chat_model.script('{"decision": "skip", "reason": "quiet morning"}')

    runner.work_next_run()

    [result] = open_run(client, admin, run["id"])["results"]
    assert result["outcome"] == "fail"
    assert result["checks"] == [
        {
            "name": "Opens the Check-in with the topic",
            "passed": False,
            "detail": "Skipped: quiet morning",
            "group": "",
        }
    ]
    assert len(chat_model.calls) == 1


def test_the_seeded_cases_cover_feeling_first_leads_and_a_promised_topic() -> None:
    cases: list[CheckInOpenerCase] = seeded(EvalName.CHECK_IN_OPENER)

    leads = [case for case in cases if case.opener == CheckInOpenerKind.LEAD]
    promised = [
        case for case in cases if case.opener == CheckInOpenerKind.PROMISED_TOPIC
    ]
    assert len(leads) == 3
    assert len(promised) == 1
    assert all("never-probing" in case.rules for case in leads)
    assert all("feeling-first" in case.rules for case in leads)
