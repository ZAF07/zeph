# 07 — Check-ins and named times

Status: completed
Type: feature
Track: B
Blocked by: 03, 05
Grill: Q5 (Check-in uses #1), Q6 (named times and edge cases), Q14, Q15
PRD stories: 13–15, 30, 31, 33, 54

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

Zeph picks up promised topics and fresh Leads on its own, even when the User doesn't write first.

- **Promised Topic opens the Check-in.** When a Check-in is due and a Promised Topic's `raise_from` has come, the Check-in opens with it, gently. Fauziah's 07:30 SGT Check-in would have opened on her family topic, not the dog with cancer.
- **Named time.** A Promised Topic with a time ("tomorrow morning", "tonight after work") that hasn't been raised by then is sent at that time like a Journey Follow-up: outside Check-in limits, sent even inside Quiet Hours (they chose it), in the User's current time zone (travel). Reuse the Journey Follow-up scheduling. Raised by the User first → nothing sent.
- **Lead in the next day's Check-in.** A Lead from yesterday's chat may open the Check-in, feeling-first only, never a probing question: "Morning Fauziah. Been thinking about what you said yesterday about your daughter and twin. How are you feeling about it today?" Only the day after the chat it came from; not if her last word on it was a brush-off; counts as one of the Lead's 2 tries.
- **Prod measures.** Write the read-only selects (per User per week) into `docs/message-pipeline/README.md` or a script in the knowledge pipeline's prod-select style: Openings where Zeph moved the Journey or aim; Promised Topics raised on the chosen day; Leads finding a 2nd Occasion within 2 chats; Leads becoming a Journey; hold-backs logged with no valid reason; Life Map aims waiting more than 3 chats. Times in the User's time zone.

## Acceptance criteria

- [x] A due Check-in with a Promised Topic opens with it (World test, Singapore User, clock moved)
- [x] Named time with no chat by then → sent at that time, inside Quiet Hours too (test); the User raised it first → not sent (test)
- [x] A User who moved to London gets it at London's morning (test)
- [x] Next-day Check-in opens feeling-first on a Lead; not two days later; not after a brush-off; counts as a try (tests)
- [x] Check-in Eval cases: feeling-first Lead opener vs a probing first message (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [x] Prod measure selects written and run once read-only on prod; results in Comments (baseline)
- [x] CONTEXT.md Promised Topic fully marked built
- [x] `/run`: chat promising "tomorrow morning", shift timestamps to the next morning (don't wait): the Check-in or named-time message raises it; a Lead chat → next morning's Check-in is feeling-first; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/moment-to-journey/issues/03-promised-topic-in-chats.md`
- `.scratch/moment-to-journey/issues/05-lead-in-the-chat.md`

## Comments

**11 Dec 2026, plan** (branch `worktree-check-ins-and-named-times`).

- **Opener rules (core, no I/O)** in a new `core/check_in_openers.py`: what may open a due Check-in, in grill Q5 order: a Promised Topic whose `raise_from` has come (day-only or a time already past), else a Lead Curiosity from the chat of the day before (User's time zone), not brushed off, tried fewer than 2 times. Nothing while the latest state is Overwhelmed.
- **Check-in:** when an opener exists, code offers only the Kinds that ask a Curiosity (past the weekly Curiosity limit, as a Promised Topic skips the pace), lists only the opener, and adds a code-built note: Promised Topic → open with it gently; Lead → feeling-first only, never a probing question (the owner's example). A skip or another Curiosity → asked once more → still not → logged, and the opener stays waiting. Sent → marked raised (one of the Lead's 2 tries). No change to `check_in_prompt`.
- **Named time:** a Promised Topic gets `named_time` (the User named a time of day). A new scheduler step sends it at that time if no chat came since then, the same local day, in the User's current time zone, inside Quiet Hours too, past Check-in limits; held by a Check-in Pause, Overwhelmed, mid-chat (the reply raises it), no Telegram. Saved as a Journey Follow-up with a new `curiosity_id` (so Check-ins right after skip it, a reply links the Curiosity to its chat, and Check-ins see it as covered). A new prompt writes it (`promised_topic_follow_up_prompt`, new key, loads by itself, no reload needed).
- **Lead chat day:** new `curiosities.lead_chat_day` (the User's local day of the chat a Lead came from), set when the Lead is saved; `created_at` is the Conversation-end time and can fall on the next day.
- **The chat after a Lead Check-in:** the Lead it raised becomes the chat's Lead, so the probing question comes in a reply (asked within the carried-Lead limit).
- Migration 0183 (renumbered after the rebase on issue 06, which took 0182) with its own test; Check-in Eval kind with feeling-first vs probing cases (not run); prod measure selects in `scripts/moment_to_journey_measures/` run with the knowledge pipeline's `run_prod_select`.

**11 Dec 2026, implemented** (branch `worktree-check-ins-and-named-times`, migration 0183 after the rebase on issue 06, which took 0182).

Decisions made while building (owner may revisit):
- **Code puts the opener in the Check-in.** With a Promised Topic or Lead to open with, the Check-in model is offered only the Kinds that ask a Curiosity (past the weekly Curiosity limit), the opener is its one Curiosity, and it gets no Due Journey or unfinished aim. A skip is asked once more, then logged ("Check-in held back its opener") and saved as skipped; the topic stays waiting for the next chat. `check_in_prompt` did not change: the rules are a note code adds (`describe_opener_for_check_in`), like issues 03 and 05.
- **A Lead may open the Check-in only when no Promised Topic is due** (grill Q5 order). Lead openers apply to Leads saved from now on: old Leads have no `lead_chat_day` (grill Q12, no backfill).
- **"The day after the chat"** is the User's local day of their last message in that chat (`curiosities.lead_chat_day`), not when the Conversation-end step ran (it can run after midnight).
- **"Not after a brush-off"**: a brush-off already closes a Lead (issue 05); the rule also skips a waiting Lead whose last reaction was a brush-off.
- **Named-time sends reuse the Journey Follow-up machinery**: saved as a `journey_follow_ups` row with a new `curiosity_id` and no step, written by the Journey Follow-up model with a new prompt `promised_topic_follow_up_prompt`. So a Check-in due within the Follow-up window is skipped, later Check-ins see it as covered, and the reply links the Curiosity to its chat. Model Call Log step: `journey_follow_up`.
- **Named time rules** (`decide_named_time_send`): sent at the named time if no chat came since then, only on that same local day (after that it waits for the next chat or Check-in), inside Quiet Hours and past Check-in limits, in the User's time zone now. Held by a Check-in Pause, Overwhelmed, an open chat (its reply raises it), or no Telegram. The issue didn't say what a pause does; a pause means "no messages", so it holds.
- **Raised by the User first**: in a chat after the time, the reply marks it raised, so nothing is sent. Talked through before its time, the keeping prompt now closes it (one line added to `curiosity_keeping_prompt`, reloaded by 0183).
- **Blocked or refused named-time send**: taken back, and the Curiosity waits again with no named time, so it isn't retried (and re-written by the model) on every tick.
- **The chat after a Lead Check-in**: the Lead the Check-in raised is the chat's Lead (`ChatLead.opened_by_check_in`), so the Casual Planner is told the Check-in opened it, asks for another Occasion by the second reply (the carried-Lead limit), and its aim points at the Curiosity, so no second Lead Curiosity is written.
- **Not in the issue, added**: `check_ins.opener` ("promised_topic" or "lead"), because a Promised Topic loses its `promised` mark once kept, and the prod measure for Promised Topics needs to count Check-ins that raised one.
- **Check-in Eval**: there was no Check-in Eval kind, so this issue adds one, "Check-in opener" (`core/evals/check_in_opener_eval.py`, 4 cases in `seed/evals/cases/check_in_opener.yaml`): code checks the Check-in opens with the topic; the Judge checks the message (feeling-first, never probing). **Not run: ask the owner (Evals cost money).**

Known limits:
- A Check-in that still skips after the retry is only logged; code can't write the message itself.
- A named time of exactly 00:00 can't be told from "a day with no time" in old data; the new `named_time` mark covers new promises.
- After an earlier chat on the same day as a named time (before the time came), the send still goes at the time unless the keeping step closed the topic as talked through. That depends on the model reading the chat.
- "Leads becoming a Journey" is measured through Observations from the Lead's chat until issue 06 records which Lead a Pattern came from.

Prod check (read-only, 11 Dec 2026): prod is at 0176; its `curiosity_keeping_prompt` is `5b69e224…` (the seed 0179 replaces), so it reloads by itself; no hand-merge. `promised_topic_follow_up_prompt` is new and loads by itself. Steps for a later edit are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0183".

**Prod measures baseline** (`uv run python -m scripts.measure_moment_to_journey --since 2026-11-30`, run once read-only on prod, 11 Dec 2026 ~17:50 SGT; prod at migration 0176, before issues 01–07 deploy; weeks start Monday in the User's time zone, all Users in Asia/Singapore or Asia/Kuala_Lumpur):
- Openings moved: week of 7 Dec, Fauziah 7 of 12, zaf 25 of 47 (Asia/Singapore). Prod has no Casual `opening` field yet (issue 04), so these are Stage Planner replies only.
- Promised Topics raised / missed: can't run until 0183 (no `check_ins.opener`; promised columns come with 0179).
- Leads finding a 2nd Occasion: 0 rows (no Leads before issue 05 deploys).
- Leads becoming a Journey: can't run until 0177 (`observations.conversation_id`).
- Hold-backs with no valid reason: 0 rows.
- Life Map aims waiting more than 3 chats (now): Drey 5 (most 6 chats, Asia/Kuala_Lumpur), Fauziah 2 (most 8, Asia/Singapore), zaf 2 (most 5, Asia/Singapore).

**/run, 11 Dec 2026, worktree stack** (real models; sends go to the load-test chat channel and are read from the database; run Users are Admins in Asia/Singapore; all times Singapore time, SGT; timestamps shifted, not waited):
- **Named time** (Fauziah): 17:49 "my daughter and my twin never gave back the support I gave them … I'm giving up on them" → Lead asked at once ("has it gone like this with other people too?"). 17:50 "I need to go now. can we talk about my daughter and twin tomorrow morning?" → "Of course … Tomorrow morning, then." Chat ended (times 3 hours back): one Curiosity, purpose `lead`, `promised`, `raise_from` 12 Dec 09:00, `named_time` true, `lead_chat_day` 11 Dec. Shifted to the next morning (chat a day back, `raise_from` to 11 Dec 09:00, past; Quiet Hours set to 17:00–23:59 so now is inside them; no Check-in due). Next tick, 17:53: the named-time message was sent and saved as a Follow-up with the Curiosity (now `raised`, `times_raised` 1); no Check-in. Her reply "yeah actually my best friend did the same last year when my dad was sick" started a chat holding the named-time message first, linked the Curiosity to it and marked the Follow-up replied.
- **Promised Topic opens the Check-in** (Mei): "had a rough dinner with my mum … I snapped at her", then "anyway I'm exhausted, can we talk about it tomorrow?" → promised, `raise_from` 12 Dec 00:00 (a day, no named time). A Check-in made due before the shift was an ordinary "A casual hello" (its day hadn't come). Shifted a day and due again: 18:00 "Hey — we said we'd come back to the job stuff today. No pressure at all, but I've been wondering how you're feeling about it now. Happy to leave it if tonight's just for resting." (Kind "Something I've been wondering", `opener` promised_topic; Curiosity raised). Her reply "can't now, on the train. can we talk tonight after work?" ended with it promised again for 11 Dec 18:30, `named_time` true. Moved to 18:10 (past): 18:11 named-time send "Hey, you wanted to pick this back up today — the job, and your mum asking about it. No pressure if now's not the moment, but where's it all sitting right now?"
- **Lead → next morning's Check-in is feeling-first** (Arjun): "my boss took credit for my work in the team meeting again and I just smiled. I hate that I do that" → Lead asked; "hmm not sure. anyway gotta run, dinner" → kept as a waiting Lead Curiosity, `lead_chat_day` 11 Dec. A Check-in due the same day was an ordinary "A follow-up" (Lead from today's chat waits). Shifted a day and due again: 18:00 "Hey Arjun. Been thinking about what you said yesterday, about the meeting and smiling through it. How's it sitting with you today?" (`opener` lead; Curiosity `raised`, `times_raised` 1 = one of its 2 tries). His reply "still annoyed tbh. mostly at myself" → "Can I ask something? Was there ever another time, maybe at work or somewhere else, where you caught yourself staying quiet instead of saying the thing?" (Casual Plan `lead_choice: ask`, aim purpose `lead` pointing at the Curiosity).
- Found in the run and fixed: the first named-time message asked two questions and said "What I'm still curious about…". The new prompt now asks for exactly one question and never says what Zeph wants to learn; Mei's 18:11 message above is from the fixed prompt.

**Code review (11 Dec 2026)**: no hard standards breach. Fixed from it:
- **An unanswered Check-in or named-time send left its Promised Topic or Lead `raised` forever** (no Conversation ever judged it). Now `CheckInService.settle_unanswered_openers` runs on each tick, first: once `check_in_reply_window_hours` passes with no reply, a Promised Topic counts as put off (as with no answer in a chat), and a Lead waits for the next chat with its try counted, or closes after its 2nd (`settle_unanswered`). Checked in the running app: Mei's unanswered 18:11 named-time send, aged 25 hours, came back `waiting`, still promised, next chat, `promise_put_offs` 1.
- **Grill Q5 order**: an Overdue Due Journey now goes before a Lead opener (`opener_before_due_journey`); a Promised Topic still goes first.
- **One push per chat**: a chat that raised a Lead (also one a Check-in opened) pushes no Promised Topic in that chat.
- **Standards**: the named-time rules moved to their own module (`core/named_time_rules.py`); `OpenerKind` lives in `models.py`, `CheckIn.opener` uses it, and the Eval reuses it (no copy); a repeated Feature check was removed; the prompt examples and Eval seed cases no longer use the real testing friend's name or family (made-up Sam, Nadia, sister, son and brother).

Left as they are: a Lead opener also goes past the weekly Curiosity limit (Q14 doesn't say it should, but grill Q11 removed the pace for Leads and Promised Topics in chats, so the same applies here); the named-time send and the opener read the latest Understanding with one query per User or promise (only Users due one); the hold reasons are kept for the tests; and the limits listed above.

**Evidence per criterion (post-implement, 11 Dec 2026):**
1. `test_a_due_check_in_opens_with_the_promised_topic` (`tests/test_check_in_openers.py`; Singapore User, clock moved to Thu 12 Nov 07:30 SGT; only "Something I've been wondering" offered, the opener note shown, the Curiosity raised, `check_ins.opener` promised_topic); rules in `tests/test_check_in_opener_rules.py`; /run (Mei's Check-in).
2. `test_at_the_named_time_with_no_chat_it_is_sent_inside_quiet_hours` (23:00 SGT, Quiet Hours 22:00–07:30), `test_raised_by_the_user_first_in_a_chat_nothing_is_sent`, `test_talked_about_before_its_time_and_closed_nothing_is_sent`, `test_before_the_named_time_nothing_is_sent` (`tests/test_named_time_sends.py`); /run (Fauziah 17:53 SGT inside Quiet Hours 17:00–23:59; Mei 18:11 SGT).
3. `test_a_user_who_moved_to_london_gets_it_at_londons_morning` (not sent at 09:00 Singapore time, sent at 09:00 London time); rule test of the same.
4. `test_a_lead_from_yesterdays_chat_opens_it_feeling_first` (raised, `times_raised` 1 = a try), `test_a_lead_two_days_later_does_not_open_it`, `test_a_lead_last_brushed_off_does_not_open_it`, `test_after_the_lead_check_in_the_chat_asks_for_another_occasion`, `test_an_unanswered_lead_check_in_counts_as_a_try_and_waits`; /run (Arjun).
5. New Eval kind "Check-in opener", 4 cases in `seed/evals/cases/check_in_opener.yaml` (3 feeling-first Lead openers with a never-probing rule, 1 Promised Topic); `tests/test_check_in_opener_eval.py` (a feeling-first opener passes, a probing first message fails, a skip fails). **Not run: ask the owner.**
6. Migration 0183 (`0183_check_in_openers.py`) reloads `curiosity_keeping_prompt` with `reload_prompt_unless_edited`; reload and edit-kept tests in `tests/test_check_in_openers_migration.py`; prod's copy is unedited (read-only check), so no hand-merge; steps for a later edit in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0183".
7. Six selects in `scripts/moment_to_journey_measures/`, run by `scripts/measure_moment_to_journey.py` (the knowledge pipeline's `run_prod_select`); `tests/test_moment_to_journey_measures.py` checks each is one read-only select that runs. Run once on prod; baseline above (prod at 0176, so two selects wait for 0177/0183 to deploy).
8. CONTEXT.md Promised Topic: "Fully built 11 Dec 2026, moment-to-journey issue 07 …"; Lead: "Day-after Check-in built …"; Journey Follow-up names named-time sends.
9. /run evidence above (named time, Promised Topic Check-in, Lead Check-in feeling-first and the chat after it, an unanswered send settled).
10. After the rebase on issue 06: `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 1560 files already formatted; `uv run mypy src` → no issues in 392 source files. Full suite `uv run pytest` → 3988 passed, 10 errors in `tests/test_lead_to_pattern_migration.py` (issue 06's saved Pattern prompt had moved with my renamed `seed_prompts_before_0182` folder; moved back in 01b5b5ea, then that file and this issue's migration test: 11 passed). Dashboard: `pnpm typecheck`, `pnpm lint`, `pnpm format:check` clean; `pnpm test` 947 passed.

## Completion

- Completed: 2026-12-11
- Commit: 9fc25d74 (merge into main; feature commits 9228402f, a0f851d3, 292eda5f, 01b5b5ea, 73ccb22e on `worktree-check-ins-and-named-times`)
