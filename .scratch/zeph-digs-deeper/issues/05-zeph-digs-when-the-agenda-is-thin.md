# 05 — Zeph digs when the Agenda is thin, and unmatched Patterns aim it

Status: ready-for-agent
Track: B (Agenda)
Blocked by: 04

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 54–57, 63–69, 71).

## What to build

When the Agenda has free places, Zeph still turns everyday chat toward the person, aimed at what it knows least about and at what keeps showing up unmatched.

- **ADR.** Add to issue 04's ADR (or a short follow-up ADR): free Agenda places take part-of-life aims and unmatched-Pattern aims; unmatched Patterns may aim questions (extends ADR-0024) but are never scored, shared or told to the User. Update `CONTEXT.md` and `docs/pattern-pipeline/README.md`.
- **Part-of-life aims.** After Pattern Explorations take their places, a free place gets an aim for the catalog Pattern Area (conflict, approval, control, achievement, relationships) with the fewest Observations for this User. The aim asks for a story about the User's part in something real (what happened, who was there, what they did, how it felt), taken from an opening in the chat, never by jumping topics.
- **Unmatched-Pattern aims.** A free place can take an unmatched Pattern, turned into an aim for a kind of situation, never a claim about the User ("chooses the hardest version" becomes "how they choose when there's an easy way and a hard way"). Answers go through normal tagging; Pattern keeping adds the stories as evidence to the unmatched Pattern.
- **Pacing and brush-offs.** Same pacing as Curiosities; never under "Be heard" or when the User is upset. A brush-off waits, then tries a different angle; repeated brush-offs rest the aim until a new story wakes it; "please don't ask" stops it for good. Directness numbers apply.
- **Admin view** shows each Agenda entry's kind of aim (noticed, suspected, part of life, unmatched).
- **Eval cases** (drafted, not run): a practical chat turned toward the person without a topic jump; an unmatched aim asked without hinting at the Pattern.

## Acceptance criteria

- [ ] The ADR covers part-of-life and unmatched aims; `CONTEXT.md` and the pattern-pipeline doc are updated
- [ ] A free Agenda place gets a part-of-life aim for the Pattern Area with the fewest Observations
- [ ] A free place can get an unmatched-Pattern aim worded as a kind of situation; the unmatched Pattern is never scored or shared
- [ ] Brush-off, rest, wake and "please don't ask" work for both kinds of aim
- [ ] In a `/run` chat about something practical, Zeph asks about the User's part in it at an opening
- [ ] Admins see each Agenda entry's kind of aim
- [ ] Eval cases drafted; the owner is told which to run
- [ ] Tests cover Agenda planning for free places, aim choice, and brush-off rules for these aims
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; and if `web/` changes, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`
- [ ] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments
