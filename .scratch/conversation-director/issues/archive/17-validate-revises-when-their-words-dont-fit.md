# 17 — Validate revises the possible reason when their words keep not fitting

Status: completed
Track: A
Blocked by: —

PRD: "Understand Stage Planner and Step Check" (Validate). ADR-0045. Builds on archived issue 05.

## Why

Prod, owner's own chat, 10 Dec 2026 17:35–18:28 SGT (Journey `c63d62c5…`, Formulation `3e97dec2…`). Read it read-only with `ssh zeph-deploy` (`conversation_messages`, `stage_plans`, `model_calls` step `step_check`).

The possible reason: "when someone they count on seems to pull back, they quickly read it as not being wanted, and the hurt comes out as sharp anger". Over 40 minutes the User's own words went against parts of it, again and again:

- "I held it I guess. I never said anything to them." (no sharp anger)
- "I think it's just how they are really" (culture, not "not wanted")
- Friends who reach out back "It doesn't really come up with them" (the sting is about one-way effort)

The Stage Planner saw it each time ("a part that may not fit … ready to judge") and set `check_step_exit` true 6 times. The Step Check said `not_reached` all 6 times, with notes like "they haven't said whether the theory fits". It waits for the User to say "it fits" or "it doesn't", which they never say in so many words. So the revise path in `core/step_check.py` (`_revise`, `revised_in_place`, `revised_into_new`) never ran. Zeph kept asking for examples to test a reason that had already failed. The User said "we're going in circles".

The revise code already works. The problem is the Exit criteria and the Step Check reading them too narrowly, plus what Zeph says straight after a revise.

## What to build

