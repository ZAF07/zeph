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
- [x] Every test still passes (11 Dec: 3764 passed; one Postgres connection drop under load, passed alone)
- [x] Quality gates pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy`

## Comments

Raised 10 Dec 2026. Do not start step 1 while other agents are running tests: the timing would be wrong and it adds load.

11 Dec 2026 (noted during moment-to-journey issue 05): the suite is now about 3,700 tests and 181 migrations. Full runs recorded today on a busy machine (two or three agents testing, load 15 to 29): 19m46s (3691 passed, issue 03) and 20m55s (3527 passed, conversation-director 22). The same 24 whole-app Lead tests took 15s at load 4 and 62s at load 19, so load is a large share. At load above 20 runs also failed with Postgres "sorry, too many clients already" (test_eval_runner.py, test_leads.py), which reads as test failures but is not. Worth adding to step 1: record the Postgres `max_connections` and how many connections one 10-worker run opens. The owner asked for this issue to be picked up in its own session; step 1 still needs a quiet machine.

11 Dec 2026 (diagnosis session, machine busy: another worktree's full suite running, load 15-36, so no full timing yet):

- **Main suspect: migration tests.** 222 tests move the test database back with `downgrade_to` and forward again. Each walks every migration between the target and head, so each new migration makes every old migration test slower (cost grows with migrations x migration tests). `test_moves_migration.py` goes back to 0049: 134 migrations down and up, per test.
- Growth since issue 04: 4 Dec 137 migrations, 24 migration test files, 85 `downgrade_to(` calls. 11 Dec 183 migrations, 67 files, 216 calls.
- Sample, one process at load ~20: migration tests 4-8s each (one setup 15s); `test_data_deletion.py` tests 4-5s; most tests well under 1s.
- Prod is at migration 0176 (read-only select of `alembic_version`). 208 of the 222 tests check a migration prod already ran. Those migrations never run in prod again, and a fresh database still runs every upgrade in the `database_url` fixture. The other 14 (0177, 0179, 0183) are not deployed yet.
- 75 tests are the same "prompt is reloaded where unedited / an Admin's edit is kept" check repeated per migration. `reload_prompt_unless_edited` itself is tested once in `tests/test_prompt_reload.py`.
- Proposal (owner said yes, done below): delete the tests of migrations prod already ran, plus the `seed_prompts_before_*` folders only they use; keep one test that goes down to base and back to head; add a rule that a migration's tests are deleted once prod is past it, and that prompt-reload migrations get no per-migration test.
- Step 1 (quiet-machine timing, `--durations=0`) still needed, before and after the deletion. Scripts: scratchpad `mig_tests.py` (lists the downgrading tests and their target revision).

11 Dec 2026, later (branch `worktree-prune-migration-tests`, not committed yet):

- Owner agreed: deleted the tests of migrations prod already ran (prod at 0176). With direct `command.downgrade` calls counted too, that was 221 tests (not 208), in 88 files; 36 files left empty were deleted, 265 helpers and constants no longer used were removed, and 45 `seed_prompts_before_*` folders went. About 21,500 lines gone. Collected tests: 3728 (was 3918 on an older main).
- Kept: the 27 tests for migrations 0177-0183 (not in prod yet), and `seed_prompts_before_0128` (a persona test still reads it).
- Shared helpers the kept tests use moved to `tests/migration_helpers.py`.
- Added `tests/test_migrations_round_trip.py`: down to base and back to head, 8.9s. Checked it goes red when a downgrade raises.
- CLAUDE.md: new "Tests (fewer, better)" rules: no migration tests by default, one at most for a migration that rewrites rows, delete them once prod has run the migration, no column/default/wording tests.
- Checks: ruff, ruff format and mypy pass. The 59 changed test files plus the new test: 460 passed (`-n 4`, 101s). Full suite not run yet.
- Still to do: step 1 timing on a quiet machine (before = main, after = this branch), then steps 3-4.

11 Dec 2026, evening, timings:

- **Before** (base f49342d2, full suite, mostly quiet: load 3.7 at start; another agent ran one test file part way): 3992 passed in 948.8s (15m49s). User CPU 1573s.
- From its JUnit times: deleted migration tests were 265 cases, 1176s of 9137s summed test time (12.9%). `test_eval_runner.py` alone was 1168s (12.8%), tests of 18-69s each.
- **Cause of slow eval runner tests:** `PostgresEvalEnvironment.start_run` dropped the Eval database's schema and ran every migration (183) at the start of every Eval Run. Profile of `test_case_history_marks_where_the_case_or_settings_changed`: 5 runs, 5 full migrations (~22s) plus app shutdowns. Like the migration tests, this grows with every new migration.
- **Fix:** `start_run` now keeps a schema already at the newest migration (each case already TRUNCATEs every table first) and rebuilds only when behind. Tests in `tests/adapters/test_eval_environment.py` (red before the fix for the up-to-date case). That test: 47s to 5s at the same load (~16). All 8 eval test files: 277 passed.
- Next: the "after" full run on a quiet machine.
- **After** (this branch, migration tests deleted + eval fix; load 3.5 at start but other agents' stacks and test runs came and went, load 15-22 by the end): 3730 passed in 913.8s (15m14s). User CPU 1359s (was 1573s, -14%). Summed test time 8359s (was 9137s). `test_eval_runner.py` 545s (was 1168s).
- Wall time fell only 4%. The kept tests ran slower than in the before run, which reads as other load, not as this change. A clean before/after needs no other agent working for ~35 min.
- 10 workers used ~1.5 host cores on average (1359s CPU over 914s): the run mostly waits, likely on the one test Postgres in the Docker VM (7 CPUs, shared with every worktree's stack).
- Slowest file now: `test_act_steps.py` 653s, tests of 18-58s. Worth profiling next (step 4), the same way as the eval runner.

11 Dec 2026, merged: 20244f67 (delete tests of migrations prod already ran, CLAUDE.md test rules), 86c7a009 (Eval runs stop re-migrating), 4664b3a9 (issues 06 and 07), all merged to main in 43225122. Full suite on the rebased branch: 3764 passed, 1 failed (Postgres closed a connection at load 17; the file passed alone).

Still open: per-test `engine` setup median below 205ms (step 3: cheaper `seed_copy` and TRUNCATE), and a clean quiet-machine before/after. Follow-ups filed as 08 (fewer database calls per reply) and 09 (slow whole-app tests build their state directly).
