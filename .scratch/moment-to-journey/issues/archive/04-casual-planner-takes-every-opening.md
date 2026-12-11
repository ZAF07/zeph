# 04 — Casual Planner takes every Opening

Status: completed
Type: feature
Track: A
Blocked by: conversation-director 22
Grill: Q9, Q10 (shared Openings, never chase, Life Map), Q11
PRD stories: 44–47, 49–53

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

The Casual Planner stops waiting. At every Opening it asks toward its aim, unless it has a listed reason.

- **Shared Openings.** The same Opening definition and prod examples issue 22 put in the Director prompt ("For sure man", "One hundred percent", "Haha right?! Love that guy", "He does yeah", a complete answer to Zeph's question) go in the Casual Planner prompt. Mid-story, Overwhelmed (struggling until 02), busy and leaving are never Openings.
- **Learning Aim rule rewritten.** Replace "ask toward the aim only at an opening… never chase it. If no opening comes, it waits" with: at an Opening, ask toward the aim unless a listed reason applies (issue 22's list). "Never chase" now means: not again after a brush-off, never cutting in mid-story. Normal aims (Life Map, Natural chat) don't "make an opening"; that is only for Leads and Promised Topics (03, 05).
- **Life Map gets its turn.** A Life Map aim that has waited 3 chats gets the first free Opening (after any Promised Topic or Lead push for that chat).
- **No fixed Curiosity gap.** Remove `replies_between` and the directness-based spacing. Keep backing off: brush-offs in a row (the Admin number, 2) → no saved Curiosities for the rest of that chat. Directness still sets how Zeph asks, not how often.
- **Check-in input wording.** A Check-in Zeph chose not to send reads "Zeph didn't send one (<reason>)", e.g. "(daily limit reached)", "(a Journey Follow-up went out)". An unanswered one still reads "<kind>, no reply".
- **Logs.** The Casual plan log shows whether the reply took an Opening, and the reason when it didn't.
- Target behaviour (owner): "F: Pancakes ate all his food today! / Zeph: Love that 😄 How's his energy been? / F: Better, he's following me around again. / Zeph: That's a good sign. …" Two Openings, two questions, no gap.

## Acceptance criteria

- [x] Casual Planner prompt has the shared Opening examples and the rewritten Learning Aim rule
- [x] Two Openings in a row both ask toward an aim (World test, the Pancakes exchange)
- [x] Mid-story messages get no aim question (test)
- [x] After 2 brush-offs in a row, no saved Curiosity is offered for the rest of the chat; the next chat may (test)
- [x] `replies_between` removed (setting migration with its own test); pace no longer counts replies
- [x] A Life Map aim waiting 3 chats is offered at the first free Opening (test)
- [x] Check-in input shows "Zeph didn't send one (<reason>)" for skipped and "<kind>, no reply" for unanswered (rule test)
- [x] Casual plan log shows Opening taken / reason (test)
- [x] Casual Planner Eval cases from the prod Openings (zaf 11 Dec, e.g. "One hundred percent" at 09:35 SGT) (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [x] ADR-0033 and ADR-0037 noted as changed by ADR-0049 (status lines)
- [x] `/run`: replay the Pancakes exchange; both replies ask; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/conversation-director/issues/22-stage-planner-not-now-hands-to-casual.md`

## Comments

**11 Dec 2026, built.** Evidence per criterion. Times are the run User's own zone, Asia/Singapore (SGT).

- **Prompt has the shared Opening examples and the rewritten Learning Aim rule:** `casual_planner_prompt` section "8. Take every Opening" carries the Director's definition and prod examples, what is never an Opening, "two Openings in a row get two questions", the three reasons to hold back and the new meaning of "never chase". Tests: `test_the_casual_planner_prompt_shares_the_directors_opening_definition`, `test_the_learning_aim_rule_is_rewritten` (`tests/test_casual_planner_takes_every_opening_migration.py`).
- **Two Openings in a row both ask:** World tests `test_two_openings_in_a_row_both_ask_toward_the_aim` and `test_a_plan_that_holds_back_at_the_second_opening_is_asked_again_and_asks` (`tests/test_casual_openings.py`). The plan says `opening`; a hold-back with no listed reason is asked for once more (`take_the_opening`).
- **Mid-story gets no aim question:** `test_a_mid_story_message_gets_no_aim_question_and_no_second_ask`, and `test_a_life_map_curiosity_that_waited_long_still_waits_mid_story`.
- **2 brush-offs in a row → none for the rest of the chat; the next chat may:** `test_after_brush_offs_in_a_row_none_is_offered_for_the_rest_of_the_conversation`, `test_after_backing_off_the_next_conversation_is_offered_one_at_once`, `test_one_engaged_answer_ends_the_backing_off_in_the_same_conversation` (`tests/test_curiosity_pace_in_replies.py`); rules in `tests/test_curiosity_pace.py`.
- **`replies_between` removed; pace no longer counts replies:** migration 0180 deletes `curiosity_replies_between`, `_gentle`, `_direct` and `curiosity_back_off_days` (it only doubled the gap), logging the stored values first. Test: `test_the_fixed_gap_settings_are_deleted_and_backing_off_is_kept`. `casual_plans.count_since` is gone. `test_the_next_reply_is_offered_a_curiosity_whatever_their_directness` (gentle, balanced, direct).
- **A Life Map aim waiting 3 chats is offered at the first free Opening:** `test_a_life_map_curiosity_that_waited_three_chats_gets_the_first_free_opening`. New Admin setting `life_map_chats_to_wait` (3).
- **Check-in input wording:** rule tests in `tests/test_check_in_input_wording.py` (`describe_not_sent`, `describe_recent_check_ins`).
- **Casual plan log shows Opening taken / reason:** `casual_plan_shape.opening` in the Model Call Log, asserted in every `tests/test_casual_openings.py` test (`taken`, `mid_story`, `asked_to_stop`, `urgent_new_topic`, `leaving`, `overwhelmed`, `held_back_without_valid_reason`); Dashboard line "Opening: …" (`web/src/lib/model-calls.test.ts`). A hold-back without a valid reason is also a backend warning.
- **Eval cases from the prod Openings (not run):** 10 `opening-…` cases in the Understanding Eval (it is the Eval that runs the Casual Planner), with a new `opening` expectation: zaf's 11 Dec turns "One hundred percent" (09:35 SGT), "For sure man" (10:10 SGT), "Haha right?! Love that guy", "He does yeah" and the complete answer (09:29 SGT), friends' names changed; the Pancakes pair; mid-story; leaving; asked to stop; urgent news. `tests/test_opening_eval_cases.py`. **No Eval was run: they cost money. Owner to say when.**
- **Prompt migrations use `reload_prompt_unless_edited`:** 0180, for `casual_planner_prompt` and `check_in_prompt`. Prod checked read-only (11 Dec 2026, at 0176): both are unedited (`8ee524cc…`, which 0178 reloads first, and `79fb9bdf…`), so both load by themselves. Hand-merge steps, in case one is edited before the deploy, are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0180".
- **ADR-0033 and ADR-0037 noted as changed by ADR-0049:** status lines added; ADR-0049 says what is built.
- **/run (worktree stack on migration 0180, real models, load-test chat channel, Admin run User "Fauziah" in Asia/Singapore, 11 Dec 2026 14:28 to 14:35 SGT).** One Casual Planner call per message; none needed the second ask.
  - "Pancakes ate all his food today!" → `opening: taken`. Reply: "Yesss! The old Pancakes is back 😄" / "Did he go off his food there for a bit, or was it just one of those fussy days?"
  - "Better, he's following me around again." → `taken`. Reply: "Oh that's a good sign. Shadowing you around the place means he's feeling like himself again" / "So what's he like now he's back on form? What kind of animal is Pancakes, and what does he get up to all day?" Two Openings, two questions, no gap.
  - Mid-story: "…the vet looks at me and says something I really did not expect" → `mid_story`. Reply: "Wait, what did the vet say? Don't leave me hanging here" (no aim question). When the story ended → `taken`, "What was he like when you first got him?". "For sure" → `taken`, "So what's the most Pancakes thing he does?…".
  - Life Map: a seeded "Work and career" Curiosity saved 3 days before, with 3 Conversations since. The planner was shown "[1] … Has waited 3 chats: ask it at the first free Opening." and the reply asked it at once: "Does he pull that stunt while you're actually trying to work on it? What is it you do, by the way?" It was marked raised.
  - Brush-offs (with `curiosities_per_conversation` set to 5 in the worktree): after one brush-off the next reply was still offered "[1] Did the new desk arrive?"; after a second in the same chat the planner was shown "whose time has come: None." and asked a plain question. Next chat (times shifted back, not waited): "hey, back home now" → "Welcome back! So did the new desk turn up while you were out?"
  - Check-in input: with seeded recent Check-ins the Check-in model was shown "- 10 Dec 2026: Zeph didn't send one (daily limit reached)", "- 9 Dec 2026: Zeph didn't send one (a Journey Follow-up went out)", "- 8 Dec 2026: A casual hello, no reply".
  - Dashboard (signed in as a test Admin): the trace page's Casual Planner card shows "Opening: Taken"; Platform settings shows "Brush-offs before backing off" and "Chats a Life Map Curiosity waits" (3), and no "Fewest replies between Curiosities" or "Days of doubled spacing".
- **Checks:** see Completion.

**Decisions made while building (owner may revisit):**
- **One field, checked by code.** The plan says `opening`: `taken`, not an Opening (`mid_story`, `busy`, `leaving`) or a listed reason (`overwhelmed`, `asked_to_stop`, `urgent_new_topic`). Any other value, or `overwhelmed` when the Understanding doesn't say so, is asked for once more, then used and logged as "held back without a valid reason" (ADR-0049: "a plan that neither moves the step or aim nor gives a listed reason is retried once"). Cost: at most one more planner call on such a turn. The issue only asked for the log; the retry is what makes the rule code-enforced.
- **A plan that leaves `opening` out** counts as holding back without a valid reason, as long as the stored prompt names the `"opening"` field. An Admin-edited prompt without the field keeps working: nothing is checked or logged for it. While the Understanding says Overwhelmed, the call is saved as `overwhelmed` whatever the plan said.
- **"Waited 3 chats"** means 3 Conversations started since the Curiosity was saved, or last asked, not counting the current one. A new Admin setting holds the 3. Code puts it first and marks it; if the plan takes the Opening but doesn't ask it, it is asked once more to ask it (following up a Curiosity already asked comes first). Every Conversation started since counts, also one where it couldn't be asked (they were Overwhelmed, or it was only a notice). Per-Conversation and per-Need Curiosity rules still apply.
- **`curiosity_back_off_days` is removed too:** it only doubled the gap that no longer exists.
- **Check-in reason words:** the daily limit, a Journey Follow-up and a Telegram block get short fixed words; the Check-in model's own skip reason is shown as it wrote it.
- The Check-in prompt gained one sentence saying "Zeph didn't send one" was Zeph's own choice.
- **Code review (11 Dec 2026), fixed:** a plan leaving `opening` out skipped the check; a long-waited Life Map Curiosity could be passed over for another saved one; the log could say `taken` while Overwhelmed; a wrong log line when the second ask failed; small naming and docstring points. The /run above was made before these fixes, so the Pancakes exchange was replayed on the final code and prompt (rebuilt worktree backend, 15:10 SGT): "Pancakes ate all his food today!" → `taken`, "…What was he like when you first got him?"; "Better, he's following me around again." → `taken`, "Ha, he's decided you're his again. How long's he been trailing you round the house like that?". The World and rule tests cover the fixes (`test_a_plan_that_leaves_the_opening_out_is_asked_again`, `test_an_admins_prompt_without_the_opening_field_is_used_as_it_is`, `test_while_they_are_overwhelmed_the_log_never_says_the_opening_was_taken`, `test_asking_another_saved_curiosity_still_passes_the_life_map_one_over`).
- **Known limits:** the model still judges whether a message is an Opening, so it can call a closing reply `mid_story` or `leaving` and be believed; the `opening-…` Eval cases are the check. The log shows the plan's call, not whether the reply's words really asked.

**Seen in the run, not fixed here:**
- Under a Need that tests the water (e.g. Just chatting), code allows one saved Curiosity per chat and drops a second pick silently. The plan's guidance still asked it ("So how did the school reunion go at the weekend?"), so the reply asked the question but the Curiosity was not marked raised and will be offered again. This is older behaviour (`offered_under`), but with no gap it will show more often. Worth its own issue: either don't show a Curiosity the Need won't allow, or decide test-the-water no longer fits "ask at every Opening".
- Prod has `curiosities_per_conversation` 5 and `curiosities_per_reply` 5. With no gap a chat can ask up to 5 saved Curiosities, one Opening after another (noted in the deploy guide).
- One reply held two question marks on one topic ("What kind of animal is Pancakes, and what does he get up to all day?"). The planner asked for one thing; the Reply worded it as two.

## Completion

- Completed: 2026-12-11
- Renumbered: main gained issue 03's migration 0179 (Promised Topics) just before the merge, so this issue's is 0180. The /run above ran it as 0179; the migration itself is unchanged.
- Checks, after the first rebase onto main (5a0432ce): `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` pass. Full `uv run pytest`: 3686 passed, 2 failed in 11m12s. Both failures were the load-test fake chat model, whose canned Casual Plan had no `opening` (so every load-test reply would have been planned twice); it now says `taken`, and `tests/adapters/test_load_test_chat_model.py` passes (8 tests). The full suite was not run again after that one-line fix. Dashboard: `pnpm lint`, `format:check` and `typecheck` pass; `pnpm test` 944 passed.
- Checks, after the second rebase (onto issue 03's merge, 5c94fb25): `ruff check`, `ruff format --check` and `mypy src` pass. Full `uv run pytest`: 3766 passed, 2 failed in 11m03s. Both came from the two issues meeting: this branch had moved the folder issue 03's migration test reads its old prompt from (moved back), and one Promised Topic test still expected the fixed gap to hide other Curiosities (that line is dropped; the test is now `test_it_is_raised_right_after_another_curiosity_and_one_is_pushed_per_chat`). After the fixes the Promised Topic and Opening test files pass (128 tests); the full suite was not run a third time. A waiting Promised Topic comes before a long-waited Life Map Curiosity (`test_a_waiting_promised_topic_comes_before_the_life_map_one`). Dashboard: `pnpm lint`, `format:check`, `typecheck` pass; `pnpm test` 945 passed.
- Not done, for the owner: no Eval was run (the 10 `opening-…` cases); say when.
- Commit: c3202425 (merge of `worktree-casual-planner-every-opening` into main: ea34f4d9, 45be6d07, 68643e9c, 13d23d32, d02e0a33)
