# 02 — No more waiting: rests and share limits

Status: completed
Type: feature
Track: B
Blocked by: —
Grill: Q5, Q6 (share limits), Q10 (cap)

## What to build

These rule changes remove every "wait for the User" and every share limit.

**Rests instead of waits (Q5):**

- **2 brush-offs** on a step rest the Journey for `journey_nudge_wait_days` (3 in prod). It no longer waits "until the User raises it". After the rest it is active and can be due again. Rename the setting if the nudge's name no longer fits (the nudge itself is retired in issue 06); keep the Admin-set value.
- **A first "no"** rests it for `journey_pause_after_no_days`, then it can be due again, and Zeph raises it itself through the normal start path. The new default is **7 days** (down from 30). The migration changes the stored value only when it is still 30.
- **A second clear "no"** ends it, and only the fact that it was declined is kept (as today).
- **"Not now"** is due again from tomorrow (as today).
- **During Explore**, a clear "I don't want to talk about X" about the Journey's topic is judged as a "no" for that Journey.
- Existing Journeys paused by brush-offs with no end time get one when this ships: the pause time plus the rest.

**Share limits removed (Q6):** drop `formulation_share_gap_days` (7), `formulation_next_share_days` (14) and `formulations_exploring_at_once` (1) from the ready-to-share rule and from Platform Settings and the Admin page. A Formulation is ready to share when it is Hypothesised, its Knowledge Version is still published, 2 or more Observations support it, and no contradicting Observation is newer than the newest supporting one.

**The weekly cap counts only starts (Q10):** `journey_asks_per_week` counts only a Journey Zeph started on its own: an Understand Explore started, or a Reflect or Act invitation raised. Carrying on a started Journey no longer counts.

## Acceptance criteria

