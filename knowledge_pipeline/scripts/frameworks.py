import argparse
import json
import sys

from dotenv import dotenv_values
from sqlalchemy import create_engine

from knowledge_pipeline.scripts.database import local_database_url
from knowledge_pipeline.scripts.knowledge_writer import update_frameworks
from knowledge_pipeline.scripts.paths import ENV_FILE, FRAMEWORKS_FILE


def main(arguments: list[str]) -> int:
    """Update the local database's frameworks from `frameworks.json`.

    `kp frameworks` adds missing frameworks and gives existing ones (seeded
    included) the file's description, purpose and limitations.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code: 0 on success.
    """
    parser = argparse.ArgumentParser(prog="kp frameworks")
    parser.add_argument("--host", default="localhost")
    parsed = parser.parse_args(arguments)
    engine = create_engine(local_database_url(dotenv_values(ENV_FILE), parsed.host))
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    blocks = json.loads(FRAMEWORKS_FILE.read_text("utf-8"))
    for slug, action in update_frameworks(engine, blocks):
        print(f"{action:<9} {slug}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
