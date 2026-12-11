"""Measure how Zeph guides with Knowledge on Journeys, read-only on prod.

Runs the selects in `scripts/knowledge_led_replies_measures/` against
production over `ssh zeph-deploy`, in a read-only transaction, with the
knowledge pipeline's `run_prod_select` (which refuses anything but one
select). Each file starts with a title line and a "Good:" line. Counts are
per User per week, in the User's own time zone (knowledge-led-replies issue
05, grill Q10).

    uv run python -m scripts.measure_knowledge_led_replies
    uv run python -m scripts.measure_knowledge_led_replies --since 2026-12-01

A select that fails (e.g. prod is behind the migration it needs) prints
the error and the rest still run.
"""

import argparse
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from knowledge_pipeline.scripts.measure import measuring_queries
from knowledge_pipeline.scripts.prod_select import Run, run_prod_select

MEASURES_DIR = Path(__file__).parent / "knowledge_led_replies_measures"
DEFAULT_DAYS_BACK = 7


def main(arguments: list[str], run: Run = subprocess.run) -> int:
    """Run every knowledge-led-replies select on production, read-only.

    Args:
        arguments: The command-line arguments.
        run: Runs a command, like `subprocess.run`.

    Returns:
        The exit code: 0 when every select ran, 1 when one failed.
    """
    parser = argparse.ArgumentParser(prog="measure_knowledge_led_replies")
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
            failed = True
            result = f"Failed: {error}\n"
        print(f"## {query.title}\n{query.good}\n\n{result}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
