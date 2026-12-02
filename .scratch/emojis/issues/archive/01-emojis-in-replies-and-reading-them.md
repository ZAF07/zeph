# 01 — Zeph uses an emoji when the moment fits, and reads the User's emojis as feeling

Status: completed
Blocked by: none

## Why

Emojis show how people feel. Zeph can already send them (they are plain text to Telegram), but no prompt says when, and none tells Zeph to read the User's emojis as feeling. Done right, Zeph sounds more human. Too many, and it sounds like a bot.

## What to build

A prompt change only. No code paths change.

1. `response_prompt` (`src/companion/seed/platform_settings.yaml`): add a short rule. Use an emoji only when it fits the moment (a joke, good news, warmth, a tease) and not in most texts. At most one per text, never as decoration. No emoji in heavy or sad moments unless the User used one first. Copy the User's emoji habits: few if they use few.
2. `understanding_prompt`: read the User's emojis (and sticker emojis) as part of how they feel. For example, "fine 🙂" is not the same as "fine 😭". Note the mood an emoji shows, or its sarcasm.
3. A migration reloads both prompts with `reload_prompt_unless_edited`, so an Admin's edit is kept (see `src/companion/adapters/postgres/migrations/README.md`).

## Decisions (defaults, 2 Dec 2026)

- Wording is guidance in the prompt, not a code rule (no counting emojis in code).
- The owner may polish the wording later.

## Acceptance criteria

- [x] `response_prompt` has the emoji rule; `understanding_prompt` reads emojis as feeling
- [x] A migration reloads both with `reload_prompt_unless_edited`; an Admin-edited prompt is left alone (test)
- [x] Checked in the running app (`/run`): a light, happy text gets a reply with at most one fitting emoji; a sad text gets none; "fine 😭" is read as not fine in the Understanding (see the Model Call Log)
- [x] Quality gates pass: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`

## Comments

## Evidence

- **Prompts:** `src/companion/seed/platform_settings.yaml` has the emoji rule at the end of `response_prompt` (only when it fits, at most one, none in heavy moments unless the User used one first, copy their habits). `understanding_prompt` reads emojis and sticker emojis (`[sticker: 😂]`) as feeling ("fine 🙂" is not "fine 😭", mood or sarcasm). Tested in `tests/test_emoji_prompts.py`.
- **Migration:** `0129_emojis_in_replies.py` (first written as 0127, renumbered after rebasing on main) calls `reload_prompt_unless_edited` for both prompts, with the full old seed hashes. Tests: each prompt reloads where unedited, and an Admin-edited prompt is kept (6 tests pass).
- **Running app (2 Dec 2026, worktree stack):** the real model and real reply path ran, with only the chat channel swapped for the logging one (`CHAT_CHANNEL_ADAPTER=load_test`, because a fake Telegram chat can't receive sends). Updates were posted to `/telegram/webhook` for test Users added with SQL. Migration head was 0127 (since renumbered to 0129) and both new prompts were stored.
  - "omg I finally got the job!! starting next month haha 😄" → "That's brilliant news, congratulations! 😄" / "What's the job? And how long were you waiting to hear back?" (one emoji, in one text).
  - "my grandma passed away this morning. I don't really know what to do with myself" → three texts, no emoji.
  - Zeph asked "What's filling your Wednesday so far?" → "fine 😭". The Model Call Log Understanding (Admin test User, full content kept) said: means "The word says fine, but the 😭 suggests it is not really fine — maybe tired, overwhelmed or only managing", feelings.read "probably weary or overwhelmed underneath", mood "weary, deflecting", struggling true. Reply: "Ah, the crying emoji next to "fine". That's a very specific combination." / "What's the actual state of things? No pressure to make it neat."
- **Running app again after rebasing on main** (new Persona with "occasional emojis", migrations 0127 and 0128 from other issues; fresh worktree database, head 0129, both new prompts stored): job news → "That's brilliant!! Congrats 🎉 All that waiting finally paid off." / "What's the job?"; grandma → three texts, no emoji; "fine 😭" → Understanding means "They're saying it's fine, but the crying emoji undercuts that", feelings.read "probably not fine — worn out, stressed or overwhelmed", mood "weary, wry", struggling true. Reply: "That emoji doesn't match the word at all 😭" / "So what happened this morning?" (the User used 😭 first, so copying it fits the rule).
- **Quality gates (after the last rebase on main):** `uv run pytest` 3032 passed (2973 before the rebase); `ruff check` all checks passed; `ruff format --check` 901 files already formatted; `mypy src` no issues in 303 files.
- **Code review:** Standards found no violations. Spec found nothing missing. Two optional wording notes for the owner: (1) the persona says no sticker when someone is struggling, but the emoji rule lets Zeph use one if the User used one first, as this issue asked; (2) the Understanding rule could say an emoji reading goes in `feelings.read`, where the model already put it.

## Completion

- Completed: 2026-12-02
- Commit: be987339 (merge into main, "Merge branch 'emojis-01-emojis-in-replies': Zeph uses an emoji when the moment fits and reads the User's emojis as feeling (emojis issue 01)"). Branch commits: 03fb55ac (prompts, migration, tests), f1709f6f (archive), 2ac05647 (message pipeline doc), 058afe71 (migration renumbered to 0129), 44d44401 (evidence after rebase)
