# 04 — Backend tests slow the machine when two agents run them at once

Status: completed

## Problem

When two agents work on one PRD at once, their full backend suites overlap and the machine slows down for everything.

Measured 3 Dec 2026 on main (10 cores, Docker VM 7 CPUs / 8 GB), 3079 tests:

- One suite alone (`-n auto` = 10 workers): 366s, about 1450 CPU-seconds.
- Two suites at once, 10 workers each: 864s each.
- Two suites at once, 4 workers each: 634s each.
- Per test: setup (TRUNCATE + reseed) about 0.55s, test body about 0.27s. Parsing seed YAML with the pure-Python loader is about 0.15s of each setup (C loader is 7-15x faster).

## Plan

1. Cap the pytest worker count so two suites don't oversubscribe the CPUs, keeping an easy way to change it.
2. Stop two full suites from fighting each other (one at a time across worktrees), if measurement shows it helps.
3. Parse seed YAML with the fast C loader.

## Acceptance criteria

- [x] Two full suites at once finish clearly faster than 864s each, with times recorded here
- [x] One suite alone is not much slower than 366s, with time recorded here
- [x] Every test still passes
- [x] Quality gates pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`

## Comments

Done, 3 Dec 2026 (branch `dev-env-04-faster-parallel-tests`):

- **Seed YAML read with the C loader.** New `companion/adapters/seed_yaml.py` (`read_seed_yaml`); every seed reader in `src/` and the per-test reads in `tests/conftest.py` use it. `tests/adapters/test_seed_yaml.py` checks each of the 36 seed files reads exactly as `yaml.safe_load` does.
- **Worker cap rejected after measuring.** With the YAML fix: one suite alone at 10 workers 290s, at 4 workers 372s; two at once at 4 workers 680s each. Capping hurts the one-agent case and still loses to taking turns.
- **Plan step 1 (worker cap) was not built, on purpose:** see the numbers above; taking turns beats it in both the one-agent and two-agent cases.
- **Full suites take turns.** A whole-suite run (parallel `pytest`, no paths) takes an OS file lock in the repo's shared `.git/full-test-run.lock` in `pytest_configure` and lets go in `pytest_unconfigure`; the OS frees it if the run dies, so it never goes stale. Runs of named files, one-process runs (`-n 0`, e.g. `make contract`) and xdist workers never wait. `pytest -k x` or `--lf` with no paths still counts as a full run and waits. Helpers in `tests/full_run_lock.py`, tests in `tests/test_full_run_lock.py`.

Evidence:

| | Before | After |
|---|---|---|
| One suite alone | 366s | 290s, 288s, 301s |
| Two suites started at once | 864s each | first done at 304s, second at 593s |

- In the two-at-once run the second printed `Waiting for another full test run (another worktree) to finish...` and started when the first ended; both 3118 passed.
- A two-file run started during a full run was not held: 39 passed, 8s wall.
- `ruff check`, `ruff format --check`, `mypy` (src) clean. `mypy` on `tests/fakes.py` shows 4 errors that were already on main (file untouched; the gate is `src/`).

Code review (Standards and Spec), 4 Dec 2026: no hard violations, no wrong behaviour. Fixed: the rule for when a run waits is now a tested pure function `is_full_suite_run` and leaves out one-process runs such as `make contract`; clearer names (`take_full_run_lock`, `full_run_lock_path`, `held_lock`, `waiting_message_output`); `read_seed_yaml` docstring names the `yaml.YAMLError` it raises. Checked against real runs with the lock held: `pytest -n 0` (no paths) did not wait (3s); parallel `pytest` (no paths) waited until the holder let go (37s of a 40s hold). Left as is: no fallback if a future image lacks libyaml (today's manylinux PyYAML wheels include it).

## Completion

- Completed: 2026-12-04
- Commits: 23098f7f "Faster backend tests with two agents: read seed YAML with the C loader, full suites take turns", review fixes 3903ffeb "Dev env issue 04 review fixes: tested full-run rule that skips one-process runs, clearer lock names"
- Merged from `dev-env-04-faster-parallel-tests` in 59500b22 "Merge branch 'dev-env-04-faster-parallel-tests': faster backend tests with two agents (dev-env issue 04)". `make check-python` green on the rebased branch before the merge: ruff, format and mypy clean, 3123 passed in 342s.
- Confirmed cause: two full suites at once oversubscribed the 10 cores (20 workers) and about half of each test's time was seeding, a large part of it pure-Python YAML parsing. Fix: C YAML loader, and parallel whole-suite runs take turns through `.git/full-test-run.lock`.
