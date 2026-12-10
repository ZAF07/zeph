import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from knowledge_pipeline.scripts.paths import GAP_LIST_FILE
from knowledge_pipeline.scripts.prod_select import Run, run_prod_select

GAP_LIST_SQL = """\
select coalesce(
  json_agg(
    json_build_object('name', pattern.name, 'description', pattern.description)
    order by pattern.name, pattern.description
  ),
  '[]'
)
from patterns pattern
where pattern.formulation_checked_at is not null
  and pattern.status <> 'faded'
  and not exists (
    select 1 from formulations formulation
    where formulation.pattern_id = pattern.id
  )
"""


@dataclass(frozen=True)
class Gap:
    """A Pattern the Formulation step found no fitting knowledge item for.

    Attributes:
        name: The Pattern's name.
        description: The Pattern's description.
    """

    name: str
    description: str


def read_gaps(output: str) -> list[Gap]:
    """Read the gap list from the gap query's JSON output.

    Args:
        output: What psql printed: a JSON list of {name, description}.

    Returns:
        The gaps, in the query's order.

    Raises:
        ValueError: When a row holds anything but a name and a description,
            so nothing else about a User can reach the file.
    """
    gaps: list[Gap] = []
    for row in json.loads(output):
        if not isinstance(row, dict) or set(row) != {"name", "description"}:
            raise ValueError("A gap row may hold only a name and a description.")
        gaps.append(Gap(name=str(row["name"]), description=str(row["description"])))
    return gaps


def gap_file_text(gaps: list[Gap], today: date) -> str:
    """Write the gap list as the Markdown `find-items` reads.

    Args:
        gaps: The gaps.
        today: The day the list was read from production.

    Returns:
        The file's text.
    """
    lines = [
        f"# Gap list ({today.isoformat()})",
        "",
        "Patterns the Formulation step checked and found no fitting knowledge "
        "item for (checked, no Formulation, not faded), read from production. "
        "Names and descriptions only. Not in git: never commit it or paste it "
        "anywhere else.",
        "",
        f"{len(gaps)} gap{'' if len(gaps) == 1 else 's'}.",
        "",
    ]
    lines += [f"- **{gap.name}**: {gap.description}" for gap in gaps]
    return "\n".join(lines) + "\n"


def main(arguments: list[str], run: Run = subprocess.run) -> int:
    """Read the gap list from production, read-only: `kp gaps`.

    Writes `gap-list.md` (git-ignored) for `find-items` and prints the count.

    Args:
        arguments: The command-line arguments.
        run: Runs a command, like `subprocess.run`.

    Returns:
        The exit code, always 0.
    """
    parser = argparse.ArgumentParser(prog="kp gaps")
    parser.add_argument("--output", type=Path, default=GAP_LIST_FILE)
    parsed = parser.parse_args(arguments)
    gaps = read_gaps(run_prod_select(GAP_LIST_SQL, run=run, tuples_only=True))
    parsed.output.write_text(gap_file_text(gaps, date.today()), "utf-8")
    print(f"{len(gaps)} gaps written to {parsed.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
