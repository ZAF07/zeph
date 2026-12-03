# 07 — Observation and Formulation Evals

Status: ready-for-agent
Track: B
Blocked by: 04, 05

## Parent

`.scratch/intelligence-engine/PRD.md` (section "Testing Decisions"; user story 35).

## What to build

Two lean Evals, built the way existing Evals are (ADR 0013, 0014), running the real step alone against the Eval database:

- **Observation Eval**: a made-up ended Conversation → checks by code that the right messages give Observations of the right type, with exact quotes, and small talk gives none. No Judge.
- **Formulation Eval**: a made-up User with Observations, a Pattern and the seed knowledge → checks by code which knowledge entry was linked (or none), and has the Judge check the evidence assessment, that a competing explanation was considered, and that there's no diagnostic wording.

About 3 starting cases each, including one where no knowledge fits.

## Acceptance criteria

- [ ] Both Evals appear on the Eval Dashboard, with cases that can be added and edited like other Evals
- [ ] The starting cases are seeded into the Eval database
- [ ] Unit tests cover each case shape's checks with a scripted model
- [ ] All checks pass; `/run`: one Eval Run of each in the running app, **only after the owner agrees** (it costs money)

## Notes

- Keep them lean: no extra scoring beyond what is listed.
- Docs: add both to the Eval entry in `CONTEXT.md`.

## Comments
