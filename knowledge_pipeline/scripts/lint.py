import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from knowledge_pipeline.scripts.crossref import (
    FetchWork,
    check_doi,
    fetch_crossref_work,
)
from knowledge_pipeline.scripts.database import database_item_types
from knowledge_pipeline.scripts.item_rules import (
    item_problems,
    known_framework_problems,
    ledger_problems,
    link_problems,
)
from knowledge_pipeline.scripts.ledger import parse_ledger
from knowledge_pipeline.scripts.paths import (
    ENV_FILE,
    FRAMEWORKS_FILE,
    ITEM_FILE_NAME,
    ITEMS_DIR,
    LEDGER_FILE_NAME,
    item_dir,
)


def known_item_types(items_dir: Path, in_database: Mapping[str, str]) -> dict[str, str]:
    """List the type of every item a link may name.

    Args:
        items_dir: The pipeline's `items/` folder.
        in_database: The type of each item in the local database, by slug.

    Returns:
        Types by slug: the database's items, then the folder's on top. A
        folder whose `item.json` can't be read is left out.
    """
    types = dict(in_database)
    for item_file in sorted(items_dir.glob(f"*/{ITEM_FILE_NAME}")):
        try:
            knowledge_item = json.loads(item_file.read_text("utf-8")).get("item", {})
        except json.JSONDecodeError:
            continue
        types[item_file.parent.name] = knowledge_item.get("type", "")
    return types


def lint_item(
    folder: Path,
    fetch_work: FetchWork | None,
    item_types: Mapping[str, str] | None = None,
) -> tuple[list[str], list[str]]:
    """Check one item's JSON against the field rules, its ledger and Crossref.

    Args:
        folder: The item's folder, holding `item.json` and `fact-check.md`.
        fetch_work: Fetches Crossref records, or None to skip the DOI check.
        item_types: The type of every item a link may name, by slug; None
            when no item exists to link to.

    Returns:
        The problems (which block it) and the warnings.
    """
    item: dict[str, Any] = json.loads((folder / ITEM_FILE_NAME).read_text("utf-8"))
    problems = item_problems(item)
    problems += link_problems(item, item_types or {})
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
    item_types = known_item_types(
        ITEMS_DIR, database_item_types(dotenv_values(ENV_FILE))
    )
    failed = False
    for slug in parsed.slugs:
        problems, warnings = lint_item(item_dir(slug), fetch_work, item_types)
        for problem in problems:
            print(f"FAIL  {slug}: {problem}")
        for warning in warnings:
            print(f"WARN  {slug}: {warning}")
        print(f"{slug}: {'FAIL' if problems else 'PASS'}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
