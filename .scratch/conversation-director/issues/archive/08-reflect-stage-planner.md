# 08 — Reflect Stage Planner

Status: completed
Track: B
Blocked by: 05

PRD: "Planners and the Reply Brief", "Step Check". GRILL: Q5, Q6, Q1b. ADR-0044, ADR-0045.

## What to build

Reflect steps are planned by their own Planner, following the pattern issue 05 set.

- **Reflect Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state (step, goal, Exit criteria, evidence with context, what's missing, Gap notes, earlier steps' outcomes), the Formulation, concept Knowledge only, the stage's Admin-set Moves, and its own earlier forms for that Journey.
  - **Output:** like the Understand Stage Planner.
- **The Director can pick Reflect.** Steps (Meaning, Origins (optional, gentle), Costs and gains, Links, What I see now) exit through the Step Check against their Exit criteria.
- The **Reflection** is kept in the User's own words when What I see now is reached, mid-Conversation or at Conversation end.
- **Remove Reflect steps and the "start Reflect" lines from the Casual Planner.** The invitation stays a Curiosity that Casual delivers.
- Add Eval cases (don't run them).

## Acceptance criteria

- [x] Seam 1: the Director picks Reflect, and the Reflect Stage Planner gets the Journey state and only concept Knowledge, with no Curiosities or Learning Aims.
- [x] Seam 1: a flagged Step Check moves a Reflect step mid-Conversation; What I see now keeps the Reflection word for word.
- [x] The Casual Planner's call no longer shows Reflect steps (test).
- [x] Origins is skipped when the User doesn't want to go there (test).
- [x] `/run`: a Reflect Journey goes through Meaning to What I see now; the Reflection shows on Home.

## Blocked by

- 05

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.
- The earlier steps' outcomes already carry context: show them with `describe_evidence` (as `reflect_steps.describe_outcomes` does today), never as bare quotes.

## Notes from issue 06 (8 Dec 2026)

Gap Match is built (archive/06-gap-match.md, `core/gap_match.py`, `core/gap_rules.py`):
- A Reflect or Act Journey's gap is only its current step's goal today (`journey_gaps` in `core/gap_rules.py`). The spec also wants "what's still missing" for the step. When this Stage Planner keeps what's missing, add it there as a gap kind, so casual chat can fill it too.
- Gap notes on this Journey are kept with their quote and `EvidenceContext` in `gap_notes`. The Stage Planner could be shown the notes on its Journey (`GapNoteRepository.list_for_journeys`, written with `core/gap_notes.py`).

## Comments

### Plan (8 Dec 2026)

- **Reflect Stage Planner** (`core/reflect_planner.py`): own prompt, model, thinking and log step `reflect_stage_planner`, copying `core/understand_planner.py`. Runs when the Director's record is Reflect with a Journey. Its form is saved in `stage_plans` (issue 05's table) and it sees its own earlier forms for that Journey.
  - **Input:** the shared base, the step with its goal and Exit criteria, earlier steps' outcomes with context, the Journey's Gap notes, whether the Journey has started yet, the Formulation, what the step reads today (`ReflectStepReader`: the Formulation item's fields for the step, the lens and the User's memory), concept Knowledge only to pick from, and the Reflect stage's Moves (new Admin setting `reflect_stage_moves`).
  - **"What's missing"** for Reflect is the step's goal and Exit criteria (as Gap Match uses).
- **Step Check** judges Reflect steps too: Meaning, Costs and gains and What I see now are reached or not; Origins and Links may also be **skipped** (their Exit criteria say so). Every result needs the User's words, checked word for word. What I see now keeps the quote as the **Reflection**, and the Journey ends (as Conversation-end judging does). The Step Check prompt is reloaded with `reload_prompt_unless_edited`.
- **Asks:** a Reflect step worked on is kept as a Journey ask, so Conversation-end judging is still the final sweep (a time, "no", brush-offs, Origins avoided). (Changed while building: see Decisions.)
- **Casual Planner:** Reflect steps are no longer offered (`offered_step_of`), and the "start Reflect" example lines are no longer shown. The invitation Curiosity stays. Scheduled Reflect Follow-ups still send on their own as today.
- **Evals:** a "Reflect Stage Planner" Eval set and Reflect cases for the Step Check (not run).

### Decisions made while building (8 Dec 2026)

