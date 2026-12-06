# 08 — Journey Follow-ups: sent at the exact time agreed, apart from Check-ins

Status: completed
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

- [x] At the scheduled time the Follow-up is sent, even inside Quiet Hours and with Check-ins off (webhook/scheduler test with the fake clock)
- [x] During a Check-in Pause it is held, and the next Conversation's Reply Plan is told to ask for a new time (test)
- [x] Mid-Conversation it is woven into the reply, not sent separately (test)
- [x] A regular Check-in due within the window after a Follow-up is skipped with a logged reason; outside the window, its decision input lists the Follow-up and it doesn't ask about the same thing (tests)
- [x] A moved time is stored and the Follow-up goes at the new time (test)
- [x] `/run`: agree a time in chat, shift it into the past in the DB, and the Follow-up arrives through the worktree's chat channel (see memory: use `CHAT_CHANNEL_ADAPTER=load_test` in worktrees); the Check-in Log shows the next Check-in skipped
- [x] All checks pass (paste output)

## Notes

- Code pointers: `adapters/scheduler.py`, `core/check_in_decision.py`, `core/check_ins.py`, `core/woven_check_ins.py`, `core/check_in_schedule.py`.
- Docs: CONTEXT.md (Journey Follow-up: built; Check-in: mention the skip window), `docs/message-pipeline/README.md`.

## Evidence (6 Dec 2026)

