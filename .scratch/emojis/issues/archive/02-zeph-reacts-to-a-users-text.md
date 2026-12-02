# 02 — Zeph can put an emoji reaction on the User's text

Status: completed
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

- [x] The Reply can pick one reaction from the friendly set; a second pick or an emoji outside the set is refused
- [x] The reaction lands on the User's newest text, before the reply texts
- [x] A reaction-only reply sends no text and is saved as `[reacted <emoji> to their text]`
- [x] A refused reaction is logged and the texts still go out
- [x] `response_prompt` reloaded with `reload_prompt_unless_edited`
- [x] Tests cover the tool, the reaction-only reply and the refusal
- [x] Checked in the running app (`/run`): post a webhook update for "just got the job!!" and see `setMessageReaction` called (fake chat IDs stop at `show_typing` in a worktree, so run core services in the container, see memory) and the saved row
- [x] Quality gates pass: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`

## Comments

- **Added beyond the list (2 Dec 2026):** a reply that is just one emoji from the friendly set, when no reaction was picked, is sent as a reaction on the User's newest text instead of a text (`pick_reaction` in `core/response_composition.py`). In running-app checks the reply model (deepseek-v4.1-flash) twice sent a lone "👍"/"👌" text instead of calling the tool, and once wrote "Reacting to that one." without calling it (that came after the prompt named the tool, so the tool name was taken back out of the prompt). An emoji outside the friendly set (e.g. 😴) stays a text. The spec review judged this support for items 4 and 6, not scope creep.
- **Review fix:** a reaction-only reply whose reaction Telegram refuses sends its emoji as a text instead, so the User isn't left with silence.
- **Module name:** issue 03 merged its own `core/reactions.py` (the User's reactions on Zeph's texts) first, so this issue's code lives in `core/companion_reactions.py`. Zeph's reaction row uses issue 03's `MessageKind.REACTION`, as its sticker rows use `STICKER`.
- **Owner may tune:** with this model Zeph reacts less often than "often" suggests. It reacted to "ok cool 👍" 4 times out of 7, but to "just got the job!!" 0 times out of 5 (it puts 🎉 in its text instead). An eval case or wording change can raise it later.

## Evidence

- **Tool and set (criterion 1):** `src/companion/core/companion_reactions.py`: `ALLOWED_REACTIONS` (Telegram's list, one constant), `FRIENDLY_REACTIONS` (the 26 offered, none of 🖕 🤮 💩 🤬 🤡), the `react_to_text` tool via `reaction_offer()`, offered to every reply by `ReactionTools` (wired in `app.py` after `StickerTools`). A second pick gets `ALREADY_REACTED`; anything outside the friendly set gets `NOT_ALLOWED`; "❤️" with the emoji style mark is read as "❤". Tests: `test_the_reaction_tool_lists_the_friendly_set_and_picks_only_one`, `..._refuses_an_emoji_outside_the_friendly_set`, `..._takes_a_heart_with_or_without_the_emoji_style_mark`, `test_the_friendly_set_is_part_of_telegrams_list_and_leaves_out_rude_ones`.
- **Lands on the newest text, before the texts (criterion 2):** `reaction_to_send` picks the newest text of the Message with a known `chat_message_id` (an Album row already holds its first item's ID). `ConversationService.deliver_reply` reacts first; if a text then fails after the reaction went on, it raises `ReplyPartlySentError`. Tests: `test_the_reaction_goes_on_the_newest_text_of_the_message`, `test_a_reaction_lands_on_the_users_text_before_the_reply_texts` (events: `reaction: 🎉` then the text), `test_a_reaction_with_no_known_text_to_go_on_is_dropped`.
- **Reaction-only (criterion 3):** `EmptyReplyError` is raised only when there is no text, sticker, photo or reaction. The saved row is outgoing, kind `reaction`, `[reacted 👍 to their text]`. Tests: `test_a_reaction_only_reply_sends_no_text_and_is_saved`, `test_a_reaction_is_saved_as_a_reaction_row_not_as_the_companions_words`, the lone-emoji tests.
- **Refusal (criterion 4):** `_react` logs "Could not react to a User's text" and the texts still go; nothing is saved. Tests: `test_a_refused_reaction_is_logged_and_the_texts_still_go_out`, `test_a_refused_reaction_only_reply_sends_the_emoji_as_a_text`.
- **Prompt (criterion 5):** new bullet at the end of `response_prompt` in `src/companion/seed/platform_settings.yaml`. Migration `0130_zeph_reacts_to_texts.py` calls `reload_prompt_unless_edited` with the full old seed hash. Tests: reloads where unedited, keeps an Admin's edit (`tests/seed_prompts_before_0130/`).
- **Tests (criterion 6):** `tests/test_companion_reactions.py`, 22 tests.
- **Running app (criterion 7), 2 Dec 2026, worktree stack, migration head 0130, new prompt stored:** real model and real reply path, with only the chat channel swapped for the logging one (`CHAT_CHANNEL_ADAPTER=load_test`, since a fake Telegram chat can't receive sends). Updates were posted to `/telegram/webhook` for test Admin Users added with SQL.
  - "ok cool 👍" (after Zeph's water reminder) → the reply call used `react_to_text`; log "Load test: reacted in chat 9100002"; rows: `[reacted 👍 to their text]` (outgoing, kind `reaction`), then "Glass of water and then bed, yeah? …". Also seen earlier: 🤩 on "ok cool 👍" after job news.
  - "just got the job!!" → the tool was offered, but the model chose "LET'S GOOO!! 🎉 …" in its text (5 out of 5 tries). See Comments.
  - "my dog died this morning…" → no reaction, three gentle texts.
  - **`setMessageReaction` called for real:** inside the backend container, the real `ConversationService.deliver_reply` ran on the real database with a chat channel that sends reactions to the real Telegram API (texts only logged). For "just got the job!!" + 🎉: `POST …/setMessageReaction "HTTP/1.1 400 Bad Request"` (chat not found, the fake chat), logged "ERROR … Could not react to a User's text", then the text was sent and saved; no reaction row. With no texts (reaction-only, 👍), the refused reaction sent "👍" as a text instead.
  - **Reaction-only in the container:** `deliver_reply` with no texts and ❤ → log "reacted in chat 9100002", row `[reacted ❤ to their text]`, nothing else sent. The real model never chose reaction-only by itself in these runs (it always added a short text); the code path is covered by tests and this run.
- **Quality gates (after rebasing on main with issue 03):** `uv run pytest` 3079 passed; `uv run ruff check .` all checks passed; `uv run ruff format --check .` 907 files already formatted; `uv run mypy src` no issues in 306 source files.
- **Code review:** Standards found no hard violations (the docstring wrap it flagged is fixed). Spec found every item built; its one gap (silence when a reaction-only reply is refused) is fixed.

## When you deploy (owner): what migration 0130 needs from you

0130 changes `response_prompt` only. Prod's copy is your own rewrite, so the deploy keeps it and logs "Kept the stored response_prompt". Do issue 01's paste first (the emoji bullet), then add this one.

1. **After deploying**, check the log: `ssh zeph-deploy 'cd ~/zeph && docker compose logs backend 2>&1 | grep "Kept the stored"'`. Expect a line for `response_prompt`.
2. Admin → Prompts & models → Reply → Prompt. Under **"## Natural texting style"**, add this as the last bullet, right after the emoji bullet ("- Use an emoji only when it fits the moment, …"). Save.

   ```
   - You can react to their text with an emoji, like tapping a ❤ or 🤣 on a friend's message. A reaction often works better than an emoji in your text. When the reaction says it all (e.g. to "ok cool 👍"), react and write no text. Don't react more than once every few replies. Never react to a serious or sad text with a playful emoji.
   ```

3. **Check:** send Zeph something, wait for its question, then send "ok cool 👍". Zeph often puts a 👍 (or similar) reaction on your text; in the Dashboard's Conversation it shows as "[reacted 👍 to their text]".

Without step 2 nothing breaks: the tool is still offered with its own "when to use" description, and a lone friendly emoji reply still becomes a reaction. The same steps are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, entry "0130".

## Completion

- Completed: 2026-12-02
- Commit: da7a9104 (merge into main, "Merge branch 'emojis-02-zeph-reacts': Zeph can put an emoji reaction on the User's text (emojis issue 02)"). Branch commits: 2e49cb4d (reaction tool, reaction-only replies, lone friendly emoji sent as a reaction, saved row, refused reaction logged, migration 0130, tests; the earlier work squashed into one when rebasing on issue 03, which had its own `core/reactions.py`), 48843553 (reaction row uses the `reaction` message kind), 35d3338d (evidence, archive, deploy notes, message pipeline and CONTEXT.md)
