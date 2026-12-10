# 04 — Overdue Journeys and the commitment exception

Status: ready-for-agent
Type: feature
Track: B
Blocked by: 01
Grill: Q2 ("can delay but can't skip forever"), Q4 (overdue), Q7 (commitment exception)

## What to build

**Overdue:** the Director can delay a Due Journey but can't skip it forever. Code keeps track of how many Conversations a Journey has been due in without being started or carried on. Once that reaches 2, it is **overdue**, and the Director is told to take it at the first calm message. A topic winding down is enough, and it doesn't need a clear lull. Struggling, upset, mid-story and leaving still stay Casual. The count resets when the Journey is worked on, or when it rests.

**The commitment exception:** when a commitment follow-up Curiosity ("did you call your mum?") has an "ask by" day of today in the User's time zone and hasn't been raised in this Conversation, it goes first. The Due Journey waits until the next Opening after it is raised. Every other Curiosity loses to the Due Journey (issue 01).

Update the Director prompt with `reload_prompt_unless_edited`.

## Acceptance criteria

- [ ] Rules test: the due-in-Conversations count goes up only for a Conversation where the Journey was due and not worked on. It resets when the Journey is worked on or rests. It is overdue at 2.
- [ ] Running-app test: an overdue Journey is taken at a topic winding down, which would not count as an Opening without overdue. An upset message still stays Casual.
- [ ] Running-app test: a commitment follow-up whose ask-by day is today is asked at the first Opening. The Due Journey starts at the next one.
- [ ] Director Eval cases added for overdue. Not run.
- [ ] `/run`: shift a Journey's due count to 2 in the DB, then a winding-down message starts it.

## Blocked by

- 01

## Comments