1. **Exit criteria for Validate (`exit_criteria_validate` in the seed Platform Settings).** Make Revised count when a real moment the User told goes against a named part of the possible reason, in their own words. They don't need to say "that's not me". Keep Rejected strict (they say clearly it isn't them). Keep "unsure" and "moved on" as not reached. Add a plain example taken from this chat: after telling a real moment, "I held it, I never said anything to them" against "the hurt comes out as sharp anger" → Revised, quote that line.
2. **Step Check prompt (`step_check_prompt`), only if the criteria alone don't do it:** when two or more of their own quotes go against the same part, judge Revised, not not reached.
3. **The reply right after a revise.** When the Step Check revises, the Journey goes back to Explore (in place) or a new Journey starts. On the next reply in the same Conversation, Zeph says plainly, in one or two short lines, which part didn't fit, using the User's words (e.g. "ok so it's not about feeling unwanted — it's that the effort only goes one way"). It does not say a new possible reason (Explore rules still hold) and does not ask for another example in that reply. Give the Understand Stage Planner a short "just revised: <what didn't fit, in their words>" line in its input for that one reply, and one line in `understand_stage_planner_prompt` saying what to do with it.
4. Migrations reload the changed prompts with `reload_prompt_unless_edited`. Check prod's stored copies first, read-only (see `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`), and write hand-merge steps in Comments if prod's text was edited.
5. **Eval cases (don't run them, Evals cost money):** Step Check cases for (a) this chat's "held it in" moment → Revised, (b) "just how they are" plus the Kris/Curtis contrast → Revised, (c) "hmm not sure" → not reached, (d) "that's me, like last week when…" → Recognised.

## Acceptance criteria

- [x] A Validate Step Check on a transcript like the one above (a real moment that goes against one part) returns Revised with a word-for-word quote, and the Formulation is rewritten through the existing revise path
- [x] "hmm not sure" and a topic change still stay not reached; a bare "yes" is still not Recognised
- [x] The reply right after a revise names what didn't fit in their words, says no new possible reason and asks for no new example (Seam 1 test with `ScriptedChatModel`)
- [x] Migrations use `reload_prompt_unless_edited`, each with its own test; prod's stored prompt checked read-only and noted in Comments
- [x] Eval cases added, not run
- [x] Checked in the running app (`/run`, worktree stack): a User at Validate whose moment goes against one part gets Revised and the plain "that part didn't fit" reply; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- How the Stage Planner asks questions at Validate (issue 18)
- Reading model answers wrapped in text (issue 18)
- What happens when the User is upset mid-Journey (issue 19)

## Comments

### Decisions (10 Dec 2026)

- **Where "what didn't fit" lives:** a new column `formulations.revised_because` (text, "" when never revised). `revised_in_place` sets it on the rewritten Formulation; `revised_into_new` sets it on the new one only.
- **Which reply gets the "just revised" line:** `just_revised` in `core/understand_planner.py`. It shows when the Formulation was revised in this Conversation (revised at or after this Conversation's first Recent Message) and no plan for this Journey was made since the revise. So only the first reply on that Journey after the revise gets it. A revise in an earlier Conversation never shows.
- **Held by code too, not only the prompt:** besides the planner's "Just revised: …" input line and the new line in `understand_stage_planner_prompt`, the Reply Brief gets `JUST_REVISED_NOTE` with their quote: name the part that didn't fit in one or two lines, no new possible reason, no new example.
- **Step Check prompt changed too (item 2):** the criteria alone were thin on "two or more quotes against the same part", so `step_check_prompt` got one rule for it.
- **Migration 0169** adds the column and reloads `exit_criteria_validate`, `step_check_prompt` and `understand_stage_planner_prompt` with `reload_prompt_unless_edited`. Test: `tests/test_validate_revises_migration.py` (column, each prompt reloaded where unedited, each Admin edit kept).
- **Eval cases** (not run, Evals cost money), in `src/companion/seed/evals/cases/step_check.yaml`: `validate-revised-by-a-real-moment-held-it-in`, `validate-revised-by-two-quotes-against-one-part`, `validate-hmm-not-sure-stays-open`, `validate-recognised-that-s-me-with-last-week`. The friends' names in the prod chat were swapped for made-up ones.
- **The reply right after a revise is held by code (from the code review):** when `revised_because` shows, the Reply Brief carries neither the possible reason nor the "ask to share" note, the Read is left out, and the form's "check step exit" is dropped (`without_step_check_if_revised`). That's because a revised Formulation that is still ready to share is planned at Share on that very reply, and a flagged plan would otherwise have said the new reason.
- **Eval case for a topic change** added too: `validate-topic-change-stays-open`.
- `conversation_start` moved from `core/act_ask.py` to `core/recent_messages.py`, so `act_ask` and `just_revised` share it.
- **Seen in the run:** a revised Formulation with enough support is ready to share again at once (the revise waives the share gap), so code reaches Explore right away and the reply after the revise is planned at Share. It still named what didn't fit first, then asked whether they want to hear a new read. That's existing behaviour; issue 18 can look at it if it feels too quick.

### Prod's stored prompts (checked read-only, 10 Dec 2026, prod at migration 0166)

- `exit_criteria_validate`: hash `00dc52b7…` = the seed 0169 replaces → reloads.
- `step_check_prompt`: hash `03953d62…` = the seed 0169 replaces → reloads.
- `understand_stage_planner_prompt`: hash `acff1603…` ≠ seed `74be16cf…`. Prod has the owner's own rewrite (PURPOSE / CORE PRINCIPLES / JOURNEY STEPS … ANSWER FORMAT), copied to `.scratch/conversation-director/prod-prompt-copies/understand_stage_planner_prompt.prod-2026-12-10.txt`. **0169 keeps it, and the backend log says "Kept the stored understand_stage_planner_prompt".**

**Hand-merge steps for the owner (after the deploy that runs 0169):**

1. Dashboard → Platform Settings → Understand Stage Planner prompt.
2. Under PLANNING THE NEXT REPLY, after point 9, add:

   > 10. If you are told "Just revised", part of the possible reason just didn't fit them and it was rewritten. In this reply only, start by saying plainly in one or two short lines which part didn't fit, in their own words (e.g. "ok so it's not about feeling unwanted, it's that the effort only goes one way"), even if Zeph touched on it before. Don't say, hint at or offer a new possible reason or theory (not even "want to hear my theory?"), and don't ask for another example in this reply. This holds at any step, Share included.

3. Under AVAILABLE CONTEXT, after "their Journeys,", add: `a "Just revised" line when the possible reason was just rewritten,`
4. Save. Even before you merge it, the reply after a revise still names what didn't fit, because code puts that note in the Reply Brief.

**Done in prod (10 Dec 2026, at the owner's request):** these rules were added to prod's stored `understand_stage_planner_prompt` by a guarded SQL update over `ssh zeph-deploy` (only if the stored hash was still `acff1603…`), together with issue 17's "Just revised" point. New stored hash `f29d264d…`, `updated_by` the owner. Nothing left to paste after the deploy.


### Evidence

- **Criterion 1** (a real moment against one part → Revised with a word-for-word quote, rewritten through the revise path):
  - Seam test: `test_revised_with_the_same_knowledge_rewrites_it_and_goes_back_to_explore` and `..._other_knowledge_...` still pass; `test_step_check_rules.py` checks both revise paths keep `revised_because`.
  - Running app (worktree stack, real models, load_test chat channel), User at Validate with the prod chat's possible reason. They said "like when my mate stopped replying for two weeks. I held it I guess. I never said anything to them." The planner flagged it (`check_step_exit` true). The Step Check answered `"result": "revised"`, quoting that line word for word, with the note "a real moment where they held it in rather than sharp anger". The Formulation was rewritten in place: new hypothesis "…the hurt that follows may be something they carry quietly rather than put into words…", status hypothesised, `revised_at` set, `revised_because` = their line.
- **Criterion 2** ("hmm not sure", topic change, bare "yes" stay not reached):
  - Exit criteria still say unsure/moved on = not reached, and a bare "yes" is not enough. New eval cases `validate-hmm-not-sure-stays-open` and `validate-topic-change-stays-open`, plus the existing `validate-bare-that-s-me` (not run).
  - Running app, second User at Validate: "hmm not sure", then "yes", then "anyway did you see the match last night? crazy ending". Validate stayed `in_progress` and the Formulation was unchanged. The planner never flagged any of them, so the Step Check wasn't called on these; the Step Check's own verdict on them is covered only by the eval cases, which weren't run.
- **Criterion 3** (the reply right after a revise names what didn't fit, no new reason, no new example):
  - Seam 1 tests with `ScriptedChatModel`: `test_the_reply_right_after_a_revise_says_no_reason_even_when_flagged` (planned at Share with the flag on: no new hypothesis, no ask-to-share note, no Step Check call), `test_the_reply_right_after_a_revise_names_what_did_not_fit_once` (the planner sees `Just revised: what didn't fit, in their words: "<quote>"`, the reply gets `JUST_REVISED_NOTE` with the quote and not the new hypothesis; the reply after that gets neither), `test_the_new_journey_after_a_revise_into_new_names_what_did_not_fit`, `test_a_revise_in_an_earlier_conversation_is_not_named`.
  - Running app: the next planner call's input had the "Just revised" line with their quote; only that reply's call got `JUST_REVISED_NOTE`. Zeph replied: "Loud for two weeks and the story you laid over it was "that's how he is." …" / "And that's where the theory I mentioned doesn't fit. It had you getting short with him, something slipping out. But that's not what you did. You held it and said nothing at all. Which is its own thing, honestly." / "I've got a different read on it. Want to hear it?" No new possible reason, no new example asked.
- **Criterion 4** (migration with `reload_prompt_unless_edited`, own test, prod checked): see Decisions and the prod section above. The worktree stack ran it (`alembic_version` 0169).
- **Criterion 5** (eval cases added, not run): see Decisions. `test_the_step_check_cases_cover_every_result` lists them.

### Run after the code review (10 Dec 2026, final code, worktree stack)

- **Second run (code-held brief, first prompt wording):** revised again on the same line. The reply after had no reason and no ask-to-share note in its Brief, but the planner's own aim at Share still had Zeph say "I've got a theory about what's under that, if you want to hear it". So `JUST_REVISED_NOTE` and the planner prompt line now say: start with which part didn't fit, even if Zeph touched on it before; don't say, hint at or offer a new possible reason or theory (not even "want to hear my theory?"); this holds at Share too.
- **Third run (final wording):** "like when my mate stopped replying for two weeks. I held it I guess. I never said anything to them." → Step Check `revised`, quote "I held it I guess. I never said anything to them.", Formulation rewritten ("…The hurt may then get swallowed and carried quietly rather than said out loud…"). Next message "more just waiting it out. I told myself that's how he is" → planned at Share with the step aim "Say plainly which part of the earlier reading didn't fit — not anger coming out, but holding it in and saying nothing … Offer no theory and ask for no further example in this reply", `check_step_exit` false. Zeph: ""That's how he is" — that's doing a lot of work in one sentence." / "Because you didn't say anything, and he probably had no idea any of it was landing on you at all." No theory offered and no example asked. **Caveat:** that reply names the held-in part only by implication (the reply before had said "No anger out loud, just sitting with it"), and "he probably had no idea" leans toward the new reason. How the reply writer words it is for issue 18 or an Eval to look at.

### Rebase onto issue 19 (10 Dec 2026)

Issue 19 merged first with its own 0168 (held Journey), so this migration was renumbered to 0169 (revises 0168), and its fixture moved to tests/seed_prompts_before_0169/. Issue 19 reloads other prompts (Director, Casual Planner), so the three hashes here still hold (checked against main). The running-app checks above ran when this migration was still numbered 0168, on the same code.

- **Criterion 7** (checks): after the rebase onto issue 19, `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 1386 files already formatted; `uv run mypy` → no issues in 389 source files; `uv run pytest` → 3342 passed.

## Completion

- Completed: 2026-12-10
- Commit: 7a2721e2 (merge "Merge conversation-director issue 17: Validate revises when their words don't fit"; work in 6bcc0c94, dffb22b4, ab0644f7, c3ad213d)
