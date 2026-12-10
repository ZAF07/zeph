# 02 — No more waiting: rests and share limits

Status: ready-for-agent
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

- [ ] Rules tests: 2 brush-offs → rest with an end time, active again after it. First "no" → rest 7 days, then due again. Second "no" → ended and declined. "Not now" → due from tomorrow.
- [ ] Journey judging test: "I don't want to talk about my sister" during Explore is judged a "no".
- [ ] Migration test: `journey_pause_after_no_days` 30 → 7, and an Admin-edited value is kept. Journeys paused by brush-offs get an end time. The three share settings are removed.
- [ ] Rules test: ready to share ignores other Formulations' share times, reactions and Exploring count.
- [ ] Rules test: the weekly cap counts only starts. Carrying-on steps and Follow-ups don't count.
- [ ] Admin Platform Settings page no longer shows the three share settings (`/run`, screenshot).
- [ ] `/run`: a Journey brushed off twice rests, then shows as active once its rest time is shifted into the past (shift DB times, don't wait).

## Blocked by

None. Can start immediately.

## Comments
