# 03 — Reflect and Act invitations move to the Director

Status: completed
Type: feature
Track: A
Blocked by: 01
Grill: Q1, Q8

## What to build

Today the "start Reflect" and "start Act" invitations are Journey invitation Curiosities that the Casual Planner asks. Curiosity rules hold them back: spacing, the per-Need treatment and the brush-off back-off. After issue 01, a Due Journey skips the Casual Planner, so the invitation must move.

The Director becomes the one starter for every stage:

- When the Due Journey is an unstarted Reflect or Act Journey and the message is an Opening, the Director picks that stage. Its Stage Planner's reply **opens with the invitation**, worded from the Admin-edited invitation lines ("want to look at what it means for you, now or another day?").
- The User's answer (now, a time, not now, no) is judged and applied as today. With "now", the planner goes straight into the first step.
- The Journey invitation Curiosity is retired. Code no longer writes one, the Casual Planner no longer sees or asks one, and its Curiosity-rule special cases are removed.
- Waiting invitation Curiosities: a migration closes them. Their Journeys stay unstarted Reflect or Act Journeys, which the Due Journey order (issue 01) already ranks next after carrying on.
- Only Journey rules apply now: never while struggling, the weekly cap, and the rests.

Update the Reflect and Act Stage Planner prompts and the Director prompt with `reload_prompt_unless_edited`.

## Acceptance criteria

- [x] Running-app test: a User with an unstarted Reflect Journey says "haha yeah". The Director picks Reflect and the reply opens with the invitation. "Now" starts Meaning in the same Conversation.
- [x] Running-app test: "another day" stores the time, "not now" is due from tomorrow, and a "no" rests it (issue 02 rules).
- [x] Running-app test: no Journey invitation Curiosity is written when a Formulation becomes Supported and relevant, or after a Reflection for an Act Tier User. The Journey is still made.
- [x] Migration test: waiting invitation Curiosities are closed, and their Journeys stay as they were.
- [x] Eval cases added for the Reflect and Act Stage Planners opening with the invitation. Not run.
- [x] `/run`: a worktree User with a Supported and relevant Formulation gets the invitation at an Opening and says "now".

## Blocked by

- 01

## Comments

### 10 Dec 2026: plan (started after issue 01 was merged, archived and torn down)

