import fcntl
import subprocess
from pathlib import Path
from typing import TextIO

FULL_RUN_LOCK_FILE_NAME = "full-test-run.lock"


def full_run_lock_file() -> Path | None:
    """Where full test runs take turns, shared by every worktree of the repo.

    It sits in the repo's shared `.git` folder, which all worktrees use, so
    agents in different worktrees see the same lock.

    Returns:
        The lock file's path, or None when the tests aren't run from a git
        checkout.
    """
    try:
        git_dir = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(git_dir) / FULL_RUN_LOCK_FILE_NAME


def wait_for_full_run_lock(lock_path: Path, notes: TextIO) -> TextIO:
    """Take the full-run lock, waiting while another full run holds it.

    Two full suites at once each take over twice as long and slow the whole
    machine; taking turns finishes both sooner. The operating system lets go
    of the lock when the holder ends, even if it crashes, so it never goes
    stale.

    Args:
        lock_path: The lock file.
        notes: Where to say that this run is waiting.

    Returns:
        The open lock file; closing it lets the next run go.
    """
    lock = lock_path.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        notes.write(
            "Waiting for another full test run (another worktree) to finish...\n"
        )
        notes.flush()
        fcntl.flock(lock, fcntl.LOCK_EX)
    return lock
