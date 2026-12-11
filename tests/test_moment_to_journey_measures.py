"""The read-only prod measures of moment-to-journey (issue 07)."""

import subprocess
from datetime import date
from typing import Any

import pytest
from sqlalchemy import Engine, text

from knowledge_pipeline.scripts.measure import MeasuringQuery, measuring_queries
from knowledge_pipeline.scripts.prod_select import check_is_one_select
from scripts.measure_moment_to_journey import MEASURES_DIR, main

QUERIES = measuring_queries(MEASURES_DIR)


def test_there_is_one_select_per_measure() -> None:
    assert [query.title.split(":")[0].split(",")[0] for query in QUERIES] == [
        "Openings where Zeph moved the Journey or its aim",
        "Promised Topics raised (by a reply",
        "Leads",
        "Leads becoming a Journey",
        "Hold-backs logged with no valid reason (Casual at an Opening",
        "Life Map aims waiting more than 3 chats",
    ]


@pytest.mark.parametrize("query", QUERIES, ids=[query.title[:40] for query in QUERIES])
def test_each_measure_is_one_read_only_select_that_runs(
    query: MeasuringQuery, engine: Engine
) -> None:
    check_is_one_select(query.sql)

    with engine.connect() as connection:
        connection.execute(
            text(query.sql.replace(":'since'", "CAST(:since AS date)")),
            {"since": date(2026, 12, 1)},
        ).all()


def test_the_script_runs_every_select_on_prod_and_reports_a_failure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sent: list[str] = []

    def fake_run(
        command: list[str], **options: Any
    ) -> subprocess.CompletedProcess[str]:
        sent.append(options["input"])
        failing = "life_map" in options["input"]
        return subprocess.CompletedProcess(
            command, 1 if failing else 0, stdout="(0 rows)\n", stderr="no column"
        )

    code = main(["--since", "2026-12-01"], run=fake_run)

    assert code == 1
    assert len(sent) == len(QUERIES)
    printed = capsys.readouterr().out
    assert "## Openings where Zeph moved the Journey or its aim" in printed
    assert "Failed: The production select failed: no column" in printed
