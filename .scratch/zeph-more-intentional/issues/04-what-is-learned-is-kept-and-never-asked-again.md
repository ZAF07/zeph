# 04 — What's learned is kept, and never asked again

Status: ready-for-agent
Track: B
Blocked by: 01

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 35–46, 54). Decisions 7, 10, 15, 18 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037, amends ADR-0036.

## What to build

What Zeph didn't get to comes back another day; what the User already answered is never asked again.

- **Never asked again in the Conversation:** any Curiosity a Reply Plan of the current Conversation named in its aim with status learned is left off the due list for the rest of that Conversation (code, where the due list is built). At Conversation end it is closed.
- **At Conversation end:** the Curiosity keeping step is given the Conversation's aims (each aim's last state, set-aside ones included) with what was learned and what is missing. Then code:
  - aim from the conversation or a Life Thread, not learned, not brushed off → one Curiosity whose Goal lists what is still missing (several items stay one Curiosity), linked to the Thread when from one, with the usual default "ask by";
  - aim from a Curiosity → the keeping step judges the outcome as today (ADR-0036); when not fully learned, the Curiosity's Goal becomes what is still missing;
  - brushed off (`"brushed_off"`) or engaging → nothing written.
- `curiosity_keeping_prompt` (seed) reads the aims and uses what is missing for Goals; migration reloads it with `reload_prompt_unless_edited`; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- Brush-offs and "please don't ask" work as today.
- Update `CONTEXT.md` (remove "not built yet" from the Curiosity note once built) and `docs/message-pipeline/README.md`.

## Acceptance criteria

- [ ] A Curiosity marked learned by a Reply Plan isn't offered again in that Conversation, and is closed at its end
- [ ] An unlearned conversation or Thread aim becomes one Curiosity with the missing items as its Goal, linked to its Thread when from one
- [ ] A Curiosity aim not fully learned has its Goal narrowed to what's missing
- [ ] A brushed-off or engaging aim writes no Curiosity
- [ ] The seeded `curiosity_keeping_prompt` reads the aims; its migration keeps an Admin-edited prompt; the deploy guide has its hand-merge steps
- [ ] Checked in the running app (`/run`): answer a due Curiosity unprompted, see it gone from the next Reply Plan's list and closed at the end; leave an aim unlearned, see the new Curiosity after the Conversation ends (end it by moving times back)
- [ ] pytest, ruff, ruff format and mypy pass

## Blocked by

- 01 (`.scratch/zeph-more-intentional/issues/01-a-learning-aim-held-across-a-conversation.md`)
