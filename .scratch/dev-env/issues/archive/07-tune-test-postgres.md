# 07 — Turn off crash-safety writes in the throwaway test Postgres

Status: completed

## Parent

Found in `05-full-suite-3x-slower.md` (11 Dec 2026): a full run's 10 workers mostly wait on the one test Postgres.

## Problem

The test Postgres keeps its data in memory and is thrown away after the run, but still does the work that protects data from a crash (fsync, synchronous commit, full page writes).

## Plan

Start it with `-c fsync=off -c synchronous_commit=off -c full_page_writes=off`. Test container only; never the app's Postgres.

## Acceptance criteria

- [x] The test container starts with those settings (checked with `SHOW` in a test)
- [x] Time of a fixed set of files before and after, recorded here
- [x] ruff, ruff format, mypy pass

## Comments

11 Dec 2026: settings added in `throwaway_postgres` (tests/conftest.py). `tests/test_throwaway_postgres.py` checks each with SHOW (red before). Timing `test_act_steps.py` + `test_reflect_steps.py`, `-n 4`, machine busy with other agents: before 52.3s, after 48.5s; second pair after 114.6s, before 198.8s (load rose between them). Faster both times, size unclear because of load. Kept: no risk, the database is thrown away.

## Completion

- Completed: 2026-12-11
- Commit: 4664b3a9 "pytest tests waits its turn; test Postgres skips crash-safety writes (dev-env 06, 07)"
- Merged from `worktree-prune-migration-tests` in 43225122 "Merge dev-env 05-07: delete tests of migrations prod already ran, Eval runs stop re-migrating, pytest tests waits its turn, test Postgres skips crash-safety writes". Full suite on the rebased branch: 3764 passed, 1 failed (test_shared_photos: Postgres closed the connection at load 17; the file passed 8/8 alone). ruff, format and mypy clean.
- Change: the throwaway test Postgres starts with fsync, synchronous_commit and full_page_writes off. Faster in both timing pairs; size unclear because other agents loaded the machine.