- [x] Rules tests: 2 brush-offs → rest with an end time, active again after it. First "no" → rest 7 days, then due again. Second "no" → ended and declined. "Not now" → due from tomorrow.
- [x] Journey judging test: "I don't want to talk about my sister" during Explore is judged a "no".
- [x] Migration test: `journey_pause_after_no_days` 30 → 7, and an Admin-edited value is kept. Journeys paused by brush-offs get an end time. The three share settings are removed.
- [x] Rules test: ready to share ignores other Formulations' share times, reactions and Exploring count.
- [x] Rules test: the weekly cap counts only starts. Carrying-on steps and Follow-ups don't count.
- [x] Admin Platform Settings page no longer shows the three share settings (`/run`, screenshot).
- [x] `/run`: a Journey brushed off twice rests, then shows as active once its rest time is shifted into the past (shift DB times, don't wait).

## Blocked by

None. Can start immediately.

## Comments

### 10 Dec 2026: built and checked

**What changed**
- Rests: `apply_brush_off` rests a Journey `journey_rest_after_brush_offs_days` (renamed from `journey_nudge_wait_days`, value kept); a first "no" rests it `journey_pause_after_no_days` (7). Each scheduler tick runs `JourneyStore.end_rests_over`, one update that makes every Journey whose rest is over active again (brush-offs cleared, "no" count kept). `plan_invitation` invites an unstarted Reflect or Act Journey again once its rest is over ("ask once more" after a "no"), only while the active limit has room. A started one is carried on instead (issue 01's Due Journey picks it up).
- Explore is now kept as a Journey ask, so Journey judging reads it. There, only a "no" or a time applies. A brush-off at quiet Explore means nothing. The judging prompt says so (reloaded with `reload_prompt_unless_edited`).
- Weekly cap: `JourneyAsk.starts_journey` (new column) is set by `ask_for` when Zeph raises a step of a Journey not started. The cap counts those plus invitations raised. Carrying on, nudges, User-raised steps and Follow-ups don't count.
- Share limits: `ready_to_share` no longer reads other Formulations. The three settings are gone from the seed, `platform_settings.py`, the Admin page and the database (values logged first).
- Migration 0162 (renumbered after issue 01 took 0161); docs: `CONTEXT.md` (Journey, Formulation, Journey nudge) and `docs/message-pipeline/README.md` (new "Journey rests ending" section).

**Decisions not spelled out in the issue**
- GRILL Q5 says a first "no" is followed by Zeph raising it "through the normal start path". For a started Journey that is carrying it on, not a new "ask once more" invitation. For an unstarted Reflect or Act Journey it is the invitation asked once more. Issue 03 moves invitations to the Director.
- A time agreed at Explore after a drift ask is still kept (the code review caught that the first version dropped it).

**Checks**
- `uv run pytest`: 3236 passed. `ruff check`, `ruff format --check`, `mypy src`: clean. `pnpm lint`, `format:check`, `typecheck`: clean. `pnpm test`: 940 passed.
- `/code-review` (Standards and Spec). Fixed: stale docstrings, a redundant check in the cap count, the Explore time answer, re-invites ignoring the active limit. Left as is: a Journey that Conversation-end judging read before a tick and saved after it can go back to paused with a past end time. The next tick ends it again (documented in the pipeline README).

**Running-app evidence (worktree stack, ports 3020/8020, real models, load-test chat channel)**
1. Rests (criteria 1 and 7):
   - Two Journeys were made through the real rules and Postgres adapter in the backend container. One was brushed off twice: `paused, brush_offs 2, pause_until = paused_at + 3 days`. One got a first "no": `paused, no_count 1, pause_until = +7 days`.
   - One tick later both were still paused. After `pause_until` was shifted 1 minute into the past, the next tick made both `active`, with brush-offs 0, rest times cleared and `no_count` 1 kept.
   - Second "no" ends it, and "not now" is due from tomorrow: checked by the running-app tests `test_a_first_no_to_the_invitation_rests_it_7_days_then_zeph_asks_again`, `test_a_first_no_at_a_step_rests_it_then_a_second_no_ends_it` and the existing "not now" test. They were not run live.
2. Explore "no" (criterion 2), with the real model end to end:
   - A seeded User (Formulation about someone they count on pulling back, its Understand Journey at Explore) chatted through the webhook. The live Understanding read them as struggling, so the replies stayed Casual, as they should.
   - The Explore ask was then recorded on Zeph's last reply ("What's it like when you see her name pop up now?") with `ask_for`, the way the Understand planner does: `raised_by zeph, starts_journey true`.
   - The User sent "honestly I don't want to talk about my sister. can we drop it". The Conversation's times were shifted past the quiet gap, and the scheduler ran Conversation end.
   - The real `journey_judging` call answered `"no"`. Its reasoning quotes the new Explore rule. The Journey became `paused, no_count 1, pause_until = +7 days`. After shifting the rest into the past, the tick made it `active` with `no_count` 1.
   - Caveat: the Director did not pick Explore on its own, so the Explore ask was recorded by hand. Making Zeph lead at an Opening is issue 01.
3. Migration (criterion 3), on the stack's database:
   - Downgraded to the revision before it and stored `journey_pause_after_no_days` 30, `journey_nudge_wait_days` 4, the three share limits, and a Journey paused by brush-offs with no end time. Then upgraded.
   - Result: 30 became 7. The key was renamed to `journey_rest_after_brush_offs_days`, keeping 4. The paused Journey got `pause_until = paused_at + 4 days`. The three share limits were deleted, and "Deleting the retired setting … it held" was logged for each. The `starts_journey` column exists.
   - The judging prompt was kept, with the expected warning, because the stored text was already the new seed.
   - Keeping an Admin's own `journey_pause_after_no_days` is in `test_an_admins_pause_after_no_is_kept`.
4. Share readiness (criterion 4), live data:
   - The User has another Formulation that is Exploring, shared 1 hour ago, with no reaction. Under the old rules that would block any share for 7 days.
   - `formulation_ready_to_share` on the Hypothesised one, with 5 supporting Observations, returned `True`.
5. Weekly cap (criterion 5), live data:
   - Carrying on the started Journey in a new Conversation kept an ask with `starts_journey false`.
   - Asks `[(zeph, True), (zeph, False)]` count as 1, so the cap of 3 is not reached.
   - Follow-ups set `starts_journey` false (`raised_by follow_up`), covered by the cap rules tests.
6. Admin page (criterion 6):
   - `/admin/settings` as an Admin, all groups expanded. "Days a Journey rests after a first no" = 7 and "Days a Journey rests after two brush-offs" = 3.
   - "Most Formulations being explored at once", "Days between shared Formulations", "Days before sharing the next Formulation without a reaction" and the old "Days before a nudge on a paused Journey" are not shown (0 matches). No page errors.
   - The Formulations group goes from "Most open Formulations per User" straight to "Most Move Outcomes per Understanding" (screenshot checked).

Evals: no Eval case added or run (the issue asks for none).


## Completion

- Completed: 2026-12-10
- Commit: a7bf53f3 (merge "Merge zeph-leads-journeys issue 02: Journeys rest instead of waiting, no share limits, the weekly cap counts only starts")
