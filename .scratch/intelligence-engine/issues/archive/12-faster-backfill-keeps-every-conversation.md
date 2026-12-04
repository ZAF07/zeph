# 12 — Faster backfill that keeps every Conversation

Status: completed
Track: A
Blocked by: none

## Parent

`.scratch/intelligence-engine/issues/archive/11-one-time-backfill-on-deploy.md`. On prod (4 Dec 2026, 13:27 UTC) the backfill did one Conversation per User per tick, one User after another, with a 60-second wait between ticks; Formulation calls (about 36 s each, up to 3 per Conversation) took about 60% of the time. Estimate for the User with 74 Conversations: 6 to 8 hours, with their new Conversation ends held all that time.

## What to build

1. **Formulations once, at the end.** Each past Conversation gets Observations and Patterns only. When a User's last marked Conversation is done, their Formulations are written once from all the evidence, with no per-Conversation cap (`FormulationKeeper.keep_all_for`), then their Formulation Curiosities are planned.
2. **Users side by side, straight through.** The tick queues one piece of work per User still awaiting the backfill (`backfill:<User ID>` on the User work queue), which runs through all their marked Conversations, oldest first, with no wait between them. The tick isn't held up. A User already queued isn't queued again.
3. **No Conversation lost.** The mark is cleared after a Conversation's work, not before. A Conversation done again after a restart skips the Observation step when its Observations are already saved. The last Conversation's mark is cleared only after the Formulations and the share step.
4. **Migration 0137** marks again every processed Conversation with no Observation from its messages. It catches the Conversations the deployed version cut off on the redeploy. One that really had nothing meaningful gets one cheap Observation call again and nothing is duplicated.

## Acceptance criteria

- [x] Past Conversations get only Observations and Patterns; Formulations are written once, after a User's last one, then the share step
  - Evidence: running app (run-only copy of main at 84369af2, copy of the main database, 4 Dec 2026): Model Call Log 13:48:33 observations, 13:48:50 patterns, 13:48:52 observations, 13:48:54 observations, 13:49:46 patterns, 13:50:02 formulations (one, at the end); then 1 Formulation and 1 Share Curiosity. Test: `test_past_conversations_get_observations_and_patterns_then_formulations_once` (exact call order).
- [x] All of a User's marked Conversations are done in one piece of work, oldest first; the tick doesn't run them itself
  - Evidence: running app: 4 marked Conversations done between 13:48:33 and 13:50:46, back to back with no 60-second wait. One tick runs them all in the tests (User work queue, `backfill:<User ID>`).
- [x] A User's ended Conversations still wait until their backfill is done
  - Evidence: `test_a_new_conversation_end_waits_until_the_users_backfill_is_done` (backfill work held: the new Conversation stays unprocessed; once run, Observations are oldest first and it is processed).
- [x] A Conversation whose Observations are already saved isn't sent to the Observation step again
  - Evidence: running app: of the 4 marked, the one with saved Observations got no Observation call (3 calls for 4). Test: `test_a_conversation_with_saved_observations_is_not_sent_to_the_observation_step` (fails with the skip removed).
- [x] Migration 0137 marks again the processed Conversations with no Observation, and no other
  - Evidence: running app: at 0136, the 3 oldest unmarked as if done, 2 of them given Observations; after 0137 only the third (no Observation) was marked again. Test: `test_migration_0137_marks_again_only_processed_conversations_with_no_observation`.
- [x] Checked in the running app
  - Evidence: above; no errors in the backend log.
- [x] Checks pass: `pytest`, `ruff`, `ruff format`, `mypy`
  - Evidence: ruff, ruff format (497 files), mypy (297 files) clean; `pytest` 2465 passed.

## Decisions

- 4 Dec 2026 (owner): do all three speed-ups and keep every Conversation; work on `main`.
- Known gap: a Conversation cut off after its Observations were saved but before the Pattern step keeps its Observations unlinked; later Pattern calls are shown earlier Observations close in meaning, so they can still be linked.

## Comments

- 4 Dec 2026 (implementation): `core/intelligence_backfill.py` rewritten (`start` queues one piece of work per User; Formulations once at the end; marks cleared after the work), `FormulationKeeper.keep_all_for`, `PostConversationProcessor.learn_observations_and_patterns`, `ObservationRepository.exist_for_conversation`, `ConversationRepository.list_to_backfill`, migration 0137, `docs/developer/how-work-runs.md`. Run-only check used a detached worktree of main with the webhook off, so the main stack and its bot were untouched.
- **Prod, what to expect after the redeploy:** about 30 to 50 seconds per Conversation per User, Users side by side; the User with about 66 left should finish in roughly 45 minutes, plus their Formulation calls at the end. A User's last Conversation can make many Formulation calls at once (no cap), one per Pattern that needs one.
- Backfill work holds one User work queue thread per User for its length (3 of 50 on prod).
- Commit: 84369af2 "Intelligence engine issue 12: faster backfill (Formulations once at the end, Users side by side, no wait) that keeps every Conversation (mark cleared after the work; migration 0137 marks again the ones cut off)" (on main, no branch), close-out 49ac9866 "Intelligence engine issue 12: evidence, criteria ticked, issue archived"
