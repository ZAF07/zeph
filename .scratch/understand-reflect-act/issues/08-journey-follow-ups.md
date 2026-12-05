# 08 — Journey Follow-ups: sent at the exact time agreed, apart from Check-ins

Status: ready-for-agent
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
