# 01 — Understand states and the Journey check

Status: completed
Type: feature
Track: A
Blocked by: —
Grill: Q1, Q3, Q4 (Aware, Revised, Rejected only), decided-by-Claude notes
PRD stories: 12–18, 40–45, 58, 60

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

The tracer bullet: a User's message on an Understand Journey → one **Journey check** before planning → code moves the state → the planner plans from the new state. The Step Check goes for Understand.

- **New Understand states** replace the steps: Get context → Share → Explore it together → Aware. Ends: Rejected (Set aside for good, Journey ends), Paused (as today). Revised rewrites the Formulation (same or other knowledge item, as today's revise code) and **stays in Explore it together** (no second Get context and Share).
- **Migration** renames the steps and maps live Journeys: Explore → Get context, Share → Share, Validate → Explore it together, Recognise → Aware. One test (it rewrites rows).
- **Exit criteria:** one Admin-written Platform Setting per state, seeded; the old Validate and Recognise criteria stop being used (leave the rows; don't drop an Admin's text).
- **Journey check** (new core module + port, ports-and-adapters): Sonnet, its own prompt, model setting and Model Call Log step. Runs before the Understand Stage Planner on every Understand turn. Shown the state, its Exit criteria, the Formulation, the evidence so far and the recent messages. Answers `{"state_change": none | to_share | shared | aware | revised | rejected, "quote", "note"}`. Code applies it; a quote is kept only when it is word for word in the User's messages (reuse `evidence_context_for` and `validate_rules`).
- **After the reply is sent:** the Formulation is marked shared only when the Share reply that shares it was sent.
- **Aware** sets `recognised_at`, makes the Formulation Supported and relevant with **no Observation floor**, and runs the existing summary reply and Reflect invitation.
- **Retired for Understand:** the Step Check call, the planner's `check_step_exit` flag, Recognition points as a gate, the planner's "Recognition point not yet shown" lines. Reflect and Act keep their Step Check.
- The planner prompt gets the new state names and goals only. Moves per state are 05; memory is 03.

Out of this issue: Journey memory, Inconclusive, Moves, Director/Casual changes, Conversation-end judging changes (06).

## Acceptance criteria

- [x] A live Journey at each old step is at the mapped state after the migration (migration test)
- [x] Get context → Share → Explore it together → Aware, each moved by the check before planning, and the planner sees the new state on the same turn (World tests)
- [x] Share is marked shared only after the sharing reply was sent (World test)
- [x] Revised rewrites the Formulation and the Journey stays in Explore it together; Rejected sets it aside and ends the Journey (World tests)
- [x] Aware makes the Formulation Supported and relevant with 1 supporting Observation, and the summary reply follows (World test)
- [x] A quote not in the User's messages is refused (World test)
- [x] No `step_check` call is made on an Understand turn; Reflect still gets one (World test)
- [x] `docs/message-pipeline/README.md` and the prompt guide updated
- [x] `/run`: a scripted chat moves Get context → Share → Explore it together → Aware in the running backend; Model Call Log shows the check before the planner

## Comments

### Plan (13 Dec 2026, worktree `journey-check`)

- `JourneyStepName`: `get_context`, `share`, `explore_together`, `aware` (values renamed). Migration 0190 (renumbered from 0189 on rebase, issue 02 took 0189) maps `journey_steps.step` (and the step goal where it is still the old seed goal), `stage_plans.step` and the `step` values inside stored `eval_cases`; archives the stored Step Check eval cases at Share and Validate (the Step Check no longer judges Understand).
- Exit criteria: new settings `exit_criteria_get_context`, `exit_criteria_explore_together`, `exit_criteria_aware`; `exit_criteria_share` is kept and reloaded unless edited. `exit_criteria_explore`, `_validate`, `_recognise` rows stay but code stops reading them.
- New `core/journey_check.py` (behind a `JourneyChecker` port in `ports.py`) + pure `core/journey_check_rules.py`. Prompt/model/thinking settings `journey_check_*` (Sonnet), `ModelStep.JOURNEY_CHECK`, Dashboard label.
- The Understand planner runs the check first. Allowed changes per state: Get context → `to_share`; Share → `shared` (their yes); Explore it together → `aware`, `revised`, `rejected`. Quote required except for `to_share`; any quote must be word for word.
- `shared` is a yes: this turn's reply shares the reason; Share is reached and the Formulation marked shared in `record_after_reply`, only after the send.
- Revised: same knowledge rewrites in place and the Journey stays at Explore it together; other knowledge makes a new Formulation (already shared) whose Journey starts at Explore it together. The reply right after names what didn't fit and offers the reworked reason.
- Aware: Explore it together and Aware reached on their words, `recognised_at` set, Supported and relevant with no Observation floor (`formulation_status` drops the floor), Reflect Journey made, summary reply on the same turn (summary uses their Aware words, not Recognition points).
- Retired for Understand: Step Check branch, planner `check_step_exit`, Recognition points (Recognition class, final sweep). Conversation-end judging's "recognised" at Explore it together applies Aware the same way (needed because the points gate is gone); its prompt is Track B's (06).

### Evidence (13 Dec 2026)

- Migration: `tests/test_understand_states_migration.py` (a live Journey at Explore/Share/Validate/Recognise lands at Get context/Share/Explore it together/Aware, status and Admin goals kept, `stage_plans.step` mapped).
- World tests: `tests/test_understand_stage_planner.py` (each state moved by the check before planning, planner sees it the same turn; Share kept in progress when the sharing send fails, reached once sent; revised in place and into new stay in Explore it together; rejected ends it; made-up quote refused; no `step_check` on a flagged Understand reply), `tests/test_aware.py` (Aware with 1 supporting Observation, summary and Reflect offer on the same turn, per Tier). Reflect still gets its Step Check: `tests/test_reflect_stage_planner.py::test_a_flagged_step_check_moves_a_reflect_step_mid_conversation`.
- Checks: ruff, ruff format, mypy (`src/`, 403 files) pass; web lint, format, typecheck and Vitest (950) pass. Full suite once after the work: 3766 passed, 3 failed on stale step names (`test_drift`, `test_lead_to_pattern`, `knowledge_pipeline/test_measure` plus the stage-plan count query); fixed, and those files re-run green.
- `/run` (worktree backend, real models, load-test chat channel, 13 Dec 2026 ~12:50 SGT, Asia/Singapore): "my manager asked me to cover the weekend…" → check `to_share` (quote kept), reply asked permission; "yeah ok go on, tell me" → `shared`, reply said the reason, then Share reached and the Formulation Exploring; "why would someone being annoyed…" → `none`, Explore it together; "…it's me dodging his annoyance. I do that with my sister too" → `aware`: Formulation Supported and relevant with 1 supporting Observation, summary with the Dashboard line and Reflect offer, Reflect Journey made. Model Call Log per turn: safeguard, understanding, conversation_director, journey_check, knowledge_fit_check, understand_stage_planner, reply. 4 `journey_check` calls, 0 `step_check`.
- Docs: `docs/message-pipeline/README.md` §4c; `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` 0190 (prod's planner prompt is Admin-edited, md5 `397a699c…`: 11 hand-merge steps; prod's `exit_criteria_share` equals the old seed, so it reloads); `CONTEXT.md`; ADR-0051.

### Caveats (from /code-review)

- A Journey whose Validate was reached but Recognise not would sit at Aware pending with nothing to reach it. Prod has 0 such open Journeys (read-only check, 13 Dec 2026); nothing in the new code makes one.
- The Journey judging, Director and Step Check prompts still say Explore/Validate/Recognise and "points": Track B's prompts (issue 06). Code hands judging the new state names.
- After Rejected, Casual plans the reply with no aim naming the rejection.
- A "shared" yes lives only for that turn: if the planner holds back or the drift ask fires, the next turn relies on the check reading the yes again.
- The Journey check seeds on Sonnet, the one exception in `tests/test_model_defaults.py`.

## Completion

- Completed: 2026-12-13
- Commit: 410f04f7 (merge of branch worktree-journey-check into main; work commits: `git log 410f04f7^1..410f04f7^2`)
