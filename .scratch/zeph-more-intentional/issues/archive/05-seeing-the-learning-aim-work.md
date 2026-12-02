# 05 — Seeing the Learning Aim work

Status: completed
Track: A
Blocked by: 01, 04

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 66–69). Decision 20 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037, ADR-0010, ADR-0018.

## What to build

The owner can see whether the Learning Aim works, without seeing any User's words.

- **Reply Plan shape** (for every User, no words): the aim's `from`, `status`, whether it changed this reply, whether it was brushed off, and counts of learned and missing. jsonb, no migration.
- **Conversation-end trace:** how many Curiosities were written from aims and how many aims were skipped as brushed off.
- **Trace page:** a "Learning aim" line, e.g. "Learning aim: from curiosity · learning · 1 learned, 2 missing", and the two Conversation-end counts. Read `web/design/README.md` in full first; change the reference file first, then build against it and pass the pixel test (ADR-0018; see the memory note on the pixel test hanging on Clerk probes).
- The Admin's own chats already show the whole aim in the Reply Plan response (ADR-0010); nothing to build for that.

## Acceptance criteria

- [x] The Reply Plan shape holds the five aim facts, and no words, for a non-Admin User
- [x] The Conversation-end trace holds the two counts
- [x] The trace page shows the "Learning aim" line and the counts; Vitest covers it; the pixel test passes against the updated reference
- [x] Checked in the running app (`/run`, run-dashboard): a chat with an aim, then the trace page shows the line
- [x] pytest, ruff, ruff format, mypy, pnpm lint, format:check, typecheck and test pass

## Blocked by

- 01 (`.scratch/zeph-more-intentional/issues/01-a-learning-aim-held-across-a-conversation.md`)
- 04 (`.scratch/zeph-more-intentional/issues/04-what-is-learned-is-kept-and-never-asked-again.md`)

## Comments

### 2 Dec 2026: what was built

