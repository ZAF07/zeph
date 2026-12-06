import argparse
import json
import sys
from typing import Any

from dotenv import dotenv_values
from sqlalchemy import create_engine

from companion.adapters.fastembed.embedder import FastEmbedEmbedder
from companion.adapters.postgres.approved_knowledge import KnowledgeLinkError
from knowledge_pipeline.scripts.database import (
    database_item_types,
    local_database_url,
)
from knowledge_pipeline.scripts.knowledge_writer import (
    ItemTypeChangedError,
    final_checks,
    load_item,
    load_links,
)
from knowledge_pipeline.scripts.lint import known_item_types, lint_item
from knowledge_pipeline.scripts.paths import (
    ENV_FILE,
    ITEM_FILE_NAME,
    ITEMS_DIR,
    item_dir,
)


def main(arguments: list[str]) -> int:
    """Load reviewed items into the local database as drafts.

    `kp load <slug> ...` lints each item first (offline: the DOIs were
    checked at lint) and loads none if any fails. Then each item goes in
    with its own transaction, then every item's links, and the note's final
    checks are printed.
    `kp load --checks` prints only the checks.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code: 0 when every item loaded and every check passed.
    """
    parser = argparse.ArgumentParser(prog="kp load")
    parser.add_argument("slugs", nargs="*")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--checks", action="store_true", help="only run the checks")
    parsed = parser.parse_args(arguments)
    env = dotenv_values(ENV_FILE)
    engine = create_engine(local_database_url(env, parsed.host))
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    if not parsed.checks:
        item_types = known_item_types(ITEMS_DIR, database_item_types(env, parsed.host))
        items: list[dict[str, Any]] = []
        for slug in parsed.slugs:
            problems, _ = lint_item(item_dir(slug), None, item_types)
            if problems:
                print(f"FAIL  {slug} does not pass lint; nothing loaded.")
                return 1
            items.append(json.loads((item_dir(slug) / ITEM_FILE_NAME).read_text()))
        embedder = FastEmbedEmbedder()
        try:
            for item in items:
                outcome = load_item(engine, item, embedder)
                print(f"{outcome.action:<9} {outcome.slug} v{outcome.version} (draft)")
            load_links(engine, items)
        except ItemTypeChangedError as error:
            print(f"FAIL  {error}")
            return 1
        except KnowledgeLinkError as error:
            print(f"FAIL  {error} Load the item it links first; no link written.")
            return 1
    passed, lines = final_checks(engine)
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
