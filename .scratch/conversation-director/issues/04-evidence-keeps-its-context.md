# 04 — Evidence keeps its Conversation context

Status: ready-for-agent
Track: B
Blocked by: 02

PRD: "Evidence context". GRILL: Q4a. ADR-0045, ADR-0027.

## What to build

Every piece of Journey evidence is kept with the Conversation around it, so later steps don't miss things or make things up.

- Journey evidence (step outcomes today; Step Check evidence, Gap notes and Recognition points use it from issues 05, 06 and 07) stores:
  - the quote, word for word,
  - **the exchange around it**: the Zeph message it answered plus the messages just before and after, both sides, word for word, up to an Admin-set number (6 to start),
  - **a one-line note** on what it shows.
- It's stored as a copy, so it outlives Message Retention, like ADR-0027 quotes. It's removed by Delete My Data and Account Deletion.
- Conversation-end Journey judging writes it for each step outcome now. Every step shown evidence (Journey judging, Follow-up writing, Formulation calls) is shown quote + exchange + note, never the bare quote.
- Evidence from before this issue is marked "no context", and steps are told so.

## Acceptance criteria

- [ ] A step reached at Conversation end saves its quote with the exchange and note (Seam 1).
- [ ] The exchange is still there after Message Retention deletes the messages (test).
- [ ] Delete My Data and Account Deletion remove it (tests).
- [ ] Later calls are shown quote + exchange + note (test on what the scripted call received); old evidence shows "no context".
- [ ] The context size is a Platform Setting.
- [ ] `/run`: reach a Reflect step on the worktree stack; the saved outcome shows its exchange and note.

## Blocked by

- 02
