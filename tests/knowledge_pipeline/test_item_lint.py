import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from knowledge_pipeline.scripts.approve import approve_item
from knowledge_pipeline.scripts.item_rules import item_problems
from knowledge_pipeline.scripts.lint import lint_item
from tests.knowledge_pipeline.helpers import example_item, write_item_folder

APPROVED_AT = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
LATER = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)


def test_the_example_item_passes(tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, example_item())

    problems, _ = lint_item(folder, None)

    assert problems == []


def break_enum(item: dict[str, Any]) -> None:
    item["claims"][0]["epistemic_status"] = "probably"


def too_few_indicators(item: dict[str, Any]) -> None:
    item["version"]["indicators"] = item["version"]["indicators"][:2]


def no_limitation(item: dict[str, Any]) -> None:
    item["version"]["limitations"] = []


def no_definition_claim(item: dict[str, Any]) -> None:
    item["claims"] = [c for c in item["claims"] if c["type"] != "definition"]


def no_limitation_claim(item: dict[str, Any]) -> None:
    item["claims"] = [c for c in item["claims"] if c["type"] != "limitation"]


def no_supporting_evidence(item: dict[str, Any]) -> None:
    for evidence in item["claims"][0]["evidence"]:
        evidence["stance"] = "qualifies"


def long_statement(item: dict[str, Any]) -> None:
    item["claims"][0]["statement"] = "x" * 300


def long_excerpt(item: dict[str, Any]) -> None:
    item["claims"][0]["evidence"][0]["source_excerpt"] = "x" * 300


def bad_slug(item: dict[str, Any]) -> None:
    item["item"]["slug"] = "Bad_Slug"


def retracted_source(item: dict[str, Any]) -> None:
    item["sources"][0]["publication_status"] = "retracted"


def a_diagnosis(item: dict[str, Any]) -> None:
    item["item"]["name"] = "Generalised anxiety disorder"


def no_mechanism_for_a_mechanism(item: dict[str, Any]) -> None:
    item["version"]["mechanism"] = ""


@pytest.mark.parametrize(
    ("breaks_it", "expected"),
    [
        (break_enum, "epistemic_status is 'probably'"),
        (too_few_indicators, "indicators needs at least 3"),
        (no_limitation, "limitations needs at least 1"),
        (no_definition_claim, "Needs at least 1 'definition' claim"),
        (no_limitation_claim, "Needs at least 1 'limitation' claim"),
        (no_supporting_evidence, "needs at least 1 evidence row that supports it"),
        (long_statement, "statement must be under 300"),
        (long_excerpt, "source_excerpt must be under 300"),
        (bad_slug, "item.slug must be lowercase kebab-case"),
        (retracted_source, "a retracted source is never cited"),
        (a_diagnosis, "looks like a clinical diagnosis"),
        (no_mechanism_for_a_mechanism, "mechanism is required for a mechanism"),
    ],
)
def test_each_field_rule_is_enforced(breaks_it: Any, expected: str) -> None:
    item = example_item()
    breaks_it(item)

    problems = item_problems(item)

    assert any(expected in problem for problem in problems), problems


def test_a_claim_not_green_lit_in_the_ledger_fails(tmp_path: Path) -> None:
    item = example_item()
    item["claims"][1]["fact_check_id"] = "FC-002"
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None)

    assert "FC-002: not green-lit in fact-check.md." in problems


def test_evidence_from_a_source_the_ledger_did_not_cite_fails(tmp_path: Path) -> None:
    item = example_item()
    item["claims"][1]["evidence"][0]["source"] = "sullivan-1995"
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None)

    assert any("'sullivan-1995' is not one the ledger cites" in p for p in problems)


def test_a_claim_status_differing_from_the_ledger_fails(tmp_path: Path) -> None:
    item = example_item()
    item["claims"][0]["epistemic_status"] = "supported"
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None)

    assert "FC-001: epistemic_status differs from the ledger." in problems


def test_an_item_without_a_ledger_fails(tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, example_item())
    (folder / "fact-check.md").unlink()

    problems, _ = lint_item(folder, None)

    assert "No fact-check.md: every claim must be fact-checked." in problems


def test_a_retracted_doi_fails_the_online_check(tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, example_item())

    def crossref(doi: str) -> dict[str, Any]:
        record: dict[str, Any] = {
            "title": ["Catastrophic thinking: A transdiagnostic process"],
            "published": {"date-parts": [[2016]]},
        }
        if doi.startswith("10.1007"):
            record["updated-by"] = [{"type": "retraction", "DOI": "10.1007/x"}]
        else:
            record["title"] = [
                "The Pain Catastrophizing Scale: Development and validation"
            ]
            record["published"] = {"date-parts": [[1995]]}
        return record

    problems, _ = lint_item(folder, crossref)

    assert problems == [
        "sources[gellatly-beck-2016]: Crossref marks this work as retracted."
    ]


def test_a_framework_not_matching_frameworks_json_fails(tmp_path: Path) -> None:
    item = example_item()
    item["framework"]["description"] = "My own words for CBT."
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None)

    assert (
        "framework 'cognitive-behavioural-therapy' differs from frameworks.json; "
        "copy its block exactly." in problems
    )


def test_an_unknown_framework_fails(tmp_path: Path) -> None:
    item = example_item()
    item["framework"]["slug"] = "astrology"
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None)

    assert "framework 'astrology' is not in frameworks.json." in problems


def test_approving_records_the_approval_and_copies_the_item(tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, example_item())
    approved_dir = tmp_path / "approved"

    approved_file = approve_item(folder, approved_dir, "owner", APPROVED_AT)

    approved = json.loads(approved_file.read_text("utf-8"))
    assert approved_file.name == "catastrophising-example.json"
    assert approved["approval"] == {
        "approved_by": "owner",
        "approved_at": "2026-12-04T09:00:00+00:00",
    }
    assert json.loads((folder / "item.json").read_text("utf-8")) == approved


def test_re_approving_unchanged_content_keeps_the_first_approval(
    tmp_path: Path,
) -> None:
    folder = write_item_folder(tmp_path, example_item())
    approved_dir = tmp_path / "approved"
    approve_item(folder, approved_dir, "owner", APPROVED_AT)

    approved_file = approve_item(folder, approved_dir, "someone", LATER)

    approval = json.loads(approved_file.read_text("utf-8"))["approval"]
    assert approval["approved_by"] == "owner"


def test_approving_changed_content_records_a_new_approval(tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, example_item())
    approved_dir = tmp_path / "approved"
    approve_item(folder, approved_dir, "owner", APPROVED_AT)
    item = json.loads((folder / "item.json").read_text("utf-8"))
    item["version"]["definition"] = "Leaping to the worst case."
    (folder / "item.json").write_text(json.dumps(item), "utf-8")

    approved_file = approve_item(folder, approved_dir, "owner", LATER)

    approval = json.loads(approved_file.read_text("utf-8"))["approval"]
    assert approval["approved_at"] == LATER.isoformat()
