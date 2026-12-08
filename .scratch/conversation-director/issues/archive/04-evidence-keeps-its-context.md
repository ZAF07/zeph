# 04 — Evidence keeps its Conversation context

Status: completed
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

- [x] A step reached at Conversation end saves its quote with the exchange and note (Seam 1).
- [x] The exchange is still there after Message Retention deletes the messages (test).
- [x] Delete My Data and Account Deletion remove it (tests).
- [x] Later calls are shown quote + exchange + note (test on what the scripted call received); old evidence shows "no context".
- [x] The context size is a Platform Setting.
- [x] `/run`: reach a Reflect step on the worktree stack; the saved outcome shows its exchange and note.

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

### Running-app evidence (`/run`, 8 Dec 2026, worktree stack on ports 3020/8020)

- *Migration on real data:* `make db-copy` copied the main stack's database (at 0135); the backend migrated it to the new head with no error and no "Kept the stored" warning: `journey_steps.outcome_context` added, `journey_evidence_context_messages` = 6, and `journey_judging_prompt` (now asks for `note`) and `journey_follow_up_prompt` (now explains "no context") reloaded. Repeated after the rebase onto issues 01 and 03 (migration renumbered 0150 → 0152): a fresh copy migrated cleanly to 0152.
- *A step reached at Conversation end saves quote, exchange and note (criteria 1 and 6):* for the copied real User, seeded a Reflect Journey with Meaning in progress and an ended Conversation (8 messages) where Zeph asked the Meaning question. The running backend's scheduler ended and processed it with the real models (Day Summary, Life Threads, Life Map, Observations, Curiosities, then `journey_judging`). Meaning was reached with outcome "I guess I'm scared they'll be disappointed in me", note "says what saying yes means for them: fear of disappointing others, after naming Dave at work and their mum", and a 6-message exchange word for word: the question it answered ("what feels different with them?") and the quote, then the message after and the three before, each with direction and time.
- *Survives Message Retention (criterion 2):* shifted that Conversation's message times 400 days back (retention 30); the scheduler deleted all 8 messages; the step still held its quote, 6-message exchange and note.
- *Delete My Data and Account Deletion (criterion 3):* gave the signed-in run-check User a reached step with context; `DELETE /api/me/data` with their own sign-in → 204, their steps 0 and the account kept; seeded again, `DELETE /api/me` → 204, the User, their Journeys and the step gone.
- *Later calls get quote + exchange + note (criterion 4):* in the backend container, `describe_follow_up` built from the stored Journey (real repositories) for the next step listed "What they said at earlier steps, in their own words, each with what it shows and the exchange it was said in:" with the Meaning quote, its note and all 6 exchange lines. ("No context" for old evidence and What I see now are covered by Seam 1 tests on what the scripted call received.)
- *Platform Setting (criterion 5):* signed in as Admin with Playwright on Admin → Platform settings: the Journeys group shows "Messages kept around Journey evidence" = 6 with its hint; saved 7, reloaded, 7 kept; set back to 6; no page errors.
- *Checks:* `ruff check`, `ruff format --check`, `mypy src` pass; `pytest` 2991 passed after rebasing on `origin/main`; web `pnpm lint`, `format:check`, `typecheck` pass and `pnpm test` 932 passed (one run before the rebase had one failure under heavy machine load; the rerun and the run after rebase passed in full).
- *Cost:* the run made real model calls on the copied data, mostly the one-time Intelligence backfill of its 29 old Conversations (about 28 Observation, 24 Pattern and 15 Formulation calls, cheap model), plus one Conversation end.


## Completion

- Completed: 2026-12-08
- Commit: aa7e44a3 (merged to main by fast-forward and pushed, 8 Dec 2026). Work commits: 630ddb31 "Journey evidence keeps its Conversation context (conversation-director issue 04)", bbef653b "Code review fixes: the exchange always keeps the question answered; shared evidence heading", d4f9794a "Rebase onto issues 01 and 03: renumber the evidence context migration to 0152", aa7e44a3 "Issue 04 done: evidence, archive, CONTEXT built note".
