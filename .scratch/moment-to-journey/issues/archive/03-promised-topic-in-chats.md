# 03 — Promised Topic in chats

Status: completed
Type: feature
Track: B
Blocked by: conversation-director 22
Grill: Q5, Q6 (catching and day timing), Q9, Q10 B, Q11, Q13
PRD stories: 29, 32, 34–37, 24 (Promised first in the window)

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

When a User asks to come back to a topic ("can we talk about my daughter and twin tomorrow?"), Zeph keeps its word: the topic comes first at the next calm Opening.

- **Store.** New `promised` (yes/no) and `raise_from` (a date-time) on Curiosities, migration with its own test.
- **Catching.** At Conversation end, the Curiosity keeping step marks `promised` when the chat shows the User asked to continue or Zeph agreed to come back, and sets `raise_from` in the User's time zone: "tomorrow" → that date's start; "tomorrow morning" / "tonight after work" → that time; vague ("some other time") → no date (next chat). **"Tomorrow" said before 4 am local means the same date.** Times follow the User's current time zone.
- **Raised first.** Order at an Opening: Promised Topic, then a Journey with an agreed time or Overdue (exists), then the Due Journey. The Director is shown a waiting Promised Topic and goes Casual for it, keeping the Due Journey waiting. Code puts it in the Casual plan; the model can't drop it. Issue 22's reason list gains `promised_topic_first`.
- **Holding it:** only Overwhelmed (02; until then, struggling) or the User saying "not today" holds it. "Not today" → next chat, still first. A second "not now" clears `promised` (an ordinary Curiosity). Something urgent from the User comes first; the Promised Topic waits for the next calm moment in that chat. Raised by the User first → counts as raised.
- **Pace:** a Promised Topic skips the Curiosity pace.
- **One push per chat:** once asked (answered or not), later Openings in that chat go to other aims.
- **Window:** when a Journey slot frees, a Promised Topic's Journey (if it has one) starts first.
- Check-ins and named-time sends are issue 07; this issue covers chats only.

## Acceptance criteria

