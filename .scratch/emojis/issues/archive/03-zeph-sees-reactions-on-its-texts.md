# 03 — Zeph sees the User's emoji reactions on its texts

Status: completed
Blocked by: none

## Why

When a User puts 😢 or ❤ on Zeph's text, that is a feeling Zeph never sees today. The webhook only asks Telegram for `"message"` updates (`src/companion/adapters/telegram/chat_channel.py:322`).

## What Telegram sends

- `message_reaction` updates must be named in `allowed_updates`. They are off by default.
- Fields: `chat`, `message_id`, `user`, `date`, `old_reaction`, `new_reaction` (lists of `{type: "emoji", emoji}` or custom emoji).
- Never sent for the bot's own reactions.
- The docs say "bot must be an administrator in the chat". That is about groups. Private chats are not stated, so **check this first** (step 0).

## What to build

0. **Check first:** register `message_reaction` on the main stack's bot, react to a Zeph text in a private chat, and confirm the update arrives. If it doesn't, stop, note it under Comments, and set `Status: wontfix`.
1. `register_webhook` asks for `["message", "message_reaction"]`. It runs from `prestart.py`, so it takes effect on the next deploy.
2. Zeph's sent texts keep their Telegram ID: `ChatChannel.send_text` returns the sent `message_id`, and outgoing `conversation_messages` rows save it (a migration adds the column, renumbered on rebase). Without this a reaction can't be matched to the text it is on.
3. `parse_update` (`adapters/telegram/webhook.py:176`) reads a `message_reaction` update into a new core model (chat ID, reacted message ID, new emojis, when).
4. Core finds the reacted text in the User's open Conversation and saves an incoming row, e.g. `[reacted 😢 to your text "that sounds rough"]`. A reaction on a text from an ended Conversation, or a removed reaction (empty `new_reaction`), is ignored. A custom emoji reaction is saved as `[reacted to your text]`.
5. A reaction never starts a reply and never restarts the message wait. The next reply, Understanding and Conversation-end steps see it through the normal transcript.
6. Delete My Data and Message Retention cover the new rows and column, since they are ordinary `conversation_messages` rows.

## Decisions (defaults, 2 Dec 2026)

- Reactions are context, not a turn: no reply to a reaction alone.
- Only the open Conversation keeps reactions. No reaching back into ended ones.
- `message_reaction_count` (anonymous, group-only) is not used.

## Acceptance criteria

- [x] Step 0 done: private-chat reaction updates confirmed (or issue closed as wontfix with the evidence) — **changed by owner decision (2 Dec 2026):** the main stack's bot is the prod bot, so the check moves to the first deploy; the steps are under "After deploy (step 0 check)" in Comments, on the owner's list. Not yet confirmed that Telegram sends reactions in private chats.
- [x] Webhook registered with `message_reaction` — `register_webhook` sends `allowed_updates: ["message", "message_reaction"]` (`test_the_webhook_asks_for_messages_and_reactions`); takes effect from `prestart.py` on the next deploy.
- [x] Zeph's sent texts save their Telegram message ID (migration) — no migration needed: reuses `conversation_messages.chat_message_id` (0077). `TelegramChatChannel.send_text` returns `message_id` (`test_a_sent_text_gives_back_its_telegram_message_id`); `deliver_reply`/`deliver_at_once`/`deliver_notice` save it (`test_a_users_text_and_the_reply_keep_their_chat_message_ids`).
- [x] A reaction on a Zeph text in the open Conversation is saved as an incoming row naming the emoji and the text; no reply is sent — /run: row 4 `incoming | reaction | [reacted 😢 to your text "Ugh. That's genuinely awful. …"]`; backend log showed no "Load test: sent a text" in the 35 s after.
- [x] Removed reactions, reactions on ended Conversations and custom emoji are handled as above — /run: removed 😢 and 👍 on the User's own text 501 saved nothing; custom emoji saved `[reacted to your text "Ugh. …"]` (row 5); ❤ after setting `ended_at` left rows at 8 and Conversations at 1.
- [x] The next reply's prompt shows the reaction (Model Call Log) — /run: `model_calls` 6–9 (safeguard, understanding, reply_plan, reply) all contain it; the Reply's user turn was `[1] [2 Dec 2026 11:35] [reacted 😢 to your text "Ugh. …"]\n[2] [2 Dec 2026 11:36] [reacted to your text …]\n[3] … he said my report was useless…`.
- [x] Tests cover parsing, matching, the ignored cases and no-reply — `tests/adapters/test_telegram_reactions.py` (8), `tests/test_reactions_on_companion_texts.py` (15), channel tests (3).
- [x] Checked in the running app (`/run`): post a `message_reaction` update to `http://localhost:<BACKEND_PORT>/telegram/webhook` and see the saved row and no reply — done on port 8020 (see above).
- [x] Quality gates pass: `uv run pytest` (3057 passed in 429.79s), `uv run ruff check .` (All checks passed), `uv run ruff format --check .` (904 files already formatted), `uv run mypy src` (no issues in 304 files)

