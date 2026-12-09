# 07 — Recognition mid-Conversation

Status: completed
Track: A
Blocked by: 05

PRD: "Understand Journey" (Recognition, On recognition). GRILL: Q1, Q1a, Q1b and its worked example. ADR-0045.

## What to build

The end of the Understand stage: a Formulation is recognised only when the User truly understands it.

- **Recognition points** (understands it; recognises it in their own experiences; connects it to specific behaviours, thoughts or emotions) are tracked per Formulation. Each is backed by a quote with its context (issue 04), and they can be met across Conversations.
- The Understand Stage Planner, at Validate and Recognise, asks toward the points still missing and flags the Step Check. The Step Check judges the points against Recognise's Exit criteria.
- **Code sets Supported and relevant** only when all 3 points are met **and** there are 3 or more supporting Observations. A bare "yes, that's me" meets none.
- **On recognition:**
  - it shows in Home's recognised section,
  - the next reply, in the same Conversation, sums it up in chat in the User's terms and says it's on their Dashboard,
  - for Reflect or Act Tier Users, the Reflect Journey and its invitation are made as today,
  - for the Understand Tier, it ends there with no upsell.
- Conversation-end judging also checks the points as a final sweep.

## Acceptance criteria

- [x] Seam 2: all 3 points + 3 Observations recognises; 2 points, or 3 points with 2 Observations, doesn't (tests).
- [x] Seam 1: the GRILL worked example (manager and weekend) recognises mid-Conversation, and the next reply in the same Conversation is the summary; Home lists it.
- [x] A bare "yes, that's me" meets no point (test).
- [x] The Reflect invitation is made for Reflect and Act Tiers, and nothing is made for the Understand Tier (tests).
- [x] `/run`: a real Conversation reaches recognition mid-Conversation; the summary is sent, and the Formulation shows on Home in the browser.

## Blocked by

- 05

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.
- Recognition points are a new place to keep it: each point's quote with its `EvidenceContext`; test that Message Retention leaves it and Delete My Data and Account Deletion remove it, as issue 04 did.

## Notes from issue 05 (8 Dec 2026)

Built for you to extend (archive/05-understand-stage-planner-and-step-check.md):
- `core/understand_planner.py` already plans at Recognise (the step aim and the hypothesis reach the Reply Brief). `core/step_check.py` makes **no call** when Recognise is flagged: `needs_model_call` in `core/step_check_rules.py` lists only Share and Validate, with their allowed results in `RESULTS_BY_STEP`. Add Recognise there, with results for the Recognition points.
- A Validate "recognised" reaches Validate with the quote and context (`validate_recognised`), so Recognise is next; the Formulation stays Exploring. Setting Supported and relevant (3 points + 3 Observations), Home's recognised section and the Reflect invitation are yours.
- Evidence: use `evidence_for` (word-for-word check, keeps the exchange and note); store it the same way.
- The final sweep never reaches Validate (only the Step Check can); decide the same for Recognise in `left_to_the_step_check` (`core/journey_judging.py`). Only Share and Validate are kept as Journey asks today (`ASKED_STEPS` in `core/understand_planner.py`).

## Comments

### Plan (8 Dec 2026)

