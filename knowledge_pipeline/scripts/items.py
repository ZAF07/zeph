import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values

from knowledge_pipeline.scripts.database import (
    database_item_types,
    database_links,
)
from knowledge_pipeline.scripts.item_rules import LINK_KINDS, LINKED_TO_TYPES
from knowledge_pipeline.scripts.lint import known_item_types
from knowledge_pipeline.scripts.paths import ENV_FILE, ITEM_FILE_NAME, ITEMS_DIR

Link = tuple[str, str, str]


def folder_links(items_dir: Path) -> set[Link]:
    """Read the links the items in `items/` ask for.

    Args:
        items_dir: The pipeline's `items/` folder.

    Returns:
        Each link as (linking slug, kind, linked slug). A folder whose
        `item.json` can't be read is left out.
    """
    links: set[Link] = set()
    for item_file in sorted(items_dir.glob(f"*/{ITEM_FILE_NAME}")):
        try:
            block = json.loads(item_file.read_text("utf-8")).get("links") or {}
        except json.JSONDecodeError:
            continue
        for kind in LINK_KINDS:
            links.update(
                (item_file.parent.name, kind, slug) for slug in block.get(kind, [])
            )
    return links


def link_gaps(item_types: Mapping[str, str], links: set[Link]) -> list[str]:
    """List the constructs and mechanisms with no concept or no practice linked.

    Args:
        item_types: The type of every item, by slug.
        links: Every link as (linking slug, kind, linked slug).

    Returns:
        One line per item with a gap, by slug, e.g. "rumination (mechanism):
        no practice".
    """
    gaps: list[str] = []
    for slug, item_type in sorted(item_types.items()):
        if item_type not in LINKED_TO_TYPES:
            continue
        missing = [
            linking_type
            for kind, linking_type in LINK_KINDS.items()
            if not any(link[1:] == (kind, slug) for link in links)
        ]
        if missing:
            gaps.append(f"{slug} ({item_type}): no {' or '.join(missing)}")
    return gaps


def main(arguments: list[str]) -> int:
    """List the items a link may name: `kp items`, or the link gaps: `kp items --gaps`.

    Items and links come from `items/` and the local database together.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code, always 0.
    """
    parser = argparse.ArgumentParser(prog="kp items")
    parser.add_argument(
        "--gaps",
        action="store_true",
        help="list constructs and mechanisms with no concept or practice linked",
    )
    parsed = parser.parse_args(arguments)
    env = dotenv_values(ENV_FILE)
    item_types = known_item_types(ITEMS_DIR, database_item_types(env))
    if parsed.gaps:
        gaps = link_gaps(item_types, folder_links(ITEMS_DIR) | database_links(env))
        print("\n".join(gaps) if gaps else "No link gaps.")
        return 0
    for slug, item_type in sorted(item_types.items()):
        print(f"{slug}  {item_type}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
