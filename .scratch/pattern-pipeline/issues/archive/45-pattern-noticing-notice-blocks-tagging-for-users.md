Status: completed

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

- [x] A User who signs up while Pattern noticing is on gets Observations kept without pressing "Got it"
- [x] ~~An existing User who hasn't pressed "Got it" sees the notice in the Dashboard~~ Owner decision (1 Dec): no User needs to see a notice or press anything; the notice is gone and existing Users get Observations kept as soon as Pattern noticing is on
- [x] Shown in the running app: a `pattern_tagging` step runs for both kinds of User after a Conversation ends
- [x] Tests cover both cases, and one was red before the fix
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; and, if `web/` changes, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`

## Comments

### 2026-12-01: diagnosis and owner decision

- Reproduced case 1 with a test (now `tests/test_pattern_noticing_for_everyone.py`): a User who onboards while Pattern noticing is on gets no `pattern_tagging` call. Cause: only "Got it" ever sets `pattern_noticing_told_at`, and the gate (`may_keep_observations`) needs it.
- Case 2 checked in the running worktree app: the notice does show on Home and Memories for an existing User who hasn't pressed "Got it". The code works; the User most likely just hasn't opened the Dashboard since 26 Nov.
- **Owner decision:** remove the guard altogether. When Pattern noticing is on, it works for every User; nobody has to accept it. This replaces the issue 13 rule in ADR 0027. The notice, the "Got it" endpoint, `show_pattern_noticing_notice` and `users.pattern_noticing_told_at` go too (the notice's text, "Nothing is kept until you press Got it", would be false). Users are still told about kept quotes on Account's retention line and the "Things you said" tab.
- Acceptance criterion 2 changes to: no User needs to see a notice or press anything; the notice is gone.

### 2026-12-01: fix and evidence

**Confirmed hypothesis:** nothing but the "Got it" button ever set `pattern_noticing_told_at`, and `may_keep_observations` required it. New Users and Users who never opened the Dashboard were never tagged. Nothing errored. The notice itself worked: in the running worktree app it showed on Home and Memories for a User who hadn't pressed it.

**Fix (owner decision):** `may_keep_observations` now only checks that Pattern noticing works. Removed: the notice (`PatternNoticingNotice`), `POST /api/me/pattern-noticing-told`, `show_pattern_noticing_notice` on `/api/me`, `UserService.mark_pattern_noticing_told` and the repository method, the `shared.pattern_noticing.*` Copy slots, and `users.pattern_noticing_told_at` (migration 0113). The eval setup no longer presses "Got it". ADR 0027, CONTEXT.md and the pattern-pipeline and developer docs are updated.

**Evidence:**
- Tests: `tests/test_pattern_noticing_for_everyone.py` (a User who onboards while noticing is on; an existing User; the notice field and endpoint are gone). Run against the old `src/` they all fail (`assert 0 == 1` on `pattern_tagging_calls` for both kinds of User). With the fix they all pass.
- Checks: `uv run ruff check .`, `uv run ruff format --check .` (830 files), `uv run mypy` (292 files, no issues), `uv run pytest` (2741 passed). `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test` (141 files, 987 tests passed).
- Running app (worktree stack, migration 0113 applied, column and Copy slots gone): Pattern noticing was switched on for everyone. User `0c61ac26` was made before the switch went on; User `629e8524` signed up through Clerk after it. Neither pressed anything. Each got an ended Conversation, and the real scheduler ran Conversation end. `model_calls` shows `pattern_tagging` with no error for both (01:49:05 and 01:50:05 UTC), and Observations were kept (2 and 3). Home shows no notice. Memories, "Things you said", lists the new User's quotes.

**Owner task:** `web/design/reference/States.html` (and `baseline/States.png`) still shows the "Home and Memories, before Zeph keeps quotes" sample, so `StatesSheet.tsx` keeps it too to stay pixel-equal. Agents don't edit `reference/` (web/design/README.md). When convenient, remove that sample from the reference, rebuild its baseline, and then remove it from `StatesSheet.tsx`.

**Prod note:** after deploy, migration 0113 drops the three Users' "Got it" times (only the owner had one). No quotes or other data are lost. Tagging starts for the other two Users at their next Conversation end. Their past Conversations are not tagged again.

## Completion

- Completed: 2026-12-01
- Commit: c94d94f3 (Pattern pipeline issue 45: Pattern noticing works for every User while it is on)
