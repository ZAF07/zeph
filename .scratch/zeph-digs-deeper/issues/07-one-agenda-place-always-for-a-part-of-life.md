# 07 — One Agenda place is always kept for a part of life

Status: in-progress
Track: B (Agenda)
Blocked by: 05

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 54–57). Follows issue 05 (`archive/05-zeph-digs-when-the-agenda-is-thin.md`, ADR-0035).

## Why

Issue 05 gave part-of-life aims only to Agenda places Patterns leave free. With the starting Agenda size of 3, a User with three noticed or suspected Patterns (the owner on prod) never gets one, so Zeph stops turning everyday chat toward them and only asks about what its Patterns already cover. The owner decided (1 Dec 2026) that one place is always kept for a part of life, so Zeph keeps getting to know the User while it discovers Patterns.

## What to build

- **One kept place.** Besides the Admin-set Agenda size, one more place always goes to a part-of-life aim: the part of life with the fewest Observations for this User (ties by area order), as issue 05 picks it. Patterns keep their places as before. Unmatched Patterns and the other parts of life still take only places Patterns leave free within the Agenda size.
- If every part of life is resting or stopped, the kept place stays empty.
- Pacing, brush-off, rest, wake, stop and directness rules are unchanged; Zeph still asks at most the Admin-set number of Curiosities per Conversation.
- **Docs:** amend ADR-0035; update `CONTEXT.md` (Agenda), `docs/pattern-pipeline/README.md` and the Admin hint for "Explorations on the Agenda".

## Acceptance criteria

- [ ] With the Agenda size filled by Patterns, a part-of-life aim still gets a place and an aimed Curiosity
- [ ] The kept place goes to the part of life with the fewest Observations; free places within the Agenda size go to unmatched Patterns, then the other parts of life
- [ ] Patterns keep every place they had before
- [ ] ADR-0035, `CONTEXT.md`, the pattern-pipeline doc and the Admin hint are updated
- [ ] Tests cover the kept place in Agenda planning
- [ ] In a `/run` check, a User whose Agenda size is filled by Patterns gets a part-of-life aim at Conversation end
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [ ] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments
