# 11 — One-time backfill on deploy: Zeph learns from past Conversations and is ready to reach out

Status: completed
Track: A
Blocked by: none

## Parent

`.scratch/intelligence-engine/PRD.md` (user story 11: "I want Zeph to reach out first when it has something worth reflecting on").

## What to build

On the first start after this deploy, Zeph runs the Intelligence Engine **once** over every User's past Conversations, so it doesn't wait for new chats to become proactive. After that it never runs again; the normal Conversation-end flow carries on as today.

Prod has been live under 30 days, so every Conversation's messages are still there (Message Retention hasn't deleted any).

**Per User:**

1. Take their Conversations that were already processed before the backfill started, **oldest first**.
2. For each one, run only: **Observations → Patterns → Formulations** (same keepers as `PostConversationProcessor`, same rules, same cap of 3 Formulation calls per Conversation). Skip Formulations when a Conversation gave no new Observations, as today.
3. Do **not** run the Day Summary, Memory Items, Life Threads, the Curiosity keeping call, Move Outcomes or the Portrait: those already ran when each Conversation really ended. Running them again would duplicate Curiosities about old things and judge old reactions twice.
4. After the User's last Conversation, run the code-only Formulation Curiosity step once (`plan_formulation_curiosities`, no model call), while the Curiosities Feature works for them. A Formulation that is ready to share gets a Share Curiosity, which the next Check-in can send.

**Runs once:**

- Prod ssh is read-only, so nothing is run by hand. Migration 0136 (plain SQL, no model calls) sets `conversations.awaits_intelligence_backfill` on every Conversation already processed. A Conversation ended later is never marked, so it runs only once.
- Each 60-second tick, before the normal Conversation ends, backfills each User's oldest marked Conversation and clears its mark (`IntelligenceBackfill.run_next`). With no mark left it does nothing.
- The mark is cleared before the model calls, as with `processed_at`, so a restart never writes an Observation twice (a Conversation cut off mid-way by a restart loses its backfill).
- One backend process runs the tick (ADR 0032), so no lock is needed.

## Acceptance criteria

- [x] On first start, every User's processed Conversations go through Observations → Patterns → Formulations, oldest first; nothing else at Conversation end is re-run
  - Evidence: running app (worktree stack, copy of the main database, 4 Dec 2026): migration 0136 marked 28 of 28 processed Conversations; 3 kept marked for cost. Model Call Log, one Conversation per tick, oldest first: 12:22 observations, patterns; 12:23 observations, patterns; 12:25 observations, patterns, formulations. No other step ran; no errors in the backend log. Test: `test_past_conversations_are_learned_from_oldest_first_and_make_a_pattern` (call order holds only these steps).
- [x] A Pattern can form across two past Conversations (one new Observation plus an earlier one), as in the normal flow
  - Evidence: running app: 26 Observations and the Pattern "Going out and doing the running first" (Emerging, 2 evidence links). The Formulation call answered `{"formulation": null}` (no knowledge entry fit), which the rules allow. Same test as above.
- [x] After the backfill, a User with a ready Formulation has a Share Curiosity waiting, linked to the Formulation and its knowledge version
  - Evidence: running app: a seeded ready Formulation on that Pattern plus one more marked Conversation; after its tick, a `share_formulation` Curiosity, `waiting`, with a knowledge version. Test: `test_a_ready_formulation_gets_a_share_curiosity_once_the_backfill_ends` (none after the first of two, one after the last).
- [x] A second start does not run it again (mark stored)
  - Evidence: only migration 0136 sets the mark; with none left the tick makes no model call (`test_past_conversations_are_learned_from_oldest_first_and_make_a_pattern`, last tick: no calls). Migration test: `test_the_migration_marks_only_the_conversations_already_processed`.
- [x] A restart mid-way finishes the rest without duplicating any Observation
  - Evidence: the mark is cleared per Conversation before its model calls (`IntelligenceBackfill._backfill`); the rest stay marked in Postgres and the next tick takes them.
