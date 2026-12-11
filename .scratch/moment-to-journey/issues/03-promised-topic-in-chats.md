# 03 — Promised Topic in chats

Status: ready-for-agent
Type: feature
Track: B
Blocked by: conversation-director 22
Grill: Q5, Q6 (catching and day timing), Q9, Q10 B, Q11, Q13
PRD stories: 29, 32, 34–37, 24 (Promised first in the window)

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

When a User asks to come back to a topic ("can we talk about my daughter and twin tomorrow?"), Zeph keeps its word: the topic comes first at the next calm Opening.

- **Store.** New `promised` (yes/no) and `raise_from` (a date-time) on Curiosities, migration with its own test.
- **Catching.** At Conversation end, the Curiosity keeping step marks `promised` when the chat shows the User asked to continue or Zeph agreed to come back, and sets `raise_from` in the User's time zone: "tomorrow" → that date's start; "tomorrow morning" / "tonight after work" → that time; vague ("some other time") → no date (next chat). **"Tomorrow" said before 4 am local means the same date.** Times follow the User's current time zone.
- **Raised first.** Order at an Opening: Promised Topic, then a Journey with an agreed time or Overdue (exists), then the Due Journey. The Director is shown a waiting Promised Topic and goes Casual for it, keeping the Due Journey waiting. Code puts it in the Casual plan; the model can't drop it. Issue 22's reason list gains `promised_topic_first`.
- **Holding it:** only Overwhelmed (02; until then, struggling) or the User saying "not today" holds it. "Not today" → next chat, still first. A second "not now" clears `promised` (an ordinary Curiosity). Something urgent from the User comes first; the Promised Topic waits for the next calm moment in that chat. Raised by the User first → counts as raised.
- **Pace:** a Promised Topic skips the Curiosity pace.
- **One push per chat:** once asked (answered or not), later Openings in that chat go to other aims.
- **Window:** when a Journey slot frees, a Promised Topic's Journey (if it has one) starts first.
- Check-ins and named-time sends are issue 07; this issue covers chats only.

## Acceptance criteria

- [ ] Migration adds `promised` and `raise_from`, with its own test; old Curiosities unchanged
- [ ] A chat where the User asks to continue tomorrow ends with a `promised` Curiosity, `raise_from` = tomorrow in their time zone (World test, Singapore User)
- [ ] Rule tests: "tomorrow" at 01:00 local = same date; at 22:00 = next date; "tomorrow morning" sets a time; vague sets none; a User in London vs Singapore
- [ ] Next day's first calm Opening raises it, even with a Due Journey waiting (World test)
- [ ] "Not today" moves it to the next chat; a second "not now" makes it ordinary (test)
- [ ] Urgent first message → handled first; the topic comes at the next calm moment (test)
- [ ] The User raises it first → marked raised, not raised again (test)
- [ ] Skips the pace; only one Promised push per chat (tests)
- [ ] `promised_topic_first` accepted as a hold-back reason for the Stage Planner (test)
- [ ] Curiosity keeping Eval cases for catching promises (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [ ] CONTEXT.md Promised Topic marked built (chats part)
- [ ] `/run`: replay "can we talk about this tomorrow?", shift timestamps a day (don't wait), send "morning!": the reply raises the topic; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/conversation-director/issues/22-stage-planner-not-now-hands-to-casual.md`
