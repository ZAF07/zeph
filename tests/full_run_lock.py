import fcntl
import subprocess
from pathlib import Path
from typing import TextIO

FULL_RUN_LOCK_FILE_NAME = "full-test-run.lock"


def is_full_suite_run(
    test_paths: list[str],
    invocation_dir: Path,
    tests_folder: Path,
    worker_count: int | str | None,
    is_xdist_worker: bool,
) -> bool:
    """Whether a pytest process is the main process of a whole-suite run.

    A whole-suite run is a parallel `pytest` of the whole tests folder,
    given as no paths or as the folder itself (`pytest tests`): it uses
    every core, so two at once overload the machine. Runs of named files or
    sub-folders, one-process runs such as `make contract`, and pytest-xdist
    workers are not.

    Args:
        test_paths: The test paths given on the command line.
        invocation_dir: The folder pytest was started from.
        tests_folder: The repo's tests folder.
        worker_count: pytest-xdist's `-n` value; 0 or None runs in one process.
        is_xdist_worker: Whether this process is a pytest-xdist worker.

    Returns:
        True for the main process of a whole-suite run.
    """
    runs_whole_folder = all(
        (invocation_dir / path).resolve() == tests_folder.resolve()
        for path in test_paths
    )
    return runs_whole_folder and bool(worker_count) and not is_xdist_worker


def full_run_lock_path() -> Path | None:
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


def take_full_run_lock(lock_path: Path, waiting_message_output: TextIO) -> TextIO:
    """Take the full-run lock, waiting first while another full run holds it.

    Two full suites at once each take over twice as long and slow the whole
    machine; taking turns finishes both sooner. The operating system lets go
    of the lock when the holder ends, even if it crashes, so it never goes
    stale.

    Args:
        lock_path: The lock file.
        waiting_message_output: Where to say that this run is waiting.

    Returns:
        The held lock as an open file; closing it lets the next run go.
    """
    held_lock = lock_path.open("w")
    try:
        fcntl.flock(held_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        waiting_message_output.write(
            "Waiting for another full test run (another worktree) to finish...\n"
        )
        waiting_message_output.flush()
        fcntl.flock(held_lock, fcntl.LOCK_EX)
    return held_lock
