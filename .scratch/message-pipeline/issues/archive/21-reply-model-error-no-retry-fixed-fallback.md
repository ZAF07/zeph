# 21 — A model error in the reply path sends one fixed fallback text, with no retry

Status: completed
Blocked by: none

## Symptom

When the Response composition model call fails (e.g. `httpx.HTTPStatusError` from OpenRouter), the User at once gets the `reply_failed_message` text. Found by reading the code on 2 Dec 2026:

- **No retry.** A failure in the reply path goes straight to the fallback text. Nothing tries the model call again. A short blip (429, 502, 503) loses the reply.
- **Admins can't edit it.** `reply_failed_message` is in `src/companion/seed/platform_settings.yaml` but not in `EDITABLE_SETTINGS`, so it doesn't show on the Platform Settings admin page.
- **Always the same words.** It is one text, so a User who hits several failures gets the identical message each time, which reads like a bot.

Expected:

1. A failed model call in the reply path is tried again a few times (short backoff, only for errors worth retrying such as timeouts, 429 and 5xx) before giving up.
2. The fallback wording is on the Platform Settings admin page.
3. The fallback is a list of texts (`SettingKind.TEXT_LIST`, read with `read_text_list`); one is picked at random each time.

## Decisions (defaults, set 2 Dec 2026)

- Retry lives in the OpenRouter adapter, so every model call in the reply path (Safeguard check, Understanding, Reply Plan, Reply) gets it, not only the Reply.
- Retry only timeouts, connection errors, 429 and 5xx. Never 4xx other than 429.
- New Platform Setting `model_retry_count`, default 2 (3 tries in all), backoff 1s then 2s. On the admin page.
- Starting a reply over (`ReplyDroppedError`) is not a failure and is never retried.
- The fallback stays the same setting key's role but becomes a list, e.g. key `reply_failed_messages`, seeded with the current text plus 3 more in Zeph's voice. The owner may polish the wording later.

## Repro

Deterministic: make the Response composition model call raise `httpx.HTTPStatusError` (e.g. point `response_model` at a bad model id, or fake a 503 in a test). Send a text. The User gets the single `reply_failed_message` text and the log shows "Could not answer a Message from a User", with only one model call attempted.

## Suspected location

- `src/companion/core/incoming_messages.py:436-442` (check failed) and `:645-657` (answer failed) send `REPLY_FAILED_MESSAGE` with no retry.
- `src/companion/core/platform_settings.py:195` — `REPLY_FAILED_MESSAGE = Setting("reply_failed_message", read_text)`; not in `EDITABLE_SETTINGS` (line 598).
- `src/companion/adapters/openrouter/chat_model.py:357` — plain `httpx.Client(timeout=60)`, no retry.

## Acceptance criteria

- [x] A retryable model error in the reply path is retried (count set in Platform Settings) before the fallback is sent; a non-retryable error (e.g. 400/401) is not retried
- [x] The fallback wording is a list, editable on the Platform Settings admin page
- [x] Each fallback picks one text from the list at random
- [x] A migration turns the stored text into a one-item list, using `reload_prompt_unless_edited` rules so an Admin edit is kept
- [x] Tests cover retry-then-succeed, retry-then-fallback, and the random pick
- [x] Checked in the running app (`/run`): a forced 503 is retried, then a fallback from the list is sent
- [x] Quality gates pass: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, and `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test` in `web/`

## Also in scope: fold each Platform Settings group (not a bug)

Added on 2 Dec 2026 at the user's request. Make each setting group on the Platform Settings page (`web/src/components/PlatformSettingsForm.tsx`, the `fieldSections` groups such as "Conversations") open and close like the cards on the Prompts and models page (`web/src/components/PromptsAndModels.tsx`, `CoreServiceCard.tsx`). Reuse that fold, don't build a new one. The new fallback-messages list goes in a group like everything else.

The Platform Settings page has no reference file of its own; it is built from the form template. Use the fold already drawn in `web/design/reference/AdminCheckInKinds.html` (and `--all-folded`); change no colours, spacing or copy. There is no pixel test for this page, so compare by eye at 1280 and 390 during `/run` (`web/design/README.md`, "Use this section for every new page...", case 2).

