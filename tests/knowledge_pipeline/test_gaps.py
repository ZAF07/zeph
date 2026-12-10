import json
import subprocess
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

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
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import publish_breath_entry
from tests.knowledge_pipeline.helpers import add_user

EMBEDDING = "[" + ",".join(["0.1"] * 384) + "]"


def add_pattern(
    engine: Engine, user_id: str, name: str, status: str, checked: bool
) -> str:
    """Add a Pattern, checked by the Formulation step or not."""
    pattern_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO patterns (id, user_id, name, description, situation, "
                "response, status, embedding, first_observed_at, last_observed_at, "
                "created_at, updated_at, formulation_checked_at) VALUES (:id, "
                ":user_id, :name, :description, 'A private situation', "
                "'A private response', :status, CAST(:embedding AS vector), now(), "
                "now(), now(), now(), :checked_at)"
            ),
            {
                "id": pattern_id,
                "user_id": user_id,
                "name": name,
                "description": f"{name}, described.",
                "status": status,
                "embedding": EMBEDDING,
                "checked_at": "2026-12-01" if checked else None,
            },
        )
    return pattern_id


def add_formulation(engine: Engine, user_id: str, pattern_id: str) -> None:
    """Give a Pattern a Formulation that rests on a published item."""
    version_id = publish_breath_entry(engine, FakeEmbedder())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO formulations (id, user_id, pattern_id, "
                "knowledge_version_id, hypothesis, reasoning, status, created_at, "
                "updated_at) VALUES (:id, :user_id, :pattern_id, :version_id, "
                "'A why', 'Because', 'hypothesised', now(), now())"
            ),
            {
                "id": str(uuid4()),
                "user_id": user_id,
                "pattern_id": pattern_id,
                "version_id": str(version_id),
            },
        )


def gap_list_from(engine: Engine) -> list[Gap]:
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


def test_the_gap_list_is_empty_when_there_are_no_gaps(engine: Engine) -> None:
    assert gap_list_from(engine) == []


def test_a_gap_row_with_anything_but_a_name_and_description_is_refused() -> None:
    with pytest.raises(ValueError):
        read_gaps(json.dumps([{"name": "A", "description": "B", "user_id": "x"}]))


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
    calls: list[dict[str, Any]] = []
    rows = [{"name": "Giving until empty", "description": "Gives too much."}]

    def run(command: list[str], **options: Any) -> Any:
        calls.append({"command": command, **options})
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps(rows) + "\n")

    output_file = tmp_path / "gap-list.md"

    exit_code = main(["--output", str(output_file)], run=run)

    assert exit_code == 0
    assert calls[0]["command"][:2] == ["ssh", "zeph-deploy"]
    assert calls[0]["input"] == GAP_LIST_SQL
    assert "- **Giving until empty**: Gives too much." in output_file.read_text()
