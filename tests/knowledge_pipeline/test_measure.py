import json
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from companion.core.casual_planner import format_knowledge_entry_for_choosing
from companion.core.models import KnowledgeEntry, KnowledgeType
from knowledge_pipeline.scripts.measure import (
    main,
    measuring_queries,
    read_measuring_query,
)
from knowledge_pipeline.scripts.prod_select import check_is_one_select
from tests.knowledge_pipeline.helpers import add_user

QUERIES = measuring_queries()


def test_there_is_a_query_for_each_measure() -> None:
    titles = " ".join(query.title for query in QUERIES).lower()

    for measure in ("casual plans", "stage plans", "gap list size", "5 most recent"):
        assert measure in titles


@pytest.mark.parametrize("query", QUERIES, ids=lambda query: query.title[:30])
def test_each_query_is_one_select_with_a_good_line(query: Any) -> None:
    check_is_one_select(query.sql)
    assert query.good.startswith("Good:")


@pytest.mark.parametrize("query", QUERIES, ids=lambda query: query.title[:30])
def test_each_query_runs_read_only_on_the_real_schema(
    engine: Engine, query: Any
) -> None:
    sql = query.sql.replace(":'since'", "'2026-12-06'")

    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.exec_driver_sql(sql).all()


def add_casual_planner_call(engine: Engine, user_id: str, knowledge_lines: str) -> None:
    """Log a Casual Planner call whose prompt lists these knowledge entries."""
    prompt = (
        "How you understood their latest message: ...\n\n"
        "Knowledge entries that match their latest message, with what each is:\n"
        f"{knowledge_lines}\n\nEarlier Casual Plans in this Conversation: None yet."
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO model_calls (id, trace_id, trace_kind, user_id, step, "
                "model, started_at, duration_ms, tokens_in, tokens_out, content) "
                "VALUES (:id, :trace_id, 'message', :user_id, 'casual_planner', "
                "'a-model', '2026-12-08', 1, 1, 1, CAST(:content AS jsonb))"
            ),
            {
                "id": str(uuid4()),
                "trace_id": str(uuid4()),
                "user_id": user_id,
                "content": json.dumps({"history": [{"role": "user", "text": prompt}]}),
            },
        )


def test_the_casual_query_counts_only_planner_calls_shown_candidates(
    engine: Engine,
) -> None:
    user_id = add_user(engine)
    shown = format_knowledge_entry_for_choosing(
        1,
        KnowledgeEntry(
            version_id=uuid4(),
            slug="should-statements",
            name='"Should" statements',
            type=KnowledgeType.MECHANISM,
            version=1,
            framework=None,
            definition="Rules about how things should be.",
            explanation="They turn wishes into rules.",
            mechanism=None,
        ),
    )
    add_casual_planner_call(engine, user_id, shown)
    add_casual_planner_call(engine, user_id, "None.")
    (casual_query,) = [query for query in QUERIES if "Casual" in query.title]

    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            casual_query.sql.replace(":'since'", "'2026-12-06'")
        ).one()

    assert (row.used_an_item, row.shown_candidates) == (0, 1)


def test_a_query_without_a_good_line_is_refused(tmp_path: Path) -> None:
    query_file = tmp_path / "bad.sql"
    query_file.write_text("-- A title\n-- no good line\nselect 1\n")

    with pytest.raises(ValueError):
        read_measuring_query(query_file)


def test_kp_measure_runs_every_query_since_the_given_day(
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[dict[str, Any]] = []

    def run(command: list[str], **options: Any) -> Any:
        calls.append({"command": command, **options})
        return subprocess.CompletedProcess(command, 0, stdout="(result)\n")

    exit_code = main(["--since", "2026-12-06"], run=run)

    assert exit_code == 0
    assert [call["input"] for call in calls] == [query.sql for query in QUERIES]
    assert all("-v since=2026-12-06" in call["command"][2] for call in calls)
    printed = capsys.readouterr().out
    assert all(query.good in printed for query in QUERIES)
