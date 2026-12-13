# 01 — Understand states and the Journey check

Status: ready-for-agent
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
