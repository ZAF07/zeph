# 06 — Retire the Journey nudge, ADR-0046 and docs

Status: completed
Type: refactor
Track: B
Blocked by: 01, 03
Grill: Q9 (nudge retired); all Qs for the ADR

## What to build

**Retire the Journey nudge.** Zeph now leads through the Due Journey instead of asking "want to start or carry on one?". Remove the nudge from the Casual Planner, the Director input and prompt, and the weekly cap count. Remove its settings, and drop the `journey_nudges` table with a migration. Open bug 14 in `.scratch/conversation-director/issues/` (the nudge's list reply) becomes `wontfix`; note why in its Comments. Prompts are reseeded with `reload_prompt_unless_edited`.

**ADR-0046: Zeph leads Journeys.** It changes ADR-0044's "the Director holds the Direction unless the Understanding gives a reason". Cover:

- code picks a Due Journey and the Director judges the Opening;
- Understand starts with no invitation;
- invitations leave Curiosities;
- rests instead of waits;
- the share limits are removed;
- the cap counts only starts;
- one Journey per Conversation.

Give the alternatives the grill rejected: prompt-only "start at a calm moment", the nudge, and the share gap.

**Docs:** update `CONTEXT.md`: **Journey**, **Journey Step**, **Journey nudge** (mark retired), **Curiosity** (Journey invitation retired), **Formulation** (share limits) and **Due Journey** (built). Update `docs/message-pipeline/README.md` for the Director's Due Journey, and the Admin docs for the settings removed or renamed in 02 and here.

## Acceptance criteria

- [x] No code path makes or reads a Journey nudge. The migration test drops the table and settings.
- [x] Running-app test: a Casual reply never offers a nudge, and the Due Journey still starts at an Opening.
- [x] `docs/adr/0046-zeph-leads-journeys.md` written, and ADR-0044 points to it.
- [x] `CONTEXT.md` and `docs/message-pipeline/README.md` match the built behaviour of 01 to 05 (or 01 to 04, plus 05 as agreed, if 05 isn't done yet; say which).
- [x] Bug 14 set to `wontfix`, with the reason.
- [x] `/run`: a full chat on a `make db-copy` of the owner's data shows no nudge, and a Journey is led at an Opening.

## Blocked by

- 01
- 03

## Comments

### 10 Dec 2026: built, reviewed

**What changed**

- Removed the Journey nudge everywhere: `core/journey_nudges.py`, `core/journey_nudge_rules.py`, the Postgres adapter, the port and `Repositories.journey_nudges`, `JourneyNudge`/`NudgeAction`/`NudgeState`, `CasualPlanForm.journey_nudge`, the Casual Planner's "Their Journeys" section and nudge brief line, the Director's nudge section, `accept_if_picked` and listing past the cap for a nudge (`ListingFacts.nudged_ids`, `may_list(nudged=…)`). `is_resting` went too (its only caller was the nudge).
- The Casual Planner now sees no Journey at all (it used to see their plain names through the nudge). An old answer with `journey_nudge` is ignored.
- Migration 0165 drops `journey_nudges` and reloads `casual_planner_prompt` and `conversation_director_prompt` with `reload_prompt_unless_edited`. **Settings:** none left to remove. The nudge's one setting, `journey_nudge_wait_days`, was already renamed `journey_rest_after_brush_offs_days` by 0162 (issue 02); the migration test checks no seeded key contains "nudge".
- Prod (read-only check): at migration 0160, both prompts still at old seeds (`49974591…`, `39dae1dd…`), so the 0161–0165 chain reloads them to the new seed. `journey_nudges` has 0 rows in prod, so nothing is lost.
- Docs: ADR-0046 written; ADR-0044's status line points to it. CONTEXT.md: Journey, Journey Step, Journey nudge (retired), Curiosity (invitation retired), Formulation (the "1 being explored" limit removed from the Admin-set list), Due Journey (built). `docs/message-pipeline/README.md`: Director How line, Due Journey, nudge notes in 4b and 6. Admin hint for "Most active Journeys at once" fixed (it still said an invitation is "written"); the other hints were already right after 02. CONTEXT.md and the pipeline doc match 01 to 04; 05 (Check-ins start the Due Journey) is being built in parallel and is marked so.
- Bug 14 (conversation-director) set to `wontfix`, reason in its Comments.

**Tests:** `tests/test_journey_nudge_retired.py` (Seam 1: a Casual reply with a started Journey shows no nudge and no Journey, an old `journey_nudge: offer` answer does nothing, then "haha yeah" is an Opening and the Due Journey is carried on with the re-anchor). `tests/test_journey_nudge_retired_migration.py` (table dropped and back on downgrade, no nudge setting, each prompt reloaded where unedited, an Admin's edit kept). Old nudge tests deleted; the 0159 migration test keeps only its `paused_at` and prompt-reload checks. The over-the-cap listing rule is still covered by `test_over_the_weekly_cap_only_the_current_journey_or_a_due_time_is_listed`.

**Code review** (`/code-review`, Standards and Spec in parallel): fixed `is_resting` left unused, moved the Casual-turn test helpers into `test_planner_split.py`, and tidied three doc lines. Spec review found nothing missing.

**Checks:** `uv run pytest` full suite 3279 passed (first commit). After the review fixes the changed files were run again: 57 passed (`test_journey_nudge_retired.py`, `test_planner_split.py`, `test_journey_rules.py`), and earlier 356 passed across every Director, Casual, Journey, Due, Overdue and Stage Planner test file. `ruff check`, `ruff format --check` and `mypy` (360 files) pass.

**Running app (`/run`, worktree stack, real models, chat channel logged, not sent).** `make db-copy` can't give the owner's data (the main stack's database is stale and a full prod copy holds the friend's data too), so the owner's state was rebuilt from read-only prod selects: 5 unstarted Understand Journeys with the owner's plain names, all Hypothesised with 0 supporting Observations, Act Tier, Admin. Hypotheses are made up.

- Stack at migration 0165: no `journey_nudges` table, and no Platform Setting key or stored prompt contains "nudge".
- "ugh ok so my sister called last night and she's moving overseas next month and": Casual. The Director said "They're mid-story about their sister's news; not an Opening yet". Due Journey marked: "one way to see it: when they finish" (oldest, all at 0 support). Reply: "That's a lot to drop in one call. How are you feeling about it?" The Casual Planner's input had no "nudge" and no Journey name.
- "honestly kinda happy for her, it's a great job. we'll just do video calls on sundays i guess": the Director picked Understand on the Due Journey: "Their story has wound down and the Due Journey's Explore step fits their mixed feeling about the news." Explore moved to `in_progress`. The reply asked about the last family change and what they did the day after, with no reason given.
- "haha yeah exactly": the Director held it: "their short agreement is an Opening to carry it on gently". The reply asked about the last big thing they finished and what they did in the hour after. The hypothesis was not said.
- Backend log over the whole run: 0 lines containing "nudge", 0 errors.

The Stage Planner is shown the hypothesis (as designed) but no reply said it.

## Completion

- Completed: 2026-12-10
- Commit: 8a86da4e (merge into main; work in 93341de6, 76c71ebd, 836f3a94)
