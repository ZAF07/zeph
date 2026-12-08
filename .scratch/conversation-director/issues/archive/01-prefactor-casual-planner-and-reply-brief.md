# 01 — Prefactor: Reply Plan becomes the Casual Planner, and the Composer reads a Reply Brief

Status: completed
Track: A
Blocked by: —

PRD: "Reply path", "Planners and the Reply Brief". GRILL: Q5, Q6. ADR-0044.

## What to build

A rename and reshape with **no change in behaviour**, so the next issues can add the Director and Stage Planners cleanly.

- The Reply Plan step becomes the **Casual Planner**: the same inputs, prompt text and output, under the new name everywhere (code, its saved records, its Model Call Log step, its Admin prompt and model setting, Evals, tests). Admin edits to the prompt are kept.
- Add the **Reply Brief**: one shape built by code from a Planner's form (Direction, aim, Read, Knowledge, Moves, tone, plus the Casual extras: Threads, Curiosity, Learning Aim, Woven-in Check-in, photo, Journey items). The Response Composer reads only the Reply Brief, never a Planner's form.
- For now the Casual Planner still carries today's Journey section, so Journeys keep working until issues 05, 08 and 09 move them out.

## Acceptance criteria

- [x] No "Reply Plan" name is left in code, prompts, Admin pages or the Model Call Log (apart from migrations and history notes); the Admin's edited prompt text is kept by the rename migration (test).
- [x] The Composer is built from a Reply Brief; a test shows a Casual form turned into a Reply Brief carries every field the reply used before.
- [x] Every existing reply-path test passes, renamed where needed, with no change to what they check.
- [x] `/run`: a casual Conversation and a Journey step on the worktree stack reply as before; the Model Call Log shows the "Casual Planner" step.

## Blocked by

None - can start immediately.

## Comments

**8 Dec 2026: what was built**

- **Names.** The step is the **Casual Planner**:
  - module `core/casual_planner.py`, class `CasualPlanner`;
  - Model Call Log step `casual_planner`;
  - settings `casual_planner_prompt`, `casual_planner_model` and `casual_planner_thinking`;
  - Admin label "Casual Planner".

  What it saves for each reply is a **Casual Plan**: `CasualPlanForm` and `CasualPlan`, stored in table `casual_plans`, with its shape in `casual_plan_shape`.
- **Migration 0150** renames:
  - the table, with its indexes, constraints and sequence;
  - `check_ins.learning_aim_casual_plan_id`;
  - the shape column and the `reply_plan` step in `model_calls` and `eval_model_calls`;
  - the three setting keys, keeping the stored value;
  - the same keys inside Eval runs' settings and variants.

  It then reloads the prompt with `reload_prompt_unless_edited` (seed hash `bc3b87b9…`), because the prompt's wording now says "Casual Plans". The downgrade runs the same renames back.

  Older migration tests store a prompt before their own migration runs. They still store it as `reply_plan_prompt`, and check the renamed key after the last migration through `key_after_rename`.
- **Reply Brief** (`core/reply_brief.py`). A `ReplyBrief` holds:
  - the Direction (only `casual` so far);
  - the aim, the Read, the lead and supporting Moves, the tone and the Knowledge;
  - the Casual extras: the ask-why note, Threads, Curiosity, Journey items (the step, then the direct-ask section), boundaries, past days, the Woven-in Check-in and Shared Photos.

  How it is built and read:
  - `casual_reply_brief` builds it from the Casual form.
  - `reply_service` adds the Knowledge, the direct-ask section, the Check-in and the photos once they are recalled.
  - `ResponseComposer.compose(recent, snapshot, brief, memory=, data_deletion_note=)` reads nothing else.
  - `guidance_from_brief` writes the same text that the old `format_reply_guidance` wrote.

  The Direction is not shown in the reply's instructions yet, so the reply's prompt is unchanged. Issue 03 adds the direction line.
