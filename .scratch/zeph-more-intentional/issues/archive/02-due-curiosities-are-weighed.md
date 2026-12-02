# 02 — Due Curiosities are weighed

Status: completed
Track: B
Blocked by: none

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 24–26, 28). Decision 11 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037.

## What to build

Zeph can tell which saved Curiosity matters most and which is about to expire.

- **Each due Curiosity line** the Reply Plan reads adds: its last day to ask (`not_after`, said as "today", "tomorrow" or "in N days"; nothing when it has none), how many times it was tried, and whether it is an Agenda aim.
- **Code orders the offered list:** last day today or tomorrow first, then Agenda aims, then guesses, then the rest; oldest first within each. Today only aimed Curiosities come first; this replaces that order. Check that Prediction follow-ups and starter Thought Experiments, which are offered first today, keep a sensible place, and say in the issue's Comments where they landed.
- No numeric score. No prompt change here: issue 01 writes the prompt text that reads these lines.
- Update the Curiosity notes in `docs/message-pipeline/README.md` (and `docs/pattern-pipeline/README.md` if it describes the order).

## Acceptance criteria

- [x] Each due Curiosity line shows its last day to ask, tries and whether it is an Agenda aim
- [x] The offered list is in the agreed order, also when the per-reply limit cuts it
- [x] Checked in the running app (`/run`): with a Curiosity whose last day is today and an older one, the Reply Plan's input shows the last-day one first with "last day to ask: today"
- [x] pytest, ruff, ruff format and mypy pass

## Blocked by

None - can start immediately.

## Comments

### 1 Dec 2026: built and checked

**Where things landed (owner, please confirm):**
- **Order:** last day to ask today, then tomorrow, then the aims code wrote, then guesses (any Curiosity with a guess), then the rest; oldest first within each (`due_curiosity_sort_key` in `core/curiosities.py`). Today comes before tomorrow (the review flagged that "oldest first" alone put an older "tomorrow" ahead of "today").
- **Prediction follow-ups and starter Thought Experiments** go in the same group as Agenda aims ("aims code wrote"). Following the spec to the letter put a fresh Prediction follow-up behind every older plain Curiosity (it showed as [5] in a test), and Predictions are how a Pattern gets confirmed. A Prediction follow-up still goes to the very top on its last two days, since it has a last day. Their lines still say "Agenda aim: no", which is true.
- **`opening` aims** (ADR-0035, asked only from an opening in what they're saying) still go last in that group, before age. Without this, the Agenda's free-place aims jumped ahead of Prediction follow-ups.
- **Tries:** no count was stored, so Curiosities get `times_raised` (migration 0121), counted up on every raise in chat and by a Check-in. Ones raised before start at 1, so one asked twice before shows 1.
- **Per-reply cut:** when the Reply Plan picks more than one reply may ask, the cut keeps the ones listed first (`read_curiosities_to_raise`).
- The same order is used for the Check-in's due list (shared `due_curiosities`).

**Evidence from the running app** (worktree stack, logging chat channel so nothing reached Telegram, real model calls, a test User made Admin so model call content was kept):
- Migration 0121 ran (`alembic_version` 0121).
- Seeded an older Curiosity ("How did the ceiling panels go?", saved 25 Nov, last day in 5 days) and a newer one ("How did the job interview go?", saved 30 Nov, last day today).
- Message 1 ("hey, finally home. long day"): the Reply Plan was offered 2, picked and asked the interview one; its `times_raised` went 0 → 1.
- After setting it back to waiting (partly learned), message 3's Reply Plan input read:
  `[1] How did the job interview go? … Last day to ask: today. Tried 1 time. Agenda aim: no. Saved 30 Nov 2026 15:07.`
  `[2] How did the ceiling panels go? … Last day to ask: in 5 days. Tried 0 times. Agenda aim: no. Saved 25 Nov 2026 15:07.`
  The model asked neither, saying they had moved off the interview question twice (fair).
- The today/tomorrow split and the rename were made after this run; they're covered by `tests/test_due_curiosity_weight.py`.

**Checks:** `uv run pytest` 2864 passed (before review fixes; rerun before merge, see Completion), `ruff check`, `ruff format --check` and `mypy src` clean.

**Code review:** Standards: one helper docstring fixed; `weight_order` renamed `due_curiosity_sort_key`. Spec: today-before-tomorrow fixed; the code-written group and openings-last are the choices above.

## Deploy notes

**Migration:** `0121_curiosity_tries` (after 0120). It runs on its own when the backend starts (`prestart.py`), like every migration.

**What it does:**
- Adds `curiosities.times_raised` (a number, 0 by default).
- Sets it to 1 on every Curiosity that was ever raised (`raised_at` is set). The count was never kept before, so one asked twice before shows 1.
- Deletes nothing. No prompt, Copy slot or Platform Setting changes, so there's nothing to copy before the deploy or merge by hand after it.

**What you need to do:** nothing beyond the usual deploy (`docs/DEPLOYMENT_GUIDE.md`).

**Check after the deploy (optional):**

```sh
ssh zeph-deploy 'cd ~/zeph && docker compose exec -T postgres sh -c "psql -U \$POSTGRES_USER -d \$POSTGRES_DB -c \"select version_num from alembic_version\" -c \"select times_raised, count(*) from curiosities group by 1\""'
```

`version_num` should be `0121` or later, and right after the deploy every Curiosity should have a `times_raised` of 0 or 1 (it grows from there as Zeph asks them).

**Rolling back:** the downgrade drops the column. Only the try counts made since the deploy are lost.

**What the friend testing it loses:** nothing. Their Curiosities keep everything; their lines just gain the last day, the tries and the Agenda mark.

## Completion

- Completed: 2026-12-01
- Commit: `85ce154b` "Intentional issue 02: due Curiosities are weighed", merged to main in `278ad896` "Merge branch 'intentional-02-weigh-curiosities': due Curiosities are weighed (intentional issue 02)"
- Checks on the final code: `uv run pytest` 2864 passed; `ruff check`, `ruff format --check` and `mypy src` clean.

## When you deploy (owner, added 2 Dec 2026)

Prod was on migration 0120 on 2 Dec 2026, so the next deploy runs 0121 to 0128 together. Migration 0121 adds `curiosities.times_raised` (table only). Nothing to do. The full list, with the two pastes you must do (Reply Plan prompt and Persona), is in issue 06's "When you deploy" section (`.scratch/zeph-more-intentional/issues/archive/06-voice-examples-and-learning-aim-eval-cases.md`) and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