- [x] Each Platform Settings group opens and closes like the Prompts and models cards
- [x] Matches the AdminCheckInKinds fold by eye at 1280 and 390
- [x] Checked in the running app (`/run-dashboard`) as an Admin

## Comments

**2 Dec 2026, implementation (branch `messages-21-reply-retry`).**

What was built:

- `ChatModel.generate` takes `retry_count` (default 0). `UsageRecordingChatModel` passes `model_retry_count` from the User's snapshot, so every model step that goes through it retries (reply path and Conversation-end steps).
- OpenRouter adapter: `send_with_retries` wraps each request (each tool round too, not the whole loop). Retries timeouts, connection errors, 429, 5xx; waits 1 s, 2 s, 4 s… (`sleep` is injected for tests). Logs a warning per retry. DeepSeek adapter passes the count as `max_retries` to `ChatDeepSeek`.
- New settings: `model_retry_count` (whole number 0–5, default 2, "Model retries" in Conversations) and `reply_failed_messages` (list of 4 seeded texts, "“Couldn’t reply” texts" in Wording). `reply_failed_message()` in `incoming_messages.py` picks one at random.
- Migration 0127: `reload_prompt_unless_edited` on the old `reply_failed_message`; if it was the seed text it is removed and the seeded list loads; if not, it is kept as a one-item list. The old key is removed either way. Downgrade keeps the list's first text.
- Platform Settings page: every group (Conversations … Data, Web search, Wording) is a `FoldingCard` inside a `CardList`, the same parts as Prompts and models. First group open, Expand all / Collapse all, "Unsaved changes" tag on a folded group. Summary line = the group's field labels.

Decision changed from the issue: the fallback list uses a new `SettingKind.TEXT_LINES` (one text per line, case kept), not `TEXT_LIST`. `TEXT_LIST` is checked as comma-separated, lower-cased words, which would break sentences with commas and capitals. Read with `read_text_list` as planned.

**2 Dec 2026, code review (standards + spec).** Fixed: added `tests/test_reply_retries.py`, the real OpenRouter adapter on a fake always-503 server inside the app, showing 3 tries and then a fallback from the list. Kept as is, with reasons:

