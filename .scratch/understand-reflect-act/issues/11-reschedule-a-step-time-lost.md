# 11 — A step the User only reschedules is often not taken, so the agreed time is lost

Status: needs-triage
Track: B
Blocked by: —

## Symptom

When the User brings up a started Journey step themselves only to put it off to a day and time ("I want to get into the people-pleasing thing but not tonight, I'm wiped. Thursday 7pm?"), the Reply Plan often answers `"journey_step": null`. Zeph's reply agrees the time ("Thursday 7pm is yours, already blocked out"), but no Journey ask is recorded for the step. So Journey judging at Conversation end never sees it, the time is never stored on the step, and no Journey Follow-up is ever sent. The User thinks a time was agreed; Zeph silently forgets it.

Expected: the Reply Plan takes the step with `raised_by_user: true`, judging answers `time`, and the step's `scheduled_at` is stored.

The same answer to a **stage invitation** worked every time in /run: the invitation is a Curiosity, which is judged without the Reply Plan having to take anything.

No error or crash: the wrong result is silent.

## Repro

Found in the issue 08 /run (6 Dec 2026, worktree stack, real models, `CHAT_CHANNEL_ADAPTER=load_test`); not deterministic (model choice).

1. A Reflect Tier User with a started Reflect Journey (Meaning `in_progress`, no `scheduled_at`) on a Supported and relevant Formulation.
2. The User sends: "hey you. I do want to dig into the always-saying-yes thing, but tonight's not it, I'm wiped. Thursday 7pm?"
3. Check `reply_plans.form->'journey_step'` (null) and `journey_asks` (no row), then end the Conversation: `journey_steps.scheduled_at` stays null.

In /run it skipped the step 3 times out of 4. Each time it was shown the step and the Reply Plan prompt's new "One exception to the openings…" sentence (0145). Its reasoning said "not taken now, they're wiped and leaving" and it set the learning aim to purpose `journey` instead. Once it took the step, judging still answered `not_reached`. That was before the judging prompt said `time` covers steps, and the time was lost there too.

## Acceptance criteria

- [ ] A User putting a started step off to a day and time gets that time stored on the step, reliably (not left to one model choice)
- [ ] A test covers it (webhook test with the scripted model, plus whatever rule decides it)
- [ ] `/run` with real models: the time is stored and the Follow-up goes at it
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest` pass

## Notes

- Context: archived issue 08 (`archive/08-journey-follow-ups.md`, Evidence and caveat), ADR-0043, `docs/message-pipeline/README.md` ("Journey Follow-ups in the reply", d2).
- Prompts: build any prompt change on prod's text plus unrun migrations (see the issues README, "Build prompts on prod's text").

## Comments

- 6 Dec 2026: issue 12 is the wider form of this (the Reply Plan passes over Journey invitations and steps when a Life Map Curiosity is due). Diagnose them together.

- 8 Dec 2026: Likely superseded by the Conversation Director release (`.scratch/conversation-director/`, ADR-0044/0045): the Reply Plan is replaced by the Director and Stage Planners, and steps exit through a Step Check. Don't fix it on the old Reply Plan. After that release, re-test this repro; close as wontfix if it no longer happens, otherwise re-file against the Stage Planners.
