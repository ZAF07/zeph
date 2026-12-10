import argparse
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from knowledge_pipeline.scripts.paths import QUERIES_DIR
from knowledge_pipeline.scripts.prod_select import Run, run_prod_select

SQL_COMMENT_PREFIX = "--"
GOOD_PREFIX = "Good:"
DEFAULT_DAYS_BACK = 7


@dataclass(frozen=True)
class MeasuringQuery:
    """One saved read-only query that measures how knowledge is used.

    Attributes:
        title: What it counts, from its first line.
        good: What "good" looks like, from its second line.
        sql: The query.
    """

    title: str
    good: str
    sql: str


def read_measuring_query(query_file: Path) -> MeasuringQuery:
    """Read a saved query: a title line, a "Good:" line, then the select.

    Args:
        query_file: The `.sql` file.

    Returns:
        The query.

    Raises:
        ValueError: When the file doesn't start with its two note lines.
    """
    sql = query_file.read_text("utf-8")
    lines = sql.splitlines()
    note_lines = lines[:2]
    if len(lines) < 3 or not all(
        line.startswith(SQL_COMMENT_PREFIX) for line in note_lines
    ):
        raise ValueError(f"{query_file.name} must start with a title and a Good line.")
    title = lines[0].removeprefix(SQL_COMMENT_PREFIX).strip()
    good = lines[1].removeprefix(SQL_COMMENT_PREFIX).strip()
    if not good.startswith(GOOD_PREFIX):
        raise ValueError(f"{query_file.name}'s second line must start with 'Good:'.")
    return MeasuringQuery(title=title, good=good, sql=sql)


def measuring_queries(queries_dir: Path = QUERIES_DIR) -> list[MeasuringQuery]:
    """Read every saved measuring query, in file-name order.

    Args:
        queries_dir: The folder of `.sql` files.

    Returns:
        The queries.
    """
    return [read_measuring_query(path) for path in sorted(queries_dir.glob("*.sql"))]


def main(arguments: list[str], run: Run = subprocess.run) -> int:
    """Run the saved measuring queries against production, read-only: `kp measure`.

    Prints each query's title, what good looks like and its result.

    Args:
        arguments: The command-line arguments.
        run: Runs a command, like `subprocess.run`.

    Returns:
        The exit code, always 0.
    """
    parser = argparse.ArgumentParser(prog="kp measure")
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=DEFAULT_DAYS_BACK),
        help="first day counted, YYYY-MM-DD (default: 7 days ago)",
    )
    parsed = parser.parse_args(arguments)
    for query in measuring_queries():
        result = run_prod_select(query.sql, run=run, since=parsed.since)
        print(f"## {query.title}\n{query.good}\n\n{result}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
