# 02 — Gap list for find-items, plus read-only measuring queries

Status: completed
Blocked by: —

PRD: `.scratch/knowledge-steering/PRD.md`. Decisions D8, D9 in `GRILL.md`. Read `knowledge_pipeline/README.md` and `knowledge_pipeline/CLAUDE.md` first. Prod is read-only (`ssh zeph-deploy`, selects only).

## What to build

Knowledge pipeline and docs only. No reply-path code.

1. **Gap list.** A read-only command that lists Patterns the Formulation step checked and found no fitting item for (checked, no Formulation, not faded). It outputs only each Pattern's name and description: never User ids, quotes or anything else about the User. It runs against prod over `ssh zeph-deploy` (select only) and writes a local file that is git-ignored. The existing `kp` scripts refuse non-local hosts, so keep that guard for them; this command is the one read-only exception, and it must refuse anything but a select.
2. **`find-items` reads it.** When the gap file exists, `find-items` reads it, groups similar gaps, and for each proposed item says which gaps it would close. The owner still picks. Gaps that aren't problems to explain (e.g. "Anchored by routine tasks") are left out with a short reason.
3. **Measuring queries.** A saved set of read-only SQL queries, documented next to the knowledge pipeline docs:
   - Casual plans that used an item, out of those whose planner was shown candidates
   - Understand, Reflect and Act stage plans that used an item
   - gap list size
   - the 5 most recent turns that used an item: the planner's knowledge point (once issue 01 lands; until then, the picked entry names) next to the reply sent

   Each query has a one-line note on what "good" looks like (from D9).
4. Update `knowledge_pipeline/README.md` ("How Zeph uses it" and a short "Gap list" section) and the user manual.

## Acceptance criteria

- [x] The gap command lists only Pattern names and descriptions, writes to a git-ignored file, and refuses anything but a select (tests in `tests/knowledge_pipeline/`)
- [x] Run once against prod read-only; the count matches a hand-run select (noted in Comments, counts only, no Pattern text)
- [x] `find-items`, given a sample gap file, proposes items naming the gaps they close (checked by a dry run; output noted in Comments)
- [x] The measuring queries run read-only against prod and give today's baseline (Casual 1 of 75 or newer); results in Comments
- [x] Docs updated
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Building any new knowledge item
- Re-checking old Patterns (already built: 3 per Conversation end)

## Comments

### 2026-12-10: implementation evidence

**What was built**
- `knowledge_pipeline/scripts/prod_select.py`: the one read-only path to prod. Runs one select over `ssh zeph-deploy` with `PGOPTIONS=-c default_transaction_read_only=on`. Refuses before sending: anything not starting `select`/`with`, a second statement, any writing word (`delete`, `into`, `set`, …), side-effect functions (`pg_*(`, `set_config(`, `lo_*(`, `dblink`) and psql backslash commands. Other `kp` scripts keep the local-only guard (`database.py` unchanged).
- `./kp gaps` (`scripts/gaps.py`): checked, no Formulation, not faded → JSON of name + description only → `knowledge_pipeline/gap-list.md` (git-ignored by `knowledge_pipeline/.gitignore`). A row with any other key is refused.
- `./kp measure [--since]` (`scripts/measure.py`) runs `knowledge_pipeline/queries/*.sql`; each file starts with a title line and a `Good:` line (from D9).
- `find-items` skill reads `gap-list.md`: groups gaps, says which gaps each row closes, leaves out non-problems with a reason. Batch files are committed, so they describe gaps by theme + count only; the exact gaps go in the agent's reply.
- Query 4 shows the Casual Planner's knowledge point (issue 01 landed during this work); stage plans show none until issues 04–06.

**Prod run, read-only (10 Dec 2026)**
- `./kp gaps`: 74 gaps written. Hand-run select (`patterns left join formulations … f.id is null and formulation_checked_at is not null and status in ('emerging','established')`): 74. File lines: 74. Match.
- `./kp measure --since 2026-12-06` (baseline):
  - Casual: 1 used an item, of 75 shown candidates (matches the PRD's 1 of 75)
  - Stage plans: understand 5 of 24 (matches D9's 5 of 24); no Reflect or Act plans yet
  - Gap list size: 74
  - 5 recent turns: 5 rows, 5 with entry names, 5 with a reply, 0 with a knowledge point (prod plans predate issue 01's deploy). Text read on screen only, not copied.
- Re-run after review fixes (stage from the plan's step, failed calls left out): same numbers.

**find-items dry run** (sample gap file of 7 gaps, D8's names; a fresh agent followed the skill, wrote only to the scratchpad)
- 6 rows proposed, 4 closing gaps: a mechanism on self-worth tied to results closes "Turning shortfalls into verdicts on themselves" and "Asking for a verdict before starting"; a belonging construct closes "Feeling like an alien among people"; a concept partly closes "Giving until there's nothing left"; a practice partly closes "Declaring they've had enough and withdrawing". 2 rows fill link gaps only.
- Left out: "Anchored by routine tasks" (a steady habit, not a problem to explain). "Expecting no one will want it" flagged as already fitting `rejection-sensitivity` / `mind-reading` (indicators may need work).
- Batch file used themes + counts only, no gap names. The skill was tightened after: "(partly)" marking, a closed / already-fits / left-out split, and how general a theme must be.

**Review** (`/code-review`, two axes): fixed stage grouping by the Journey's current stage (now by the plan's step), failed planner calls counted as shown (now skipped), side-effect functions passing the guard (now refused), a missing test docstring, duplicated test fakes, `since` parsed as a date at the edge. Kept `./kp measure` as a small runner (the spec asked for saved queries; the runner keeps them runnable read-only).

**Running app:** no backend or reply-path change; the "running app" for this issue is the `kp` commands against prod, run above.

**Checks (after rebase on main with issue 01):** `uv run ruff check .` all passed; `uv run ruff format --check .` 1412 files formatted; `uv run mypy` no issues in 395 files; `uv run pytest` 3422 passed in 9m34s.

## Completion

- Completed: 2026-12-10
- Commit: 6fadcacc (merge into main; work in b9bd4086, 6716bb2f, 7c7fff16)
