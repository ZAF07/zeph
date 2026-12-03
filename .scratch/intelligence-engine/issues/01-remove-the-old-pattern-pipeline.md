# 01 — Remove the old Pattern pipeline; new Observation and Pattern tables

Status: ready-for-agent
Track: A
Blocked by: none

## Parent

`.scratch/intelligence-engine/PRD.md` (sections "What is replaced", "Conversation-end order", "Schema", "Curiosities"; user stories 1, 2, 30).

## What to build

Clear the ground for the Intelligence Engine. The old Pattern pipeline goes, and empty tables in the new shape take its place. Zeph must keep chatting, keeping memory and asking Curiosities throughout.

**Remove** (code, tables, prompts, settings, Admin pages, tests):
- Pattern Catalog and Pattern Types (git files and seed), Pattern tagging, scoring, Ready gate, Familiarity, the unmatched-Pattern review
- Agenda, Explorations, Approaches, Conditions, Predictions, Starter Thought Experiments, Thought Experiments and their Admin pages
- The "something I've noticed" Check-in Kind and Pattern sharing
- The Tagging and Whole-pipeline Evals and their cases
- The Curiosity aims tied to Explorations and Predictions
- The Patterns tab on the Memories page (issue 03 brings it back on the new table)

**Change**
- The Reply Plan sees the User's open Curiosities instead of the Agenda. The Read no longer gets Patterns; it works from the Outlook, the Understanding and memory until issue 06.
- Add the **Fill a gap** Curiosity aim: a Memory Category or part of life Zeph knows little about. It is asked only when the User's own message opens the topic, never in a Check-in. This replaces the Agenda's part-of-life places, so Zeph keeps digging.

**New tables** (Detailed ERD shape, empty for now): `observations`, `patterns`, `pattern_evidence`. Add nullable `formulation_id` and `knowledge_version_id` to `curiosities`, as plain UUID columns for now. Issue 04 adds their foreign keys once those tables exist.

## Acceptance criteria

- [ ] No code, table, prompt, setting, Admin page or Eval of the list above remains; `pytest`, `ruff`, `mypy` and the web checks pass
- [ ] Removed prompts and settings go through a migration that follows ADR 0029 (an edited prompt is logged, not silently lost)
- [ ] The new `observations`, `patterns` and `pattern_evidence` tables match the Detailed ERD; Delete My Data and Account Deletion clear them
- [ ] A Conversation end runs: Day Summary + Memory Items → Life Threads → Curiosities → Move Outcomes → User Portrait, with no errors in the log
- [ ] The Reply Plan's input shows open Curiosities and no Agenda; a Fill a gap Curiosity is written at Conversation end and is never sent as a Check-in
- [ ] `/run`: chat with Zeph in the running app, end a Conversation (shift timestamps), and see a reply, a Day Summary and a Curiosity with no errors

## Notes

- This is the biggest deletion. Check what each piece is wired to before removing it: the Dashboard, the Model Call Log shapes, the eval runner and seeds.
- Track B (issue 02) adds migrations in parallel. Renumber yours on every rebase.
- Docs: add an ADR "The Intelligence Engine replaces the Pattern pipeline", marking ADR 0024, 0025, 0030, 0031, 0034 and 0035 as superseded. Remove the old terms from `CONTEXT.md`, mark `docs/pattern-pipeline/README.md` as replaced, and update the Conversation-end flow in `docs/message-pipeline/README.md`.

## Comments
