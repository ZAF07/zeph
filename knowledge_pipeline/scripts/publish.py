import argparse
import sys
from datetime import UTC, datetime

from dotenv import dotenv_values
from sqlalchemy import create_engine

from knowledge_pipeline.scripts.database import local_database_url
from knowledge_pipeline.scripts.knowledge_writer import (
    PublishError,
    final_checks,
    publish_item,
)
from knowledge_pipeline.scripts.paths import ENV_FILE


def main(arguments: list[str]) -> int:
    """Publish reviewed drafts: `kp publish <slug> ... --reviewer "<name>"`.

    Each item's latest draft is published and its old published version
    retired, one transaction per item. Then the note's checks are printed.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code: 0 when every item published and every check passed.
    """
    parser = argparse.ArgumentParser(prog="kp publish")
    parser.add_argument("slugs", nargs="+")
    parser.add_argument("--reviewer", required=True, help="who reviewed them")
    parser.add_argument("--host", default="localhost")
    parsed = parser.parse_args(arguments)
    engine = create_engine(local_database_url(dotenv_values(ENV_FILE), parsed.host))
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    failed = False
    for slug in parsed.slugs:
        try:
            version = publish_item(engine, slug, parsed.reviewer, datetime.now(UTC))
            print(f"published {slug} v{version}")
        except PublishError as error:
            print(f"FAIL  {error}")
            failed = True
    passed, lines = final_checks(engine)
    print("\n".join(lines))
    return 0 if passed and not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