- **Journeys made, no Curiosity.** `JourneyInviter` becomes `StageJourneyMaker`: at Conversation end and on recognition it makes the Reflect Journey for each Supported and relevant Formulation (and the Act Journey after a Reflection, Act Tier), every step pending. No invitation Curiosity. The "ask once more" path goes: a rest ends (issue 02) and the unstarted Journey is due again.
- **An unstarted Reflect or Act Journey waits for its invitation.** The Director lists it and `due_journey` ranks it after carrying on (as issue 01 does for "invited"); it is now marked Due. `invited_ids` goes; code reads "not started" from the Journey.
- **The Stage Planner opens with the invitation.** For an unstarted Journey the Reflect and Act planners are told to open with it, worded from the Admin-edited `invitation_lines_start_reflect` / `invitation_lines_start_act` (both brought back: migration 0160 deleted them because nothing read them; issue says "Admin-edited invitation lines"), "ask once more" wording after a first "no", and the "pick a time" lines. A new form field `starts_now` says their latest message said yes to now, so the reply goes straight into the first step.
- **What is kept.** An invitation reply keeps a Journey ask on the first step (raised by Zeph, counts as a start for the weekly cap) and leaves it pending. A `starts_now` reply starts the step (in progress) as any step taken.
- **Journey judging.** An ask whose Journey is still a not-started Reflect or Act Journey is judged as a stage invitation: now / a time → started (time kept); "no" → rest (issue 02) or ended; a brush-off counts; "not now", a single brush-off or no answer → rests until tomorrow (User's local midnight), so it is due from tomorrow.
- **Recognition summary** offers Reflect when the Formulation's Reflect Journey is not started (and the active limit has room), and keeps that as the invitation ask.
- **Retired:** the Casual Planner's invitation handling, every Curiosity-rule special case for the aim, `list_journey_invitations`, `list_invitations_raised_since`. The enum value stays so old closed rows still read.
- **Migration:** close every invitation Curiosity still waiting or raised; Journeys untouched. Reload the Director, Reflect, Act, Casual Planner and Curiosity keeping prompts with `reload_prompt_unless_edited`.
- **Evals:** Reflect and Act Stage Planner cases that open with the invitation. Not run.

### 10 Dec 2026: built, tests and running-app evidence

**Decisions where the issue left room**

- **Admin-edited invitation lines.** The issue says the invitation is "worded from the Admin-edited invitation lines". `invitation_lines_start_reflect` and `invitation_lines_start_act` had been deleted on 9 Dec (migration 0160) because nothing read them, so they are back (seed, Platform Settings, Admin page). Prod's log of that deletion (read-only) shows they held exactly the seed lines, so nothing an Admin wrote is lost.
- **How the invitation is kept.** It is a Journey ask on the first step (raised by Zeph, `starts_journey` true, step left pending). Journey judging treats an ask on a Reflect or Act Journey still not started as its stage invitation. A Stage Planner form field `starts_now` (their latest message said yes to now) starts the first step in the same Conversation.
- **Answers.** Now / a time: started (time on the step). No: rests (issue 02, 7 days), a second ends it. Not now or no answer: rests until the start of the User's next day, then the scheduler (issue 02) makes it active and it is due again. A first brush-off only counts (a rest would let issue 02's scheduler reset the count every day, so two brush-offs could never add up); two rest it.
- **An invitation reply makes no Move**, so the invitation is its only question (found in /run: the planner's "Get curious" Move won over the invitation once).
- **Director holds the stage for the answer** ("not now", a time) so the planner can settle when; only a clear no or wanting to stop goes Casual. In /run the model still picked Casual for a bare "not now" twice; the outcome is right either way (judged "not now", rests until tomorrow).
- Journeys are made at Conversation end whether or not Curiosities work for the User (they are no longer Curiosities). Several Reflect Journeys may be made at once; the Due Journey order and the active limit pick which is invited.

**Checks:** full suite `uv run pytest -n 6`: 3276 passed, 1 failed (`test_drift`, an exact planner-call count now off by the invitation call; fixed, 9/9 in that file). ruff, ruff format, mypy (361 files) pass. Web: lint, format:check, typecheck, `PlatformSettingsForm` tests 53/53.

**Prod (read-only):** no invitation Curiosity and no Reflect or Act Journey exists (15 active Understand Journeys), so migration 0164 closes nothing and the friend loses nothing. Stored Casual, Reflect and Act prompts are at the seed hashes 0164 expects; the Director prompt is at the pre-0161 seed, which 0161 removes, so startup loads the new text.

**Running app** (worktree stack on a `make db-copy` of the main stack, real models, chat channel `load_test`: sends logged, not sent; Users run03_31..35 seeded by SQL: Reflect Tier (35 Act), a Formulation they recognised with 3 supporting Observations, Asia/Singapore):

- Migration 0164 applied on the copy; `invitation_lines_start_*` back; reloaded Director, Reflect and Act prompts carry the new text, the Casual prompt has no "Stage invitations" section.
- [AC3] First Conversation ended (times moved back): all five Formulations Supported and relevant, each got a Reflect Journey with every step pending; `journey_invitation` Curiosities for these Users: 0. User 35 (Act Tier) with its Reflect Journey ended with "What I see now" reached: at the next Conversation end an Act Journey was made, every step pending, still 0 Curiosities.
- [AC1] User 31, new Conversation, "haha yeah": Director listed "[1] … Reflect, step Meaning, active, not started yet: its first reply opens with the stage invitation, Due Journey …" and picked it: "First reply, Due Journey not started: open the stage invitation …". Reply: "Want to get into where it actually shows up for you? The people and moments where a no feels harder than it should. Now works, or another day if you'd rather leave it." Ask kept on Meaning (zeph, starts_journey true), steps pending. Then "yeah ok, let's do it now": planner `"starts_now": true`, reply "Pick one from the last week or two, a yes you wished you hadn't given. Who was it with…", Meaning `in_progress` in the same Conversation.
- [AC2] Users 32–34 invited at "haha yeah", then: 32 "not today, another day. maybe saturday 10am?" (Director held Reflect "to settle the Saturday slot"), 33 "not now", 34 "no, I'd rather not look at that". Judging shown "[1] Stage invitation: start Reflect …", answered time / not_now / no. Result: 32 Meaning in progress at 2026-12-12 02:00 UTC (Sat 10:00 SGT); 33 paused until 2026-12-10 16:00 UTC (midnight SGT), no_count 0, brush_offs 0; 34 paused no_count 1 until 7 days later. 33's rest moved into the past: the scheduler made it active and the Director listed it again as waiting for its invitation (that turn the Due slot went to a started Understand Journey the pattern pipeline had made for 33, carried on first per issue 01's order).
- Act invitation: User 35 "hey hey, what's up": Director "Due Journey Act not started yet, and their greeting is an Opening"; reply "…that habit of saying yes to everyone… Want to start on it now, or leave it for another day?"; ask on Choose a change, step pending.
- [AC6] = User 31 above.
- Admin Platform Settings (run-dashboard, Admin session): Journeys section shows "Invitation lines: start Reflect" and "start Act" with the seeded lines, no page errors.
- [AC4] Migration test `tests/test_invitations_move_migration.py`: waiting and raised invitation Curiosities closed, other Curiosities and the Journey unchanged; each prompt reloaded where unedited, an Admin's edit kept.
- [AC5] Eval cases added (Reflect and Act: opens with the invitation at an Opening; yes now goes straight in), with a `starts_now` check. **Not run** (Evals cost money).

