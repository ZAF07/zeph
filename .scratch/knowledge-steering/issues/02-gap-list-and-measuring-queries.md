# 02 — Gap list for find-items, plus read-only measuring queries

Status: ready-for-agent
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

- [ ] The gap command lists only Pattern names and descriptions, writes to a git-ignored file, and refuses anything but a select (tests in `tests/knowledge_pipeline/`)
- [ ] Run once against prod read-only; the count matches a hand-run select (noted in Comments, counts only, no Pattern text)
- [ ] `find-items`, given a sample gap file, proposes items naming the gaps they close (checked by a dry run; output noted in Comments)
- [ ] The measuring queries run read-only against prod and give today's baseline (Casual 1 of 75 or newer); results in Comments
- [ ] Docs updated
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Building any new knowledge item
- Re-checking old Patterns (already built: 3 per Conversation end)

## Comments
