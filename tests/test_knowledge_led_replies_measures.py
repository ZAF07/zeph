"""The read-only prod measures of knowledge-led-replies (issue 05)."""

from datetime import date

import pytest
from sqlalchemy import Engine, text

from knowledge_pipeline.scripts.measure import MeasuringQuery, measuring_queries
from knowledge_pipeline.scripts.prod_select import check_is_one_select
from scripts.measure_knowledge_led_replies import MEASURES_DIR

QUERIES = measuring_queries(MEASURES_DIR)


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
