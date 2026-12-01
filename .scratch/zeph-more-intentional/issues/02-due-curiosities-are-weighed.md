# 02 — Due Curiosities are weighed

Status: ready-for-agent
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

- [ ] Each due Curiosity line shows its last day to ask, tries and whether it is an Agenda aim
- [ ] The offered list is in the agreed order, also when the per-reply limit cuts it
- [ ] Checked in the running app (`/run`): with a Curiosity whose last day is today and an older one, the Reply Plan's input shows the last-day one first with "last day to ask: today"
- [ ] pytest, ruff, ruff format and mypy pass

## Blocked by

None - can start immediately.
