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

## When you deploy (owner): what migration 0129 needs from you

0129 changes two prompts: `response_prompt` (the Reply) and `understanding_prompt`. Each reloads by itself only where nobody edited it.

**Checked on prod on 2 Dec 2026 (read only):** prod is on migration **0120**, and both prompts are your own rewrites (their text matches no seed version ever). No migration from 0121 to 0128 touches them. So the deploy **keeps both** and you paste the new parts by hand. Copies of both, as they are on prod now: `.scratch/pattern-pipeline/prod-prompt-copies/response_prompt.prod-2026-12-02.txt` and `understanding_prompt.prod-2026-12-02.txt`. No data moves and nothing else needs turning on.

1. **Before deploying:** if you edit either prompt on the Dashboard before this deploy, that's fine: the spots below stay the same as long as you keep those headings.
2. **After deploying**, check the log:

   ```
   ssh zeph-deploy 'cd ~/zeph && docker compose logs backend 2>&1 | grep "Kept the stored"'
   ```

   Expect lines for `response_prompt` and `understanding_prompt` (plus the ones other issues' notes expect, such as `persona` and `reply_plan_prompt`).
3. **Reply prompt:** Admin → Prompts & models → Reply → Prompt. Under **"## Natural texting style"**, add this as the last bullet, right after "- Avoid sounding like a customer support bot, a self-help article, or a therapist following a script." Save.

   ```
   - Use an emoji only when it fits the moment, like a friend would: a joke, good news, warmth or a tease. Most of your texts have none. At most one emoji in a text, and never just as decoration. No emoji when the moment is heavy or sad, unless they used one first. Copy their emoji habits: if they rarely use emojis, you rarely do too.
   ```

4. **Understanding prompt:** Admin → Prompts & models → Understanding → Prompt. Under **"## 2. Understand Their Inner Experience"**, add this paragraph right after "A person can experience several emotions simultaneously. Someone expressing excitement may also be uncertain. Someone expressing anger may also feel disappointed." with one empty line before and after it. Save.

   ```
   Read their emojis, and the emoji of a sticker they send (shown as "[sticker: 😂]"), as part of how they feel: "fine 🙂" is not "fine 😭". An emoji can show a mood their words don't, or make the words sarcastic. Note what it shows in feelings and mood.
   ```

5. **Check:** send Zeph "got some great news today!!" (expect at most one emoji per text). After Zeph asks how you are, send "fine 😭" (expect Zeph to treat it as not fine). In the Model Call Log, the Understanding for "fine 😭" should say it isn't really fine.

Without steps 3 and 4 nothing breaks: Zeph just keeps its old emoji habits. The same steps are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, entry "0129".

## Completion

- Completed: 2026-12-02
- Commit: be987339 (merge into main, "Merge branch 'emojis-01-emojis-in-replies': Zeph uses an emoji when the moment fits and reads the User's emojis as feeling (emojis issue 01)"). Branch commits: 03fb55ac (prompts, migration, tests), f1709f6f (archive), 2ac05647 (message pipeline doc), 058afe71 (migration renumbered to 0129), 44d44401 (evidence after rebase)
