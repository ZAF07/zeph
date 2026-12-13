# 01 — Understand states and the Journey check

Status: in-progress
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

- [ ] A live Journey at each old step is at the mapped state after the migration (migration test)
- [ ] Get context → Share → Explore it together → Aware, each moved by the check before planning, and the planner sees the new state on the same turn (World tests)
- [ ] Share is marked shared only after the sharing reply was sent (World test)
- [ ] Revised rewrites the Formulation and the Journey stays in Explore it together; Rejected sets it aside and ends the Journey (World tests)
- [ ] Aware makes the Formulation Supported and relevant with 1 supporting Observation, and the summary reply follows (World test)
- [ ] A quote not in the User's messages is refused (World test)
- [ ] No `step_check` call is made on an Understand turn; Reflect still gets one (World test)
- [ ] `docs/message-pipeline/README.md` and the prompt guide updated
- [ ] `/run`: a scripted chat moves Get context → Share → Explore it together → Aware in the running backend; Model Call Log shows the check before the planner

## Comments

### Plan (13 Dec 2026, worktree `journey-check`)

- `JourneyStepName`: `get_context`, `share`, `explore_together`, `aware` (values renamed). Migration 0189 maps `journey_steps.step` (and the step goal where it is still the old seed goal), `stage_plans.step` and the `step` values inside stored `eval_cases`; archives the stored Step Check eval cases at Share and Validate (the Step Check no longer judges Understand).
- Exit criteria: new settings `exit_criteria_get_context`, `exit_criteria_explore_together`, `exit_criteria_aware`; `exit_criteria_share` is kept and reloaded unless edited. `exit_criteria_explore`, `_validate`, `_recognise` rows stay but code stops reading them.
- New `core/journey_check.py` (behind a `JourneyChecker` port in `ports.py`) + pure `core/journey_check_rules.py`. Prompt/model/thinking settings `journey_check_*` (Sonnet), `ModelStep.JOURNEY_CHECK`, Dashboard label.
- The Understand planner runs the check first. Allowed changes per state: Get context → `to_share`; Share → `shared` (their yes); Explore it together → `aware`, `revised`, `rejected`. Quote required except for `to_share`; any quote must be word for word.
- `shared` is a yes: this turn's reply shares the reason; Share is reached and the Formulation marked shared in `record_after_reply`, only after the send.
- Revised: same knowledge rewrites in place and the Journey stays at Explore it together; other knowledge makes a new Formulation (already shared) whose Journey starts at Explore it together. The reply right after names what didn't fit and offers the reworked reason.
- Aware: Explore it together and Aware reached on their words, `recognised_at` set, Supported and relevant with no Observation floor (`formulation_status` drops the floor), Reflect Journey made, summary reply on the same turn (summary uses their Aware words, not Recognition points).
- Retired for Understand: Step Check branch, planner `check_step_exit`, Recognition points (Recognition class, final sweep). Conversation-end judging's "recognised" at Explore it together applies Aware the same way (needed because the points gate is gone); its prompt is Track B's (06).
