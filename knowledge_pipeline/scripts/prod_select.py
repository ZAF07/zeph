import re
import subprocess
from collections.abc import Callable
from datetime import date
from typing import Any

PROD_HOST = "zeph-deploy"
WRITE_WORDS = (
    "insert",
    "update",
    "delete",
    "merge",
    "upsert",
    "drop",
    "alter",
    "create",
    "truncate",
    "grant",
    "revoke",
    "copy",
    "call",
    "do",
    "into",
    "set",
    "reset",
    "lock",
    "vacuum",
    "analyze",
    "cluster",
    "reindex",
    "refresh",
    "comment",
    "begin",
    "commit",
    "rollback",
    "savepoint",
    "prepare",
    "execute",
    "listen",
    "notify",
    "discard",
    "import",
    "security",
)
WRITE_WORD_PATTERN = re.compile(r"\b(" + "|".join(WRITE_WORDS) + r")\b")
LINE_NOTE_PATTERN = re.compile(r"--[^\n]*")

Run = Callable[..., Any]


class NotASelectError(Exception):
    """Raised when a query sent to production is anything but one select."""


def check_is_one_select(sql: str) -> None:
    """Check that a query is a single read-only select.

    This is the one place the pipeline reads production. It allows one
    statement that starts with `select` or `with`, and refuses a second
    statement, any word that writes or changes the session (e.g. `delete`,
    `into`, `set`) and any psql backslash command. Production also runs it
    in a read-only transaction, so this is the first of two locks.

    Args:
        sql: The query, with `--` notes allowed.

    Raises:
        NotASelectError: When it is not one select.
    """
    statement = LINE_NOTE_PATTERN.sub(" ", sql).strip().rstrip(";").strip()
    lowered = statement.lower()
    if not lowered.startswith(("select", "with")):
        raise NotASelectError("Refusing: only a select may run against production.")
    if ";" in statement or "\\" in statement:
        raise NotASelectError("Refusing: only one select, and no psql commands.")
    found = WRITE_WORD_PATTERN.search(lowered)
    if found:
        raise NotASelectError(
            f"Refusing: '{found.group(1)}' may write; only a plain select may run."
        )


def prod_psql_command(tuples_only: bool, since: str | None) -> list[str]:
    """Build the ssh command that runs psql on production, read-only.

    Args:
        tuples_only: Whether psql prints bare rows (`-At`) instead of a table.
        since: A `YYYY-MM-DD` date passed as the psql variable `since`;
            None for none.

    Returns:
        The command, for `subprocess.run`. The query goes on stdin.

    Raises:
        ValueError: When `since` is not a date.
    """
    flags = ["-X", "-q", "-v", "ON_ERROR_STOP=1"]
    if tuples_only:
        flags.append("-At")
    if since is not None:
        flags += ["-v", f"since={date.fromisoformat(since).isoformat()}"]
    psql = (
        'PGOPTIONS=\\"-c default_transaction_read_only=on\\" '
        "psql -U \\$POSTGRES_USER -d \\$POSTGRES_DB " + " ".join(flags)
    )
    return [
        "ssh",
        PROD_HOST,
        f'cd ~/zeph && docker compose exec -T postgres sh -c "{psql}"',
    ]


def run_prod_select(
    sql: str,
    run: Run = subprocess.run,
    tuples_only: bool = False,
    since: str | None = None,
) -> str:
    """Run one select against production over `ssh zeph-deploy`, read-only.

    The other `kp` scripts refuse any database but the local one; this is
    the one read-only exception. The query is checked first, then run in a
    read-only transaction.

    Args:
        sql: The select.
        run: Runs a command, like `subprocess.run`.
        tuples_only: Whether psql prints bare rows instead of a table.
        since: A `YYYY-MM-DD` date the query reads as `:'since'`; None for
            none.

    Returns:
        What psql printed.

    Raises:
        NotASelectError: When the query is not one select.
        ValueError: When `since` is not a date.
        RuntimeError: When the query fails on production.
    """
    check_is_one_select(sql)
    command = prod_psql_command(tuples_only, since)
    result = run(command, input=sql, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"The production select failed: {result.stderr.strip()}")
    output: str = result.stdout
    return output
