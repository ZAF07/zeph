# 05 — Understand Stage Planner and Step Check (Explore, Share, Validate)

Status: completed
Track: A
Blocked by: 02, 03, 04

PRD: "Planners and the Reply Brief", "Understand Journey", "Step Check". GRILL: Q1, Q1b, Q1d, Q5, Q7. ADR-0045.

## What to build

The first Stage Planner and the mid-Conversation step exit. This also sets the pattern that issues 08 and 09 copy.

- **Understand Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state (step, goal, Exit criteria, evidence with context, what's missing), the Formulation, construct and mechanism Knowledge only, the stage's Admin-set Moves, and its own earlier forms for that Journey across Conversations.
  - **Output:** step aim, Read (about the Formulation only), Knowledge, Moves, check-step-exit. Turned into a Reply Brief.
- **The Director can pick Understand.** Explore needs no invitation. Share opens by asking permission; "not now", a time, "no" and brush-offs follow today's invitation rules.
- **Step Check:** its own prompt and model. It runs after the reply is sent and before the next message is handled (per-User queue), only when flagged. It judges the step against its Exit criteria, using the Conversation and the evidence with context. Code applies it, with quotes checked word for word.
  - **Explore** exits on code's existing "ready to share" rule.
  - **Share** exits once the hypothesis was sent (status becomes Exploring).
  - **Validate** returns recognised, revised or rejected. Recognised moves to Recognise; issue 07 finishes it.
  - **Revised:** if the same knowledge fits, the Formulation call rewrites it at once and the Journey goes back to Explore. Otherwise a new Formulation and Understand Journey are made, and the old one is Set aside as "revised" (it can reopen). A revised one waives the 7-day share gap but must still be ready to share.
  - **Rejected:** Set aside, and the Journey ends.
- Conversation-end Journey judging stays as the final sweep.
- **Retire** the Share and Explore Formulation Curiosities and the Casual Planner's Formulation section.
- Add Eval cases for the planner and the Step Check (don't run them).

## Acceptance criteria

- [x] Seam 1: the Director picks Understand, and the Understand Stage Planner's call gets the Journey state and only construct and mechanism Knowledge, with no Curiosities or Learning Aims.
- [x] Seam 1: Share asks permission before the hypothesis is said; a yes then shares it, and the status becomes Exploring.
- [x] Seam 1: a flagged Step Check on Validate moves the step mid-Conversation, and the next reply in the same Conversation is planned at the new step.
- [x] Revised (same knowledge) rewrites and goes back to Explore; revised (other knowledge) makes a new Formulation and sets the old aside as revised; rejected sets aside and ends the Journey (tests).
- [x] An unflagged reply makes no Step Check call; a quote not in the User's messages is refused (tests).
- [x] No Share or Explore Formulation Curiosity is written any more (test).
- [x] `/run`: a real Conversation goes casual → Explore → Share (permission) → Validate, with the step moving mid-Conversation; the Model Call Log shows the Director, Understand Stage Planner and Step Check steps.

## Blocked by

- 02
- 03
- 04

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.
- Step Check evidence is a new place to keep it: store it the same way (a copy with the quote), and test that Message Retention leaves it and Delete My Data and Account Deletion remove it, as issue 04 did.

## Comments

### Plan (8 Dec 2026)

- **Understand Stage Planner** (`core/understand_planner.py`): own prompt, model, thinking and log step `understand_stage_planner`. Runs when the Director's record is Understand with a Journey; otherwise the Casual Planner runs as before. Its form is saved per reply in a new `stage_plans` table (by Journey, so the next call sees its earlier forms across Conversations). Moves come from a new Admin setting, `understand_stage_moves`. Knowledge: construct and mechanism only, plus the Formulation's own entry.
- **Reply Brief:** direction Understand, an aim naming the step, the step aim, the Read, Moves and Knowledge. The hypothesis reaches the Composer only from Share on; at Explore the Brief says not to say it.
- **Explore** is reached by code's "ready to share" rule, at the start of planning and when a flagged Step Check runs (no model call).
- **Share** asks permission first; the Share ask is kept in `journey_asks` (raised by Zeph, so it counts toward the weekly cap), so Conversation-end judging applies "a time", "no", brush-offs and "not now" as today.
- **Step Check** (`core/step_check.py`, rules in `core/step_check_rules.py`): own prompt, model, thinking and log step `step_check`. Runs at the end of the reply, after it is sent, on the User's replies line, so the next Message waits for it. Only when the planner flagged it. Code applies it: the quote must be in the User's messages word for word, kept with its context on the step (`journey_steps.outcome_context`, issue 04's place and shape).
- **Validate:** recognised → Validate reached, Recognise next (issue 07). Rejected → Set aside, Journey ended. Revised → the Formulation call is run at once with what doesn't fit: same knowledge → same Formulation rewritten, back to Explore; other knowledge → new Formulation with its own Understand Journey, old one Set aside as revised and its Journey ended.
- **Formulations** get `revised_at` (waives the share gap until shared again) and `set_aside_revised_at` (Set aside as revised; reopens only on newer supporting evidence).
- **Retire:** no Share or Explore Formulation Curiosity is written any more; the Casual Planner no longer gets the Formulation section.

### Decisions made while building (8 Dec 2026)

- **Share's Exit criteria reloaded.** The first version said Share needs them to "have had a chance to answer". The issue says Share exits once the possible reason is sent, and the Step Check runs right after that reply. So the seed now says it is reached as soon as Zeph's reply says it. Migration 0154 reloads it with `reload_prompt_unless_edited`, so an Admin's edit is kept.
- **Share's permission is held by code, not only by the prompt.** At Share, the Reply Brief gets the hypothesis only on the reply the planner flags for the Step Check (the sharing reply after their yes). Before that, the Brief says to only ask whether they want to hear Zeph's theory.
- **Final sweep.**
  - Share and Validate are kept as Journey asks raised by Zeph, so they count toward the weekly cap, and Conversation-end judging applies a time, "no", brush-offs and "not now" as for an invitation.
  - The sweep never reaches Validate itself: only the Step Check can tell recognised, revised and rejected apart.
  - A step the Step Check already reached is not judged again, so its kept quote is never overwritten.
- **Revised.** The Formulation call is run at once with what doesn't fit (`FormulationKeeper.revise`).
  - Same knowledge: the same Formulation is rewritten and every Observation shown is reassessed (its stance is stored again, not only new ones). Its Journey goes back to Explore.
  - Other knowledge: a new Formulation is made with its own Understand Journey. The old one is Set aside as revised (`set_aside_revised_at`) and its Journey ends. A Formulation Set aside as revised reopens only on supporting evidence newer than that; a reopened Formulation whose Journeys all ended gets a new Understand Journey.
  - A revised Formulation (`revised_at`) waives the gap between shares until it is shared again, but must still be ready to share.
  - When the Formulation call gives nothing usable, nothing changes and Validate stays open.
- **Rejected:** Validate is reached on their words (quote and context kept), then the Journey ends and the Formulation is rejected and Set aside for good.
- **Step Check evidence** lives on the step (`journey_steps.outcome_context`), the shape and place from issue 04. Issue 04's tests already cover Message Retention keeping it and Delete My Data and Account Deletion removing it.
- **Stage plans** (`stage_plans`) go with their Journey and User, and outlive their Message and Conversation (SET NULL), since GRILL Q6 calls stage state lasting. The Delete My Data test seeds one.
- **Explore** is reached by code's "ready to share" rule, at the start of planning and when a flagged Step Check runs. No model call.
- **Recognise** is not judged mid-Conversation yet (issue 07). A flag at Recognise makes no call.
- **The Understand Stage Planner and Step Check** run on their own Model Call Log steps, with thinking on by default. The Understand stage's Moves are a new Platform Setting, `understand_stage_moves` (Get curious, Mirror, Reframe), edited one per line in the Journeys group.
- **Retired:**
  - No Share or Explore Formulation Curiosity is written any more; ones left from before are closed at Conversation end.
  - The Intelligence backfill no longer plans them.
  - The Casual Planner no longer gets the Formulation section (it still numbers theories for an Act Tier Direct ask).
  - What is left to remove is listed in issue 12's Comments.
- **Evals:** "Understand Stage Planner" and "Step Check" Eval sets, 6 seed cases each (`src/companion/seed/evals/cases/understand_stage_planner.yaml`, `step_check.yaml`). **Not run** (they cost money). The model calls are repeated in `adapters/evals/in_process_companion.py`; issue 12 should pull them into one shared function.
- **Rebase onto issue 06:**
  - The migration was renumbered 0153 → 0154; its fixture is in `tests/seed_prompts_before_0154/`.
  - Gap Match now also runs after a stage reply (it skips the current Direction's Journey).
  - Issue 06's "not matched on the Journey the reply was on" test now sends on the Understand path.

### Evidence

- **Criterion 1** (Director picks Understand; planner gets Journey state, only construct and mechanism Knowledge, no Curiosities or Learning Aims): `test_the_director_picks_understand_and_the_planner_sees_only_its_stage`.
  - The call order is Director → Understand Stage Planner → Reply, with no Casual Planner.
  - The input has the step, goal, Exit criteria, hypothesis and missing evidence.
  - A matching mechanism is listed and a matching concept is not.
  - The Learning Aim and any "Curiosit" are absent.
- **Criterion 2** (Share asks permission; a yes shares it; the status becomes Exploring): `test_share_asks_first_then_a_yes_shares_it_and_it_becomes_exploring`.
  - The first reply is told only to ask, with no hypothesis.
  - The Share ask is kept as raised by Zeph.
  - After "ok go on, tell me" the reply gets the hypothesis, and the Step Check runs after the reply.
  - Share is reached with the quote and context; the Formulation is Exploring with `shared_at`.
- **Criterion 3** (a flagged Validate check moves the step mid-Conversation; the next reply is planned at the new step): `test_a_flagged_validate_check_moves_the_step_and_the_next_reply_plans_from_it`. The next planner call in the same Conversation says "step Recognise" and shows the Validate quote.
- **Criterion 4** (revised same knowledge, revised other knowledge, rejected):
  - `test_revised_with_the_same_knowledge_rewrites_it_and_goes_back_to_explore`: rewritten hypothesis, Hypothesised, not shared, `revised_at`, evidence reassessed (one stance now "contradicts"), back at Explore.
  - `test_revised_with_other_knowledge_makes_a_new_one_and_sets_the_old_aside`: the old one is Set aside as revised (not rejected) and its Journey ends; the new one is Hypothesised with `revised_at` and its own Journey at Explore.
  - `test_rejected_sets_it_aside_and_ends_the_journey`.
  - Plus the Seam 2 rules in `tests/test_step_check_rules.py` (13 tests), and `test_a_revise_with_no_usable_rewrite_leaves_validate_open`.
- **Criterion 5:** `test_an_unflagged_reply_makes_no_step_check_call` and `test_a_quote_not_in_their_messages_is_refused`. Seam 2 also refuses Zeph's own words or no quote.
- **Criterion 6:** `test_no_share_or_explore_curiosity_is_written_for_a_ready_formulation`. Also `tests/test_formulation_curiosities.py` (nothing is added; waiting ones are closed) and the backfill tests.
- **Also tested:**
  - Migration `tests/test_understand_stage_planner_migration.py` (6 tests): starting values, Share's criteria reloaded where unedited and kept where edited, stage plans go with their Journey and outlive their Messages, and the downgrade.
  - The final sweep: `test_the_final_sweep_leaves_a_step_the_step_check_reached` and `test_the_final_sweep_applies_a_no_to_validate_but_leaves_reached_to_the_check`.
  - Delete My Data removes stage plans.
  - Dashboard Vitest for the Moves setting and the Model Call Log labels.
- **Criterion 7, `/run` (8 Dec 2026, worktree stack on 3010/8010):** real models, with only the chat channel swapped (`CHAT_CHANNEL_ADAPTER=load_test`). The run used a signed-in Admin (run-dashboard), a Telegram link, a Pattern with one supporting Observation, and a Hypothesised Formulation on a published construct, with its Understand Journey made by `understand_journey_for`. All seeded by a script in the backend container. Messages were posted to `/telegram/webhook`. All in one Conversation:
  1. "hey! finally home, long day at work" → Director asked → **Casual** ("they're greeting and winding down"); steps Safeguard > Understanding > Conversation Director > Casual Planner > Reply.
  2. "…my manager dumped another project on me and of course I said yes again…" → **Understand**; steps … > Conversation Director > **Understand Stage Planner** > Reply. Explore in progress. Zeph asked "what's actually going through your head in that second before you say yes?" without saying the reason.
  3. A second supporting Observation was added with SQL, standing in for a Conversation end. Then "honestly I think it's that I can picture his face if I said no…" → code reached **Explore** (ready to share) and the planner planned **Share**. Zeph: "I've got a theory about why that keeps happening. Want to hear it?" The theory was not said. The Share ask was kept as raised by Zeph.
  4. "yeah go on, tell me" → the planner flagged; steps … > Reply > Settings claim check > **Step Check**. Share reached with outcome "yeah go on, tell me" and its context; the Formulation is **Exploring**, shared. Zeph offered the theory as a possibility and asked "Does that ring true at all?"
  5. "yeah it really does. like last week when he asked me to cover the weekend, I said yes before he even finished…" → flagged → Step Check **recognised**. Validate reached mid-Conversation, with note "Says the theory fits and ties it to the weekend-cover moment…" and a 6-message exchange.
  6. "huh. yeah. I never thought of it like that" → the planner planned **Recognise** in the same Conversation ("invite them to say it back in their own words").
  - **Dashboard as Admin:** the Model Call Log lists every trace with "Conversation Director → Understand Stage Planner → Reply" and, on the two flagged replies, "→ Step Check". The trace page shows the cards. No errors, no page errors.
  - **Repeated after the rebase onto issue 06**, on a fresh database (migrated to 0154 with no warnings): Explore → permission ask (no theory said: "Want to hear my theory about why that face lands so hard?") → "yeah go on, tell me" → Step Check → Share reached, Formulation Exploring.
- **Checks:**
  - `ruff check`, `ruff format --check` and `mypy src` (341 files) are clean.
  - Full `uv run pytest` after the rebase: 3064 passed and 1 failed (issue 06's Gap Match test, still sending through the Casual Planner helper; fixed). Its file then passed 14/14, so 3065 pass in total.
  - Web: `pnpm typecheck`, `lint` and `format:check` are clean; `pnpm vitest run` gives 935 passed.
- **`/code-review`:**
  - Standards found no hard violations. Fixed: the shared Journey loading and "reach Explore" between the planner and the Step Check, one Formulation keeper in `app.py`, the reused `read_text`, `end_journey` reusing the skip-steps loop, the keyword `new_evidence=`, and two clearer names. Left as is: the long parameter lists and the second compose-and-deliver block for the stage reply (it has no Check-in to take back).
  - Spec found 5 gaps, all fixed (see Decisions): Validate added to the final sweep, stage plans outlive their Message, Share's permission held by code, evidence kept on rejected and reassessed on revise, and a failed revise changes nothing.
  - The Understand path doesn't mark Threads raised, since its planner never brings a Thread up.

**Owner to-do:** the first versions of the Understand Stage Planner and Step Check prompts are ready to edit on Admin → Prompts & models. The Moves for the Understand stage are on Platform settings → Journeys. The Eval sets are ready to run when you choose (they cost money).


## Completion

- Completed: 2026-12-08
- Commit: 84f9dde3 (merged to main by fast-forward and pushed, 8 Dec 2026). Work commits: d69eaca8 "Understand Stage Planner and Step Check (conversation-director issue 05)", dd4ba124 "Rebase onto issue 06: migration renumbered to 0154, Gap Match runs after a stage reply too, its test sends on the Understand path", 84f9dde3 "Issue 05 done: evidence, archive, handover note on issue 07".
