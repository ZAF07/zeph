import json
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from knowledge_pipeline.scripts.added import check_added_item
from tests.knowledge_pipeline.helpers import (
    EXAMPLE_TYPES,
    example_item,
    write_item_folder,
)

APPROVAL = {"approved_by": "owner", "approved_at": "2026-12-04T09:00:00+00:00"}


def approved_without_new_fields(tmp_path: Path) -> tuple[Path, Path]:
    """An approved item from before the two fields, and its draft with them added.

    Returns:
        The draft's folder and the approved file.
    """
    draft = example_item()
    draft["approval"] = APPROVAL
    folder = write_item_folder(tmp_path, draft)
    approved = example_item()
    approved["approval"] = APPROVAL
    del approved["version"]["examples"]
    del approved["version"]["look_alike_questions"]
    approved_file = tmp_path / "catastrophising-example.json"
    approved_file.write_text(json.dumps(approved), "utf-8")
    return folder, approved_file


def refuse_network(*_: Any, **__: Any) -> None:
    """Stands in for `urlopen`, failing the test if anything reaches the network."""
    raise AssertionError("the add mode must not call Crossref")


def test_adding_the_two_fields_passes_without_calling_crossref(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, approved_file = approved_without_new_fields(tmp_path)
    monkeypatch.setattr(urllib.request, "urlopen", refuse_network)

    problems = check_added_item(folder, approved_file, EXAMPLE_TYPES)

    assert problems == []


def a_reworded_claim(item: dict[str, Any]) -> None:
    item["claims"][0]["statement"] = "A stronger statement than the ledger's."


def a_new_source(item: dict[str, Any]) -> None:
    item["sources"][0]["title"] = "Another title"


def a_reordered_indicator(item: dict[str, Any]) -> None:
    item["version"]["indicators"].reverse()


def a_space_in_the_definition(item: dict[str, Any]) -> None:
    item["version"]["definition"] += " "


@pytest.mark.parametrize(
    ("changes_it", "expected"),
    [
        (a_reworded_claim, "claims changed"),
        (a_new_source, "sources changed"),
        (a_reordered_indicator, "version.indicators changed"),
        (a_space_in_the_definition, "version.definition changed"),
    ],
)
def test_adding_the_fields_refuses_any_other_change(
    tmp_path: Path, changes_it: Any, expected: str
) -> None:
    folder, approved_file = approved_without_new_fields(tmp_path)
    draft = json.loads((folder / "item.json").read_text("utf-8"))
    changes_it(draft)
    (folder / "item.json").write_text(json.dumps(draft), "utf-8")

    problems = check_added_item(folder, approved_file, EXAMPLE_TYPES)

    assert any(expected in problem for problem in problems), problems


def test_adding_the_fields_needs_an_approved_item(tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, example_item())

    problems = check_added_item(folder, tmp_path / "missing.json", EXAMPLE_TYPES)

    assert any("not approved yet" in problem for problem in problems), problems
