# 03 — Zeph sees the User's emoji reactions on its texts

Status: in-progress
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

- [ ] Step 0 done: private-chat reaction updates confirmed (or issue closed as wontfix with the evidence)
- [ ] Webhook registered with `message_reaction`
- [ ] Zeph's sent texts save their Telegram message ID (migration)
- [ ] A reaction on a Zeph text in the open Conversation is saved as an incoming row naming the emoji and the text; no reply is sent
- [ ] Removed reactions, reactions on ended Conversations and custom emoji are handled as above
- [ ] The next reply's prompt shows the reaction (Model Call Log)
- [ ] Tests cover parsing, matching, the ignored cases and no-reply
- [ ] Checked in the running app (`/run`): post a `message_reaction` update to `http://localhost:<BACKEND_PORT>/telegram/webhook` and see the saved row and no reply
- [ ] Quality gates pass: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`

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
