import subprocess
from typing import Any

import pytest

from knowledge_pipeline.scripts.prod_select import (
    NotASelectError,
    check_is_one_select,
    run_prod_select,
)


class RecordingRun:
    """Stands in for `subprocess.run`, keeping each call and giving set output."""

    def __init__(self, stdout: str = "", returncode: int = 0) -> None:
        self.calls: list[dict[str, Any]] = []
        self.stdout = stdout
        self.returncode = returncode

    def __call__(self, command: list[str], **options: Any) -> Any:
        self.calls.append({"command": command, **options})
        return subprocess.CompletedProcess(
            command, self.returncode, stdout=self.stdout, stderr="boom"
        )


@pytest.mark.parametrize(
    "sql",
    [
        "select 1",
        "SELECT name FROM patterns;",
        "-- a note\nwith gap as (select 1) select * from gap",
        "select count(*) from casual_plans where made_at >= :'since'",
    ],
)
def test_a_single_select_is_allowed(sql: str) -> None:
    check_is_one_select(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "delete from patterns",
        "update patterns set name = 'x'",
        "insert into patterns values (1)",
        "drop table patterns",
        "select 1; delete from patterns",
        "with gone as (delete from patterns returning id) select * from gone",
        "select * into copied from patterns",
        "select 1\n\\! rm -rf /",
        "",
        "-- only a note",
    ],
)
def test_anything_but_a_single_select_is_refused(sql: str) -> None:
    with pytest.raises(NotASelectError):
        check_is_one_select(sql)


def test_a_refused_query_never_reaches_production() -> None:
    run = RecordingRun()

    with pytest.raises(NotASelectError):
        run_prod_select("delete from patterns", run=run)

    assert run.calls == []


def test_a_select_runs_over_ssh_in_a_read_only_transaction() -> None:
    run = RecordingRun(stdout="3\n")

    output = run_prod_select("select 3", run=run)

    assert output == "3\n"
    (call,) = run.calls
    assert call["command"][:2] == ["ssh", "zeph-deploy"]
    assert "default_transaction_read_only=on" in call["command"][2]
    assert call["input"] == "select 3"


def test_a_failed_query_raises_with_its_error() -> None:
    run = RecordingRun(returncode=1)

    with pytest.raises(RuntimeError, match="boom"):
        run_prod_select("select 3", run=run)


def test_the_since_date_is_passed_as_a_psql_variable() -> None:
    run = RecordingRun()

    run_prod_select("select :'since'", run=run, since="2026-12-06")

    assert "-v since=2026-12-06" in run.calls[0]["command"][2]


def test_a_since_that_is_not_a_date_is_refused() -> None:
    run = RecordingRun()

    with pytest.raises(ValueError):
        run_prod_select("select :'since'", run=run, since="2026-12-06; rm -rf /")

    assert run.calls == []
