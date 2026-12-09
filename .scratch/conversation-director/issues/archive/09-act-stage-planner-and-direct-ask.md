# 09 — Act Stage Planner and Direct ask

Status: completed
Track: B
Blocked by: 08

PRD: "Planners and the Reply Brief" (Act, Direct ask). GRILL: Q5, Q10. ADR-0044.

## What to build

Act steps and the Direct ask are planned by the Act Stage Planner.

- **Act Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state, the Change Plan, the stage's Admin-set Moves, and **practice Knowledge only, from published Knowledge (research-backed or established practice), never made up by the model.**
  - **Output:** like the other Stage Planners.
- **The Director can pick Act.** Steps (Choose a change, Pick a practice, Plan, Try and follow up, Review) exit through the Step Check. The Change Plan is kept as today, and marked part of life at Review.
- **Direct ask:** the Director spots it (Act Tier, not struggling) and picks Act. The Act Stage Planner makes the offer from the Admin-edited lines. Code turns the User's choice into the next Direction:
  - "look at why now" → Formulation at once, then Understand,
  - "another time" → Understand Journey Follow-up,
  - "hear a theory" → Share,
  - "practices now" → Act at Pick a practice.

  Other Tiers get Casual's usual reply, never an upsell.
- **Remove Act steps, the "start Act" lines and the Direct ask lines from the Casual Planner.**
- Add Eval cases (don't run them). Check whether understand-reflect-act issue 14 (Direct ask reliability) is now covered, and say so in Comments.
- **Change Plan evidence keeps its context** (issue 04, GRILL Q4a). The goal (from Choose a change) and each try (from Try and follow up) are stored with their exchange and note, in the same shape as step outcomes (`EvidenceContext`), including every try: today only the last try gets context, since earlier ones just move the step to the next agreed time.
  - Every call shown the goal or the tries (the Act Stage Planner, the Step Check, Follow-up writing) is shown quote + note + exchange, never the bare quote. Goals and tries kept before this show "no context".
  - Home still shows only their words: nothing changes for the User.
  - Needs a migration on `change_plans` (a context field for the goal, and context inside each try's JSON); check the newest migration number first.
  - The Follow-up message shows the goal twice today: with context (Choose a change's outcome, under earlier steps) and bare ("Their goal, in their words"). Keep one.

## Acceptance criteria

- [x] Seam 1: the Director picks Act, and the planner gets only published practice Knowledge, with no Curiosities or Learning Aims.
- [x] Seam 1: each Direct ask choice gives the right next Direction (4 tests); a non-Act Tier User gets no offer.
- [x] A practice not in the Knowledge shown is refused (test).
- [x] The Casual Planner's call no longer shows Act steps or Direct ask lines (test).
- [x] `/run`: an Act Tier User asks for help; "practices now" leads to Pick a practice and a Change Plan.
- [x] Each try kept at Conversation end saves its exchange and note, also tries before the last (Seam 1); Delete My Data and Account Deletion remove them (tests).
- [x] The Act Stage Planner's and the Follow-up's calls show the goal and tries with their exchange and note; old ones show "no context" (test on what the scripted call received).

## Blocked by

- 08

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.

## Notes from issue 08 (8 Dec 2026)

Built for you to copy (archive/08-reflect-stage-planner.md):
- `core/reflect_planner.py` is the second Stage Planner. The reply path picks a planner by Direction in `ReplyService._stage_planners()`; add Act there.
- **Keeping the step:** don't write a new record. Take the step's terms from `journey_rules.step_terms_of` (agreed time come or to come, Check-in Pause, only if they raise it), show them with `journeys.step_notes`, and keep the step with `JourneySteering.record_taken`, as `ReflectStagePlanner.record_after_reply` does. Then woven Follow-ups, user-raised asks and lifted brush-off pauses keep working. To take Act steps off the Casual Planner, add Act to the Reflect check in `offered_step_of`.
- **Weekly cap** counts a Journey once per Conversation (`zeph_asks_this_week` with each step's Journey).
- **Step Check:** `StepCheck.check` routes a Reflect Journey to `_check_reflect`; add Act beside it. Allowed results per step are in `RESULTS_BY_STEP` (`core/step_check_rules.py`). Conversation-end judging now leaves reached and skipped steps alone.
- **Eval:** `core/evals/reflect_planner_eval.py` reuses the Understand eval's helpers; `understand_planner_eval.journey_at` builds a Journey of any stage at a step. The Reflect planner's model call is one shared function (`ask_reflect_stage_planner_model`) used by the reply path and the Eval; do the same for Act.
- `core/understand_planner.py` holds the shared Stage Planner parts for now (see issue 12's Comments).

## Comments

### Plan (9 Dec 2026)

- **Act Stage Planner** (`core/act_planner.py`): own prompt, model, thinking and log step `act_stage_planner`, copying `core/reflect_planner.py`. Runs when the Director's record is Act. Two modes:
  - **On a Journey:** the shared base, the step with its goal and Exit criteria, earlier steps' outcomes with context, Gap notes, the Formulation (if any), what the step reads (`ActStepReader`: practices shown at Pick a practice, the Change Plan with the goal and every try shown with context), **practice Knowledge only** (published, matched to the Message), the Act stage's Moves (new setting `act_stage_moves`), its own earlier forms. Keeps the step as an ask with `JourneySteering.record_taken`, as Reflect does.
  - **Direct ask** (no Journey): shown the case (no Formulation / open theories), the Admin-edited lines and its earlier direct-ask forms in this Conversation, plus practice Knowledge. It fills `act_ask` as the Casual Planner did; `DirectAsk.prepare`/`record` (today's code) still make the Formulation at once, the Understand Journey for another time, the Act Journey for practices now and mark a theory shared.
- **Director:** an Act Tier User who isn't struggling may get a **Direct ask** pick (`{"direction": "act", "direct_ask": true}`); other Tiers are never offered it, and code refuses it. So an Act Tier User with no Journey still gets a Director call (a cost: noted). The Direction record gets a `direct_ask` flag.
- **Next Direction from the choice:** a new `direct_asks` table keeps each direct-ask form (offer or choice) with the next Direction code worked out. The next Director turn takes it with no call (unless struggling or Safeguard):
  - "look at why now" → Understand on the Formulation made at once (its Journey, at Validate since the reply told it),
  - "another time" → Casual; the Understand Journey keeps the time at Conversation end and its Follow-up comes then (as today),
  - "hear a theory" → the reply tells it (as today), Share is reached on their words, and the next Direction is Understand on that Journey,
  - "practices now" → Act on the new Journey at Pick a practice, with its Change Plan.
- **Step Check judges Act steps** by reusing Conversation-end's `apply_to_act_step`: Choose a change, Pick a practice (with the practice, only one of those shown), Plan (with the plan), Try and follow up (each try), Review (part of life / needs adjusting / not working / unsure). Step Check prompt reloaded with `reload_prompt_unless_edited`. Conversation-end judging leaves a try the Step Check kept alone.
- **Casual Planner:** no Act steps (`offered_step_of`), no "start Act" lines, no Direct ask section or reading.
- **Change Plan evidence context:** migration adds `change_plans.goal_context` (JSON) and `context` inside each try; `ChangePlan.goal_context`, `ChangePlanTry.context`. Shown with `describe_evidence` to the Act planner, the Step Check and the Follow-up (goal shown once, with context). Home unchanged.
- **Evals (not run):** an "Act Stage Planner" Eval set and Act cases for the Step Check.

### Decisions made while building (9 Dec 2026)

- **Direct ask in the Director.** An Act Tier User's Director is offered "Direct ask" (`DIRECT_ASK_OPTION`) and is asked even with no Journey to pick; a Direct ask answer is refused for other Tiers. Cost: one Director call per message for an Act Tier User with no Journey (Act Tier is the paid top Tier; the friend testing is the only User). `directions.direct_ask` marks the record.
- **The choice leads the very next reply, by code.** The Act Stage Planner reads the choice; once the reply is sent `DirectAsk.record` returns the next Direction and it is kept in a new `direct_asks` table (with the planner's `act_ask` and aim, so the next Direct ask call sees what it offered). The next Director turn takes it with no call (`handoff_choice`), unless struggling or the Safeguard. Mapping: look at why now → Understand on the Formulation made at once (its Journey at Validate, since the reply told it); another time → Casual (the Understand Journey keeps its time at Conversation end and its Follow-up comes then); hear a theory → the reply tells it, its Understand Journey has Explore and Share reached (Share keeps their yes with context; a theory with no Journey gets one) and Understand comes next; practices now → Act on the Journey at Pick a practice. With both "now" and "practices now", Understand comes first; the Act Journey is still made and the Director can pick it later.
- **The "another time" Understand Journey** (no Formulation) is now taken up by the Act Stage Planner: it is listed to the Director for Act Tier Users only ("their Direct ask, put off to look at why another time"), and picking it is a Direct ask on that Journey; the planner is shown their kept words, and "now" makes the Formulation from its Observation as before. It is no longer offered to the Casual Planner.
- **Practices, never made up.** On a Journey the planner may pick only practices: the step's own (at Pick a practice only those `ActStepReader.candidates` gives, so the Step Check and Conversation-end judging accept exactly what was shown), plus at other steps published practices matching the Message. On a Direct ask it is shown the practices found for what they asked about (`practices_about`); with "practices now" and none picked, the reply gets the 2 best found (found in `/run`: the planner otherwise wrote a practice of its own into the aim). The prompt says the aim never names a practice.
- **Step Check for Act steps** reuses Conversation-end judging's `apply_to_act_step` (one set of rules): Pick a practice gives `practice`, Plan gives `plan`, Review gives its result. It is shown the time and what the step reads. A try whose words are already kept is never kept again (found in `/run`: the Step Check reads the whole Conversation and re-found the first try). At Conversation end a try or Review the Step Check kept after their latest message is left alone; a later try is still judged.
- **Change Plan context.** `change_plans.goal_context` and a `context` in each try (migration 0158), set from Choose a change (judging or Step Check), from practices now (their words in the ask, note = what they asked about), and for every try. Shown with `describe_evidence` by the Act Stage Planner, the Step Check and the Follow-up; the Follow-up shows the goal (and tries) once, from the Change Plan, leaving Choose a change's and Try and follow up's outcomes out of "earlier steps".
- **Casual Planner:** no Act steps (`offered_step_of`), no "start Act" lines, no Direct ask section, `act_ask` gone from its prompt. Leftovers listed in issue 12's Comments.
- **Migration 0158** (0157 before the rebase onto issue 10) adds `directions.direct_ask`, `direct_asks` and `change_plans.goal_context`; reloads `step_check_prompt`, `conversation_director_prompt` and `casual_planner_prompt` with `reload_prompt_unless_edited`. The Act Stage Planner's prompt, model, thinking and `act_stage_moves` (Get curious, Mirror, Suggest, Plan steps) are new keys from the seed.
- **Evals (not run, they cost money):** an "Act Stage Planner" Eval set (6 cases, `seed/evals/cases/act_stage_planner.yaml`) and 5 Act cases in the Step Check Eval. The Understanding Eval's Act-journey case can no longer pass as meant (noted for issue 12).

### understand-reflect-act issue 14 (Direct ask reliability)

Covered by this issue's design, not by prompt wording: the Direct ask no longer rides on the Casual Planner among everything else. The Director now picks it as its own Direction, and the Act Stage Planner's only job on it is the offer or reading the choice, with its earlier Direct ask forms shown. In `/run` (below) the Director picked it on the plain ask and on the answer, and the planner filled `act_ask` correctly both times. Issue 14's 5-tries-per-moment check was not repeated (real model calls cost money); one ask and one "practices now" answer worked. Suggest closing 14 as superseded, and reopening only if real chats show misses.

### Code review (9 Dec 2026)

- **Fixed:** "hear a theory" now keeps their yes on Share with its context; Pick a practice lists only practices the Step Check accepts; the final sweep judges a try told after the one the Step Check kept (it skipped the whole step before); an explicit Step Check → judging answer map; a named `direct_ask=True`; two nested f-strings made plain.
- **Left (noted for issue 12):** `act_planner.py` repeats Reflect's model call, Moves, Gap notes and step terms code; `reply_service.py` repeats compose-and-deliver for the stage and Direct ask paths. Both belong in the shared `stage_planner` module issue 12 plans.
- **Accepted as is:** the Director must pick the Direct ask again on their answer for the choice to count (it is shown "hold it until they choose" and the current Direction; code can't tell a choice without a model); a User who drops below the Act Tier can't move an "another time" Journey on (the Direct ask is an Act Tier thing).

### Evidence

- **Criterion 1** (Director picks Act; the planner gets only published practice Knowledge, no Curiosities or Learning Aims):
  - Test: `test_the_director_picks_act_and_the_planner_sees_only_published_practices` (calls run Director → Act Stage Planner → Reply, no Casual; a concept is not listed, the Learning Aim and "Curiosit" are absent; the form is saved in `stage_plans`).
  - `/run`: Sam's turn at Pick a practice ran `safeguard > understanding > act_stage_planner > reply`; its input listed only "Practices you may use (published practices only…)" (The evening review, …), with no Curiosity or Learning Aim section.
- **Criterion 2** (each Direct ask choice gives the right next Direction; a non-Act Tier User gets no offer):
  - Tests: `test_look_at_why_now_makes_a_formulation_then_understand_comes_next`, `test_another_time_keeps_a_follow_up_that_is_sent_and_casual_comes_next`, `test_hearing_a_theory_tells_it_then_understand_comes_next`, `test_practices_now_starts_an_act_journey_and_pick_a_practice_comes_next`, `test_an_understand_user_gets_no_offer`, `test_a_struggling_act_user_gets_no_offer`; rules in `tests/test_direction_rules.py` (`handoff_choice`, the Direct ask read only when offered) and `tests/test_act_ask_rules.py` (`next_direction_of`, `theory_told`).
  - `/run`:
    - Sam's "practices now" led to Act with no Director call ("They chose on their Direct ask: Act.").
    - Cal's "let's look at why now" made a Formulation at once (Exploring, shared), and the next reply was Understand on it with no Director call.
    - Bea's "another time for the why, maybe saturday morning?" was read as another time plus practices now. It made the Understand Journey and the Act Journey, and Act came next with no call.
    - Dee (Reflect Tier) asking the same got no Director call and a Casual reply. Their Casual Planner input had no "If they ask you for help" section and the prompt had no `act_ask`.
    - "Hear a theory" was not reached in the app: when Eli asked "what's your theory?", the Director sent it to Eli's Understand Journey (Explore) instead. It is covered by its Seam 1 test.
- **Criterion 3** (a practice not in the Knowledge shown is refused): `test_a_practice_not_in_the_knowledge_shown_is_refused` (Step Check names "Yoga": not kept, step stays in progress); `test_pick_a_practice_mid_conversation_keeps_a_practice_shown`. `/run`: Sam's pick of "The evening review" (shown) was kept by the Step Check; Bea's "I'll just go with yoga" kept no practice.
- **Criterion 4** (the Casual Planner's call no longer shows Act steps or Direct ask lines): `test_the_casual_planners_call_no_longer_shows_act_steps`, `test_the_casual_planners_call_no_longer_shows_direct_ask_lines`, `test_the_act_invitation_shows_no_start_act_lines_and_yes_starts_choose_a_change`, `test_a_direct_ask_journey_is_not_offered_to_the_casual_planner`; `/run` Dee's Casual input above.
- **Criterion 5, `/run`** (9 Dec 2026, worktree stack on 3010/8010, fresh database at 0157 (now 0158), real models, only the chat channel swapped: `CHAT_CHANNEL_ADAPTER=load_test` with `LOAD_TEST_RUN=true` and developer logs set in a throwaway compose override). Act Tier User Sam (seeded by SQL), messages posted to `/telegram/webhook`, one Conversation:
  1. "honestly I keep saying yes…what can I do about always saying yes to everyone?" The Understanding read it as struggling, so Casual with no Director call (as it should).
  2. A reply call got a one-off OpenRouter 400 (Casual path, not this issue's code); the fallback message was sent.
  3. "…what can I actually do about always saying yes to everyone?" → Director → **Direct ask** → Act Stage Planner, `act_ask` no_formulation with nothing chosen; the reply offered practices now or looking at why, with no practice given.
  4. "just the practices for now please" → Direct ask, `practices_now` true → **Act Journey with Choose a change skipped and Pick a practice in progress**, and a **Change Plan** with the goal in their words, `goal_context` with its note and 6 messages; next Direction Act on it. *Found here and fixed:* only one unrelated practice was listed, the planner picked none and its aim named a made-up "pause-and-cost routine". Now the topic's practices are found and used, and the aim never names a practice (test `test_practices_now_with_none_picked_gets_the_practices_found_for_the_topic`).
  5. "ok, what are my options then?" → Act at **Pick a practice** with no Director call; the planner saw the goal with its note and exchange; the reply offered two published practices (The evening review, Self-compassion).
  6. "the evening review sounds good…" → Step Check: Pick a practice reached, `practice` "The evening review", kept on the Change Plan.
  7. "every night around 10pm, on the couch…thursday 8pm and sunday 8pm" → Plan reached: when, where, how often, Follow-up times 10 and 13 Dec 12:00 UTC (8pm Singapore), Try and follow up scheduled, Review at 14 days.
  8. Two tries told → each kept with its own note and exchange. *Found here and fixed:* the second Step Check re-found the first try and kept it twice; now a try already kept is refused (test `test_a_try_already_kept_is_not_kept_again`), and after the fix a new try was kept once with its own context.
  9. Conversation end (times shifted back): processed with no errors; no Journey judging call was needed, and still 2 tries.
- **Criterion 6** (each try keeps its exchange and note, also before the last; Delete My Data and Account Deletion remove them): `test_each_try_keeps_its_exchange_and_note_also_before_the_last`, `test_a_try_told_after_the_one_the_step_check_kept_is_judged_at_the_end`, `test_delete_my_data_removes_the_tries_and_their_context`, `test_account_deletion_removes_the_change_plan`, `tests/test_data_deletion.py` (seeds a Change Plan with goal and try context and a Direct ask record). `/run`: Sam's two tries above; in the backend container, Delete My Data for Sam removed the Change Plan, Direct ask records and Journeys and kept the account; Account Deletion for Cal left nothing.
- **Criterion 7** (the Act Stage Planner's and Follow-up's calls show goal and tries with exchange and note; old ones "no context"): `test_the_planner_and_step_check_are_shown_each_try_with_its_context`, `test_goals_and_tries_kept_before_context_show_no_context` (planner and Follow-up; the Follow-up shows the goal once), `test_the_follow_up_is_shown_the_tries_with_their_context`. `/run`: Sam's Follow-up (try time moved into the past) was sent and its call showed "Their goal, … - Goal: … What it shows: … The exchange around it" once, the practice, the plan and the try with its note and exchange; Bea's goal with its context cleared showed "(no context: kept before the exchange around it was saved)" to the planner.
- **Seen in the run, not this issue's code:** the Step Check's notes still sometimes say "her" (noted in issue 08); Eli's "still on the saying yes thing: what can I do about it?" in a new Conversation after an offer in the earlier one was read as "practices now" without offering again (the planner sees only this Conversation's earlier Direct asks, but recent messages across Conversations).
- **Checks:** `uv run pytest` 3166 passed (after the code-review fixes); `ruff check`, `ruff format --check` and `mypy src` (352 files) clean; `pnpm lint`, `format:check`, `typecheck` pass and `pnpm test` 937 passed.

### Rebase onto issue 10 (9 Dec 2026)

- Issue 10 (Drift, Follow-ups set the Direction) merged first with its own migration 0157, so this issue's migration is now **0158** (`down_revision` 0157). Its previous seed hash for `conversation_director_prompt` is now issue 10's version; the fixtures are in `tests/seed_prompts_before_0158/` (issue 10 keeps `seed_prompts_before_0157/`).
- **Drift and the Act Stage Planner:** the Act planner now takes issue 10's `drift` action like the other two: a pull-back note in its input ("whether they drifted off this step", and a pull-back line in its prompt), and past the limit the shared `plan_ask_to_go_on` reply with no model call. A Direct ask is never a Drift (`journey_drifted_from` returns None for it; the Director prompt says `drift` is false on a Direct ask), since it has no step to pull back to.
- Director prompt merged: issue 10's Casual and Drift rules kept, with the Direct ask rule and the `direct_ask` field added to its JSON. `DirectionChoice` carries both `drift` and `direct_ask`; `ListedJourney` both `follow_up_due` and `direct_ask`; `DirectionRecord` both `drifted` and `direct_ask`.
- Tests: `test_a_drift_on_an_act_journey_is_pulled_back_by_the_act_planner`; full suite after the rebase 3197 passed (before this one test was added), `pnpm test` 938 passed, ruff, format and mypy clean.
- `/run` after the rebase (fresh database migrated to 0158, same setup): an Act Tier User's ask → Director → Direct ask → Act Stage Planner offer; "practices now please" → Act Journey and Change Plan (goal with its note); "ok, which ones?" → Act at Pick a practice with no Director call. An off-topic "anyway did you see the football last night?" was taken by the real Director as Casual, not a Drift (issue 10's Director prompt), so the Act pull-back was checked by the test above.
- My branch's commits were squashed into one before the rebase. The handover note I had added to issue 10 was dropped (issue 10 is archived).

## Completion

- Completed: 2026-12-09
- Commit: ba61d4df (merged to main by fast-forward and pushed, 9 Dec 2026). Work commits: 73ddaa17 "Act Stage Planner and Direct ask through the Director; Act Step Check; Change Plan evidence context (conversation-director issue 09)" (the branch squashed and rebased onto issue 10), ba61d4df "Act Stage Planner pulls back a Drift (test); rebase notes and post-rebase run evidence".