- [x] Migration adds `promised` and `raise_from`, with its own test; old Curiosities unchanged
- [x] A chat where the User asks to continue tomorrow ends with a `promised` Curiosity, `raise_from` = tomorrow in their time zone (World test, Singapore User)
- [x] Rule tests: "tomorrow" at 01:00 local = same date; at 22:00 = next date; "tomorrow morning" sets a time; vague sets none; a User in London vs Singapore
- [x] Next day's first calm Opening raises it, even with a Due Journey waiting (World test)
- [x] "Not today" moves it to the next chat; a second "not now" makes it ordinary (test)
- [x] Urgent first message → handled first; the topic comes at the next calm moment (test)
- [x] The User raises it first → marked raised, not raised again (test)
- [x] Skips the pace; only one Promised push per chat (tests)
- [x] `promised_topic_first` accepted as a hold-back reason for the Stage Planner (test)
- [x] Curiosity keeping Eval cases for catching promises (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [x] CONTEXT.md Promised Topic marked built (chats part)
- [x] `/run`: replay "can we talk about this tomorrow?", shift timestamps a day (don't wait), send "morning!": the reply raises the topic; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/conversation-director/issues/22-stage-planner-not-now-hands-to-casual.md`

## Comments

**11 Dec 2026, implemented** (branch `worktree-promised-topic-in-chats`).

Decisions made while building (owner may revisit):
- **`raise_from` has no time zone.** It is what the clock reads where the User is (`timestamp without time zone`), compared with their local time on each reply. So "tomorrow 09:00" follows a User who travels, as grill Q6 asks.
- **"Tomorrow" counts from the User's last message in the chat**, read in their time zone (not from when the Conversation end runs, which is later and may be past midnight). The keeping model only says `raise_day` (`today` / `tomorrow` / a date / null) and `raise_time` (`HH:MM` / null); code works out the date (`plan_raise_from` in `core/promised_topics.py`), so the 4 am rule is code, not a prompt wish.
- **Only one prompt changed** (`curiosity_keeping_prompt`). The Director, the Casual Planner and the Stage Planners are told about a waiting Promised Topic by a note code adds to their input, so no other seed prompt changed and nothing needs a hand-merge. The grill wanted the rule enforced by code, and this also keeps clear of issue 02 and 04's prompt edits.
- **How the model "can't drop it".** The Casual Plan form has `promised_topic`: `raise` (default, also for a missing or odd value), `they_raised_it`, `not_today`, `urgent_new_topic`. Anything else raises it. On `raise` it is the reply's only Curiosity, whatever the Need, the pace or the per-chat limit say. A reply that still leaves it out (found by the asked check) keeps it waiting, so the next reply raises it.
- **"Not today" has its own count** (`curiosities.promise_put_offs`, a third column the issue didn't list; found in review, since `times_raised` is already 1 when Zeph asked the Curiosity before it was promised). Raised and put off once ("not today", or no answer at all): back to waiting, still promised, next chat. Put off in a second chat in a row: ordinary, waiting, due again after the usual wait (3 days by default). A new promise starts the count again.
- **Urgent holds it for 2 replies in a row at most.** After that, code raises it whatever the plan says (grill Q10 B: Zeph makes the opening within 2 replies). The planner is told so.
- **A promise talked about is kept**: it is no longer promised and is judged like any Curiosity. If they name a new time ("not today, tomorrow morning?"), the keeping step marks it promised again.
- **Mid-story counts as `urgent_new_topic`** in the Casual Planner's note (the issue lists only urgent; the grill's Opening rule says never cut in mid-story).
- **Overwhelmed holds it** (issue 02 merged before this; Hurting does not hold it).
- **A Promised Topic is exempt** from "every new Curiosity needs a purpose and target" and from the waiting limit, so a promise is never lost to a rule.
- **Window:** a Promised Topic "has a Journey" when its Curiosity points at a Formulation (`formulation_id`). That is rare today; the pick is ready for it (`DueFacts.promised_journey_ids`).
- **Check-ins:** a Check-in never asks a Promised Topic until issue 07 builds that (else the Check-in would mark it raised and the next chat would not raise it first).
- **Known limits (from the code review):** (1) while a Journey is under way in the same chat, raising the topic depends on its Stage Planner giving `promised_topic_first` (a note, not code); a chat that starts fresh is code-enforced. (2) "Tomorrow" counts from the User's last message, so said at 03:30 with a last message at 04:10 lands a day late. (3) The window rule only bites when a second due Promised Topic waits after one was raised in the chat, since while one is due no Journey is due at all.
- **Eval:** there was no Curiosity keeping Eval, so this issue adds the Eval kind and its cases (see below). **Not run.**

Prod check (read-only, 11 Dec 2026): prod is at 0176 and its `curiosity_keeping_prompt` hash is `5b69e224…`, the seed 0179 replaces, so it reloads by itself. No hand-merge. Noted in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0179".

**/run, 11 Dec 2026, worktree stack** (real models, sends logged by the load-test chat channel; run User "Fauziah", `Asia/Singapore`, Admin; all times Singapore time, SGT):
- 14:10 SGT: "my daughter and my twin never gave back the support I gave them. most people around me don't really care. I'm giving up on them" → a listening reply.
- 14:11 SGT: "I need to go now. can we talk about my daughter and twin tomorrow?" → "Yeah of course. Tomorrow it is." / "Go on, we'll pick it up then."
- Conversation ended by moving its times 3 hours back. The keeping call saved one Curiosity: `promised = true`, `raise_from = 2026-12-12 00:00:00` (tomorrow's start, SGT), `state = waiting`, no "not before" or "ask by" day. Question: "We said we'd come back to this — what was it you gave your daughter and your twin, and what happened when you needed something back?"
- Shifted a day (not waited): chat times 21 hours back (so it reads 10 Dec 14:11 SGT), `raise_from` one day back (11 Dec 00:00).
- 11 Dec 14:12 SGT: "morning!" → "Morning! Good to see you back." / "Can I pick up where we left off? You were going to tell me what you gave your daughter and your twin, and what happened when you needed something back. No rush — just take it at your pace."
- After it: the Curiosity is `raised`, `times_raised = 1`; the Casual Plan form has `promised_topic: raise` and its one Curiosity marked promised; the asked check ran once.

**Curiosity keeping Eval (new, not run):** Eval kind `curiosity_keeping` (`core/evals/curiosity_keeping_eval.py`), 9 cases in `seed/evals/cases/curiosity_keeping.yaml`: tomorrow, tomorrow said at 01:10 (same date), tomorrow morning, tonight after work, a vague time, Zeph offers and they agree, a plain goodbye (not promised), "let's not talk about this again" (not promised), and a London User. Each case runs the real keeping call on a made-up chat and code checks `promised` and `raise_from`. It shows on the Dashboard Evals page like the others. **No Eval was run: ask the owner first (they cost money).**

**Code review (11 Dec 2026):** no hard standards breach. Fixed from it: the put-off count, a promise no longer lost when the User never answers, the 2-reply cap on "urgent", Check-ins kept away from Promised Topics until 07, a wrong docstring and two nested calls. Left as they are, with the limits listed above.

**/run again on the final code, 11 Dec 2026** (after the review fixes and the rebase on issue 02; fresh worktree database at migration 0179, real models, same run User, SGT):
- 14:41 SGT: "I have to go. can we talk about my daughter and twin tomorrow morning?" → "Yeah of course. Tomorrow morning it is."
- Conversation ended (times moved 3 hours back). Saved: `promised = true`, `raise_from = 2026-12-12 09:00:00` ("tomorrow morning", SGT), `promise_put_offs = 0`.
- Shifted a day (chat times 21 hours back, `raise_from` to 11 Dec 09:00), then 14:44 SGT "morning!" → "Morning! Well, afternoon now — I see you took the resting bit seriously 😄" / "Can I go back to something from yesterday? About the support you were giving them — what did that actually look like, day to day? And how long had it been going on?" The Curiosity is `raised`, `times_raised = 1`.
- 14:44 SGT "not today please, maybe another day" → "Of course. Not today then." The Casual Plan read `curiosity_taken: brushed_off`.
- That Conversation ended (times moved back): the Curiosity is `waiting`, still `promised`, `raise_from` empty (next chat), `promise_put_offs = 1`.

**Evidence per criterion (post-implement, 11 Dec 2026):**
1. Migration 0179 (`0179_promised_topics.py`) adds `promised`, `raise_from` and `promise_put_offs`; `tests/test_promised_topics_migration.py` (4 tests; old rows: not promised, no time, 0 put-offs).
2. `test_asking_to_continue_tomorrow_ends_with_a_promised_topic_in_their_time_zone` (Singapore User, said 04:01 SGT → next date); both /runs above.
3. `tests/test_promised_topic_rules.py`: tomorrow at 01:00 and 03:59 = same date, at 04:00 and 22:00 = next date, "tomorrow morning" sets 09:00, vague or past sets none, the same moment read in London vs Singapore.
4. `test_the_next_days_first_opening_raises_it_even_with_a_due_journey_waiting` (the Director picked the Due Journey; code made it Casual, no Journey marked due); /run "morning!".
5. `test_not_today_moves_it_to_the_next_chat_and_a_second_not_now_makes_it_ordinary`, `test_not_today_said_before_zeph_asks_counts_as_the_first_not_today`, `test_a_curiosity_zeph_asked_before_keeps_its_first_not_today`; second /run.
6. `test_something_urgent_comes_first_and_it_is_raised_at_the_next_calm_moment`, `test_after_two_urgent_replies_in_a_row_code_raises_it`.
7. `test_raised_by_the_user_first_it_counts_as_raised_and_is_not_raised_again`.
8. `test_it_skips_the_pace_and_only_one_is_pushed_per_chat`, `test_the_model_cannot_drop_it`.
9. `test_promised_topic_first_holds_the_journey_back_while_one_waits`, `test_promised_topic_first_with_none_waiting_counts_as_no_reason`, `test_a_stage_planner_may_hold_its_journey_back_for_a_promised_topic`.
10. New Eval kind and 9 cases (`seed/evals/cases/curiosity_keeping.yaml`); **not run**.
11. Migration 0179 uses `reload_prompt_unless_edited` for `curiosity_keeping_prompt`; reload and edit-kept tests pass; prod's copy is unedited, so no hand-merge.
12. CONTEXT.md Promised Topic entry: "Built for chats 11 Dec 2026, moment-to-journey issue 03 …"; the Eval entry names the Curiosity keeping Eval.
13. Two /runs above (the second on the final code).
14. `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 1529 files already formatted; `uv run mypy src` → no issues in 382 files. Full suite after the rebase on main (with issue 02): `uv run pytest` → **3691 passed in 19m46s**. Dashboard: `pnpm typecheck`, `pnpm lint`, `pnpm format:check` clean; `pnpm test` 944 passed.

## Completion

- Completed: 2026-12-11
- Commit: 120e1efb (merge into main; feature commits bf792d70, 05d9f6e9, 8f88d224 on `worktree-promised-topic-in-chats`)
