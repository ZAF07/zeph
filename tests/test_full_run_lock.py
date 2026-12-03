import fcntl
import io
import threading
from pathlib import Path

import pytest

from tests.full_run_lock import (
    full_run_lock_path,
    is_full_suite_run,
    take_full_run_lock,
)


def test_a_parallel_run_with_no_test_paths_is_a_full_suite_run() -> None:
    assert is_full_suite_run(
        test_paths_given=False, worker_count=10, is_xdist_worker=False
    )


@pytest.mark.parametrize(
    ("test_paths_given", "worker_count", "is_xdist_worker"),
    [
        (True, 10, False),
        (False, 0, False),
        (False, None, False),
        (False, 10, True),
    ],
    ids=["named-test-files", "one-process-run", "no-xdist", "xdist-worker"],
)
def test_other_runs_are_not_full_suite_runs(
    test_paths_given: bool, worker_count: int | None, is_xdist_worker: bool
) -> None:
    assert not is_full_suite_run(
        test_paths_given=test_paths_given,
        worker_count=worker_count,
        is_xdist_worker=is_xdist_worker,
    )


def test_the_lock_file_is_shared_by_every_worktree_of_the_repo() -> None:
    lock_path = full_run_lock_path()

    assert lock_path is not None
    assert lock_path.parent.name == ".git"
    assert lock_path.parent.is_dir()


def test_a_free_lock_is_taken_at_once_without_a_waiting_message(
    tmp_path: Path,
) -> None:
    waiting_message_output = io.StringIO()

    held_lock = take_full_run_lock(tmp_path / "run.lock", waiting_message_output)
    held_lock.close()

    assert waiting_message_output.getvalue() == ""


def test_a_second_run_waits_until_the_first_run_lets_go(tmp_path: Path) -> None:
    lock_path = tmp_path / "run.lock"
    first_run_lock = lock_path.open("w")
    fcntl.flock(first_run_lock, fcntl.LOCK_EX)
    waiting_message_output = io.StringIO()
    second_run_got_lock = threading.Event()

    def second_run() -> None:
        """Take the lock as a second full run would, then let it go."""
        take_full_run_lock(lock_path, waiting_message_output).close()
        second_run_got_lock.set()

    waiter = threading.Thread(target=second_run)
    waiter.start()

    assert not second_run_got_lock.wait(timeout=0.3)
    assert "Waiting for another full test run" in waiting_message_output.getvalue()

    first_run_lock.close()
    assert second_run_got_lock.wait(timeout=5)
    waiter.join()
