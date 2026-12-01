Status: needs-triage

# Pattern noticing never starts for Users who haven't pressed "Got it"

## Symptom

In prod, two of three Users have `users.pattern_noticing_told_at` empty, so Zeph never keeps Observations for them. Tagging only runs once a User has pressed "Got it" on the Pattern-noticing notice in the Dashboard (`may_keep_observations`). As a result, Patterns can't be scored and no Agenda ever forms for these Users.

Two cases:

1. **User `cd2148a8…` signed up after Pattern noticing was switched on.** All three Pattern switches (`pattern_noticing`, `pattern_exploring`, `pattern_sharing`) were turned on 2026-11-26 08:44 UTC. The User signed up 2026-11-26 13:52 UTC. Expected: a User who signs up while Pattern noticing is on has it working from the start, with no need to press "Got it". Actual: `pattern_noticing_told_at` is empty and no tagging runs.
2. **User `b7ff3a46…` never saw the notice.** The owner (`ee61512c…`) saw it and pressed "Got it" (2026-11-26 08:51 UTC). This User signed up 2026-11-22 and says they never got the notice. Actual: `pattern_noticing_told_at` is empty and no tagging runs.

Evidence (prod, read only, 2026-12-01): `model_calls` since 26 Nov has `pattern_tagging` steps only for the owner (15), while `conversation_end` ran for all three (16, 11, 10). There are 4 Observations in total, all for the owner.

No error is thrown. The pipeline quietly does nothing.

## Repro

Not yet reproduced locally.

- Case 1: with `pattern_noticing` switched on, sign up a new User and have a Conversation end. Check `pattern_noticing_told_at`, and check whether a `pattern_tagging` model call happened.
- Case 2: an existing User who has not pressed "Got it" opens the Dashboard. Check whether the notice shows (on Home and on Memories).

## Suspected location

- Gate: `may_keep_observations` in `src/companion/core/observations.py`
- Notice flag: `show_pattern_noticing_notice` in `src/companion/core/me.py`
- Notice UI: `web/src/components/PatternNoticingNotice.tsx`, used in `DashboardHome.tsx` and `Memories.tsx`
- Column added in migration `0085_pattern_noticing_told.py`

## Acceptance criteria

- [ ] A User who signs up while Pattern noticing is on gets Observations kept without pressing "Got it"
- [ ] An existing User who hasn't pressed "Got it" sees the notice in the Dashboard (or the owner decides on another way to tell them)
- [ ] Shown in the running app: a `pattern_tagging` step runs for both kinds of User after a Conversation ends
- [ ] Tests cover both cases, and one was red before the fix
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; and, if `web/` changes, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`

## Comments
