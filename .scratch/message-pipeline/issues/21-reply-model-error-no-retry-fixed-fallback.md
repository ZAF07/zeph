# 21 — A model error in the reply path sends one fixed fallback text, with no retry

Status: ready-for-agent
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
