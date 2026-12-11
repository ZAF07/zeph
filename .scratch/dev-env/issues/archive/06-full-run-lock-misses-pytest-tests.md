# 06 — `pytest tests` skips the full-run lock

Status: completed

## Parent

Found in `05-full-suite-3x-slower.md` (11 Dec 2026).

## Problem

Full suites take turns through `.git/full-test-run.lock`. `is_full_suite_run` only counts a run with no test paths. Agents often run `uv run pytest tests`, which runs the same whole suite but does not wait, so two full runs overlap and both slow down.

## Acceptance criteria

- [x] A parallel run whose only path is the `tests` folder (`tests`, `tests/`, `./tests`) takes the lock
- [x] A run of named files or a sub-folder still does not
- [x] Tests for the rule; ruff, ruff format, mypy pass

## Comments

11 Dec 2026: `is_full_suite_run` now takes the paths and counts a run whose every path resolves to the tests folder. 15 tests in `tests/test_full_run_lock.py` (12 red before the change). Checked for real: with the lock held, `uv run pytest tests --co` printed "Waiting for another full test run..." and waited; `uv run pytest tests/test_full_run_lock.py` did not.

## Completion

- Completed: 2026-12-11
- Commit: 4664b3a9 "pytest tests waits its turn; test Postgres skips crash-safety writes (dev-env 06, 07)"
- Merged from `worktree-prune-migration-tests` in 43225122 "Merge dev-env 05-07: delete tests of migrations prod already ran, Eval runs stop re-migrating, pytest tests waits its turn, test Postgres skips crash-safety writes". Full suite on the rebased branch: 3764 passed, 1 failed (test_shared_photos: Postgres closed the connection at load 17; the file passed 8/8 alone). ruff, format and mypy clean.
- Cause: `is_full_suite_run` only counted a run with no paths, so `pytest tests` ran the whole suite without waiting. Fix: a run whose every path is the tests folder counts too.
