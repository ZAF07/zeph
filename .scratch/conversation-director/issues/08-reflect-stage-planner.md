# 08 — Reflect Stage Planner

Status: ready-for-agent
Track: B
Blocked by: 05

PRD: "Planners and the Reply Brief", "Step Check". GRILL: Q5, Q6, Q1b. ADR-0044, ADR-0045.

## What to build

Reflect steps are planned by their own Planner, following the pattern issue 05 set.

- **Reflect Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state (step, goal, Exit criteria, evidence with context, what's missing, Gap notes, earlier steps' outcomes), the Formulation, concept Knowledge only, the stage's Admin-set Moves, and its own earlier forms for that Journey.
  - **Output:** like the Understand Stage Planner.
- **The Director can pick Reflect.** Steps (Meaning, Origins (optional, gentle), Costs and gains, Links, What I see now) exit through the Step Check against their Exit criteria.
- The **Reflection** is kept in the User's own words when What I see now is reached, mid-Conversation or at Conversation end.
- **Remove Reflect steps and the "start Reflect" lines from the Casual Planner.** The invitation stays a Curiosity that Casual delivers.
- Add Eval cases (don't run them).

## Acceptance criteria

- [ ] Seam 1: the Director picks Reflect, and the Reflect Stage Planner gets the Journey state and only concept Knowledge, with no Curiosities or Learning Aims.
- [ ] Seam 1: a flagged Step Check moves a Reflect step mid-Conversation; What I see now keeps the Reflection word for word.
- [ ] The Casual Planner's call no longer shows Reflect steps (test).
- [ ] Origins is skipped when the User doesn't want to go there (test).
- [ ] `/run`: a Reflect Journey goes through Meaning to What I see now; the Reflection shows on Home.

## Blocked by

- 05
