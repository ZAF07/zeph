import argparse
import json
import sys
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

from companion.adapters.postgres.approved_knowledge import APPROVAL_KEY
from knowledge_pipeline.scripts.database import database_item_types
from knowledge_pipeline.scripts.lint import known_item_types, lint_item
from knowledge_pipeline.scripts.paths import (
    APPROVED_ITEMS_DIR,
    ENV_FILE,
    ITEM_FILE_NAME,
    ITEMS_DIR,
    item_dir,
)

ADDED_FIELDS = ("examples", "look_alike_questions")


def check_added_item(
    folder: Path, approved_file: Path, item_types: Mapping[str, str]
) -> list[str]:
    """Check a draft only adds examples and look-alike questions to an approved item.

    The "add to an existing item" mode writes no new research, sources or
    claims, so it lints without Crossref and refuses any other change.
    Every other field must match the approved file exactly, so the
    definition, indicators, applicability and mechanism stay byte for
    byte the same and no User's Patterns are checked again.

    Args:
        folder: The item's pipeline folder, holding the draft `item.json`.
        approved_file: The item's approved copy in the app's seed data.
        item_types: The type of every item a link may name, by slug.

    Returns:
        One line per problem; empty when the draft is fine to show the owner.
    """
    if not approved_file.exists():
        return [f"{folder.name} is not approved yet; build it with the full pipeline."]
    problems, _ = lint_item(folder, None, item_types)
    draft = json.loads((folder / ITEM_FILE_NAME).read_text("utf-8"))
    approved = json.loads(approved_file.read_text("utf-8"))
    return problems + changes_beyond_added_fields(draft, approved)


def changes_beyond_added_fields(
    draft: dict[str, Any], approved: dict[str, Any]
) -> list[str]:
    """List every part of the draft that differs from the approved item.

    The approval and the version's `ADDED_FIELDS` may differ; nothing else.

    Args:
        draft: The parsed draft `item.json`.
        approved: The parsed approved file.

    Returns:
        One problem per changed top-level key or version field.
    """
    return changed_keys(draft, approved, "", {APPROVAL_KEY, "version"}) + changed_keys(
        draft.get("version", {}), approved.get("version", {}), "version.", ADDED_FIELDS
    )


def changed_keys(
    draft: dict[str, Any],
    approved: dict[str, Any],
    prefix: str,
    allowed_to_change: Collection[str],
) -> list[str]:
    """List the keys of one block whose values differ, leaving some out.

    Args:
        draft: The block in the draft.
        approved: The same block in the approved file.
        prefix: How to name the block's keys in a problem, e.g. "version.".
        allowed_to_change: The keys that may differ.

    Returns:
        One problem per changed key, in key order.
    """
    return [
        f"{prefix}{key} changed; this mode adds only {', '.join(ADDED_FIELDS)}."
        for key in sorted((set(draft) | set(approved)) - set(allowed_to_change))
        if draft.get(key) != approved.get(key)
    ]


def added_fields_for_review(item: dict[str, Any]) -> str:
    """Show an item's examples and look-alike questions for the owner, side by side.

    Args:
        item: The parsed `item.json`.

    Returns:
        Markdown: one table of examples, with the good and bad replies next
        to each other, and one of look-alike questions.
    """
    knowledge_item = item.get("item", {})
    version = item.get("version", {})
    lines = [
        f"## {knowledge_item.get('name')} ({knowledge_item.get('type')})",
        "",
        "| Move | User | Good | Bad | Why |",
        "|---|---|---|---|---|",
    ]
    for example in version.get("examples", []):
        cells = [
            example.get(part, "") for part in ("move", "user", "good", "bad", "why")
        ]
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "| Look-alike question | Tells apart from |", "|---|---|"]
    for asked in version.get("look_alike_questions", []):
        lines.append(f"| {asked.get('question')} | {asked.get('tells_apart_from')} |")
    return "\n".join(lines)


def main(arguments: list[str]) -> int:
    """Check and show added fields: `kp added <slug> ...`. Exits 1 on any problem.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code: 0 when every item only gained the two fields and lints.
    """
    parser = argparse.ArgumentParser(prog="kp added")
    parser.add_argument("slugs", nargs="+")
    parsed = parser.parse_args(arguments)
    item_types = known_item_types(
        ITEMS_DIR, database_item_types(dotenv_values(ENV_FILE))
    )
    failed = False
    for slug in parsed.slugs:
        folder = item_dir(slug)
        problems = check_added_item(
            folder, APPROVED_ITEMS_DIR / f"{slug}.json", item_types
        )
        for problem in problems:
            print(f"FAIL  {slug}: {problem}")
        if not problems:
            item = json.loads((folder / ITEM_FILE_NAME).read_text("utf-8"))
            print(added_fields_for_review(item) + "\n")
        print(f"{slug}: {'FAIL' if problems else 'PASS'}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