- [x] Check-ins and Conversation ends keep running while it works
  - Evidence: the tick still runs Check-ins, Portrait rewrites, Message Retention after the backfill step. A User's new Conversation end waits until their backfill is done: `test_a_new_conversation_end_waits_until_the_users_backfill_is_done` (fails with the wait removed); running app: 0 unprocessed Conversations after.
- [x] Verified in the running app on a copy of the main stack's database, Model Call Log showing the steps per Conversation
  - Evidence: above.
- [x] Checks pass: `pytest`, `ruff`, `ruff format`, `mypy`
  - Evidence: after the review fixes: ruff, ruff format (496 files), mypy (296 files) clean; `pytest` 2463 passed.

## Decisions

- 4 Dec 2026 (owner): backfill only. Issue 08 (Check-ins rarely pick a Share Curiosity) stays separate.
- 4 Dec 2026 (owner): oldest first per Conversation; runs once, started by the backend itself, guarded by a stored mark; ends with the code-only share step.
- A Conversation that ends while the backfill is still working for the same User could add Observations out of order. Built: that User's normal Conversation end waits until their backfill is done.
- Built on the tick, not on its own thread: simpler, keeps order with normal Conversation ends, no lock. The tick is longer while the backfill runs.

## Notes

- Code: `core/post_conversation.py` (`PostConversationProcessor.process`, `_keep_observations`, `_keep_patterns`, `_keep_formulations`), `core/formulation_curiosities.py` (`plan_formulation_curiosities`), `core/curiosities.py` (`CuriosityKeeper.keep_from`).
- Knowledge: `prestart.py` publishes the 40 approved items on every start, before the app serves, so the backfill finds them.
- Costs money: real model calls for every past Conversation (Observations, Patterns, up to 3 Formulation calls each).

## Comments

- 4 Dec 2026 (implementation): migration 0136, `core/intelligence_backfill.py`, `PostConversationProcessor.learn_from` (shared by the normal flow and the backfill), `ScheduledWork.tick`, three Conversation repository methods, `docs/developer/how-work-runs.md`. Not committed.
- **Prod, what to expect** (read-only select, 4 Dec 2026): 3 Users with 74, 35 and 16 Conversations (125), all messages kept (oldest 11 Nov). One Conversation per User per tick, so about 74 ticks: roughly 1.5 to 3 hours. Until a User's backfill is done, their new Conversation ends wait (no Day Summary or Memory Items for those yet); replies and Check-ins carry on. Cost: about 125 Observation calls, a Pattern call for each Conversation with Observations, up to 3 Formulation calls each.
- Whether Zeph then reaches out by Check-in still depends on issue 08.
- Code review (two reviewers). Fixed: a failure on a User's last marked Conversation (snapshot or message load) skipped their share step for good; now it is planned for every User whose last mark was cleared (test `test_a_share_is_planned_even_when_the_last_conversation_fails_to_backfill`, red before the fix). Also: `run_next` returns the Users still waiting (one query per tick), one `wait_before_asking_again` helper shared with the Curiosity step, `FormulationFollowUp` injected. Kept: the backfill's model calls use the `conversation_end` trace kind (a new kind would need Dashboard changes); the share step calls `FormulationFollowUp.follow_up` with no reactions, which also counts an ignored Formulation Check-in as a brush-off, as the normal flow does.
- Commit: 65be134c (merge "Merge branch 'worktree-intelligence-11-backfill': one-time Intelligence backfill over past Conversations on deploy (intelligence-engine issue 11)"); work in 22d02521 "Intelligence engine issue 11: one-time backfill runs Observations, Patterns and Formulations over past Conversations, then plans the share", review fixes d3133455 "Intelligence engine issue 11: review fixes (share planned even when a User's last Conversation fails to backfill; run_next returns the Users still waiting; shared wait-again helper)", close-out 9c4f2fdb "Intelligence engine issue 11: evidence, criteria ticked, issue archived"