- **Knowledge.** The planner may pick concepts only (from the Knowledge matching the Message). "What this step reads" still shows the Formulation's own item fields for the step (applicability, one Origins route and its claim, mechanism), the lens concept and the User's memory, from `ReflectStepReader` (GRILL D16). That is Journey state the step is built on, not Knowledge to pick.
- **"What's missing"** for a Reflect step is its goal and Exit criteria, shown under the heading "The step's Exit criteria (what is still missing until they hold)", as Gap Match already reads it.
- **Keeping the step is the Casual path's own code.** `journey_rules.step_terms_of` gives the terms a step may be taken on (an agreed time come or to come, a Check-in Pause, only if they raise it). `offered_step_of` is now that plus "not Reflect" for the Casual Planner. The Reflect planner shows the same notes (`journeys.step_notes`) and keeps the step through `JourneySteering.record_taken`. So these still work as before:
  - a time come is a woven Follow-up, not sent again on its own;
  - a step the Director could pick only because they raised it (paused by brush-offs, time still to come, weekly cap used) is raised by the User and lifts the pause;
  - asks stay one row per step per Conversation.
- **A Journey only invited is not started by its reply.** When the Director picks an invited Reflect Journey, the planner is told it hasn't started. No step or ask is kept, and Conversation-end invitation judging starts it on their yes.
- **Weekly cap:** steps of one Journey asked in one Conversation now count once (`zeph_asks_this_week` with each step's Journey), so working through Meaning, Origins and Costs and gains in one chat doesn't use the whole cap.
- **Final sweep:** a step already skipped (e.g. Origins by the Step Check) is left out of Conversation-end judging, as a reached one already was.
- **Step Check:** Reflect steps are reached or not; Origins and Links may also be `skipped` (their Exit criteria say so). Every result needs the User's words word for word. What I see now keeps them as the Reflection, saved with the Journey in one transaction; reaching it ends the Journey. Reflect steps get no Recognition points.
- **Links** is skipped when the User recognised no other Formulation, now by the planner (it was the Casual steering).
- **Casual Planner:** offers no Reflect step and shows no "start Reflect" example lines. The Reflect invitation is still a Curiosity it delivers. The setting `invitation_lines_start_reflect` is now unread; its removal is listed in issue 12's Comments, with the other leftovers.
- **Shared code:** the Reflect planner reuses `PlannedStage` (now with `step_terms`), `read_stage_plan_form`, `knowledge_lookup` and `mood_lines` from `core/understand_planner.py`. Its model call is one function, `ask_reflect_stage_planner_model`, used by the reply path and the Eval.
- **Migration 0156** reloads the Step Check prompt with `reload_prompt_unless_edited` (previous seed = issue 07's). The Reflect planner's prompt, model, thinking and `reflect_stage_moves` (Get curious, Mirror, Reframe) are new keys from the seed.
- **Evals (not run, they cost money):** a "Reflect Stage Planner" Eval set (6 seed cases, `seed/evals/cases/reflect_stage_planner.yaml`), and 6 Reflect cases added to the Step Check Eval (`step_check.yaml`), which now builds a Reflect Journey for a Reflect step.
- **Rebase onto issue 07:** migration renumbered 0155 → 0156; issue 07's `mood_lines` replaces my copy; issue 07's `seed_prompts_before_0155` fixtures kept beside mine in `seed_prompts_before_0156`.

### Evidence

- **Criterion 1** (Director picks Reflect; planner gets Journey state, only concept Knowledge, no Curiosities or Learning Aims): `test_the_director_picks_reflect_and_the_planner_sees_only_its_stage`.
  - Calls run Director → Reflect Stage Planner → Reply, with no Casual or Understand planner.
  - The input has "Reflect, step Meaning.", the step goal, Meaning's Exit criteria, the hypothesis and the Gap note.
  - "Weekend guilt (concept" is listed; the matching mechanism is not.
  - The Learning Aim and any "Curiosit" are absent.
  - The stage plan is saved, and the log step has no error.
- **Criterion 2** (flagged Step Check moves a Reflect step mid-Conversation; What I see now keeps the Reflection word for word):
  - `test_a_flagged_step_check_moves_a_reflect_step_mid_conversation`: the Step Check runs after the reply and is shown "The step: Reflect, Meaning.". Meaning is reached with the quote, note and exchange, and the next reply in the same Conversation is planned at Origins.
  - `test_what_i_see_now_keeps_the_reflection_word_for_word_mid_conversation`: the Reflection text equals the quote, the Journey ends and Home lists it.
  - Rules: `tests/test_reflect_step_check_rules.py` (5 tests).
  - Also: `test_a_reflect_quote_not_in_their_messages_is_refused`, `test_an_unflagged_reflect_reply_makes_no_step_check_call`.
- **Criterion 3** (Casual Planner's call no longer shows Reflect steps):
  - `test_the_casual_planners_call_no_longer_shows_reflect_steps`.
  - `test_a_reflect_step_is_never_offered_to_the_casual_planner`.
  - `test_the_invitation_is_shown_without_reflect_lines_and_never_to_the_keeper`: the invitation Curiosity is still shown, without the start Reflect lines.
- **Criterion 4** (Origins skipped when they don't want to go there):
  - Mid-Conversation: `test_origins_is_skipped_when_they_dont_want_to_go_there` (skipped, no outcome kept, no brush-off, next reply at Costs and gains).
  - At Conversation end, as before: `test_origins_is_skipped_when_they_avoid_it_and_costs_and_gains_comes_next` (avoided, brushed off).
- **Review fixes tested:**
  - `test_a_journey_only_invited_keeps_no_step_or_ask_from_a_reflect_reply`
  - `test_a_step_the_step_check_skipped_is_left_alone_at_conversation_end`
  - `test_steps_of_one_journey_in_one_chat_count_once_toward_the_weekly_cap` and `test_steps_of_one_journey_asked_in_one_conversation_count_once`
  - follow-ups through the Reflect planner: `tests/test_journey_follow_ups.py` (woven in, time held in a pause, moved time)
- **Migration:** `tests/test_reflect_stage_planner_migration.py` (starting values; the Step Check prompt reloaded where unedited and kept where edited).
- **Criterion 5, `/run` (8 Dec 2026, worktree stack on 3010/8010):**
  - Setup: real models, only the chat channel swapped (`CHAT_CHANNEL_ADAPTER=load_test`), messages posted to `/telegram/webhook`. A signed-in Admin (run-dashboard), seeded by a script in the backend container: Reflect Tier, a Telegram link, a Pattern with 3 supporting Observations, a Supported and relevant Formulation on the published People-pleasing entry, and its Reflect Journey started (Meaning in progress).
  - One Conversation, before the rebase onto issue 07:
    1. "hey, finally home…" → Casual.
    2. "…my manager asked if I could take on the client deck too and I said yes before he even finished…" → **Reflect**: Director → Reflect Stage Planner → Reply → Settings claim check → **Step Check**. **Meaning reached mid-Conversation** with the quote and note "Names the manager and the exact moment the yes came out before he finished asking."
    3. "yeah with my mum on our sunday calls too…" → planned at **Origins**, offered gently: "…Or we can leave that alone, honestly no pressure."
    4. "honestly I'd rather not dig into where it started…" → flagged → **Origins skipped**, nothing kept, brush-offs 0.
    5. "in the moment it's relief honestly … but then I'm up till midnight … and I resent it" → **Costs and gains reached** (note names the gain and the cost).
    6. "the resentment, by a mile. I think I buy five minutes of nobody being annoyed with me and pay for it all night" → Links skipped (no other recognised Formulation), planned at **What I see now**, flagged → **reached**. The **Reflection** equals their message word for word, and the **Journey ended**.
  - **Home in the browser** (as that User) lists it under "Your reflections" ("Kept 8 Dec"), with no page errors.
  - **Model Call Log page** shows each trace as "Conversation Director → Reflect Stage Planner → Reply" with "→ Step Check" on flagged ones, and no errors.
  - **Conversation end** (timestamps shifted back): processed with no errors. There is still exactly one Reflection and steps keep their states. No Journey judging call was needed (nothing left to judge), and no Act invitation was made (Reflect Tier). The backend log has no errors.
  - **Repeated after the rebase onto issue 07**, on a fresh database migrated to 0156 (the merged Step Check prompt holds both Recognition points and the Reflect results):
    - A first upset message went Casual (struggling skips the Director, as it should).
    - "…same with my mum on sunday calls…" → Reflect → Step Check → **Meaning reached**.
    - Steps were moved to What I see now with SQL; "…I keep the peace by giving myself away, and I don't actually have to" → **What I see now reached**, Reflection kept word for word, Journey ended, no log errors.
    - Home wasn't re-shot after the rebase (the Reflection row was checked in the database; the Home code is unchanged by this issue).
  - **Seen in the run, not this issue's code:** the Step Check's model-written notes guessed the User's gender ("his mum", "her own words"). It's worth a line in the Step Check prompt to write notes with they/them.
- **Checks:**
  - Final full run after the rebase onto issue 07: `uv run pytest` 3128 passed; `ruff check`, `ruff format --check` and `mypy src` (348 files) clean.
  - `pnpm lint`, `format:check` and `typecheck` pass; `pnpm test` is 936 passed.

## Completion

- Completed: 2026-12-08
- Commit: 7d4eba5f (merged to main by fast-forward and pushed, 8 Dec 2026). Work commits: e38a89c2 "Reflect Stage Planner and Reflect Step Check (conversation-director issue 08)", 3cbaef07 "Rebase onto issue 07: migration renumbered to 0156 (reloads issue 07's Step Check prompt), mood_lines shared, issue 07's 0155 fixtures kept", 7d4eba5f "Issue 08 done: evidence, archive, CONTEXT and message pipeline built notes, Eval README, handover note on issue 09".
