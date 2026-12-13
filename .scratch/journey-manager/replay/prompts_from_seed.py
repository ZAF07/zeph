"""Load the seed's Director and Understand planner prompts into the replay database.

A migration reloads a prompt only once; when the seed text changes again on
the branch after the worktree database already ran it, the replay would use
the older text. Run inside the worktree's backend container, never on prod:

    docker compose exec -T backend python - \
        < .scratch/journey-manager/replay/prompts_from_seed.py
"""

import json
from pathlib import Path

import yaml
from sqlalchemy import text

from companion.config import load_settings
from companion.main import build_database_engine

KEYS = ("conversation_director_prompt", "understand_stage_planner_prompt")
SEED = Path("/app/src/companion/seed/platform_settings.yaml")


def main() -> None:
    """Write each prompt's seed text over the stored one, and say which changed."""
    seed = yaml.safe_load(SEED.read_text())
    engine = build_database_engine(load_settings())
    with engine.begin() as connection:
        for key in KEYS:
            changed = connection.execute(
                text(
                    "update platform_settings set value = cast(:value as jsonb) "
                    "where key = :key and value <> cast(:value as jsonb)"
                ),
                {"key": key, "value": json.dumps(seed[key])},
            ).rowcount
            print(f"{key}: {'updated' if changed else 'already the seed'}")


main()
