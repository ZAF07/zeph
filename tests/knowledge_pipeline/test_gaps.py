import json
import subprocess
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import Engine, text

from knowledge_pipeline.scripts.gaps import (
    GAP_LIST_SQL,
    Gap,
    gap_file_text,
    main,
    read_gaps,
)
from knowledge_pipeline.scripts.paths import PIPELINE_DIR, REPO_ROOT
from knowledge_pipeline.scripts.prod_select import check_is_one_select
from tests.knowledge_pipeline.helpers import (
    RecordingRun,
    add_formulation,
    add_pattern,
    add_user,
)


def gap_list_from(engine: Engine) -> list[Gap]:
    """Run the gap query in a read-only transaction and read its gaps."""
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        output = connection.execute(text(GAP_LIST_SQL)).scalar_one()
    return read_gaps(json.dumps(output))


def test_the_gap_query_is_one_select() -> None:
    check_is_one_select(GAP_LIST_SQL)


def test_the_gap_list_holds_checked_patterns_with_no_formulation_that_have_not_faded(
    engine: Engine,
) -> None:
    user_id = add_user(engine)
    add_pattern(engine, user_id, "Giving until empty", "established", checked=True)
    add_pattern(engine, user_id, "Expecting no one wants it", "emerging", True)
    add_pattern(engine, user_id, "Not checked yet", "established", checked=False)
    add_pattern(engine, user_id, "Faded away", "faded", checked=True)
    explained = add_pattern(engine, user_id, "Explained", "established", True)
    add_formulation(engine, user_id, explained)

    gaps = gap_list_from(engine)

    assert gaps == [
        Gap(
            name="Expecting no one wants it",
            description="Expecting no one wants it, described.",
        ),
        Gap(name="Giving until empty", description="Giving until empty, described."),
    ]


def test_gaps_from_a_lead_come_first_and_are_marked(engine: Engine) -> None:
    user_id = add_user(engine)
    add_pattern(engine, user_id, "Always early", "established", checked=True)
    add_pattern(
        engine, user_id, "Giving up on them", "emerging", checked=True, from_lead=True
    )

    gaps = gap_list_from(engine)

    assert [(gap.name, gap.from_lead) for gap in gaps] == [
        ("Giving up on them", True),
        ("Always early", False),
    ]
    written = gap_file_text(gaps, date(2026, 12, 11))
    assert "- **Giving up on them** (from a Lead): Giving up on them, described." in (
        written
    )
    assert "- **Always early**: Always early, described." in written


def test_the_gap_query_runs_before_patterns_have_the_from_lead_column(
    engine: Engine,
) -> None:
    user_id = add_user(engine)
    add_pattern(engine, user_id, "Always early", "established", checked=True)
    with engine.connect() as connection:
        connection.execute(text("ALTER TABLE patterns DROP COLUMN from_lead"))
        output = connection.execute(text(GAP_LIST_SQL)).scalar_one()
        connection.rollback()

    assert read_gaps(json.dumps(output)) == [
        Gap(name="Always early", description="Always early, described.")
    ]


def test_the_gap_list_is_empty_when_there_are_no_gaps(engine: Engine) -> None:
    assert gap_list_from(engine) == []


def test_a_gap_row_with_anything_but_a_name_and_description_is_refused() -> None:
    with pytest.raises(ValueError):
        read_gaps(
            json.dumps(
                [{"name": "A", "description": "B", "from_lead": False, "user_id": "x"}]
            )
        )


def test_the_gap_file_lists_names_and_descriptions_and_warns_it_is_private() -> None:
    gaps = [Gap(name="Giving until empty", description="Gives too much.")]

    written = gap_file_text(gaps, date(2026, 12, 10))

    assert "# Gap list (2026-12-10)" in written
    assert "1 gap." in written
    assert "- **Giving until empty**: Gives too much." in written
    assert "not in git" in written.lower()


def test_the_gap_file_is_git_ignored() -> None:
    result = subprocess.run(
        ["git", "check-ignore", str(PIPELINE_DIR / "gap-list.md")],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0


def test_kp_gaps_reads_production_and_writes_the_gap_file(tmp_path: Path) -> None:
    rows = [
        {
            "name": "Giving until empty",
            "description": "Gives too much.",
            "from_lead": False,
        }
    ]
    run = RecordingRun(stdout=json.dumps(rows) + "\n")
    output_file = tmp_path / "gap-list.md"

    exit_code = main(["--output", str(output_file)], run=run)

    assert exit_code == 0
    assert run.calls[0]["command"][:2] == ["ssh", "zeph-deploy"]
    assert run.calls[0]["input"] == GAP_LIST_SQL
    assert "- **Giving until empty**: Gives too much." in output_file.read_text()
