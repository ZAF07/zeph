# 02 — Zeph can put an emoji reaction on the User's text

Status: ready-for-agent
Blocked by: 01

## Why

A ❤ or 😂 reaction on the User's text is what a friend does. Sometimes it is the whole answer (to "ok cool 👍"). Sometimes it goes with a reply.

## What's already there

- `ChatChannel.react(chat_id, message_id, emoji)` exists in `src/companion/core/ports.py:221`. The Telegram adapter calls `setMessageReaction` (`src/companion/adapters/telegram/chat_channel.py:215`). Today only `core/sticker_adding.py` uses it.
- The Reply already picks an optional sticker through a tool (`StickerTools`, `core/stickers.py`), and `core/conversations.py` sends it after the texts. Reactions follow the same shape.
- The User's messages have `chat_message_id` (`core/models.py:741`).

## What to build

1. A reaction tool offered to the Reply, next to the sticker tool. It takes one emoji from Telegram's allowed list and is usable once per reply. A second call is refused, like `ALREADY_PICKED` for stickers.
2. The allowed list lives in one constant in core. Telegram's list: ❤ 👍 👎 🔥 🥰 👏 😁 🤔 🤯 😱 🤬 😢 🎉 🤩 🤮 💩 🙏 👌 🕊 🤡 🥱 🥴 😍 🐳 ❤‍🔥 🌚 🌭 💯 🤣 ⚡ 🍌 🏆 💔 🤨 😐 🍓 🍾 💋 🖕 😈 😴 😭 🤓 👻 👨‍💻 👀 🎃 🙈 😇 😨 🤝 ✍ 🤗 🫡 🎅 🎄 ☃ 💅 🤪 🗿 🆒 💘 🙉 🦄 😘 💊 🙊 😎 👾 🤷‍♂ 🤷 🤷‍♀ 😡. Offer Zeph a short, friendly set only (e.g. ❤ 👍 🔥 🥰 👏 😁 🤔 🤯 😢 🎉 🤩 🙏 👌 😍 💯 🤣 💔 😭 🤗 🫡 👀 🙈 😇 🤝 😎 😘). Never offer 🖕 🤮 💩 🤬 🤡.
3. The reaction goes on the newest User text of the Message (for an Album, its first item), sent before the reply texts, as a person would.
4. Zeph may react with no texts at all when that is the natural answer. This needs a "reaction only" outcome in the reply path, so the Reply may return no texts when it reacted.
5. The reaction is saved in the Conversation as an outgoing row, e.g. `[reacted ❤ to their text]`, so later replies and Conversation-end steps see it.
6. `response_prompt` says when to react: often instead of an emoji in the text, rarely more than once every few replies, never on serious or sad texts with a playful emoji. Reload it with `reload_prompt_unless_edited`.
7. A reaction Telegram refuses is logged and doesn't stop the reply (as `sticker_adding` does).

## Decisions (defaults, 2 Dec 2026)

- One reaction per reply (Telegram allows one per message for bots).
- No `is_big` animation.
- No new Platform Setting. The allowed set is a code constant.

## Acceptance criteria

- [ ] The Reply can pick one reaction from the friendly set; a second pick or an emoji outside the set is refused
- [ ] The reaction lands on the User's newest text, before the reply texts
- [ ] A reaction-only reply sends no text and is saved as `[reacted <emoji> to their text]`
- [ ] A refused reaction is logged and the texts still go out
- [ ] `response_prompt` reloaded with `reload_prompt_unless_edited`
- [ ] Tests cover the tool, the reaction-only reply and the refusal
- [ ] Checked in the running app (`/run`): post a webhook update for "just got the job!!" and see `setMessageReaction` called (fake chat IDs stop at `show_typing` in a worktree, so run core services in the container, see memory) and the saved row
- [ ] Quality gates pass: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`

## Comments
