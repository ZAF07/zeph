# 06 — `pytest tests` skips the full-run lock

Status: done, waiting for review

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
