"""Measure how the Journey Manager runs Understand Journeys, read-only on prod.

Runs the selects in `scripts/journey_manager_measures/` against production
over `ssh zeph-deploy`, in a read-only transaction, with the knowledge
pipeline's `run_prod_select` (which refuses anything but one select). Each
file starts with a title line and a "Good:" line. Counts are per User per
week, in the User's own time zone, named (journey-manager issue 07).

    uv run python -m scripts.measure_journey_manager
    uv run python -m scripts.measure_journey_manager --since 2026-11-29

A select whose table prod doesn't have yet (before release) prints "n/a".
Any other failure prints the error and the rest still run.
"""

import argparse
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from knowledge_pipeline.scripts.measure import measuring_queries
from knowledge_pipeline.scripts.prod_select import Run, run_prod_select

MEASURES_DIR = Path(__file__).parent / "journey_manager_measures"
DEFAULT_DAYS_BACK = 7
MISSING_TABLE_ERROR = re.compile(r'relation "[^"]+" does not exist')


def main(arguments: list[str], run: Run = subprocess.run) -> int:
    """Run every Journey Manager select on production, read-only.

    Args:
        arguments: The command-line arguments.
        run: Runs a command, like `subprocess.run`.

    Returns:
        The exit code: 0 when every select ran or its data isn't kept yet,
        1 when one failed for another reason.
    """
    parser = argparse.ArgumentParser(prog="measure_journey_manager")
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=DEFAULT_DAYS_BACK),
        help="first day counted, YYYY-MM-DD (default: 7 days ago)",
    )
    parsed = parser.parse_args(arguments)
    failed = False
    for query in measuring_queries(MEASURES_DIR):
        try:
            result = run_prod_select(query.sql, run=run, since=parsed.since)
        except RuntimeError as error:
            if MISSING_TABLE_ERROR.search(str(error)):
                result = f"n/a: prod doesn't keep this yet ({error})\n"
            else:
                failed = True
                result = f"Failed: {error}\n"
        print(f"## {query.title}\n{query.good}\n\n{result}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
