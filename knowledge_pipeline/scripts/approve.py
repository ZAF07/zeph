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
    KnowledgeLinkError,
    file_hash,
    linked_slugs,
    load_approved_knowledge,
)
from knowledge_pipeline.scripts.database import (
    database_item_types,
    local_database_url,
)
from knowledge_pipeline.scripts.knowledge_writer import final_checks
from knowledge_pipeline.scripts.lint import known_item_types, lint_item
from knowledge_pipeline.scripts.paths import (
    APPROVED_DIR,
    APPROVED_ITEMS_DIR,
    ENV_FILE,
    ITEM_FILE_NAME,
    ITEMS_DIR,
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


def links_not_approved(item: dict[str, Any], approved_slugs: set[str]) -> list[str]:
    """List the slugs an item links that production would not have.

    Production holds approved items only, so a link to an item that is
    still a draft would stop its backend from loading the knowledge.

    Args:
        item: The parsed `item.json`.
        approved_slugs: The slugs approved already or being approved now.

    Returns:
        The linked slugs that are not approved, in the file's order.
    """
    return [slug for _, slug in linked_slugs(item) if slug not in approved_slugs]


def main(arguments: list[str]) -> int:
    """Approve items: `kp approve <slug> ... [--by owner]`.

    Lints each item and checks every item it links is approved or being
    approved with it (stopping if any fails), records the approval, copies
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
    env = dotenv_values(ENV_FILE)
    engine = create_engine(local_database_url(env, parsed.host))
    item_types = known_item_types(ITEMS_DIR, database_item_types(env, parsed.host))
    approved_slugs = {path.stem for path in APPROVED_ITEMS_DIR.glob("*.json")}
    approved_slugs.update(parsed.slugs)
    for slug in parsed.slugs:
        problems, _ = lint_item(item_dir(slug), None, item_types)
        if problems:
            print(f"FAIL  {slug} does not pass lint; nothing approved.")
            return 1
        item = json.loads((item_dir(slug) / ITEM_FILE_NAME).read_text("utf-8"))
        not_approved = links_not_approved(item, approved_slugs)
        if not_approved:
            print(
                f"FAIL  {slug} links {', '.join(not_approved)}, not approved "
                "yet; approve them first or together. Nothing approved."
            )
            return 1
    now = datetime.now(UTC)
    for slug in parsed.slugs:
        approved_file = approve_item(item_dir(slug), APPROVED_ITEMS_DIR, parsed.by, now)
        print(f"approved  {slug} -> {approved_file.name}")
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    try:
        outcomes = load_approved_knowledge(engine, APPROVED_DIR, FastEmbedEmbedder())
    except KnowledgeLinkError as error:
        print(f"FAIL  {error}")
        return 1
    for outcome in outcomes:
        print(f"{outcome.action:<9} {outcome.slug} v{outcome.version} (published)")
    passed, lines = final_checks(engine)
    print("\n".join(lines))
    print("Commit the approved files: production loads them on the next deploy.")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
