# 05 — Lead in the chat

Status: completed
Type: feature
Track: B
Blocked by: conversation-director 22
Grill: Q1, Q3, Q5 (Lead in the order, 2 tries), Q8, Q10 (bridge, story feeds the Lead, one push per chat), Q13
PRD stories: 1–12, 48

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

When a User shares a strong moment, Zeph treats it as a **Lead** and goes after one more Occasion, in the same chat and in later chats.

- **Spotting it (Casual Planner).** A Lead is a real moment plus at least one sign it matters: strong feeling, a belief about themselves or people, a big decision or reaction ("I'm giving up on them"), they say it matters, or they ask to continue. The prompt carries yes, no and borderline examples so the model follows these rules and doesn't invent its own: ✅ Fauziah's daughter and twin; ✅ "my boss took credit again and I just smiled, I hate that I do that"; ❌ "traffic was bad, so annoyed"; ❌ "most people don't care" with no moment (ask for a moment first). No Lead when an existing Pattern covers the same situation → response, and none while Overwhelmed (struggling until 02; noted as waiting).
- **Holding it.** New Learning Aim purpose `lead`, with the moment as a situation → response guess and what has been learned so far. One Lead per chat.
- **Asking.** Zeph asks for another Occasion within 2 replies ("Is it mostly them two, or has it happened with other people as well?"). If no Opening comes, it makes one with a gentle bridge ("Can I go back to something you said earlier, about your daughter and twin?"). Never mid-story. If the story already gave another Occasion, Zeph reflects it instead of asking ("So it's not just your daughter and twin, your friends weren't there either."). **Code check:** a Lead not asked toward within 2 replies with no listed reason → the planner is asked once more → still not → logged as held back without a valid reason.
- **During a stage reply.** A strong new moment counts as a Drift, so the Director goes Casual and the Casual Planner sets the Lead.
- **Carried over.** A Lead not found by chat end is saved as a Curiosity with new purpose `lead` and a `moment` field (migration). In later chats it is raised at an Opening after any Promised Topic or agreed/Overdue Journey and **before the Due Journey**: the Director is shown it and goes Casual for it; issue 22's reason list gains `lead_first`. Tried in at most 2 chats (`times_raised`), then dropped. A brush-off closes it with no Curiosity.
- **One push per chat** (shared with 03): once a Lead or Promised Topic is asked, later Openings go to other aims.
- Turning a Lead into a Pattern is issue 06; Check-ins are issue 07.

## Acceptance criteria

