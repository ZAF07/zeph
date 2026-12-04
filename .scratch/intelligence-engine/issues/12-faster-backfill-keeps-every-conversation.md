# 12 — Faster backfill that keeps every Conversation

Status: ready-for-agent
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

- [ ] Past Conversations get only Observations and Patterns; Formulations are written once, after a User's last one, then the share step
- [ ] All of a User's marked Conversations are done in one piece of work, oldest first; the tick doesn't run them itself
- [ ] A User's ended Conversations still wait until their backfill is done
- [ ] A Conversation whose Observations are already saved isn't sent to the Observation step again
- [ ] Migration 0137 marks again the processed Conversations with no Observation, and no other
- [ ] Checked in the running app
- [ ] Checks pass: `pytest`, `ruff`, `ruff format`, `mypy`

## Decisions

- 4 Dec 2026 (owner): do all three speed-ups and keep every Conversation; work on `main`.
- Known gap: a Conversation cut off after its Observations were saved but before the Pattern step keeps its Observations unlinked; later Pattern calls are shown earlier Observations close in meaning, so they can still be linked.

## Comments
