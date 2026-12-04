import argparse
import json
import sys
from typing import Any

from dotenv import dotenv_values
from sqlalchemy import create_engine

from companion.adapters.fastembed.embedder import FastEmbedEmbedder
from knowledge_pipeline.scripts.database import local_database_url
from knowledge_pipeline.scripts.knowledge_writer import final_checks, load_item
from knowledge_pipeline.scripts.lint import lint_item
from knowledge_pipeline.scripts.paths import ENV_FILE, ITEM_FILE_NAME, item_dir


def main(arguments: list[str]) -> int:
    """Load reviewed items into the local database as drafts.

    `kp load <slug> ...` lints each item first (offline: the DOIs were
    checked at lint) and loads none if any fails. Then each item goes in
    with its own transaction, and the note's final checks are printed.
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
    engine = create_engine(local_database_url(dotenv_values(ENV_FILE), parsed.host))
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    if not parsed.checks:
        items: list[dict[str, Any]] = []
        for slug in parsed.slugs:
            problems, _ = lint_item(item_dir(slug), None)
            if problems:
                print(f"FAIL  {slug} does not pass lint; nothing loaded.")
                return 1
            items.append(json.loads((item_dir(slug) / ITEM_FILE_NAME).read_text()))
        embedder = FastEmbedEmbedder()
        for item in items:
            outcome = load_item(engine, item, embedder)
            print(f"{outcome.action:<9} {outcome.slug} v{outcome.version} (draft)")
    passed, lines = final_checks(engine)
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