- **Reply Plan shape** (`core/models.py` `LearningAimShape`, filled by `describe_learning_aim_shape` in `core/learning_aims.py`): `reply_plan_shape.learning_aim` = `{source, status, changed, brushed_off, learned, missing}`, or null when the Reply Plan held no aim. Enums, bools and counts only. `changed` is "`changed_because` set"; `brushed_off` is "`changed_because` is `brushed_off`". jsonb, no migration; an old shape reads back with no aim.
- **Conversation-end counts** (`CuriosityKeepingShape`): after `CuriosityKeeper` saves its changes, the Curiosities call gets `curiosity_keeping_shape` = `{written_from_aims, skipped_as_brushed_off}`. `written_from_aims` counts the saved new Curiosities with aim `learning_aim`, so it counts only what code wrote (the keeping model can't give that aim). `skipped_as_brushed_off` counts the Conversation's aims (not engaging) that were brushed off and not learned. This needed a new jsonb column, **migration 0126** (`model_calls` and `eval_model_calls`, nullable, no data change), saved like `tagging_shape` (`set_curiosity_keeping_shape`, `ModelCallLog.record_curiosity_keeping_shape`, which never raises). The "no migration" in the spec was about the Reply Plan shape.
- **Admin API and trace page**: `ReplyPlanShapeResponse.learning_aim` and `ModelCallResponse.curiosity_keeping_shape`. On the trace page, the Reply Plan card has a "Learning aim" fact, e.g. "From curiosity · learning · 1 learned, 2 missing", with "changed" or "brushed off" before the counts when the aim changed. The line is left out when there is no aim, because an old trace and "no aim" read the same. The Curiosities card shows "Curiosities from aims" and "Aims skipped as brushed off".
- **Design**: `web/design/reference/AdminModelCallTrace.html` got a "Learning aim" fact on both Reply Plan cards, plus a new sample section "Curiosities, at a Conversation end". The baseline was rebuilt the same way `shoot.cjs` does it, for this one ref, on the owner's machine. Before that, a fresh shot of the old reference was checked against the old baseline: 0.00% differs, height 2274 vs 2274. The fixture trace's Reply Plan holds the drawn aim.
- **Review** (`/code-review`).
  - Standards: no hard violations. Taken: status labels from a map. Left as they are: `changed` and `brushed_off` stay two flags (minor), and the order rule copies the tagging pattern.
  - Spec, taken: hide "Learning aim" when null, since old traces would wrongly show "None"; don't count a learned aim as skipped for a brush-off (test was red without the fix, then green).
  - Spec, left as is: `eval_model_calls.curiosity_keeping_shape` is never filled, the same gap `tagging_shape` has.

### Evidence

- **Tests:** `tests/test_learning_aim_trace.py` (7 tests):
  - a plain User's shape holds the six aim facts and no words (checked in the response and in the stored rows);
  - a brushed-off aim shows changed and brushed off;
  - an aim changed for another reason shows changed but not brushed off;
  - no aim gives null;
  - the Conversation-end counts: 1 from aims, 1 skipped, with content kept off;
  - zero counts with no aims;
  - a learned aim brushed off afterwards is not counted.

  `tests/test_model_call_log.py` exact shape updated. Vitest: `model-calls.test.ts` (line wording for each source, status and change; nothing for null or missing; Curiosity keeping facts) and `ModelCallTraceView.test.tsx` (Learning aim line on a plain User's Reply Plan; the Conversation end's two counts).
- **Pixel test** (git-ignored copy of `compare.cjs` that blocks Clerk's protect probes, per the known hang):
  - `FAIL AdminModelCallTrace 0.02% differs, height 1379 vs 2655`. It fails on height only, because the app doesn't draw the reference's sample sections (open issue `.scratch/redesign/issues/19`; it failed the same way before, 1357 vs 2274).
  - Checked by parts, as in redesign issue 13: the reference with only the sample sections removed, against the app, same rules: `PASS AdminModelCallTrace 0.00% differs, height 1379 vs 1379`.
- **Running app (`/run`, run-dashboard).** Setup:
  - The worktree stack, real models (DeepSeek, a few cents), and the logging chat channel, so nothing reached Telegram.
  - A fresh plain User "Sam" linked to a fake chat with SQL. Updates were posted to the worktree's `/telegram/webhook`.
  - Conversations ended by moving `conversations.last_message_at` back.
  - Pages viewed as a signed-in Admin.

  First build:
  - "they cut my salary by 30%…" → shape `{conversation, learning, changed false, learned 2, missing 3, brushed_off false}`, with content null.
  - "can we not" → the model set the aim aside as brushed off → `{set_aside, changed true, brushed_off true, 3, 0}`.
  - "my sister's moving to Berlin" → a new conversation aim.
  - At the end: `curiosity_keeping_shape {written_from_aims 1, skipped_as_brushed_off 1}`, and one `learning_aim` Curiosity was saved (about the sister).
  - The trace page showed "Learning aim: From conversation · set aside · brushed off · 3 learned, 0 missing", "From conversation · learning · changed · 2 learned, 3 missing", and on the Conversation end "Curiosities from aims 1 / Aims skipped as brushed off 1" with the lock line, at 1280 and 390, with no page errors.

  Final build (after review and rebase):
  - The next Conversation's first Reply Plan held an aim from the sister Curiosity ("From curiosity · learning · 2 learned, 3 missing").
  - At the end: `{written_from_aims 2, skipped_as_brushed_off 0}`. Two `learning_aim` Curiosities were saved (the model's own `guess` Curiosity rightly not counted).
  - The page showed "Curiosities from aims 2 / Aims skipped as brushed off 0" and "Learning aim: From conversation · learning · changed · 2 learned, 2 missing" at 1280 and 390, with no page errors.
- **Checks on the final code** (rebased on main): `uv run pytest` 2967 passed; `ruff check`, `ruff format --check`, `mypy src` clean; `pnpm lint`, `pnpm format:check`, `pnpm typecheck` clean, `pnpm test` 141 files, 992 tests passed.
- **Seen, not in scope:** the model didn't mark "can we talk about something else" as a brush-off in the second run (its call; prompt behaviour, issue 06 territory).

### Deploy notes

**Short version: nothing to do by hand for this issue.** Migration 0126 runs by itself when the backend starts, it changes no prompt and no setting, and it deletes nothing.

- **Where prod is:** `origin/production` is at migration **0120** (checked 2 Dec 2026). The next deploy of main runs **0121 → 0122 → 0123 → 0124 → 0125 → 0126** in that order. 0126 is this issue's; the others belong to issues 01–04 and 07.
- **What 0126 does:** adds one empty, nullable jsonb column, `curiosity_keeping_shape`, to `model_calls` and `eval_model_calls`. Postgres adds a nullable column with no default without rewriting the table, so it takes a moment even on a big `model_calls`. There is no backfill.
- **What you need to do for 0126:** nothing. There is no prompt to merge, so there is no section for it in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- **What the same deploy does need from you (from other issues):** the prompt migrations in 0122 (`reply_plan_prompt`, edited on prod), 0123 and 0125 (`check_in_prompt`) and 0124 (`curiosity_keeping_prompt`). Follow their sections in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` and the deploy notes in the archived issue 03 before you deploy.
- **Order of backend and web:** either order works. An older Dashboard ignores the new fields. A newer Dashboard with an older backend just shows no "Learning aim" line and no counts.
- **Your friend (the one real User):** loses nothing. Their old traces show no "Learning aim" line and no counts, because those weren't recorded then. From the deploy on, their traces show the aim's labels and counts, never its words.
- **After the deploy, check:**
  1. The backend log shows the migrations running up to 0126, with no error. Or in the database: `SELECT version_num FROM alembic_version;` gives `0126`.
  2. Send Zeph a message about something real. Then open Admin → Model call log → the newest Message trace. The Reply Plan card has a "Learning aim" line, e.g. "From conversation · learning · 2 learned, 3 missing". A plan that held no aim shows no line.
  3. After a Conversation ends, open its Conversation end trace. The Curiosities card has "Curiosities from aims" and "Aims skipped as brushed off".
- **Rolling back:** rolling back to older code is safe without touching the database, because older code ignores the column. Don't run `downgrade()` unless you mean to drop the column. It only loses the counts.

## Completion

- Completed: 2026-12-02
- Commits: `3808113a` "Zeph more intentional issue 05: the trace shows the Learning Aim (source, status, change, counts) and the Conversation end's Curiosities from aims and brush-offs", `9ca9c35c` "Learning aim trace: hide the line when no aim is recorded (old traces read the same); don't count a learned aim as skipped for a brush-off; status labels from a map, after review", `8a2cf529` "Intentional issue 05 done: archive the issue with evidence", `30065ed7` "Docs: the Model Call Log shows the Learning Aim's shape and the Conversation end's counts (intentional issue 05)"; merged to main in `41e3d737` "Merge branch 'intentional-05-seeing-learning-aim': the trace shows the Learning Aim and the Conversation end's counts (intentional issue 05)"
- Checks on the final code: `uv run pytest` 2967 passed; `ruff check`, `ruff format --check`, `mypy src` clean; `pnpm lint`, `pnpm format:check`, `pnpm typecheck` clean, `pnpm test` 992 passed. On main after the merge: `ruff check`, `mypy src`, `pnpm typecheck` clean; the three trace and aim test files 43 passed, the two Vitest trace files 25 passed.

## When you deploy (owner, added 2 Dec 2026)

Prod was on migration 0120 on 2 Dec 2026, so the next deploy runs 0121 to 0128 together. Migration 0126 changes only what the Conversation-end trace keeps. Nothing to do. The full list, with the two pastes you must do (Reply Plan prompt and Persona), is in issue 06's "When you deploy" section (`.scratch/zeph-more-intentional/issues/archive/06-voice-examples-and-learning-aim-eval-cases.md`) and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
