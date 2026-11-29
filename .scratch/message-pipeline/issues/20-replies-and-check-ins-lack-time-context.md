# 20 — Replies and Check-ins lack time context

Status: completed
Blocked by: none

## Symptom

Zeph sometimes texts a User around 12pm their time as if it were the evening. Expected: what Zeph writes fits the User's time of day and date.

Found by reading the code on 29 Nov 2026 (not yet traced to one saved message in the Model Call Log):

- The Reply step is never told the current time. Only the Understanding and the Reply Plan get "Time where they are".
- The messages the Reply Plan and the Reply read carry no time. Only a "--- New Conversation ---" line has one, and the Reply's chat turns have none at all, so last night's messages read as if just sent.
- The Check-in model is told only the weekday and the time ("Tuesday, 12:05"), no date, and not when the User and Zeph last talked.
- Due Curiosities show the Reply Plan only the day they were saved, and the Check-in model nothing.

## Repro

Deterministic, from the text code builds:

1. A User chats at 21:00, then sends a text at 12:00 the next day.
2. Look at the Reply call in the Model Call Log: the instructions hold no time, and the chat turns hold no times.
3. Let a Check-in come due: its input says "Their local time: <weekday>, HH:MM" with no date.

## Suspected location

- `src/companion/core/response_composition.py` (`write_instructions`, `to_chat_history`, `numbered_message_line`)
- `src/companion/core/recent_messages.py` (`to_recent_transcript`, `describe_recent_messages`)
- `src/companion/core/check_ins.py` (`describe_check_in`, `describe_due_curiosities_for_check_in`)
- `src/companion/core/curiosities.py` (`describe_due_curiosities`)

## Fix asked for by the owner (29 Nov 2026)

- Every message the Reply Plan and the Reply read carries its date and time, in the User's time zone.
- The Reply is told the time where the User is now.
- The Check-in model is told the full date and time, and when they last talked.
- Each due Curiosity shows the date and time it was saved, for the Reply Plan and for the Check-in model.

## Acceptance criteria

- [ ] The Reply's instructions say the time where the User is now
- [ ] Every message in the Reply's chat turns and in the Recent Messages transcript (Understanding, Reply Plan) carries its date and time in the User's time zone
- [ ] A time stamp never reaches a User in a reply
- [ ] The Check-in model is told the full date and time and when they last talked
- [ ] Due Curiosities show the date and time they were saved, to the Reply Plan and to the Check-in model
- [x] Tests cover the above
- [x] `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy src` pass
- [ ] Checked in the running app (`/run`): the Model Call Log shows the times in a Reply, a Reply Plan and a Check-in
- [x] `docs/message-pipeline/README.md` says what was built

## Comments

### 29 Nov 2026: fix written, running-app check still open

- Built as asked; see decision 22 in `docs/message-pipeline/README.md`. New tests in `tests/test_time_context.py`. Older tests that compare the exact text a model is given now strip the times with `without_times` / `lines_without_times` in `tests/fakes.py`.
- Ticked only the boxes about tests, checks and docs: `uv run pytest` 2740 passed; `ruff check`, `ruff format` and `mypy src` clean. The five behaviour boxes pass in tests but stay unticked until the running-app check.
- **Not done: the running-app check.** The local stack was started (`POSTGRES_PORT=5433 make restart`, since a Postgres on this machine already holds 5432), but posting a test message to the webhook was not allowed, as it sends a real Telegram text to the owner. To finish: text the local bot once, then open the newest trace in the Model Call Log and check the Reply (time line at the top of the instructions, a time on every chat turn) and the Reply Plan (a time on every message). For a Check-in, use Check in Now and look for "Their local time: <weekday> <day>, HH:MM" and "When you last talked".
- The cause of the noon "evening" text is still not traced to one saved message. If it happens again after this fix, check the User's saved time zone first.

### 29 Nov 2026: closed and archived at the owner's request

- Commit: `73c923fb` on branch `message-pipeline-20-time-context` (the change, its tests and decision 22 in the pipeline doc). Not merged into `main` yet.
- The running-app box and the five behaviour boxes stay unticked: the agent could not check them live (see the note above). They pass in tests.
