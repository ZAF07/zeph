# 05 — User Memory is always on

Status: completed
Track: B
Blocked by: 02

## Parent

`.scratch/intelligence-engine/PRD.md` (section "What is replaced"; user stories 26–28).

## What to build

Remove the User Memory off setting everywhere: the Dashboard toggle, the chat setting tool, the stored per-User setting, and every "while User Memory is off" branch in the reply path, Conversation end and Check-ins. Users can still delete single memories, use Delete My Data and delete their account. Onboarding and AI Notice wording say plainly that Zeph remembers what they share. Copy changes go through Copy slots (ADR 0019); Dashboard changes follow `web/design/README.md` and the pixel test.

## Acceptance criteria

- [x] No setting, toggle, chat tool or code branch for User Memory off remains; a User who had it off is now treated as on
  - Evidence: running app (worktree stack, final code, 4 Dec 2026): a copy of the main database at 0132, with its User set to memory off, a `user_memory` switch for everyone off and a Move needing `user_memory`, migrated to 0133 on start: `users.user_memory_enabled` gone, 0 `user_memory` switches, the "changed in chat" mark gone, `memory_off_chat_line` gone, 0 removed Copy slots left, the Move needs nothing, backend healthy, no "Kept the stored" warnings. Browser (run-dashboard): 0 switches on Home, Memories and the Onboarding Memory step; Account has only the photo switch; Admin Features and Platform settings show no "User Memory" or "Memory off". A new User's Conversation end kept 3 Memory Items, 1 Day Summary, 2 Life Threads, 2 Observations and a Portrait. Code: no `user_memory_enabled`, `Feature.USER_MEMORY` or `turn_user_memory_on_or_off` in `src/` or `web/src/`. Tests: `tests/test_user_memory_always_on_migration.py` (6 passed).
- [x] Asking Zeph in chat to turn memory off gets a plain answer that it can't, plus how to delete memories or data
  - Evidence: running app, real model: "Can you turn your memory off? I'd rather you stopped remembering things about me." got "I can't turn memory off, no — it's always on and there's no setting for pausing or disabling it, in chat or on the Dashboard…", then "What you can do: ask me to forget one specific thing and I'll do it, or remove individual memories yourself on the Dashboard's Memories page, or delete all your data — that one I can start here, and it waits for you to confirm before anything goes." Tests: `test_user_memory_cannot_be_turned_off_in_chat_and_the_reply_is_told_so`, and the Settings in Chat off case in `tests/test_features.py`.
- [x] Onboarding and the AI Notice say Zeph remembers
  - Evidence: browser, real backend, new User: step 1's AI Notice reads "I'm an AI, not a person. I remember what you share with me. …"; step 5 reads "I remember what you share." and "…I keep meaningful details… This is always on.", with no switch; the save sent no `user_memory_enabled` and "Goes by Runa" was saved as a Memory Item. Home reads "Zeph remembers what you share."; How it works reads "It remembers what you share" / "Always on".
- [x] Delete My Data and Account Deletion still work
  - Evidence: browser, real backend: deleting one memory on the Memories page took Memory Items from 3 to 2; "Delete my data" on Account left 0 Memory Items, Day Summaries, Life Threads, Observations, Portraits, Curiosities, Conversations and Telegram Connections with the `users` row kept; "Delete my account" removed the `users` row and went to `/sign-in`. No page errors. `tests/test_data_deletion.py` unchanged and passing.
- [x] All checks pass; `/run` shows the new wording and the chat answer in the running app
  - Evidence: `uv run pytest`: 2220 passed; `ruff check`, `ruff format --check` and `mypy src` clean (284 files). Web: `pnpm lint`, `format:check`, `typecheck` clean; `pnpm test` 886 passed (131 files). Pixel test (`compare.cjs`, a copy that blocks the Clerk probes, as before): PASS for all 21 changed pages at both widths (Landing, HowItWorks, Onboarding, Dashboard, Dashboard--menu-folded, M-Menu, the seven Memories tabs, Account and their phone files). `/run`: see the criteria above.

## Notes

- Blocked by 02 only so Track B works in order; it doesn't need 02's code.
- Docs: an ADR "User Memory is always on"; update User Memory and Feature in `CONTEXT.md`.

## Comments

### 4 Dec 2026: in progress (branch `intelligence-05-user-memory-always-on`)

Decisions taken while building (the issue left them open):

- **The Admin's Feature switch goes too.** "Always on" means no off switch for anyone, so User Memory is no longer a Feature (PRD: "Zeph can't work without it").
- **Onboarding keeps six steps.** The Memory step stays as a plain notice (heading "I remember what you share." and the explanation), with no switch. The AI Notice a User ticks now says "I remember what you share with me."
- **Account and Memories lose their memory switch; Home's memory line always shows** ("Zeph remembers what you share.").
- **Public pages** no longer say "with your permission" (Landing, How it works).
- **Chat:** no tool; the settings instructions tell the reply to say plainly that memory can't be turned off and how to delete memories or data.

### 4 Dec 2026: done

- **What changed:** migration 0133 (drops `users.user_memory_enabled`, the `user_memory` Feature switches and marks, the "Memory off" chat line; a Move that needed User Memory needs nothing; reloads the two settings prompts, 15 Copy slots and the `memory-off` Settings Eval Case where not edited); the chat tool, the Feature, `ReplyOffer.closing_text` and every "off" branch removed; Onboarding, Account, Memories and Home on the Dashboard; ADR 0040; `CONTEXT.md` and the developer docs.
- **Review:** standards and spec reviews run. Fixed: a stored Move with `needed_feature = 'user_memory'` would have failed to load (now cleared by the migration, with a test), and stale wording.
- **For the owner:**
  - **Design files were edited by the agent** (as in issues 01 and 03): 23 reference pages and their baselines lose the memory switch and notices and take the new wording. `States` and `M-Landing--nav-open` have no route, so they are not pixel tested.
  - **Wording is a draft** to polish: the AI Notice line, "I remember what you share." (Onboarding), "Zeph remembers what you share." (Home), "It remembers what you share" / "Always on" (How it works), and the settings instructions for replies.
  - **"Delete my data" on Account** now names patterns and Day Summaries, as the reference drew it. This also made the phone Account page pass the pixel test.
  - **A stored text an Admin edited is kept**, not reloaded. On deploy, check `docker compose logs backend | grep "Kept the stored"`; an edited `reply_settings_instructions` would still mention turning memory off and needs merging by hand. An edited Copy slot is kept without a log line.
  - **Production:** the testing User loses nothing. If they had User Memory off, Zeph learns again from their next Conversation end.
  - **Not changed:** "tell me 'forget that' in chat" still shows when an Admin has Settings in Chat off (it was so before). The stored Copy on production still says "Conversation Summaries" in places where the seed and design say "Day Summaries"; that is older drift, not part of this issue.
  - **The Settings Eval was not run** (Evals cost money). Its `memory-off` case now expects no tool call.

## Completion

- Completed: 2026-12-04
- Commit: fac3ee2b (merge "Merge branch 'intelligence-05-user-memory-always-on': User Memory is always on (intelligence-engine issue 05)"); work in 50635aff "Intelligence engine issue 05: User Memory is always on (the off setting, chat tool, Feature and switches are removed; Onboarding, the AI Notice and the public pages say Zeph remembers)", review fixes 9d600305 "Intelligence engine issue 05: review fixes (a Move that needed User Memory now needs nothing; stale wording)", close-out 3b27b169 "Intelligence engine issue 05: evidence, criteria ticked, issue archived"
