# 01 — Zeph uses an emoji when the moment fits, and reads the User's emojis as feeling

Status: ready-for-agent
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

- [ ] `response_prompt` has the emoji rule; `understanding_prompt` reads emojis as feeling
- [ ] A migration reloads both with `reload_prompt_unless_edited`; an Admin-edited prompt is left alone (test)
- [ ] Checked in the running app (`/run`): a light, happy text gets a reply with at most one fitting emoji; a sad text gets none; "fine 😭" is read as not fine in the Understanding (see the Model Call Log)
- [ ] Quality gates pass: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`

## Comments
