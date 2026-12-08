# 04 — Evidence keeps its Conversation context

Status: in-progress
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

## Comments

### Decisions (8 Dec 2026)

- **Where it lives:** `journey_steps.outcome_context` (JSON: `note` and `exchange`, each line its direction, text and time), migration 0152. A copy on the step, so Message Retention can't touch it, and it goes with the step on Delete My Data and Account Deletion. `EvidenceContext` / `ExchangeMessage` in `core/models.py` and `core/journey_evidence.py` are the shared shape issues 05 to 07 reuse for Step Check evidence, Gap notes and Recognition points.
- **The exchange:** the User's latest message holding the quote and the Zeph message it answered, with the ones in between, always kept (when those are more than the size, the in-between ones nearest the quote stay). Then one after, one before, in turn, up to "Messages kept around Journey evidence" (`journey_evidence_context_messages`, 6, Admin-set 1 to 20, on the Platform Settings page's Journeys group).
- **The note:** the judging call now gives `note` with an outcome (prompt reloaded where unedited). A missing note keeps the evidence with no note line, rather than losing the outcome.
- **No context:** an outcome with no saved context is shown `"quote" (no context: kept before the exchange around it was saved)`. The Follow-up prompt is told what that means; the Reflect and Act step text is self-explaining. (The 0149 reset wiped Journeys, so no such outcome exists in prod today; the mark is for safety.)
- **Shown with context:** the Follow-up message's earlier steps, What I see now's earlier steps, and Pick a practice's Reflection and Origins. Journey judging is shown no earlier evidence today, and Formulation calls read Observations, not Journey evidence, so both are unchanged.
- **Left out (code review, spec axis):** the Change Plan's goal and tries are still shown as plain quotes, and tries before the last keep no context. They are Change Plan records (shown on Home), not step outcomes; giving them context means changing `change_plans`, which this issue doesn't ask for. Worth a look in issue 09 (Act Stage Planner).
- **Left out (code review, standards axis):** bundling quote + context into one `Evidence` type. Wait until issues 05 to 07 add their evidence, then decide on the real uses.
