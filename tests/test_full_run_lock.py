import fcntl
import io
import threading
from pathlib import Path

from tests.full_run_lock import full_run_lock_file, wait_for_full_run_lock


def test_the_lock_file_is_shared_by_every_worktree_of_the_repo() -> None:
    lock_file = full_run_lock_file()

    assert lock_file is not None
    assert lock_file.parent.name == ".git"
    assert lock_file.parent.is_dir()


def test_a_free_lock_is_taken_at_once_without_a_waiting_note(tmp_path: Path) -> None:
    notes = io.StringIO()

    held = wait_for_full_run_lock(tmp_path / "run.lock", notes)
    held.close()

    assert notes.getvalue() == ""


def test_a_second_run_waits_until_the_first_run_lets_go(tmp_path: Path) -> None:
    lock_path = tmp_path / "run.lock"
    first_run = lock_path.open("w")
    fcntl.flock(first_run, fcntl.LOCK_EX)
    notes = io.StringIO()
    second_run_got_lock = threading.Event()

    def second_run() -> None:
        wait_for_full_run_lock(lock_path, notes).close()
        second_run_got_lock.set()

    waiter = threading.Thread(target=second_run)
    waiter.start()

    assert not second_run_got_lock.wait(timeout=0.3)
    assert "Waiting for another full test run" in notes.getvalue()

    first_run.close()
    assert second_run_got_lock.wait(timeout=5)
    waiter.join()