- **Learning Aim is not a Brief field.** The issue lists it among the Casual extras. But the reply never got the Learning Aim before, so adding it would change behaviour. It stays on the Casual Plan, where the next Casual Planner sees it.
- **Two lines of the issue pull against each other:** "same prompt text" and "no Reply Plan name left in prompts". The seed prompt's 7 mentions of "Reply Plan(s)" now say "Casual Plan(s)", and so do the headings the code writes into the model's input. A prompt an Admin edited is kept word for word.

**Evidence**

- **Criterion 1.** `grep -rniE "reply[ _-]?plan" src web/src web/design scripts evals` finds the name only in old migrations, the `seed_prompts_before_*` snapshots and migration tests. `tests/test_casual_planner_migration.py` has 3 tests:
  - an Admin's edited prompt and model move to the new keys;
  - an unedited prompt is reloaded, with no "Reply Plan" in it;
  - old log calls show step `casual_planner` and keep their shape.
- **Criterion 2.** `tests/test_reply_brief.py` has 4 tests:
  - a Casual form turns into a `ReplyBrief` with every field;
  - `guidance_from_brief` gives exactly the old boundaries, plan and past-days text;
  - a Read that isn't said never reaches the Brief;
  - an empty Brief gives no guidance.
- **Criterion 3.** The full `uv run pytest` run: **2899 passed** (7 min 18 s). Existing tests changed only by the rename. Two tests that call `compose()` directly now pass a `ReplyBrief` instead of separate arguments, and assert the same things.

  Also clean: ruff, ruff format, mypy (346 files), and the web lint, format, typecheck and vitest runs (930 passed).
- **Criterion 4.** `/run` on the worktree stack, with the main stack's data copied in by `make db-copy` and the chat channel set to `load_test`:
  - **Migration 0150 (then numbered 0149) on real data:** 28 saved plans and 28 log calls were renamed. The unedited prompt was reloaded, with no "Kept the stored" warning.
  - **Casual message** ("just got back from a long walk by the river"): the calls ran Safeguard → Understanding → `casual_planner` → Reply, with no errors. The Casual Plan was saved (Just chatting, Get curious). Zeph replied: "Is that river walk a regular thing for you, or was today a one-off?" The reply call's instructions carried the Brief's guidance ("What they need from you right now: Just chatting. … Lead with: Get curious. …").
  - **Journey message:** I seeded a Reflect Journey at "meaning" and the Reflect Tier with SQL. The Casual Plan took `journey_step`, raised by the User. The `journey_asks` row was saved, the step stayed in progress, and the reply worked on the meaning step ("the yes happens before you check your own load…").
  - **Dashboard, as an Admin:** the Model Call Log lists "Safeguard → Understanding → Casual Planner → Reply". The trace page has a "Casual Planner" card, and Prompts & models has a "Casual Planner" section.
  - **A traceback in the Patterns step** came from the Observation I seeded by hand, which had no `occurred_at`. It was not caused by this change. I fixed that row.
- **`/code-review`:**
  - Standards found doc paths still naming the old file and some "Plan" where "Planner" was meant. Both are fixed, and the migration's helpers were renamed.
  - Spec found no defects.
- **Rebase onto issue 02**, which merged first with its own migration 0149:
  - My migration became **0150**. It reloads the prompt against issue 02's seed (hash `ebf0fb98…`, snapshot in `tests/seed_prompts_before_0150/`).
  - Issue 02's new migration test now checks the renamed key through `key_after_rename`.
  - The full `uv run pytest` after the rebase: **2920 passed**. ruff, ruff format and mypy are clean.
- **Not run:** the design pixel test. The text "Casual Planner" changed the same way in `AdminModelCallTrace.html` and `AdminPrompts.html` and in their fixtures.

## Completion

- Completed: 2026-12-08
- Commit: f1ffbe24 (merged to main; work in d32d4301, eb70379c, 06dac267, f1ffbe24)