- **Sent at the agreed time, in Quiet Hours, with Check-ins off**: `tests/test_journey_follow_ups.py` `test_at_the_agreed_time_it_is_sent_even_in_quiet_hours` (23:00 Singapore with Quiet Hours 22:00–07:30: nothing a minute before, sent at the time, sent once; row with what it covered, step started, model call input has the agreed time, possible reason and goal, Model Call Log step and trace kind `journey_follow_up`), `test_it_is_sent_with_check_ins_off` (the User's Check-ins off and the Admin Feature off). Rules: `tests/test_journey_follow_up_rules.py` (15 tests).
- **Held during a Check-in Pause; next Reply Plan asks a new time**: `test_during_a_check_in_pause_it_is_held_and_the_next_reply_asks_a_new_time` (held, not sent even after resuming; the Reply Plan is shown "came while their Check-ins were paused … ask … what day and time"; judging's new time clears the hold and the Follow-up goes then). Mid-Conversation during a pause: `test_during_a_check_in_pause_a_time_come_asks_for_a_new_time_not_woven_in` (found in code review).
- **Woven in mid-Conversation**: `test_mid_conversation_it_is_woven_into_the_reply_not_sent_separately` (woven-in row, no separate message, no Follow-up model call), `test_mid_conversation_one_the_reply_leaves_out_goes_once_the_chat_is_quiet`, and `test_a_follow_up_sent_while_a_reply_is_planned_is_not_woven_in_too` (a test that failed before the code review fix and passes after it).
- **Check-in skip window / not repeated**: `test_a_check_in_due_within_the_window_after_it_is_skipped_with_a_reason` (Check-in Log: skipped, "A Journey Follow-up went out within the last 24 hours", next Due Time ≥ Follow-up + 24 h), `test_outside_the_window_the_check_in_is_told_the_follow_up_to_not_repeat` (input lists it with "never ask about the same thing again"). Rules: 5 new tests in `tests/test_check_in_decision.py`.
- **Moved time**: `test_a_moved_time_is_stored_and_the_follow_up_goes_at_the_new_time` ("make it Friday instead" taken as raised by the User, judging shown the agreed time, new time stored; nothing at the old time, sent at the new one), `test_taking_an_upcoming_step_without_moving_it_keeps_the_time`.
- **Also tested**: a reply starts the Conversation with the Follow-up and is judged (`test_a_reply_to_it_starts_a_conversation_with_it_and_is_judged`); refused → retried 15 minutes later; blocked → dropped; Delete My Data removes `journey_follow_ups` (`tests/test_data_deletion.py`); migration 0145 (new columns, prompt reloads kept when edited) in `tests/test_journeys_migration.py`.
- **/run** (worktree stack, real models, chat channel `load_test`, quiet gaps passed by moving times back): a Reflect Admin User with a recognised people-pleasing Formulation was asked the stage invitation by Zeph ("where does the going-along thing show up most for you? …"). They answered "earl grey :) and yes I want to get into that, but not today, I want a lazy day. can we do Thursday at 7pm?". At Conversation end, Journey judging answered `{"answer":"time","time":"2026-12-10 19:00"}` and the Meaning step stored `scheduled_at` 2026-12-10 11:00 UTC (19:00 Singapore), with the invitation closed. Moving `scheduled_at` back a minute: the next tick wrote and sent the Follow-up (backend log "Load test: sent a text to chat 880808"; row in `journey_follow_ups` with what it covered; model call `journey_follow_up` with trace kind `journey_follow_up`; message "You picked noon today for this, so here I am. Where do you notice that smoothing thing most …"). With the User's next Check-in made due right after, the tick skipped it: the Check-in Log page (browser, Admin) showed "Skipped · A Journey Follow-up went out within the last 24 hours", next Due Time exactly 24 h after the Follow-up. The User's reply started a new Conversation beginning with the Follow-up, marked it replied and recorded a Journey ask raised by `follow_up`; at its end judging marked Meaning reached with their words as outcome. Platform settings (browser): "Hours a Check-in waits after a Follow-up" in the Journeys group, saved 12 (stored 12), set back to 24. After the code review fixes, the stack was rebuilt and a second Follow-up was sent at its time.
- **Found in /run and fixed**: "not tonight, Thursday 7pm?" said to a step (not an invitation) lost the time. The Reply Plan prompt said never to take a step when the User is leaving, and the judging prompt read "time" as invitation-only. Both prompts now say so plainly, and 0145 reloads them where no Admin edited them (prod: nothing to merge, see `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` 0145). **Caveat:** even then, the Reply Plan model sometimes still skips the step when the User only reschedules it, and that time is lost. The invitation path worked every time.
- **Checks**: `uv run ruff check .` All checks passed; `uv run ruff format --check .` 1135 files already formatted; `uv run mypy src` Success: no issues found in 314 source files; `uv run pytest` 2758 passed in 487.55s; web `pnpm lint` clean, `pnpm format:check` All matched files use Prettier code style, `pnpm typecheck` clean, `pnpm test` 134 files, 920 tests passed.
- **Code review** (standards + spec): fixed a double send (a Follow-up the job sends while a reply is planned was also woven in) and weaving during a Check-in Pause, both test-first; cleanups (one Follow-up builder, a Formulations-by-ID helper, `clear_follow_up`, skip window on the plan, no hidden defaults). Left as known: a held step stays held until a reply asks for a new time (shown on every reply until then); taking back a refused send isn't guarded against a change made during the send (tiny window); mid-Conversation weaving uses Journey steering rather than the Woven-in Check-in code (same behaviour).

### Decisions made while building (6 Dec 2026)

- Follow-ups have their own table, never rows in `check_ins`, so they stay out of every Check-in count.
- A held Follow-up is never sent late, even after the pause ends: the next reply asks for a new time.
- A step whose agreed time is still to come is shown to the Reply Plan "only if they raise it", so a User can move the time; taking it keeps the time.
- Owner (6 Dec 2026): open issues 02, 07, 09 and 10 build prompt changes on prod's text plus the unrun migrations; copies are in `../prod-prompt-copies/`.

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

## Completion

- Completed: 2026-12-06
- Commit: merged to `main` by fast-forward on 6 Dec 2026 and pushed. Code: `87fc8263` (Follow-up job, rules, own table, Check-in skip window and listing, steering notes, moved times, judging and Reply Plan prompt fixes found in /run, settings, Dashboard), `d69d7520` (code review fixes: no double send when a reply is planned, a Check-in Pause holds a time come mid-Conversation, cleanups; open issues told to build prompts on prod's text). Close-out: `ebf9398b` (evidence, criteria ticked, issue archived), `36477749` (ADR-0043 consequences).
