# 07 — Check-ins and named times

Status: ready-for-agent
Type: feature
Track: B
Blocked by: 03, 05
Grill: Q5 (Check-in uses #1), Q6 (named times and edge cases), Q14, Q15
PRD stories: 13–15, 30, 31, 33, 54

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

Zeph picks up promised topics and fresh Leads on its own, even when the User doesn't write first.

- **Promised Topic opens the Check-in.** When a Check-in is due and a Promised Topic's `raise_from` has come, the Check-in opens with it, gently. Fauziah's 07:30 SGT Check-in would have opened on her family topic, not the dog with cancer.
- **Named time.** A Promised Topic with a time ("tomorrow morning", "tonight after work") that hasn't been raised by then is sent at that time like a Journey Follow-up: outside Check-in limits, sent even inside Quiet Hours (they chose it), in the User's current time zone (travel). Reuse the Journey Follow-up scheduling. Raised by the User first → nothing sent.
- **Lead in the next day's Check-in.** A Lead from yesterday's chat may open the Check-in, feeling-first only, never a probing question: "Morning Fauziah. Been thinking about what you said yesterday about your daughter and twin. How are you feeling about it today?" Only the day after the chat it came from; not if her last word on it was a brush-off; counts as one of the Lead's 2 tries.
- **Prod measures.** Write the read-only selects (per User per week) into `docs/message-pipeline/README.md` or a script in the knowledge pipeline's prod-select style: Openings where Zeph moved the Journey or aim; Promised Topics raised on the chosen day; Leads finding a 2nd Occasion within 2 chats; Leads becoming a Journey; hold-backs logged with no valid reason; Life Map aims waiting more than 3 chats. Times in the User's time zone.

## Acceptance criteria

- [ ] A due Check-in with a Promised Topic opens with it (World test, Singapore User, clock moved)
- [ ] Named time with no chat by then → sent at that time, inside Quiet Hours too (test); the User raised it first → not sent (test)
- [ ] A User who moved to London gets it at London's morning (test)
- [ ] Next-day Check-in opens feeling-first on a Lead; not two days later; not after a brush-off; counts as a try (tests)
- [ ] Check-in Eval cases: feeling-first Lead opener vs a probing first message (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [ ] Prod measure selects written and run once read-only on prod; results in Comments (baseline)
- [ ] CONTEXT.md Promised Topic fully marked built
- [ ] `/run`: chat promising "tomorrow morning", shift timestamps to the next morning (don't wait): the Check-in or named-time message raises it; a Lead chat → next morning's Check-in is feeling-first; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/moment-to-journey/issues/03-promised-topic-in-chats.md`
- `.scratch/moment-to-journey/issues/05-lead-in-the-chat.md`