### 10 Dec 2026: code review and fixes

`/code-review` against main (Standards and Spec in parallel). Fixed:

- A rest after "not now" read as a "no" to the rest of the code (`is_paused_by_no` was any pause without brush-offs), so it was out of reach and a User raising it themselves couldn't pick it up. `is_paused_by_no` now needs a recorded "no". The Director now shows any paused Journey as "resting, only if they raise it" (was "paused by brush-offs"), and its prompt line says so (same reload in 0164).
- The recognition summary offered Reflect past the weekly cap; `reflect_journey_to_offer` now checks it.
- The Understand Stage Planner keeps its own `JourneySteering`, as the others do.
- Shared `record_invitation_reply` in `stage_planner` instead of the same branch in the Reflect and Act planners; one `STAGE_INVITATIONS` map (what the stage asks, its lines); `ListedJourney.invited` renamed `awaits_invitation`, `AWAITS_INVITATION_NOTE`.
- Tests: the summary offer's rules (Tier, cap, room); a "not now" rest listed as resting but never Due; an invitation Brief makes no Move.

Kept as decided (not changed):

- A single brush-off to an invitation only counts; it isn't rested until tomorrow (issue 02's scheduler clears brush-offs when a rest ends, so two could never add up). The spec says answers are "applied as today"; this is the one difference, for that reason.
- Every Supported and relevant Formulation gets its Reflect Journey at once (before: one at a time, only with room). The Due Journey order and the active limit decide which is invited, so no more invitations go out.
- A Journey the User raises themselves still keeps the invitation ask as raised by Zeph (counts as a start). The Director's pick doesn't say who raised it; small.
- A Check-in carrying the invitation (GRILL Q8, Q4) is issue 05.

**After the fixes:** full suite `uv run pytest -n 6`: 3280 passed. ruff, ruff format, mypy pass. Running app (backend rebuilt, the stored Director prompt removed so the new seed loads): User 33 resting after "not now" (paused, no "no") says "actually, can we talk about that saying-yes-to-everyone thing? it happened again today"; the Director is shown "[1] … Reflect, step Meaning, resting, only if they raise it, not started yet: its first reply opens with the stage invitation." (before the fix it wasn't listed at all). It picked 33's started Understand Journey on the same pattern, which is Due.

### 10 Dec 2026: rebased onto issue 04

Issue 04 merged first with its own 0163 (overdue Journeys), so this migration is now **0164** (`Revises: 0163`) and the Director prompt's previous seed hash is issue 04's (`c412045a…`); the Casual, Reflect and Act hashes are unchanged. Conflicts kept both sides: `mark_due` marks overdue and no longer skips a Journey waiting for its invitation; Conversation end counts due Conversations (issue 04), then makes the Journeys due with no Curiosities gate; the Director prompt keeps issue 04's "Overdue" line next to the invitation line. Issue 04's `tests/seed_prompts_before_0163/` is kept (a folder move had swept it into `before_0164`).

**Checks:** full suite `uv run pytest -n 6`: 3302 passed, 1 failed (issue 04's migration test, the swept file), fixed: both migration test files 13/13. ruff, ruff format, mypy (384 files) pass.

**Running app on the rebased code** (fresh copy of the main stack's database at 0135, migrated 0136 → 0164 by the new image; the old backend container removed first, since `make db-copy` restarts it): Director prompt has the invitation and the Overdue text, `directions` has issue 04's columns, `invitation_lines_start_*` back, no "Kept the stored" warning. User 31: Reflect Journey made at Conversation end (0 invitation Curiosities); "haha yeah": "First reply of a new conversation is an Opening, and the Reflect Journey 1 is due: open with its stage invitation." → "…where this habit of saying yes to everyone actually shows up, the people and moments. Happy to start now, or leave it for a day…"; ask on Meaning (starts_journey); "yeah ok, let's do it now" → Meaning `in_progress`, reply goes into the step. User 33: invited at "haha yeah", "not now", Conversation ended → paused until 2026-12-10 16:00 UTC (midnight SGT), no_count 0.

## Completion

- Completed: 2026-12-10
- Commit: 8132f681 (merge into main; work in 6a60e570, e6205d56, e8660746)