- The fold uses card-list parts on a form-template page: asked for in this issue. New words it brings: the toolbar count ("11 groups") and the summary line (the group's field labels). Owner to check by eye.
- Migration 0127 deletes the old key after copying it: it is a rename, and an edit is always carried over. Downgrade keeps only the first text (a downgrade can't hold a list in the old one-text key). When the stored text was edited, the helper's log line says "merge the new seed text by hand", which is true: the 3 new texts were not added.
- DeepSeek path: `max_retries` follows the OpenAI SDK's rules (also retries 408/409, its own short waits), not exactly 1 s then 2 s. It is only the backup adapter.
- Retry covers Conversation-end steps too (they use the same wrapper). Worst case a step waits about 3 × 60 s timeouts + 3 s before giving up.

## Evidence

- **Retryable error retried, non-retryable not.** Running app (2 Dec 2026): the real backend app was run in the worktree's backend container on a copy of the main database, with a recording chat channel and OpenRouter pointed at a local server. Forced 503: `OpenRouter requests: 3`, `gaps between tries (s): [1.01, 2.01]`, log `A call to OpenRouter failed (try 1 of 3)… (try 2 of 3)`, then one fallback text sent. Forced 401: `OpenRouter requests: 1`, no retry warning, fallback sent. Tests: `tests/adapters/test_openrouter_chat_model.py` (503/502/500/429/timeout/connect retried then succeed; 400/401/403/404 raised at once; 1 s then 2 s; none by default), `tests/test_model_call_log.py` (wrapper passes `model_retry_count`).
- **Fallback is a list, editable on Platform Settings.** Dashboard as an Admin at `/admin/settings`: "Model retries" set to 3 and a 5th line added to "“Couldn’t reply” texts", saved, reloaded: page showed 3 and 5 texts; DB `model_retry_count = 3`, list of 5. Set back to 2 and the 4 seeded texts afterwards. Tests: `tests/test_admin_settings.py`, `PlatformSettingsForm.test.tsx`.
- **Random pick.** Three forced-503 runs sent three different texts from the list ("Hmm, that didn't come through…", "Sorry, my thoughts got tangled…", "Sorry, my head went blank…"). Test: `test_each_fallback_reply_picks_one_text_from_the_list_at_random`.
- **Migration keeps an edit.** `make db-copy` of the main database, then the backend migrated to 0127: `reply_failed_message` gone, `reply_failed_messages` = the 4 seeded texts. Tests: `tests/test_reply_failed_messages_migration.py` (unedited → seeded list; edited → one-item list).
- **Tests for retry-then-succeed, retry-then-fallback, random pick.** Adapter tests above; `tests/test_reply_retries.py` (real OpenRouter adapter inside the app, always 503 → 3 tries → fallback from the list); random pick test above.
- **Quality gates** (after rebasing on main `4f319086`): `ruff check` All checks passed; `ruff format --check` 896 files already formatted; `mypy` no issues in 308 source files; `pytest` 2996 passed; `pnpm lint` clean; `pnpm format:check` clean; `pnpm typecheck` clean; `pnpm test` 997 passed.
- **Groups fold like Prompts and models.** Dashboard: on load `Conversations=true`, the other 10 `false`; Collapse all → all false; Expand all → 0 folded; editing then folding Conversations shows "Unsaved changes". Built from `CardList` + `FoldingCard`.
- **Matches the AdminCheckInKinds fold by eye at 1280 and 390.** Screenshots of `/admin/settings` next to `AdminCheckInKinds--all-folded.html` (1280) and `M-AdminCheckInKinds.html` (390): same card, chevron, title and summary lines, toolbar with count, Expand all and Collapse all. New words for the owner to check: the "11 groups" count and the summary line (the group's field labels).
- **Checked in the running app as an Admin**: the two Dashboard points above.

## Deploy notes

**Nothing to run by hand.** Migration 0127 runs on its own when the backend starts (`companion.prestart` migrates, then loads the seed). It turns `reply_failed_message` into `reply_failed_messages`:

- Stored text still the old seed text (expected on prod: the old text was never on the Dashboard, so no one could edit it): it is removed and the seeded list of 4 texts loads.
- Stored text different: it is kept as a one-item list, and the log says "Kept the stored reply_failed_message".

`model_retry_count` is new, so the seed loads it as 2.

**After the deploy, check (read only):**

1. The log line, which should be empty:

   ```
   ssh zeph-deploy 'cd ~/zeph && docker compose logs backend 2>&1 | grep "Kept the stored reply_failed_message"'
   ```

   If a line shows, the old text had been changed on prod and is now the only text in the list. Add the other texts by hand: Dashboard → Admin → Platform settings → Wording → "“Couldn’t reply” texts", one per line (the seeded ones are in `src/companion/seed/platform_settings.yaml`).

2. The stored values:

   ```
   ssh zeph-deploy 'cd ~/zeph && docker compose exec -T postgres sh -c "psql -U \$POSTGRES_USER -d \$POSTGRES_DB -c \"select key, value from platform_settings where key in ('\''reply_failed_message'\'', '\''reply_failed_messages'\'', '\''model_retry_count'\'')\""'
   ```

   Expected: `reply_failed_messages` with 4 texts, `model_retry_count` = 2, and no `reply_failed_message` row.

3. On the Dashboard, Platform settings shows "Model retries" (Conversations) and "“Couldn’t reply” texts" (Wording).

## Completion

- Completed: 2026-12-02
- Commit: 0deb3a2f (merge "Merge branch 'messages-21-reply-retry': failed model calls are retried and the fallback reply is picked from an editable list (message-pipeline issue 21)"; feature commits b70a9b3c, bc07bbca, 45a9fc8a, 87731dac)
