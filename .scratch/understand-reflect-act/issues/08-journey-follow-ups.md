# 08 — Journey Follow-ups: sent at the exact time agreed, apart from Check-ins

Status: in-progress
Track: B
Blocked by: 06

## Parent

`../PRD.md`: "Journey Follow-ups"; user stories 21, 61, 64–70. `../GRILL.md`: D18.

## What to build

- A **separate scheduled job**, not part of the Check-in decision, that sends a Journey Follow-up when a Journey Step's scheduled time (stored by issue 06, in the User's time zone) has come.
- The message is written by a model call that knows the step, its goal and what was agreed ("you said Thursday 7pm we'd look at where the re-checking started"). New prompt and model setting; Model Call Log step.
- **Rules** (plain code, tested exhaustively):
  - first in priority; not counted in Check-in limits;
  - ignores Quiet Hours (they chose the time);
  - still sent when the Check-ins Feature is off for the User;
  - **held during a Check-in Pause**; in the User's next Conversation the Reply Plan is told to ask for a new time;
  - **mid-Conversation**: woven into the reply instead of a separate message (same mechanism as Woven-in Check-ins);
  - needs a Telegram Connection; a send Telegram refuses is retried as Check-ins are; sent once only;
  - a User's reply within the reply window counts as the reply to it.
- **The Check-in decision** is shown the Follow-ups sent recently and what each covered, never repeats them, and is **skipped** when a Follow-up went out within an Admin-set window (setting, e.g. 24 hours). The skip shows in the Check-in Log with its reason.
- **Changing a time**: a User asking to move a Follow-up ("make it Friday instead") updates the step's time (judged at Conversation end or by the Reply Plan, whichever 06 set up for "pick a time"; reuse it).

## Acceptance criteria

- [ ] At the scheduled time the Follow-up is sent, even inside Quiet Hours and with Check-ins off (webhook/scheduler test with the fake clock)
- [ ] During a Check-in Pause it is held, and the next Conversation's Reply Plan is told to ask for a new time (test)
- [ ] Mid-Conversation it is woven into the reply, not sent separately (test)
- [ ] A regular Check-in due within the window after a Follow-up is skipped with a logged reason; outside the window, its decision input lists the Follow-up and it doesn't ask about the same thing (tests)
- [ ] A moved time is stored and the Follow-up goes at the new time (test)
- [ ] `/run`: agree a time in chat, shift it into the past in the DB, and the Follow-up arrives through the worktree's chat channel (see memory: use `CHAT_CHANNEL_ADAPTER=load_test` in worktrees); the Check-in Log shows the next Check-in skipped
- [ ] All checks pass (paste output)

## Notes

- Code pointers: `adapters/scheduler.py`, `core/check_in_decision.py`, `core/check_ins.py`, `core/woven_check_ins.py`, `core/check_in_schedule.py`.
- Docs: CONTEXT.md (Journey Follow-up: built; Check-in: mention the skip window), `docs/message-pipeline/README.md`.

## Comments

### Plan (6 Dec 2026, agent on branch `ura-08-journey-follow-ups`)

- **Own table, not Check-ins.** `journey_follow_ups` (user, step (set null if the step goes), what it covered, message, sent at, woven in, the Conversation it was woven into or replied in, replied at). Keeping them out of `check_ins` keeps them out of every Check-in count (ignored in a row, Curiosity Check-ins, last sent, the User's Check-ins page). User Memory: removed by Delete My Data with the Journeys.
- **Two new step columns.** `follow_up_held` (the time came during a Check-in Pause) and `follow_up_retry_at` (Telegram refused it; try again in 15 minutes, like Check-ins).
- **Rules (plain code):** which step is due a Follow-up (active Journey, stage in Tier, next step wired, time come, not held, retry time passed); what to do: Check-in Pause → hold (pause wins); no Telegram → wait; mid-Conversation → wait to be woven in; else send. Quiet Hours, the Check-ins Feature and the User's own Check-ins switch are not looked at.
- **Job:** `JourneyFollowUps.send_due` runs on each tick *before* Check-ins (first in priority). Model call (new prompt, model, thinking settings, Model Call Log step `journey_follow_up`, trace kind `journey_follow_up`) writes the message from the step, its goal, the agreed time, the possible reason and earlier step outcomes. Saved first (guarded on the step's time as read, so never sent twice), then sent; blocked → row removed; refused → taken back, retry in 15 minutes.
- **Reply:** a new Conversation within the reply window starts with the Follow-up's message (as Check-ins do), marks it replied and records a Journey ask (raised by `follow_up`) so Conversation-end judging judges the step.
- **Mid-Conversation:** steering already shows a step whose time came first, marked so. If the Reply Plan takes it, that is the woven-in Follow-up (a row with `woven_in`); if not, it waits and goes on its own once the Conversation goes quiet (same as Woven-in Check-ins).
- **Held during a pause:** the step is shown to the next Reply Plan with "the time passed while Check-ins were paused: ask when would suit them now"; judging's existing "time" answer stores the new time and clears the hold.
- **Moving a time:** a step with an upcoming time is shown "only if they raise it" with the agreed time, so "make it Friday instead" is taken (raised by the User) and judged; judging's "time" answer moves it (reuses 06). Taking a step keeps an agreed time still to come.
- **Check-in decision:** new setting "Hours a Check-in waits after a Follow-up" (24). A due Check-in within that window after a Follow-up is skipped (logged with reason, next Due Time not before the window ends). Otherwise the decision input lists Follow-ups of the last 7 days and what each covered, with "never ask about these again". Check in Now is not affected.
