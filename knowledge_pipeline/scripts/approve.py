import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import dotenv_values
from sqlalchemy import create_engine

from companion.adapters.fastembed.embedder import FastEmbedEmbedder
from companion.adapters.postgres.approved_knowledge import (
    APPROVAL_KEY,
    file_hash,
    load_approved_knowledge,
)
from knowledge_pipeline.scripts.database import local_database_url
from knowledge_pipeline.scripts.knowledge_writer import final_checks
from knowledge_pipeline.scripts.lint import lint_item
from knowledge_pipeline.scripts.paths import (
    APPROVED_DIR,
    APPROVED_ITEMS_DIR,
    ENV_FILE,
    ITEM_FILE_NAME,
    item_dir,
)


def approve_item(
    folder: Path, approved_items_dir: Path, approver: str, approved_at: datetime
) -> Path:
    """Record the owner's approval and copy the item into the app's seed data.

    The approval goes into the item's own `item.json` and the copy at
    `<approved_items_dir>/<slug>.json`, which the backend loads on every
    start, production included. Re-approving unchanged content keeps the
    first approval, so the file doesn't change for nothing.

    Args:
        folder: The item's pipeline folder, holding `item.json`.
        approved_items_dir: The app's approved items folder.
        approver: Who approved it.
        approved_at: When.

    Returns:
        The approved copy's path.
    """
    item_file = folder / ITEM_FILE_NAME
    item: dict[str, Any] = json.loads(item_file.read_text("utf-8"))
    approved_file = approved_items_dir / f"{item['item']['slug']}.json"
    earlier_approval = None
    if approved_file.exists():
        approved: dict[str, Any] = json.loads(approved_file.read_text("utf-8"))
        if file_hash(approved) == file_hash(item):
            earlier_approval = approved[APPROVAL_KEY]
    item[APPROVAL_KEY] = earlier_approval or {
        "approved_by": approver,
        "approved_at": approved_at.isoformat(),
    }
    text = json.dumps(item, indent=2, ensure_ascii=False) + "\n"
    item_file.write_text(text, "utf-8")
    approved_items_dir.mkdir(parents=True, exist_ok=True)
    approved_file.write_text(text, "utf-8")
    return approved_file


def main(arguments: list[str]) -> int:
    """Approve items: `kp approve <slug> ... [--by owner]`.

    Lints each item (stopping if any fails), records the approval, copies
    it into the app's seed data, then loads all approved knowledge into the
    local database with the same loader the backend runs on start, and
    prints the checks. Commit the result: production loads it on the next
    deploy.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code: 0 when every item was approved and every check passed.
    """
    parser = argparse.ArgumentParser(prog="kp approve")
    parser.add_argument("slugs", nargs="+")
    parser.add_argument("--by", default="owner", help="who approved them")
    parser.add_argument("--host", default="localhost")
    parsed = parser.parse_args(arguments)
    engine = create_engine(local_database_url(dotenv_values(ENV_FILE), parsed.host))
    for slug in parsed.slugs:
        problems, _ = lint_item(item_dir(slug), None)
        if problems:
            print(f"FAIL  {slug} does not pass lint; nothing approved.")
            return 1
    now = datetime.now(UTC)
    for slug in parsed.slugs:
        approved_file = approve_item(item_dir(slug), APPROVED_ITEMS_DIR, parsed.by, now)
        print(f"approved  {slug} -> {approved_file.name}")
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    for outcome in load_approved_knowledge(engine, APPROVED_DIR, FastEmbedEmbedder()):
        print(f"{outcome.action:<9} {outcome.slug} v{outcome.version} (published)")
    passed, lines = final_checks(engine)
    print("\n".join(lines))
    print("Commit the approved files: production loads them on the next deploy.")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