- [x] Fauziah's chat (World test, scripted): Lead aim set; the next reply or the one after asks for another Occasion
- [x] No Opening for 2 replies → bridge question (test); mid-story → waits (test)
- [x] Story already gave another Occasion → reflected, not asked (test)
- [x] Invalid hold-back on a Lead → retry → logged (test)
- [x] Brush-off closes the Lead; no Curiosity saved (test)
- [x] Not found → saved as a `lead` Curiosity with its moment (migration with its own test)
- [x] Next chat: the Lead is raised before the Due Journey; after 2 chats unanswered, dropped (World tests)
- [x] A strong moment during a stage reply → Drift → Casual → Lead set (test)
- [x] Only one Lead per chat; none when an existing Pattern covers it; none while Overwhelmed (tests)
- [x] `lead_first` accepted as a hold-back reason (test)
- [x] Casual Planner Eval cases for Lead signs with borderline yes/no (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [x] CONTEXT.md Lead marked built (chat part)
- [x] `/run`: replay Fauziah's 10 Dec opening line with a fake User; the bridge question comes within 2 replies; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/conversation-director/issues/22-stage-planner-not-now-hands-to-casual.md`

## Comments

- 11 Dec 2026 (knowledge-led-replies grill, ADR-0050): the "asked toward within 2 replies" check stays as written. The reply that asks for another Occasion may also offer something first (say what a fitting idea means for their situation), and the question is open, about their life, never an either/or with two prepared answers. See `.scratch/knowledge-led-replies/grill-decisions.md`, Q5 and Q8.

**11 Dec 2026, implemented** (branch `worktree-lead-in-the-chat`; migration 0181 after the rebase on issue 04, which took 0180).

Decisions made while building (owner may revisit):
- **Rules live in `core/leads.py`.** The planner holds the Lead as the Learning Aim (`purpose` "lead", with a `moment`) and says in a new form field `lead` what the reply does: `ask`, `reflect`, or a listed reason (`mid_story`, `urgent_new_topic`, `asked_to_stop`, `overwhelmed`). Code adds `promised_topic_first` and `not_asked`. Saved on the Casual Plan form as `lead_choice`.
- **"Within 2 replies" in code.** A Lead set in the chat: the reply that sets it may ask at once; if neither it nor the next reply asked, the one after must ask or give a listed reason. A Lead carried over: the 2nd reply of the chat must. Replies held for a listed reason don't reset the count: when the reason ends, the next reply must ask.
- **After the retry the plan is kept, only logged** (as the issue says). Code does not force the ask, unlike a Promised Topic. The plan is marked `lead_held_back_without_reason`, the backend log warns "Lead held back without a valid reason", and the Model Call Log shows it.
- **A strong moment during a stage reply is not counted as a Drift.** The issue says "counts as a Drift, so the Director goes Casual", but a counted Drift makes the Stage Planner pull the User back (issue 22's rule). So the Director prompt treats it as "new and big": Casual with `drift` false. The result is what the issue wants (Casual, Lead set); the wording differs.
- **One push per chat, shared with 03:** while a Promised Topic waits or was raised in the chat, the Lead is not asked in that chat (it is still held and kept). The Director is not shown it then.
- **Order:** an Overdue Journey, and one whose agreed time has come, still go before a Lead; the Due Journey waits.
- **None while Overwhelmed** means none asked: the moment is held as the aim, nothing is asked, and it is kept as a waiting Lead Curiosity at chat end. Calm again in the same chat, it is asked.
- **Pattern cover:** the planner is shown the User's Patterns that haven't Faded (while the chat has no Lead yet) and names one in `covered_by_pattern`; code then drops the Lead. The model judges "covers".
- **Brush-off needs words** ("I'd rather not", "drop it"). A vague answer, a change of subject or having to go keeps the Lead for the next chat (found in the first /run, see below).
- **Carried over:** purpose `lead`, the `moment`, goal "one more time this happened", due at the next chat, never in the ordinary due list, never in a Check-in (07 builds that), never closed to make room. After 2 chats that raised it without another Occasion it is closed. The default ask-by day still applies (7 days in the run), so a Lead never raised in that time stops being offered.
- **`occasion_ids` is not added:** the issue lists only `moment`; counting Occasions is issue 06.
- **Not in the issue, added:** the Model Call Log and Dashboard trace show the aim's purpose, the Lead choice and the Promised Topic choice (PRD "Logs and measures"); the Casual Planner prompt limit went from 40,000 to 60,000 characters (issues 04 and 05 together pass 40,000).
- **Three prompts changed** (`casual_planner_prompt`, `conversation_director_prompt`, `curiosity_keeping_prompt`). Stage Planners are told about a waiting Lead by a note code adds, like issue 03.

Known limits:
- A Lead set in the chat counts as asked from the plan's own `lead` choice; no model call checks the reply really asked (a carried-over Lead does go through the asked check).
- A Journey whose agreed time has come and is already under way: its Stage Planner is still shown the Lead and may give `lead_first` (an Overdue Due Journey's planner is not shown it).
- The reply sometimes words the question as an either/or ("…with other people too, or is it mostly those two?") although the plan and reply notes ask for one open question (11 Dec comment, ADR-0050). The Casual Planner prompt's Hurting example from issue 02 still reads that way.
- A Lead retry can follow an Opening retry (issue 04), so a reply can make up to 4 Casual Planner calls in the worst case.
- With a prod-edited Casual Planner prompt that lacks the `lead` field, a Lead is never set, so nothing is checked.

Prod check (read-only, 11 Dec 2026): prod is at 0176; its `casual_planner_prompt` (`8ee524cc…`), `conversation_director_prompt` (`0b2399d0…`) and `curiosity_keeping_prompt` (`5b69e224…`) are the seeds 0178 and 0179 replace, so all reload by themselves. No hand-merge. Steps for a later edit are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0181".

**/run, 11 Dec 2026, worktree stack** (real models, sends logged by the load-test chat channel; run User "Fauziah", `Asia/Singapore`, Admin; all times Singapore time, SGT). First run, before the review fixes:
- 16:02 SGT: Fauziah's 10 Dec opening line → Lead set (`moment`: "she gave support to her daughter and twin and it never came back → she is giving up on them"), `lead: ask`; reply: "Can I ask you something, though. Has this happened before, with other people? …".
- An earlier try read "hmm not sure. anyway I need to go cook dinner now" as `asked_to_stop` and closed the Lead. The brush-off wording was tightened (prompt and notes); on the re-run the Lead stayed `learning`.
- Conversation ended (times moved 3 hours back): one `lead` Curiosity, waiting, with the moment and the goal "one more time this happened…".
- Shifted a day (times 21 hours back), "Pancakes ate all his food today!" → "Can I go back to something you said the other day, about your daughter and twin …"; Curiosity `raised`, `times_raised = 1`. Next reply asked about Pancakes, not the Lead (one push).

**/run again on the final code, 11 Dec 2026** (after the review fixes and the rebase on issue 04; fresh worktree database at 0181):
- 16:28 SGT: opening line → "That's a heavy thing to carry, giving and giving and getting nothing back. …" / "Can I ask — has it been like this with other people in your life too, or is it mostly those two?" Plan: `lead_choice: ask`, `opening: taken`, aim purpose `lead`. The question came in the first reply, so within 2 replies.
- 16:29 SGT: "hmm not sure. anyway I need to go cook dinner now, Pancakes is hungry too" → "Fair enough. What you said about giving and getting nothing back — that stays with me …" / "Go on, enjoy dinner …". Plan: `opening: leaving`, Lead aim still `learning`.
- Conversation ended (times moved 3 hours back). Saved: purpose `lead`, the moment, question "Has something like this happened before — giving a lot to someone and it not coming back?", `waiting`, `times_raised = 0`, no "not before" day.
- Shifted a day (21 hours back), 16:31 SGT "Pancakes ate all his food today!" → "That's my boy! Empty bowl energy 😄" / "Can I go back to something you said earlier, about your daughter and twin? I keep thinking about it. Has that ever happened with anyone else — giving a lot to someone and it just never coming back?" Plan: `lead_choice: ask`, its one Curiosity marked `lead`, aim from the Curiosity. Curiosity: `raised`, `times_raised = 1`.
- 16:32 SGT "Better, he's following me around again." → "Ha, clingy little shadow again. That's a good sign though — I'm glad." No second push; the Curiosity's reaction read `changed_subject`.
- Not shown in the run: a Due Journey waiting behind the Lead (the run User has no Journeys; covered by `test_the_next_chat_raises_the_lead_before_the_due_journey`).

**Code review (11 Dec 2026):** no hard standards breach. Fixed from it: a carried-over Lead held for a reply was turned into a second Lead (now its aim points at the Curiosity); a brush-off said on a reply holding another aim still saved a Curiosity; an Overdue Journey's Stage Planner was shown the Lead; an asked carried-over Lead showed an empty moment. Left as they are: the limits above, and naming and duplication notes (the Lead rules mirror the Promised Topic ones).

**Lead Eval cases (new, not run):** 10 cases in `seed/evals/cases/understanding.yaml` with a new check `aim_lead` (the Casual Plan's aim is, or is not, a Lead): 3 yes (Fauziah's line, the boss taking credit, snapping at mum), 2 no (traffic, a long meeting), 2 "not yet" (a belief with no moment, a vague line), 3 borderline (sister forgot again "I'm used to it" = yes; forgot and laughed about it = no; an awful day = no). **No Eval was run: ask the owner first (they cost money).**

**Evidence per criterion (post-implement, 11 Dec 2026):**
1. `test_fauziahs_chat_sets_a_lead_and_the_next_reply_asks_for_another_occasion`, `test_the_reply_that_sets_the_lead_may_ask_at_once` (`tests/test_leads.py`); both /runs (the question came in the first reply).
2. `test_with_no_opening_for_two_replies_zeph_bridges_back`, `test_mid_story_the_lead_waits_and_the_planner_is_not_asked_again`; rule tests `test_a_lead_not_asked_in_two_replies_must_be_asked_now`, `test_replies_held_for_a_listed_reason_still_count_as_waited` (`tests/test_lead_rules.py`).
3. `test_a_story_that_already_gave_another_occasion_is_reflected_not_asked`.
4. `test_a_hold_back_with_no_reason_is_retried_then_logged` (2 planner calls, the note, the form flag, the log shape and the backend warning), `test_a_retry_that_asks_is_used`, `test_a_carried_lead_not_asked_by_the_second_reply_is_sent_back_once`.
5. `test_a_brush_off_closes_the_lead_and_no_curiosity_is_saved`, `test_a_brush_off_said_on_a_reply_with_another_aim_saves_no_curiosity`, `test_a_brush_off_of_a_carried_lead_closes_it`.
6. `test_a_lead_not_found_is_saved_as_a_lead_curiosity_with_its_moment`, `test_the_keeping_model_is_told_which_aim_is_a_lead`; migration 0181 (`0181_leads.py`) with `tests/test_leads_migration.py` (9 tests: column comes and goes, old rows have no moment, three prompts reload, an Admin's edit is kept); both /runs.
7. `test_the_next_chat_raises_the_lead_before_the_due_journey` (the Director picked the Due Journey; code made it Casual, no Journey marked due), `test_once_the_lead_is_asked_the_due_journey_may_be_taken`, `test_a_lead_unanswered_in_two_chats_is_dropped`; second /run (next-day bridge).
8. `test_a_strong_moment_during_a_stage_reply_goes_casual_and_sets_the_lead` (Casual, not counted as a Drift: see the decisions above).
9. `test_only_one_lead_per_chat`, `test_no_lead_when_a_pattern_zeph_knows_covers_the_moment`, `test_no_lead_is_asked_while_overwhelmed_and_it_is_kept_as_waiting`, `test_calm_again_the_held_lead_is_asked`.
10. `test_a_stage_planner_may_hold_its_journey_back_for_a_lead`, `test_lead_first_with_no_lead_waiting_counts_as_no_reason`, `test_lead_first_is_a_valid_not_now_reason_only_while_a_lead_waits`.
11. 10 cases with the new `aim_lead` check in `seed/evals/cases/understanding.yaml`; `tests/test_lead_eval_cases.py`. **Not run.**
12. Migration 0181 uses `reload_prompt_unless_edited` for the three prompts; prod's copies are unedited (read-only check), so no hand-merge; steps for a later edit are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0181".
13. CONTEXT.md Lead entry: "Built for chats 11 Dec 2026, moment-to-journey issue 05 …"; Hurting, Overwhelmed and Not-now reason entries updated; ADR-0048 and ADR-0049 status lines.
14. Two /runs above (the second on the final code): the question for another Occasion in the first reply, and the bridge "Can I go back to something you said earlier, about your daughter and twin?" in the next day's first reply.
15. After the rebase on main (with issue 04): `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 1543 files already formatted; `uv run mypy src` → no issues in 386 files; full suite `uv run pytest` → **3864 passed in 13m55s**. Dashboard: `pnpm typecheck`, `pnpm lint`, `pnpm format:check` clean; `pnpm test` 946 passed.

## Completion

- Completed: 2026-12-11
- Commit: 80754b5a (merge into main; feature commits 1f9ce1f1, 4403a7c8, 858f7caf, 3a4404f1 on `worktree-lead-in-the-chat`)
