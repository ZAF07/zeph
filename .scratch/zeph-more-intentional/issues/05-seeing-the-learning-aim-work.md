# 05 — Seeing the Learning Aim work

Status: ready-for-agent
Track: A
Blocked by: 01, 04

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 66–69). Decision 20 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037, ADR-0010, ADR-0018.

## What to build

The owner can see whether the Learning Aim works, without seeing any User's words.

- **Reply Plan shape** (for every User, no words): the aim's `from`, `status`, whether it changed this reply, whether it was brushed off, and counts of learned and missing. jsonb, no migration.
- **Conversation-end trace:** how many Curiosities were written from aims and how many aims were skipped as brushed off.
- **Trace page:** a "Learning aim" line, e.g. "Learning aim: from curiosity · learning · 1 learned, 2 missing", and the two Conversation-end counts. Read `web/design/README.md` in full first; change the reference file first, then build against it and pass the pixel test (ADR-0018; see the memory note on the pixel test hanging on Clerk probes).
- The Admin's own chats already show the whole aim in the Reply Plan response (ADR-0010); nothing to build for that.

## Acceptance criteria

- [ ] The Reply Plan shape holds the five aim facts, and no words, for a non-Admin User
- [ ] The Conversation-end trace holds the two counts
- [ ] The trace page shows the "Learning aim" line and the counts; Vitest covers it; the pixel test passes against the updated reference
- [ ] Checked in the running app (`/run`, run-dashboard): a chat with an aim, then the trace page shows the line
- [ ] pytest, ruff, ruff format, mypy, pnpm lint, format:check, typecheck and test pass

## Blocked by

- 01 (`.scratch/zeph-more-intentional/issues/01-a-learning-aim-held-across-a-conversation.md`)
- 04 (`.scratch/zeph-more-intentional/issues/04-what-is-learned-is-kept-and-never-asked-again.md`)