- **Recognition points** get their own table, `recognition_points`: Formulation, point (understands, recognises, connects), quote, a copy of its context (issue 04's shape), the Conversation (set to null when it goes) and when it was met. It goes with its Formulation and User. A point counts only when it was met since the Formulation was last shared, so a Formulation revised or reopened has to be recognised again.
- **Step Check** also judges the points: at Validate when it gives "recognised", and at Recognise (where `needs_model_call` now includes Recognise and the points alone decide). Code keeps each point only when its quote is word for word in the User's messages.
- **Recognised:** when all 3 points are met, code sets `recognised_at`, and the existing status rule then gives Supported and relevant once there are 3 or more supporting Observations. When it becomes Supported and relevant, code reaches Recognise (the Journey ends) and, for Reflect or Act Tier Users, the existing `JourneyInviter` makes the Reflect Journey and its invitation at once.
- **The bare "yes, that's me" reaction** judged at Conversation end no longer sets `recognised_at`, so it never counts toward Supported and relevant. Home's recognised section lists only Supported and relevant Formulations.
- **The summary reply:** a new `formulations.recognition_summed_up_at`. While a Supported and relevant Formulation has none, the Director makes no call and picks its Understand Journey (unless the User is struggling or the Safeguard was set off). The Understand Stage Planner then writes the summary Brief by code, with no model call. It sums the Formulation up in their words (the points' quotes), says it's on their Dashboard and, when a Reflect invitation is waiting, offers it. After sending, the summary is marked done and the invitation is marked raised in the Conversation, so Conversation-end judging applies their answer as today.
- **Planner input** at Validate and Recognise lists the points met so far and the ones still missing. The prompt asks toward the missing ones.
- **Final sweep:** at Conversation end, before the invitation step, the Step Check is run at Recognise for each Understand Journey planned in this Conversation whose next step is Recognise. Then any Understand Journey at Recognise whose Formulation is now Supported and relevant (for example after new Observations) has Recognise reached, and its summary is given at the next reply.
- **Migration 0155:** the new table and column, `recognised_at` cleared where it came from a bare yes, and the Step Check and Understand Stage Planner prompts reloaded with `reload_prompt_unless_edited`.

### Decisions made while building (8 Dec 2026)

- **`recognised_at` now means "all three Recognition points met since it was last shared"**, set only by code. The existing status rule is unchanged: Supported and relevant = `recognised_at` + 3 or more supporting Observations. So 3 points with 2 Observations stays Exploring, and turns Supported and relevant at a later Conversation end once a third Observation comes; the final sweep then reaches Recognise and the summary is given at the next reply.
- **"Recognised" on Home and for Links** (`is_recognised`) now means Supported and relevant, not just `recognised_at`.
- **A point counts only when met since the Formulation was last shared** (`points_counted`), so a revised or reopened Formulation (no longer shared) must be recognised afresh. Nothing is deleted.
- **Step Check at Recognise:** the result isn't read (always "not reached"); the points alone decide. At Validate, points are read only with "recognised".
- **The bare yes:** the Conversation-end "recognised" reaction no longer sets `recognised_at` (it still sets `reacted_at`, so it counts for the share gate). Whether a quote is a bare agreement is judged by the model against the Admin-written Recognise Exit criteria (owner, Q1a: criteria never hard-coded); code keeps only the word-for-word rule.
- **The summary reply is written by code, with no planner call.** While a Formulation with Recognise reached is owed its summary (`recognition_summed_up_at` is null), the Director makes no call and picks its Understand Journey (reason "They just recognised a possible reason…"); being struggling or the Safeguard set off goes Casual first and keeps it owed. The Brief sums it up in their words (the points' quotes), says it's on Home and, when a Reflect invitation waits (Reflect or Act Tier), offers it; after sending, the summary is marked and the invitation is marked raised in the Conversation, so Conversation-end judging applies their answer as today. The Understand Tier gets "Don't suggest a next step".
- **The Reflect invitation is made at once** on recognition, by the existing `JourneyInviter` (only while Curiosities work for the User), instead of waiting for Conversation end.
- **Final sweep** (`StepCheck.final_sweep`, run in the Journeys step at Conversation end, before the invitation): one Step Check call at Recognise per Understand Journey planned in the Conversation whose next step is Recognise, then every Journey at Recognise is settled.
- **Recognise's Exit criteria were not reloaded:** the issue 02 seed already defines the three points well. The Step Check and Understand Stage Planner prompts were reloaded (migration 0155).
- **Found in `/run`:** (1) the Step Check answered "reached" for Validate, so it was refused; the prompt now says Validate is never "reached". (2) The Composer answered the User's new remark and dropped the summary (their need ranks above guidance); the summary aim now says the reply must sum it up, answering their message first in a line.
- **`/code-review`:**
  - Standards found no hard violations. Fixed: the duplicated "keep the points" call in `_judge`, the Formulation lookup reusing `formulations_by_id`, clearer names (`recognise_if_points_met`, `recognise_all_at_recognise`, `context_messages`), optional parameters made required, and brackets that did nothing. Left as is: the summary path lives in the Understand Stage Planner (it plans the Understand reply that follows Recognise), and the point-with-quote-and-context tuple.
  - Spec: the point definitions were in the Step Check prompt as well as the Recognise Exit criteria. Now the prompt only names the points and points at the criteria, and at Validate the Step Check is shown Recognise's criteria (test added). Not changed, with reasons:
    - Clearing `recognised_at` in 0155 loses nothing: 0149 already cleared every recognition, so any set since came from a bare yes.
    - `is_recognised` for Links is meant to change too.
    - A re-share can't keep an old `recognised_at`: reopening and revising both clear it, and only a Hypothesised Formulation is shared again.
    - The invitation made at once is "as today", so it may be for another Formulation first, or held back by a limit. The summary offers Reflect only when this Formulation's invitation waits.
- **Eval cases** for Recognise were not added (the issue doesn't ask); the existing Step Check Eval set still reads (Recognise answers read as "not reached").

### Evidence

- **Seam 2 (all 3 points + 3 Observations recognises; 2 points, or 3 points with 2 Observations, doesn't):** `tests/test_recognition_rules.py` `test_all_three_points_and_three_observations_recognise_it`, `test_two_points_dont_recognise_it`, `test_three_points_with_two_observations_dont_recognise_it_yet`, plus points since last shared, Recognise reached and the Journey ending, the summary due rules and aim. Seam 1 too: `tests/test_recognition.py` `test_two_points_dont_recognise_it`, `test_three_points_with_two_observations_dont_recognise_it`.
- **Seam 1 worked example:** `test_the_worked_example_is_recognised_mid_conversation_and_summed_up_next`. The GRILL messages at Validate, one flagged Step Check with the 3 points → Supported and relevant, Validate and Recognise reached, Journey ended, 3 points kept, Home lists it. The next reply makes no Director or planner call, the Direction is Understand on that Journey (not asked), the reply is told the points' quotes and "Dashboard", and the Formulation is marked summed up. Also `test_the_summary_is_given_once`, `test_points_met_at_recognise_over_two_messages_recognise_it` (planner told "still missing: Understands it"), `test_the_final_sweep_checks_the_points_at_recognise`.
- **Bare yes:** `test_a_bare_yes_meets_no_point` (Seam 1) and `test_a_bare_yes_judged_recognised_doesnt_count_toward_supported` (Seam 2); the old reaction tests were updated to the new rule.
- **Tiers:** `test_reflect_tier_gets_the_reflect_invitation_offered_in_the_summary` (Reflect Journey + waiting invitation at recognition; summary offers Reflect; invitation raised), `test_act_tier_gets_the_reflect_invitation_too`, `test_understand_tier_ends_there_with_no_upsell`.
- **Storage:** `tests/test_recognition_points_migration.py` (new prompts, both reloaded where unedited and kept where edited, a bare recognition from before cleared, points outlive Message Retention with their exchange, downgrade). A deleted Formulation takes its points (`test_a_deleted_formulation_takes_its_points_with_it`); Delete My Data seeds and clears a point (`tests/test_data_deletion.py`).
- **`/run` (8 Dec 2026, worktree stack on 3020/8020):** real models; only the chat channel swapped (`CHAT_CHANNEL_ADAPTER=load_test`). A signed-in Admin (run-dashboard) on the Reflect Tier, linked to a fake chat, with a shared Formulation ("They may say yes to everyone because someone's displeasure feels harder to bear than the cost of saying yes.", 3 supporting Observations) and its Understand Journey at Validate, seeded by a script in the backend container. Messages posted to `/telegram/webhook`, all one Conversation:
  1. "ugh my manager asked me to cover saturday again…" → Director asked → Understand; planner at Validate.
  2. The two GRILL messages (answered as one Message) → planner flagged → Step Check got the 3 points right but answered "reached", refused (prompt fixed, see Decisions).
  3. "yeah. it's exactly that. the second I picture him annoyed I just fold", then "honestly yeah, same thing…" → flagged → Step Check **recognised** with the 3 points, each kept word for word with its note and exchange. Formulation **Supported and relevant**; Understand Journey explore/share/validate/recognise all reached, **ended**; a Reflect Journey and a **waiting** invitation made at once.
  4. Next message → Direction Understand, `asked_director` false, reason "They just recognised a possible reason: Understand, to sum it up."; stage plan at Recognise. The first try answered only their remark (aim fixed, see Decisions; owed state reset in the worktree database and re-run). The re-run reply: "…You say yes to everyone. Not because you don't know what you want… the second you picture someone annoyed with you, you fold. His annoyance beats losing your whole Saturday. It beat keeping your word to your sister…" | "That's on your Dashboard now, on Home, so you can come back to it." | "No pressure at all — but some time, if you want, we could look at what this actually means for you…". Formulation marked summed up; the invitation **raised**.
  - **Browser (Admin, Home):** "What you've recognised" lists the hypothesis, "Recognised 8 Dec". No page errors.
  - **Repeated after the code-review fixes** (Step Check prompt now points at Recognise's Exit criteria, shown to it at Validate). Formulation reset to Validate in the worktree database, backend rebuilt, prompt reloaded. "you know that theory about me saying yes? ok yeah that does sound like me. like last week…" → planner flagged → Step Check **recognised** with the 3 points (understands: "honestly just that he'd be annoyed with me, and I couldn't stand that feeling…", recognises: "like last week when my manager asked me to cover the weekend…", connects: "the second I picture him annoyed I just fold"). Formulation Supported and relevant, Journey ended, invitation made. The next message ("not really. honestly it's just that…") got the summary with no Director call: "…his annoyance is the thing you can't stand, so you'd rather lose the weekend… It's on your Home page whenever you want to look at it again — and if you ever do want to poke at what it means, I'm here for that. No rush." Summary marked; invitation raised.
  - Seen, not from this change: one reply in the run copied a "[8 Dec 2026 10:28]" timestamp into its text.

- **Checks (final, 8 Dec 2026):** `ruff check`, `ruff format --check` and `mypy src` (345 files) clean; full `uv run pytest` 3098 passed. No Dashboard code changed, so the web checks were not needed.

**Owner to-do:** the Step Check and Understand Stage Planner prompts were reloaded (migration 0155); if either was edited on Admin → Prompts & models, the backend log says "Kept the stored …" and the new text needs merging by hand. The three Recognition points are defined by the Recognise Exit criteria on the same page.

## Completion

- Completed: 2026-12-08
- Commit: 18dc48f2 (merged to main by fast-forward and pushed, 8 Dec 2026). Work commits: 92245fd1 "Recognition mid-Conversation: Recognition points, Supported and relevant on all 3 points + 3 Observations, the summary reply and the Reflect invitation (conversation-director issue 07)", 1486fdd5 "Code review fixes: Step Check reads the points from Recognise's Exit criteria, one keep-points path, clearer names; issue 07 evidence", 9dbd712f "Issue 07 docs: Recognition points, Step Check and Formulation built notes; message pipeline Recognition section", 18dc48f2 "Issue 07 done: evidence, archive".
