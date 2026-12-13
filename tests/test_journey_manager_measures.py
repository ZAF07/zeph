"""The read-only prod measures of the Journey Manager (journey-manager issue 07)."""

import subprocess
from datetime import date
from typing import Any

import pytest
from sqlalchemy import Engine, text

from knowledge_pipeline.scripts.measure import MeasuringQuery, measuring_queries
from knowledge_pipeline.scripts.prod_select import check_is_one_select
from scripts.measure_journey_manager import MEASURES_DIR, main

QUERIES = measuring_queries(MEASURES_DIR)


def test_there_is_one_select_per_measure() -> None:
    assert [query.title.split(",")[0].split(":")[0] for query in QUERIES] == [
        "Understand replies that only asked",
        "Understand replies by how they met the knowledge rule",
        "Journey questions asked twice on the same Journey",
        "Understand Journeys ending Aware",
        "Understand turns per state",
        "Knowledge offered on Journeys and how it landed",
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


def test_a_table_prod_lacks_says_na_and_another_failure_is_reported(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sent: list[str] = []

    def fake_run(
        command: list[str], **options: Any
    ) -> subprocess.CompletedProcess[str]:
        sent.append(options["input"])
        if "journey_questions" in options["input"]:
            error = 'relation "journey_questions" does not exist'
        elif "journey_knowledge_offered" in options["input"]:
            error = "column offered.landed does not exist"
        else:
            error = ""
        return subprocess.CompletedProcess(
            command, 1 if error else 0, stdout="(0 rows)\n", stderr=error
        )

    code = main(["--since", "2026-11-29"], run=fake_run)

    assert code == 1
    assert len(sent) == len(QUERIES)
    printed = capsys.readouterr().out
    assert "n/a: prod doesn't keep this yet" in printed
    assert (
        "Failed: The production select failed: column offered.landed does not exist"
        in printed
    )
