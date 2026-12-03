# 01 — Remove the old Pattern pipeline; new Observation and Pattern tables

Status: completed
Track: A
Blocked by: none

## Parent

`.scratch/intelligence-engine/PRD.md` (sections "What is replaced", "Conversation-end order", "Schema", "Curiosities"; user stories 1, 2, 30).

## What to build

Clear the ground for the Intelligence Engine. The old Pattern pipeline goes, and empty tables in the new shape take its place. Zeph must keep chatting, keeping memory and asking Curiosities throughout.

**Remove** (code, tables, prompts, settings, Admin pages, tests):
- Pattern Catalog and Pattern Types (git files and seed), Pattern tagging, scoring, Ready gate, Familiarity, the unmatched-Pattern review
- Agenda, Explorations, Approaches, Conditions, Predictions, Starter Thought Experiments, Thought Experiments and their Admin pages
- The "something I've noticed" Check-in Kind and Pattern sharing
- The Tagging and Whole-pipeline Evals and their cases
- The Curiosity aims tied to Explorations and Predictions
- The Patterns tab on the Memories page (issue 03 brings it back on the new table)

**Change**
- The Reply Plan sees the User's open Curiosities instead of the Agenda. The Read no longer gets Patterns; it works from the Outlook, the Understanding and memory until issue 06.
- Add the **Fill a gap** Curiosity aim: a Memory Category or part of life Zeph knows little about. It is asked only when the User's own message opens the topic, never in a Check-in. This replaces the Agenda's part-of-life places, so Zeph keeps digging.

**New tables** (Detailed ERD shape, empty for now): `observations`, `patterns`, `pattern_evidence`. Add nullable `formulation_id` and `knowledge_version_id` to `curiosities`, as plain UUID columns for now. Issue 04 adds their foreign keys once those tables exist.

## Acceptance criteria

- [x] No code, table, prompt, setting, Admin page or Eval of the list above remains; `pytest`, `ruff`, `mypy` and the web checks pass
  - Evidence: 16 core modules, 3 Admin APIs and pages, the catalog/Thought Experiment seeds, the Tagging and Whole-pipeline Evals and 58 web files deleted; a grep of `src/`, `web/src` and `tests/` finds no live use. Final run on the rebased branch: ruff, ruff format, mypy (291 files) clean; `pytest` 2195 passed; web `pnpm lint`, `format:check`, `typecheck` clean, `pnpm test` 928 passed.
- [x] Removed prompts and settings go through a migration that follows ADR 0029 (an edited prompt is logged, not silently lost)
  - Evidence: migration 0131 removes the 4 retired prompts with the new `remove_retired_prompt` (logs an edited text in full), reloads `reply_plan_prompt`, `curiosity_keeping_prompt`, `portrait_prompt` with `reload_prompt_unless_edited`, logs edited removed Eval cases in full. Tests: `tests/test_prompt_reload.py` (10 passed), `tests/test_remove_old_pattern_pipeline_migration.py` (5 passed, incl. the edited-prompt and edited-case log lines). Ran on a copy of the main stack's data (rev 0112 → 0131) with no errors.
- [x] The new `observations`, `patterns` and `pattern_evidence` tables match the Detailed ERD; Delete My Data and Account Deletion clear them
  - Evidence: `test_the_new_tables_have_the_detailed_erd_shape` checks every column in ERD order; enums as Text + CHECK constraints (repo style). `tests/test_data_deletion.py` (13 passed) gives a User an Observation, a Pattern and its evidence, and checks Delete My Data and Account Deletion leave none.
- [x] A Conversation end runs: Day Summary + Memory Items → Life Threads → Curiosities → Move Outcomes → User Portrait, with no errors in the log
  - Evidence (running app, worktree stack, 4 Dec 2026): Model Call Log for the ended Conversation shows `conversation_end` 17:07:45 → `life_threads` 17:07:52 → `curiosities` 17:07:57 → `move_outcomes` 17:08:08 → `portrait` 17:08:11, none failed; backend log has no errors.
- [x] The Reply Plan's input shows open Curiosities and no Agenda; a Fill a gap Curiosity is written at Conversation end and is never sent as a Check-in
  - Evidence (running app): the logged Reply Plan input has "Their open Curiosities: …" and no Agenda/Familiarity/Pattern section; after the Conversation end a `fill_a_gap` Curiosity "What would they tell you about this part of their life: Values & beliefs?" was saved and showed as item [11] (last) with "Ask it only when their own latest message opens this topic". A real Check-in then went out: its model input listed 9 other Curiosities and not the Fill a gap one, which stayed waiting; a second Conversation end wrote no duplicate. Tests: `tests/test_fill_a_gap.py` (8 passed), `tests/test_due_curiosity_weight.py`.
- [x] `/run`: chat with Zeph in the running app, end a Conversation (shift timestamps), and see a reply, a Day Summary and a Curiosity with no errors
  - Evidence: worktree backend with the load-test chat channel and a copy of the main stack's data; "long day at work today, my manager moved the deadline again…" got a real two-text reply; after shifting timestamps 2 h back the Conversation ended, the Day Summary for 2026-12-03 was written ("They had a long day at work. Their manager moved a deadline again…") and a `learning_aim` and a `fill_a_gap` Curiosity were saved; no errors in the backend log.

## Notes

- This is the biggest deletion. Check what each piece is wired to before removing it: the Dashboard, the Model Call Log shapes, the eval runner and seeds.
- Track B (issue 02) adds migrations in parallel. Renumber yours on every rebase.
- Docs: add an ADR "The Intelligence Engine replaces the Pattern pipeline", marking ADR 0024, 0025, 0030, 0031, 0034 and 0035 as superseded. Remove the old terms from `CONTEXT.md`, mark `docs/pattern-pipeline/README.md` as replaced, and update the Conversation-end flow in `docs/message-pipeline/README.md`.

## Comments

- 4 Dec 2026 (implementation): Fill a gap is written by code, not the model: when none is waiting, for the non-archived Memory Category with the fewest Memory Items (under 3, first in order on a tie), skipping one the User asked to drop; due list puts it last; never offered to Check-ins. Also removed, as part of the old Observations and Pattern sharing: the kept-quotes tab and `deleted_quotes`, the "Keep noticing after I disagree" setting and chat tool, the Admin Users list's Pattern/quote/Familiarity counts. `exploration_wait_days*` renamed to `curiosity_wait_again_days*`. Small `observations`/`patterns` repositories hold only `delete_for_user` until issue 03. Docs: ADR-0038 (supersedes 0024, 0025, 0030, 0031, 0034, 0035), CONTEXT.md, both pipeline READMEs, migrations README.
- Caveats: the old Agenda Understanding Eval cases an Admin edited stay (logged), as ADR-0029 asks. `FEW_ITEMS_FOR_A_GAP = 3` is a code constant, not a Platform Setting. Pixel test: the 11 reference pages changed here pass; ConnectTelegram, AdminUsers (side panel), the admin pages' full-page height and two Memories pages' Copy text still differ, none from the removed parts. Code review: Standards found 1 hard breach (fixed: edited removed Eval cases now logged in full) and judgement calls (gap identified by question text; `"pattern"` guess kind still read as open; CHECK-constraint value lists to share with issue 03's enums). Spec: no gaps.

## Completion

- Completed: 2026-12-04
- Commit: 6ad56bfd (merge "Merge branch 'intelligence-01-remove-pattern-pipeline': remove the old Pattern pipeline; new empty Observation and Pattern tables (intelligence-engine issue 01)"); work in 44c7f1ac, review fixes 7ea4dced, close-out ebf98efb
