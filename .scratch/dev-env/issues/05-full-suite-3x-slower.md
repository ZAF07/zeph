# 05 — Full backend suite is about 3x slower than after issue 04

Status: ready-for-agent

## Parent

Follows `archive/04-tests-slow-with-two-agents.md` (C YAML loader, full suites take turns through `.git/full-test-run.lock`, worker cap measured and rejected).

## Problem

Two agents work on issues at once. Their test runs slow down development and load the machine.

- 4 Dec 2026, after issue 04: one full suite alone took about 290s (3118 tests, 10 workers).
- 10 Dec 2026: an agent's full suite in the `cd-issue-18` worktree took 1001s (3362 passed). The machine was busy (another agent working), so it is not yet known whether this is a real slowdown or just load.
- Because full suites take turns, the second agent can wait the whole length of the first run, so a slow suite costs both agents.

Measured 10 Dec in one process (`-n 0`, `tests/test_data_deletion.py`, quiet enough for a rough number):

- `engine` fixture (TRUNCATE + reseed) median about 205ms per test: TRUNCATE about 54ms, `seed_copy` about 97ms, every other seed about 2ms.
- `client` fixture median about 45ms.
- `database_url` (migrate about 170 migrations into one worker's database) about 2.8s, once per worker.
- Some test bodies take 2-3.5s (for example `test_delete_my_data_leaves_other_users_alone` 3.56s).

## Plan

1. **Measure on a quiet machine first** (no other agents, no stacks running): `time uv run pytest --durations=40`. Compare with 290s. If it's near 290-350s the 1001s was load, and the work is steps 2-4 only. If it's much slower, find what changed (slowest tests, setup vs call split) before anything else.
2. **Run fewer full suites.** While working on an issue, agents run only the related test files. They run the full suite once, before merge. Write this into CLAUDE.md (and the `/implement` skill if it says to run the full suite at each step). Consider `pytest-testmon` to pick tests touched by changed code.
3. **Cheaper per-test reset.** Make `seed_copy` fast (one bulk write, or skip when the stored Copy already matches the seed), and look at cutting TRUNCATE time (for example only tables with rows). Keep every test starting from the same clean, seeded database.
4. **Fix the slowest tests** found in step 1, if a few of them are a large share of the time.

Not in scope: a worker cap (measured and rejected in issue 04).

## Acceptance criteria

- [ ] Quiet-machine full-suite time recorded before and after, with the slowest tests listed
- [x] CLAUDE.md says to run related tests while working and the full suite once before merge (10 Dec: rule under Python coding standards; Git workflow step 4 marked as the one full run)
- [ ] Per-test `engine` setup median clearly below 205ms, with numbers recorded here
- [ ] Every test still passes
- [ ] Quality gates pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`

## Comments

Raised 10 Dec 2026. Do not start step 1 while other agents are running tests: the timing would be wrong and it adds load.

11 Dec 2026 (noted during moment-to-journey issue 05): the suite is now about 3,700 tests and 181 migrations. Full runs recorded today on a busy machine (two or three agents testing, load 15 to 29): 19m46s (3691 passed, issue 03) and 20m55s (3527 passed, conversation-director 22). The same 24 whole-app Lead tests took 15s at load 4 and 62s at load 19, so load is a large share. At load above 20 runs also failed with Postgres "sorry, too many clients already" (test_eval_runner.py, test_leads.py), which reads as test failures but is not. Worth adding to step 1: record the Postgres `max_connections` and how many connections one 10-worker run opens. The owner asked for this issue to be picked up in its own session; step 1 still needs a quiet machine.
