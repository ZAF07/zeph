# 21 — A model error in the reply path sends one fixed fallback text, with no retry

Status: in-progress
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

- [ ] A retryable model error in the reply path is retried (count set in Platform Settings) before the fallback is sent; a non-retryable error (e.g. 400/401) is not retried
- [ ] The fallback wording is a list, editable on the Platform Settings admin page
- [ ] Each fallback picks one text from the list at random
- [ ] A migration turns the stored text into a one-item list, using `reload_prompt_unless_edited` rules so an Admin edit is kept
- [ ] Tests cover retry-then-succeed, retry-then-fallback, and the random pick
- [ ] Checked in the running app (`/run`): a forced 503 is retried, then a fallback from the list is sent
- [ ] Quality gates pass: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, and `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test` in `web/`

## Also in scope: fold each Platform Settings group (not a bug)

Added on 2 Dec 2026 at the user's request. Make each setting group on the Platform Settings page (`web/src/components/PlatformSettingsForm.tsx`, the `fieldSections` groups such as "Conversations") open and close like the cards on the Prompts and models page (`web/src/components/PromptsAndModels.tsx`, `CoreServiceCard.tsx`). Reuse that fold, don't build a new one. The new fallback-messages list goes in a group like everything else.

The Platform Settings page has no reference file of its own; it is built from the form template. Use the fold already drawn in `web/design/reference/AdminCheckInKinds.html` (and `--all-folded`); change no colours, spacing or copy. There is no pixel test for this page, so compare by eye at 1280 and 390 during `/run` (`web/design/README.md`, "Use this section for every new page...", case 2).

- [ ] Each Platform Settings group opens and closes like the Prompts and models cards
- [ ] Matches the AdminCheckInKinds fold by eye at 1280 and 390
- [ ] Checked in the running app (`/run-dashboard`) as an Admin

## Comments

**2 Dec 2026, implementation (branch `messages-21-reply-retry`).**

What was built:

- `ChatModel.generate` takes `retry_count` (default 0). `UsageRecordingChatModel` passes `model_retry_count` from the User's snapshot, so every model step that goes through it retries (reply path and Conversation-end steps).
- OpenRouter adapter: `send_with_retries` wraps each request (each tool round too, not the whole loop). Retries timeouts, connection errors, 429, 5xx; waits 1 s, 2 s, 4 s… (`sleep` is injected for tests). Logs a warning per retry. DeepSeek adapter passes the count as `max_retries` to `ChatDeepSeek`.
- New settings: `model_retry_count` (whole number 0–5, default 2, "Model retries" in Conversations) and `reply_failed_messages` (list of 4 seeded texts, "“Couldn’t reply” texts" in Wording). `reply_failed_message()` in `incoming_messages.py` picks one at random.
- Migration 0126: `reload_prompt_unless_edited` on the old `reply_failed_message`; if it was the seed text it is removed and the seeded list loads; if not, it is kept as a one-item list. The old key is removed either way. Downgrade keeps the list's first text.
- Platform Settings page: every group (Conversations … Data, Web search, Wording) is a `FoldingCard` inside a `CardList`, the same parts as Prompts and models. First group open, Expand all / Collapse all, "Unsaved changes" tag on a folded group. Summary line = the group's field labels.

Decision changed from the issue: the fallback list uses a new `SettingKind.TEXT_LINES` (one text per line, case kept), not `TEXT_LIST`. `TEXT_LIST` is checked as comma-separated, lower-cased words, which would break sentences with commas and capitals. Read with `read_text_list` as planned.

**2 Dec 2026, code review (standards + spec).** Fixed: added `tests/test_reply_retries.py`, the real OpenRouter adapter on a fake always-503 server inside the app, showing 3 tries and then a fallback from the list. Kept as is, with reasons:

- The fold uses card-list parts on a form-template page: asked for in this issue. New words it brings: the toolbar count ("11 groups") and the summary line (the group's field labels). Owner to check by eye.
- Migration 0126 deletes the old key after copying it: it is a rename, and an edit is always carried over. Downgrade keeps only the first text (a downgrade can't hold a list in the old one-text key). When the stored text was edited, the helper's log line says "merge the new seed text by hand", which is true: the 3 new texts were not added.
- DeepSeek path: `max_retries` follows the OpenAI SDK's rules (also retries 408/409, its own short waits), not exactly 1 s then 2 s. It is only the backup adapter.
- Retry covers Conversation-end steps too (they use the same wrapper). Worst case a step waits about 3 × 60 s timeouts + 3 s before giving up.