## Comments

### 2 Dec 2026 — implementation (branch `emojis-03-reactions`)

- **Step 0 decision (owner, 2 Dec 2026):** the token in the main `.env` is the **prod** bot (`@Zeph_07_bot`, webhook `https://zeph-dev.duckdns.org/telegram/webhook`, `allowed_updates: ["message"]`), so a pre-check meant calling `setWebhook` on the live bot. The owner chose "skip; the deploy checks it": `prestart.py` registers `message_reaction` on the next deploy, and the private-chat check is done then (see "After deploy" below).
- **No migration needed:** `conversation_messages.chat_message_id` already exists (0077, for User texts). Telegram numbers both sides of a private chat in one sequence, so Zeph's texts use the same column.
- Built: `ChatChannel.send_text` returns the sent ID; `deliver_reply`, `deliver_at_once` and `deliver_notice` save it. `parse_reaction` (`adapters/telegram/webhook.py`) reads `message_reaction` into `ChannelReaction`. `ReactionKeeper` (`core/reactions.py`) runs on the sender's texts line, finds the outgoing row with that ID in the open Conversation and saves an incoming row via `add_message_if_open`; no typing, no wait, no reply.
- Rows are `kind = 'reaction'` (new `MessageKind.REACTION`, no migration), so Observations never take the quoted Zeph text as the User's words (found in code review).
- Custom emoji: saved as `[reacted to your text "<text>"]` (keeps the quoted text, which helps the reply).

#### After deploy (step 0 check)

1. `getWebhookInfo` on the prod bot shows `allowed_updates: ["message", "message_reaction"]`.
2. React to a Zeph text in a private chat; a `conversation_messages` row `[reacted … to your text "…"]` appears (read-only select on prod).
3. If nothing arrives: reactions don't reach bots in private chats. Then reopen this issue as wontfix; the code is harmless (no rows written).

#### /run evidence (2 Dec 2026, worktree stack on port 8020)

Backend started with `CHAT_CHANNEL_ADAPTER=load_test` (real model and reply path; sends go to the log). That adapter returns no message ID, so after Zeph's real reply the first reply text's `chat_message_id` was set to 502 with SQL, standing in for Telegram (the real adapter returning it is covered by tests). An onboarded Admin User and Telegram Connection were seeded with SQL.

```
 position | direction |   kind   | chat_message_id | content
        1 | incoming  | text     |             501 | work was awful today, my boss yelled at me in front of everyone.
        2 | outgoing  | text     |             502 | Ugh. That's genuinely awful. Being yelled at in front of everyone is …
        3 | outgoing  | text     |                 | What happened?
        4 | incoming  | reaction |                 | [reacted 😢 to your text "Ugh. That's genuinely awful. …"]
        5 | incoming  | reaction |                 | [reacted to your text "Ugh. That's genuinely awful. …"]
        6 | incoming  | text     |             505 | he said my report was useless. in front of the whole team.
        7 | outgoing  | text     |                 | "Useless" in front of the whole team. That word is the bit that sticks, isn't it
        8 | outgoing  | text     |                 | Which report was it?
```

Model Call Log, positions 6–10: safeguard t, understanding t, reply_plan t, reply t, settings_claim_check f (contains the reaction line).

#### Known limits (code review, left as is)

- Check-in texts keep no ID (they are saved through `check_ins`, then copied into the Conversation), so a reaction on a Check-in is ignored. A follow-up would need a `check_ins` column and a migration.
- A reaction row moves `last_message_at`, so it keeps the Conversation open like a text does.
- Changing 😢 to ❤ saves a second row; the first stays.
- Reactions count in the Admin Users list's "messages sent".

## Completion

- Completed: 2026-12-02
- Commit: b42d2857 (merge of branch `emojis-03-reactions`: d009af52 build, 45339198 code review fixes, 55266d0e evidence and archive, 31d9daa7 CONTEXT.md)
