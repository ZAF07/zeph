# 12 — Cleanup and docs

Status: ready-for-agent
Track: A
Blocked by: 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11

PRD: "Learning Aims and Curiosities", "Check-ins and Follow-ups", "Docs". GRILL: Q9, Q12.

## What to build

Finish the split, so each Planner holds only its own job, and bring the docs up to date.

- **The Casual Planner loses any Journey detail left over.** It keeps only the high-level Journey list, invitations and the nudge.
- **Learning Aims are Casual only:** purpose Life Map or Natural chat. Purpose Journey is removed, and a migration clears or converts old held ones (say how in Comments).
- **Curiosity keeping** no longer writes Journey Curiosities from a missed next Move. The only Journey Curiosities left are the Reflect and Act invitations.
- **Woven-in Check-ins** come from the Casual Planner only; Stage Planners never get one.
- Remove dead code, prompts and settings left from the Reply Plan, "Start understanding", and the Share and Explore Curiosities.
- **Docs:** update `docs/message-pipeline/README.md` for the new path. Update the "Agreed, not built" notes in `CONTEXT.md` to "Built". Mark ADR-0044 and ADR-0045 as built.

## Acceptance criteria

- [ ] The Casual Planner's call shows no step goals, Exit criteria or Formulation details (test).
- [ ] No Learning Aim with purpose Journey can be made or is left in the database (tests, migration test).
- [ ] Curiosity keeping writes no Journey Curiosity (test).
- [ ] A Stage Planner's call never carries a Woven-in Check-in (test).
- [ ] The full test suite, ruff, ruff format and mypy pass; no dead references (grep evidence in Comments).
- [ ] The docs are updated.
- [ ] `/run`: a full pass on the worktree stack: casual chat with a Check-in → nudge → Understand through recognition → Reflect invitation. The Model Call Log shows the expected steps.
- [ ] No model call is shown a bare Journey quote: every step outcome, Step Check evidence, Gap note, Recognition point and Change Plan goal or try goes through `describe_evidence` (grep evidence in Comments; issue 04, GRILL Q4a).

## Blocked by

- 01 to 11

## Comments

**From issue 05 (8 Dec 2026):** the Casual Planner no longer gets the Formulation section, and Share and Explore Curiosities are no longer written. These are now dead or stale and are left for this issue:
- Seed Understanding Eval cases that expect a Casual Read to say a told Formulation (`formulation_said: true`) or a Share Curiosity to be asked, in `src/companion/seed/evals/cases/understanding.yaml` (around the `told-formulation` and `share-curiosity-asked-when-it-fits` cases). Changing them needs `reload_eval_case_unless_edited`.
- `formulations_said` on the Casual Plan form, `formulation_read.py` (the sayable/silent sorting and pinned Knowledge), the Casual Planner's `formulations` parameters (always empty now), and `CuriosityAim.SHARE_FORMULATION` / `EXPLORE_FORMULATION` with the Formulation reaction path in Curiosity keeping (it still closes Share and Explore Curiosities left from before).
- The Understand Stage Planner and Step Check model calls are written twice: in `core/understand_planner.py` / `core/step_check.py` and in `adapters/evals/in_process_companion.py`. Pull each into one shared function.
