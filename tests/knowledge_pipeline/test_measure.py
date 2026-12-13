import json
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from companion.core.casual_planner import format_knowledge_entry_for_choosing
from companion.core.journey_rules import STEPS_BY_STAGE
from companion.core.models import KnowledgeEntry, KnowledgeType
from knowledge_pipeline.scripts.measure import (
    MeasuringQuery,
    main,
    measuring_queries,
    read_measuring_query,
)
from knowledge_pipeline.scripts.prod_select import check_is_one_select
from tests.knowledge_pipeline.helpers import (
    RecordingRun,
    add_formulation,
    add_pattern,
    add_user,
)

QUERIES = measuring_queries()
SINCE = "'2026-12-06'"


def query_titled(words: str) -> MeasuringQuery:
    """Find the one saved query whose title holds these words."""
    (query,) = [query for query in QUERIES if words in query.title]
    return query


def sql_since_6_december(query: MeasuringQuery) -> str:
    """The query, counting from 6 Dec 2026, as psql's `since` would set it."""
    return query.sql.replace(":'since'", SINCE)


def test_there_is_a_query_for_each_measure() -> None:
    titles = " ".join(query.title for query in QUERIES).lower()

    for measure in ("casual plans", "stage plans", "gap list size", "5 most recent"):
        assert measure in titles


@pytest.mark.parametrize("query", QUERIES, ids=lambda query: query.title[:30])
def test_each_query_is_one_select_with_a_good_line(query: MeasuringQuery) -> None:
    check_is_one_select(query.sql)
    assert query.good.startswith("Good:")


@pytest.mark.parametrize("query", QUERIES, ids=lambda query: query.title[:30])
def test_each_query_runs_read_only_on_the_real_schema(
    engine: Engine, query: MeasuringQuery
) -> None:
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.exec_driver_sql(sql_since_6_december(query)).all()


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
    with engine.connect() as connection:
        row = connection.exec_driver_sql(
            sql_since_6_december(query_titled("Casual"))
        ).one()

    assert (row.used_an_item, row.shown_candidates) == (0, 1)


def test_the_stage_query_names_every_step_under_its_stage() -> None:
    sql = query_titled("stage plans").sql

    for stage, steps in STEPS_BY_STAGE.items():
        stage_line = next(line for line in sql.splitlines() if f"'{stage}'" in line)
        assert all(f"'{step}'" in stage_line for step in steps)


def add_stage_plan(
    engine: Engine, user_id: str, journey_id: str, step: str, used_an_item: bool
) -> None:
    """Save a stage plan made at this step, with or without a picked item."""
    form = {"knowledge": [str(uuid4())] if used_an_item else []}
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO stage_plans (id, user_id, journey_id, step, form, "
                "made_at) VALUES (:id, :user_id, :journey_id, :step, "
                "CAST(:form AS jsonb), '2026-12-08')"
            ),
            {
                "id": str(uuid4()),
                "user_id": user_id,
                "journey_id": journey_id,
                "step": step,
                "form": json.dumps(form),
            },
        )


def test_the_stage_query_counts_a_plan_in_the_stage_it_was_made_in(
    engine: Engine,
) -> None:
    user_id = add_user(engine)
    pattern_id = add_pattern(engine, user_id, "A pattern", "established", True)
    formulation_id = add_formulation(engine, user_id, pattern_id)
    journey_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO journeys (id, user_id, formulation_id, stage, status, "
                "created_at, updated_at) VALUES (:id, :user_id, :formulation_id, "
                "'reflect', 'active', now(), now())"
            ),
            {"id": journey_id, "user_id": user_id, "formulation_id": formulation_id},
        )
    add_stage_plan(engine, user_id, journey_id, "share", used_an_item=True)
    add_stage_plan(engine, user_id, journey_id, "explore_together", used_an_item=False)
    add_stage_plan(engine, user_id, journey_id, "meaning", used_an_item=False)

    with engine.connect() as connection:
        rows = connection.exec_driver_sql(
            sql_since_6_december(query_titled("stage plans"))
        ).all()

    assert [tuple(row) for row in rows] == [("reflect", 0, 1), ("understand", 1, 2)]


def test_a_query_without_a_good_line_is_refused(tmp_path: Path) -> None:
    query_file = tmp_path / "bad.sql"
    query_file.write_text("-- A title\n-- no good line\nselect 1\n")

    with pytest.raises(ValueError):
        read_measuring_query(query_file)


def test_kp_measure_runs_every_query_since_the_given_day(
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = RecordingRun(stdout="(result)\n")

    exit_code = main(["--since", "2026-12-06"], run=run)

    assert exit_code == 0
    assert [call["input"] for call in run.calls] == [query.sql for query in QUERIES]
    assert all("-v since=2026-12-06" in call["command"][2] for call in run.calls)
    printed = capsys.readouterr().out
    assert all(query.good in printed for query in QUERIES)


def test_kp_measure_refuses_a_since_that_is_not_a_date() -> None:
    run = RecordingRun()

    with pytest.raises(SystemExit):
        main(["--since", "2026-12-06; rm -rf /"], run=run)

    assert run.calls == []
