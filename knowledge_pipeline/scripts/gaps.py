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
    json_build_object(
      'name', gap.name, 'description', gap.description, 'from_lead', gap.from_lead
    )
    order by gap.from_lead desc, gap.name, gap.description
  ),
  '[]'
)
from (
  select pattern.name, pattern.description,
    coalesce((to_jsonb(pattern) ->> 'from_lead')::boolean, false) as from_lead
  from patterns pattern
  where pattern.formulation_checked_at is not null
    and pattern.status <> 'faded'
    and not exists (
      select 1 from formulations formulation
      where formulation.pattern_id = pattern.id
    )
) gap
"""
FROM_A_LEAD = " (from a Lead)"
GAP_FIELDS = {"name", "description", "from_lead"}


@dataclass(frozen=True)
class Gap:
    """A Pattern the Formulation step found no fitting knowledge item for.

    `from_lead` is read through `to_jsonb` in the query, so the query also
    runs on a production database that doesn't have the column yet (every
    gap then reads as not from a Lead).

    Attributes:
        name: The Pattern's name.
        description: The Pattern's description.
        from_lead: Whether the Pattern was made from a Lead: Zeph went
            after that moment, so its gap is picked first.
    """

    name: str
    description: str
    from_lead: bool = False


def read_gaps(output: str) -> list[Gap]:
    """Read the gap list from the gap query's JSON output.

    Args:
        output: What psql printed: a JSON list of {name, description,
            from_lead}.

    Returns:
        The gaps, in the query's order: those from a Lead first.

    Raises:
        ValueError: When a row holds anything but a name, a description
            and the from-a-Lead mark, so nothing else about a User can
            reach the file.
    """
    gaps: list[Gap] = []
    for row in json.loads(output):
        if not isinstance(row, dict) or set(row) != GAP_FIELDS:
            raise ValueError(
                "A gap row may hold only a name, a description and from_lead."
            )
        gaps.append(
            Gap(
                name=str(row["name"]),
                description=str(row["description"]),
                from_lead=row["from_lead"] is True,
            )
        )
    return gaps


def gap_file_text(gaps: list[Gap], today: date) -> str:
    """Write the gap list as the Markdown `find-items` reads.

    Args:
        gaps: The gaps.
        today: The day the list was read from production.

    Returns:
        The file's text; a gap from a Lead is marked "(from a Lead)".
    """
    lines = [
        f"# Gap list ({today.isoformat()})",
        "",
        "Patterns the Formulation step checked and found no fitting knowledge "
        "item for (checked, no Formulation, not faded), read from production. "
        "Names and descriptions only. Not in git: never commit it or paste it "
        "anywhere else.",
        "",
        'A gap marked "(from a Lead)" is a moment Zeph went after until it '
        "found a second Occasion. They are listed first: pick them first.",
        "",
        f"{len(gaps)} gap{'' if len(gaps) == 1 else 's'}.",
        "",
    ]
    lines += [
        f"- **{gap.name}**{FROM_A_LEAD if gap.from_lead else ''}: {gap.description}"
        for gap in gaps
    ]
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
