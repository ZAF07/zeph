# 03 — Pattern guesses, and tagging stays unswayed

Status: ready-for-agent
Track: A (Curiosities), after both tracks
Blocked by: 02, 04

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 37–38, 40–46).

## What to build

A guess about how the User acts can be tied to a Pattern Type, so Zeph's questions serve CAPS, while tagging stays the only judge of evidence.

- **Pattern guesses.**
  - The Curiosity-keeping step is shown the Pattern Catalog with IDs (Pattern Types and their signs) and, for a guess about how the User acts that fits one, gives the Pattern Type ID and sign ID. Its guess kind is "pattern".
  - Code drops an ID not in the catalog (or a sign not of that Pattern Type) and keeps the Curiosity as an open guess.
  - New Curiosity fields: Pattern Type ID and sign ID, nullable.
  - A Pattern guess counts toward the pace of that Pattern's Exploration, so Zeph doesn't ask a Curiosity and an Agenda question about the same Pattern at once.
- **Tagging stays unswayed.**
  - Tagging's input never includes Curiosity guesses (goal, guess, kind, IDs).
  - The tagging prompt adds: a bare "yes" (or similar) to a leading question is not evidence; only the User's own words that show a sign count.
  - The check that every quote is in the User's own texts stays.
  - Reload the keeping and tagging prompts with `reload_prompt_unless_edited`.
- **Update docs.** Add Pattern guesses to the ADR from issue 02; update `CONTEXT.md` and `docs/pattern-pipeline/README.md`.
- **Eval cases** (drafted, not run): a Tagging Eval case where the User answers "yeah" to a leading question and no Observation is kept; one where an open question gets a story that is tagged.

## Acceptance criteria

- [ ] Pattern guesses carry valid Pattern Type and sign IDs; invalid ones are dropped to an open guess (tested and checked in the running app)
- [ ] A Pattern guess counts toward its Pattern's Exploration pacing
- [ ] Tagging's input contains no Curiosity guess (tested)
- [ ] The tagging prompt has the leading-question rule; Admin-edited prompts are kept and the deploy guide lists what to merge
- [ ] Docs updated
- [ ] Eval cases drafted; the owner is told which to run
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [ ] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments
