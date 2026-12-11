# 06 — Lead → Pattern → Journey

Status: completed
Type: feature
Track: A
Blocked by: 01, 05
Grill: Q7 (rules 1, 2, 4 and Lead-born first), Q10 A (whole chat), Q13
PRD stories: 19, 20, 24, 26, 27

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

Once a Lead has 2 separate Occasions, code carries it all the way to a Journey.

- **Linking (Pattern step).** At Conversation end the Pattern step is shown the open Leads (the chat's `lead` Learning Aim and saved `lead` Curiosities) and says which new Observations are Occasions of each. It reads the whole chat, not only replies to Zeph's question. Store found Observations on the Lead (`occasion_ids`, migration).
- **Pattern from the Lead (code).** With Observations from 2+ separate Occasions (01's counting), code makes the Pattern from the Lead's situation → response, Emerging, with those Observations as supporting evidence. An `unclear` link to another Pattern never blocks it (Fauziah's let-down moments were filed `unclear` under "Preferring their own company"). The Lead Curiosity closes as learned. With fewer, the Lead is saved or updated with what it found.
- **Formulation first.** A Pattern made from a Lead is first in that Conversation end's Formulation checks (the per-end limit stays). Note: this pushes knowledge re-checks further back (intelligence-engine issue 13 part 1, out of scope); mention it in Comments. *(11 Dec 2026: intelligence-engine issue 13 is built. `pick_work` in `core/formulation_rules.py` returns the longest-waiting knowledge re-check first, then the rest; put Lead Patterns in front of that list, so the re-check keeps the next slot.)*
- **No fitting knowledge.** No Formulation (ADR-0039). The gap list marks the Pattern "from a Lead" so the knowledge pipeline picks it first. Zeph can still talk about it in Casual.
- **Window.** When a Journey slot frees, the next to start is: Promised Topic (03), then born from a Lead, then most supporting evidence (01 already skips Faded).

## Acceptance criteria

- [x] Fauziah's story end to end (World test): 2 Occasions in one chat → Pattern from the Lead → Formulation checked first → Understand Journey made, waiting for a slot
- [x] One Occasion in chat 1, another in chat 2 (told inside a long story, never asked) → Pattern at chat 2's end (test)
- [x] An `unclear` link to an existing Pattern doesn't stop the new Pattern (test)
- [x] With 3 other Patterns having new evidence, the Lead's Pattern is still checked (cap 3) (test)
- [x] No fitting knowledge → no Formulation; gap list shows "from a Lead" (test)
- [x] Window order: Promised → Lead-born → most evidence (rule test)
- [x] Migration for `occasion_ids` with its own test
- [x] Pattern step Eval cases for linking Occasions to Leads (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [x] CONTEXT.md Lead fully marked built; ADR-0048 status updated
- [x] `/run`: run Fauziah's chat with a fake User through Conversation end; show the new Pattern, Formulation and Journey rows; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/moment-to-journey/issues/01-occasions-and-the-sliding-window.md`
- `.scratch/moment-to-journey/issues/05-lead-in-the-chat.md`

## Comments

**11 Dec 2026, implemented** (branch `worktree-lead-to-pattern-to-journey`, started after issue 05 was merged; migration 0182).

Decisions made while building (owner may revisit):
- **Code's count of Occasions decides, not a model's "learned".** A Lead with fewer than 2 counted Occasions is kept (as a Lead Curiosity, with the Observations found in `occasion_ids`) even when the planner or the keeping model called it learned. It still ends after 2 chats, or on a brush-off. This changes one issue 05 test (`test_a_carried_lead_called_learned_waits_until_code_counts_two_occasions`). Why: grill Q13 step 3, and Q2 (a vague line keeps the Lead open).
- **The Pattern step writes the Lead Curiosity itself** (closes it as learned, or saves what it found), then hands its results to the Curiosity step, which only decides about the Lead the chat set itself.
- **Any shown Observation may be an Occasion of a Lead**, not only new ones (the issue says "new"): an older one close in meaning can count too.
- **The Pattern's words:** situation and response are the Lead's moment split at the arrow; the name and description are the model's, or else the response and the whole moment.
- **A Lead that is also a Promised Topic** stays a plain Promised Topic when its Pattern is made, so Zeph still keeps its word.
- **A new Pattern the model writes on only a Lead's Observations is dropped**, so there is no double Pattern.
- **Lead-born first means the first Formulation look** (no Formulation yet, new Observations). A Lead Pattern's later knowledge re-check goes first among the re-checks. An update of a Lead Pattern's Formulation is ordered like any other.
- **Knowledge re-checks are pushed back** (the note asked for here): at a Conversation end that makes a Lead's Pattern, the longest-waiting re-check still gets the second call, and other work gets one call fewer.
- **Eval cases:** there is no Pattern Eval kind, so the Observation Eval was extended instead of building a new kind: a case may hold an open Lead (`lead`) and check `lead_pattern` (`made` / `not_made`); with a Lead, the real Pattern step runs after the Observation step. 7 drafted cases (`lead-…` in `seed/evals/cases/observation.yaml`): 3 made (two Occasions in one chat, the second inside a long story, borderline: same person on another date), 4 not made (same moment told twice, a belief, a different response, what they did after a moment). **No Eval was run: ask the owner first (they cost money).**
- **Gap list:** `./kp gaps` reads `from_lead` through `to_jsonb`, so it also runs on prod before 0182 is deployed there.

Found in the /run and fixed: on the first run the Pattern was made from one real event. "My friends didn't visit in March" and "I stopped messaging them after that" were counted as two Occasions, while the daughter-and-twin line was rightly judged vague. The Pattern prompt now says what they did or felt because of a moment is the same moment (step 2 and step 4), with an Eval case for it. On both later runs the same two messages counted as one Occasion and the Lead was kept.

Known limits:
- The models judge which Observations fit a Lead and which tell the same moment; code only counts. The new prompt text is not Eval-tested yet.
- A moment with no arrow is used as both the Pattern's situation and response.
- A Lead's Pattern is made even when its Observations also `support` another Pattern (the issue only names `unclear`): blocking on a link would be a way to bury it again.
- A carried-over Lead brushed off in the chat is still counted if only the keeping model (not the planner) saw the brush-off, since the Pattern step runs first.
- A Pattern with 4+ Observations from 2 Occasions is made Emerging and set Established by the status rule in the same step (seen in the /run).
- The new "An open Lead" section of the Observation Eval case form was not opened in a browser (the form is drawn from the shape the backend serves; shape tests pass).
- CONTEXT.md marks the Lead built except the day-after Check-in, which is issue 07.

Prod check (read-only, 11 Dec 2026): prod is at 0176 and its `pattern_prompt` (hash `7ae31963…`) is the seed that 0177 replaces, so 0182 reloads it by itself. No hand-merge. Steps for a later edit are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0182".

**/run, 11 Dec 2026, worktree stack** (real models, sends logged by the load-test chat channel; run User "Fauziah", `Asia/Singapore`, Admin; all times Singapore time, SGT; fresh worktree database at 0182). Second run, on the final code after the review fixes:
- 17:53 SGT: Fauziah's 10 Dec opening line → Lead set; Zeph asked for another time in the first reply.
- 17:55 SGT: "it's not only them. when I was in hospital in March my friends from church didn't call or visit once … I just stopped messaging them after that".
- Conversation ended (times moved 3 hours back). 5 Observations; only the hospital one had an Occasion of its own ("I just stopped messaging them" was marked the same moment; the daughter-and-twin line, the belief and "I'm giving up on them" had none). **No Pattern.** Lead Curiosity saved: `waiting`, `times_raised = 0`, 4 Observations found, moment "she gave years of support to her daughter and her twin and got none back → she is giving up on them".
- Shifted a day (21 hours back). 17:59 SGT "Pancakes ate all his food today!" → "Can I go back to something you said the other day? You mentioned giving years to your daughter and your twin and getting nothing back. …"
- 18:00 SGT: "ya it happened again actually. last month I looked after my daughter's kids for two weeks while she travelled, then when I asked her to drive me to the clinic she said she was too busy. I didn't ask her again".
- Conversation ended. **Pattern row:** "Support given, none returned, they stop asking", situation "she gave years of support to her daughter and her twin and got none back", response "she is giving up on them", `from_lead = true`, 5 supporting Observations (2 Occasions: hospital in March, the clinic lift last month), checked for a Formulation. **Lead Curiosity:** `closed`, outcome `learned`. **Formulation rows:** "keeping a tally of favours" (knowledge: Keeping score) and a competing one, "not asking again after a no" (Rejection sensitivity), both Hypothesised. **Journey rows:** two Understand Journeys, every step pending (not started, waiting for a slot).
- First run (before the review fixes, after the prompt fix) gave the same result with other wording (Pattern "Gives support, gets nothing back, gives up asking"; Formulations on People-pleasing and Rejection sensitivity).
- Formulation order on real rows (first run's database; 3 seeded older Patterns each with 5 new Observations, the Lead's Pattern put back to not looked at): the real `list_work` and `pick_work` in the backend container picked 1. the Lead's Pattern, 2. Older A, 3. Older B, of 4 calls asked for.
- Gap list on real rows (same database, the Lead's Formulations deleted): the real gap query and file writer gave "- **Gives support, gets nothing back, gives up asking** (from a Lead): …" first, then "- **Older A**: …".
- Not shown in the run: the window order with a Promised Topic and a full window (covered by `test_the_window_starts_promised_then_lead_born_then_most_evidence` and `test_the_lead_born_journey_starts_before_one_with_more_evidence`).

**Code review (11 Dec 2026):** no hard standards breach. Fixed from it: a Lead whose Pattern was already saved (a save that failed half-way) could get a second Pattern; a Lead dropped after 2 chats kept the outcome "learned"; a Lead the model called learned was dropped when the Pattern step made no call or got an unreadable answer; two open Leads on the same Observations made two Patterns; a Lead Pattern's knowledge re-check was not first among re-checks. Left as they are: the limits above, and naming and duplication notes (the Pattern step now also writes Lead Curiosities; `from_lead` is read in three places).

**Evidence per criterion (post-implement, 11 Dec 2026):**
1. `test_fauziahs_two_occasions_in_one_chat_become_a_pattern_and_a_waiting_journey` (`tests/test_lead_to_pattern.py`): Pattern from the Lead, its Formulation call, an Understand Journey at `explore:pending`, no Lead Curiosity left. Both /runs.
2. `test_an_occasion_told_inside_a_long_story_in_a_later_chat_makes_the_pattern` (the chat-2 plan says `mid_story`, so Zeph never asked); second /run (the Occasion came in chat 2).
3. `test_an_unclear_link_to_an_older_pattern_does_not_stop_the_leads_pattern`.
4. `test_the_leads_pattern_is_checked_though_three_others_have_more_new_evidence` (3 calls, the Lead's first, one older Pattern left unchecked); rule tests `test_a_lead_pattern_is_checked_before_three_with_more_new_evidence`, `test_the_longest_waiting_recheck_keeps_the_slot_after_the_lead_pattern`; the pick order printed from real rows in the /run.
5. `test_with_no_fitting_knowledge_there_is_no_formulation_and_the_gap_is_marked`; `test_gaps_from_a_lead_come_first_and_are_marked`, `test_the_gap_query_runs_before_patterns_have_the_from_lead_column` (`tests/knowledge_pipeline/test_gaps.py`); the gap list printed from real rows in the /run.
6. `test_the_window_starts_promised_then_lead_born_then_most_evidence` (`tests/test_lead_to_pattern_rules.py`); `test_the_lead_born_journey_starts_before_one_with_more_evidence` (the Director's list marks it due).
7. Migration `0182_lead_to_pattern.py` (`curiosities.occasion_ids`, `patterns.from_lead`); `tests/test_lead_to_pattern_migration.py` (4 tests: prompt reloaded, an Admin's edit kept, old rows empty and false, columns come and go). The /run database was at 0182.
8. 7 `lead-…` cases in `seed/evals/cases/observation.yaml`; `tests/test_lead_pattern_eval_cases.py`, and two runner tests in `tests/test_eval_runner.py` (the Pattern step runs on a case with a Lead; pass and fail). **Not run against a real model.**
9. 0182 uses `reload_prompt_unless_edited` for `pattern_prompt`; prod's copy is unedited (read-only check above), so no hand-merge; steps for a later edit are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0182".
10. CONTEXT.md Lead entry: "Built 11 Dec 2026, moment-to-journey issue 06 …" (only the day-after Check-in, issue 07, is left); the Formulation entry; ADR-0048 status line; `docs/message-pipeline/README.md` steps c2, c3, d and 4b.
11. The two /runs above, the second on the final code: the Pattern, Formulation and Journey rows are listed there.
12. On the final code (main had no new commits, so no rebase was needed): `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 1548 files already formatted; `uv run mypy src` → no issues in 387 files. Full suite `uv run pytest`: **3917 passed, 1 failed in 17m36s**. The one failure was `test_the_new_tables_have_the_detailed_erd_shape`, a fixed list of the `patterns` columns that lacked the new `from_lead`; the list was updated and its file rerun: 5 passed. The full suite was not run a second time. The Dashboard was not changed, so its checks were not run.

## Completion

- Completed: 2026-12-11
- Commit: e2a54606 (merge into main; feature commits 3732b0ce, a76e95b2, f2a81e59, 239264c2, 591a9e91 on `worktree-lead-to-pattern-to-journey`)
