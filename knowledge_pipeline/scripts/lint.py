import argparse
import json
import sys
from pathlib import Path
from typing import Any

from knowledge_pipeline.scripts.crossref import (
    FetchWork,
    check_doi,
    fetch_crossref_work,
)
from knowledge_pipeline.scripts.item_rules import (
    item_problems,
    known_framework_problems,
    ledger_problems,
)
from knowledge_pipeline.scripts.ledger import parse_ledger
from knowledge_pipeline.scripts.paths import (
    FRAMEWORKS_FILE,
    ITEM_FILE_NAME,
    LEDGER_FILE_NAME,
    item_dir,
)


def lint_item(
    folder: Path, fetch_work: FetchWork | None
) -> tuple[list[str], list[str]]:
    """Check one item's JSON against the field rules, its ledger and Crossref.

    Args:
        folder: The item's folder, holding `item.json` and `fact-check.md`.
        fetch_work: Fetches Crossref records, or None to skip the DOI check.

    Returns:
        The problems (which block it) and the warnings.
    """
    item: dict[str, Any] = json.loads((folder / ITEM_FILE_NAME).read_text("utf-8"))
    problems = item_problems(item)
    known_frameworks = json.loads(FRAMEWORKS_FILE.read_text("utf-8"))
    problems += known_framework_problems(item.get("framework", {}), known_frameworks)
    if item.get("item", {}).get("slug") != folder.name:
        problems.append(f"item.slug must match its folder name '{folder.name}'.")
    ledger_file = folder / LEDGER_FILE_NAME
    if ledger_file.exists():
        problems += ledger_problems(item, parse_ledger(ledger_file.read_text("utf-8")))
    else:
        problems.append(f"No {LEDGER_FILE_NAME}: every claim must be fact-checked.")
    warnings: list[str] = []
    if fetch_work is not None:
        for source in item.get("sources", []):
            if not source.get("doi"):
                continue
            check = check_doi(
                source["doi"],
                source.get("title", ""),
                source.get("publication_year"),
                fetch_work,
                authors=source.get("authors", []),
                author_note=(source.get("metadata") or {}).get("author_note", ""),
            )
            problems += [f"sources[{source['key']}]: {p}" for p in check.problems]
            warnings += [f"sources[{source['key']}]: {w}" for w in check.warnings]
    return problems, warnings


def main(arguments: list[str]) -> int:
    """Lint items: `kp lint <slug> ...`. Exits 1 if any item breaks a rule.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code: 0 when every item passes.
    """
    parser = argparse.ArgumentParser(prog="kp lint")
    parser.add_argument("slugs", nargs="+")
    parser.add_argument(
        "--offline", action="store_true", help="skip the Crossref DOI check"
    )
    parsed = parser.parse_args(arguments)
    fetch_work = None if parsed.offline else fetch_crossref_work
    failed = False
    for slug in parsed.slugs:
        problems, warnings = lint_item(item_dir(slug), fetch_work)
        for problem in problems:
            print(f"FAIL  {slug}: {problem}")
        for warning in warnings:
            print(f"WARN  {slug}: {warning}")
        print(f"{slug}: {'FAIL' if problems else 'PASS'}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
