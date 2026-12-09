# 12 — Cleanup and docs

Status: completed
Track: A
Blocked by: 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11

PRD: "Learning Aims and Curiosities", "Check-ins and Follow-ups", "Docs". GRILL: Q9, Q12.

## What to build

Finish the split, so each Planner holds only its own job, and bring the docs up to date.

- **The Casual Planner loses any Journey detail left over.** It keeps only the high-level Journey list, invitations and the nudge.
- **Learning Aims are Casual only:** purpose Life Map or Natural chat. Purpose Journey is removed, and a migration clears or converts old held ones (say how in Comments).
- **Curiosity keeping** no longer writes Journey Curiosities from a missed next Move. The only Journey Curiosities left are the Reflect and Act invitations.
- **Woven-in Check-ins** come from the Casual Planner only; Stage Planners never get one.
- Remove dead code, prompts and settings left from the Reply Plan, "Start understanding", and the Share and Explore Curiosities.
- **Docs:** update `docs/message-pipeline/README.md` for the new path. Update the "Agreed, not built" notes in `CONTEXT.md` to "Built". Mark ADR-0044 and ADR-0045 as built.

## Acceptance criteria

- [x] The Casual Planner's call shows no step goals, Exit criteria or Formulation details (test).
- [x] No Learning Aim with purpose Journey can be made or is left in the database (tests, migration test).
- [x] Curiosity keeping writes no Journey Curiosity (test).
- [x] A Stage Planner's call never carries a Woven-in Check-in (test).
- [x] The full test suite, ruff, ruff format and mypy pass; no dead references (grep evidence in Comments).
- [x] The docs are updated.
- [x] `/run`: a full pass on the worktree stack: casual chat with a Check-in → nudge → Understand through recognition → Reflect invitation. The Model Call Log shows the expected steps.
- [x] No model call is shown a bare Journey quote: every step outcome, Step Check evidence, Gap note, Recognition point and Change Plan goal or try goes through `describe_evidence` (grep evidence in Comments; issue 04, GRILL Q4a).

## Blocked by

- 01 to 11

## Comments

**From issue 05 (8 Dec 2026):** the Casual Planner no longer gets the Formulation section, and Share and Explore Curiosities are no longer written. These are now dead or stale and are left for this issue:
- Seed Understanding Eval cases that expect a Casual Read to say a told Formulation (`formulation_said: true`) or a Share Curiosity to be asked, in `src/companion/seed/evals/cases/understanding.yaml` (around the `told-formulation` and `share-curiosity-asked-when-it-fits` cases). Changing them needs `reload_eval_case_unless_edited`.
- `formulations_said` on the Casual Plan form, `formulation_read.py` (the sayable/silent sorting and pinned Knowledge), the Casual Planner's `formulations` parameters (always empty now), and `CuriosityAim.SHARE_FORMULATION` / `EXPLORE_FORMULATION` with the Formulation reaction path in Curiosity keeping (it still closes Share and Explore Curiosities left from before).
- The Understand Stage Planner and Step Check model calls are written twice: in `core/understand_planner.py` / `core/step_check.py` and in `adapters/evals/in_process_companion.py`. Pull each into one shared function.

**From issue 08 (8 Dec 2026):** the Casual Planner no longer offers Reflect steps or shows the "start Reflect" example lines. Left for this issue:
- The `invitation_lines_start_reflect` Platform Setting is no longer read anywhere, but Admins can still edit it (`core/platform_settings.py`, `seed/platform_settings.yaml`, `PlatformSettingsForm.tsx` and its test). Remove it.
- `ReflectStepReader` (`core/reflect_steps.py`) is now read only by the Reflect Stage Planner; `describe_offered_step`'s Reflect wording in `core/journeys.py` is dead for Reflect.
- `core/understand_planner.py` now acts as the shared Stage Planner module: the Reflect planner imports `PlannedStage`, `FALLBACK_AIM`, `read_stage_plan_form`, `understand_moves`, `describe_journey_list`, `knowledge_lookup` and `mood_tone` from it, and `core/evals/reflect_planner_eval.py` reuses `core/evals/understand_planner_eval.py`. Move the shared parts into a `stage_planner` module (and rename `understand_moves` to fit) once issue 09 adds the Act one.
- The Reflect Stage Planner's model call is already one shared function (`ask_reflect_stage_planner_model`), used by the reply path and the Eval; do the same for the Understand one.

**From issue 09 (9 Dec 2026):** the Casual Planner no longer offers Act steps, shows the "start Act" lines or handles a Direct ask (the Act Stage Planner does). Left for this issue:
- `invitation_lines_start_act` is no longer read anywhere (like `invitation_lines_start_reflect`); remove it from `core/platform_settings.py`, the seed, `PlatformSettingsForm.tsx` and its test.
- `CasualPlanForm.act_ask` is never filled now (the Casual prompt has no `act_ask`), but the field, its storage in `casual_plans.form` and `_to_act_ask` in `adapters/postgres/repositories.py` remain. `describe_journey_steps`' Act wording and `JourneySteering.next_steps`' Act details (`ActStepReader` in `core/journeys.py`) are dead for Act too.
- The Act Stage Planner (`core/act_planner.py`) also imports the shared Stage Planner parts from `core/understand_planner.py` and two from `core/reflect_planner.py` (`GAP_NOTES_HEADING`, `describe_step_notes`): fold them into the `stage_planner` module. Its own `describe_shared_base` could serve the other planners.
- The Understanding Eval's Act-journey case (`offers_only_practices_that_are_right_now` in `seed/evals/cases/understanding.yaml`) can no longer pass as meant: the Act step is planned by the Act Stage Planner now, and the Understanding Eval needs a Casual Plan. Move it to the Act Stage Planner Eval (with practices listed) or drop it.
- From issue 09's code review: `act_planner.py` repeats `reflect_planner.py`'s model call, Moves lookup, Gap notes and step-terms code, and `ReplyService._reply_on_direct_ask` repeats `_reply_on_stage`'s compose-and-deliver. Fold both into the shared `stage_planner` module.

**From issue 11 (9 Dec 2026):** the Journey nudge is built (`core/journey_nudges.py`, `core/journey_nudge_rules.py`). Left for this issue:
- The Casual Planner now gets the high-level Journey list from the nudge (`JourneyNudger.options`), while `JourneySteering.next_steps` / `describe_journey_steps` still feed it the old "Journey next steps" (now only a few Understand steps). Check whether any step is still offered there; if not, remove `journey_steps` from the Casual path and the `journey_step` section of `casual_planner_prompt` (reload it with `reload_prompt_unless_edited`).
- There is no check that a reply really asked the nudge (Curiosities and woven Check-ins have one). If the owner wants it, add a small brought-up check before `JourneyNudger.record` keeps an `offered` nudge.

**Done (9 Dec 2026, branch `cd-12-cleanup-and-docs`):**

What changed:
- **Casual Planner holds only its own job.** The "Journey next steps" path is gone: `offered_step_of` could only offer an Understand Journey with neither a Formulation nor an Observation, which is never made, so `JourneySteering.next_steps`, `JourneySteps`, `describe_journey_steps`, `apply_taken_step`, `read_taken_step`, `journey_aim`, `TakenJourneyStep`, `CasualPlanForm.journey_step` and the prompt's `journey_step` section are removed. The Formulation path is gone too: `core/formulation_read.py`, `formulations_said`, and the `formulations` parameters. A due stage invitation now gets only the "pick a time" lines (`describe_invitation_time_lines`). `JourneySteering` only keeps the step a Stage Planner took.
- **Learning Aims are Casual only:** `LearningAimPurpose.JOURNEY`, `LearningAim.formulation_id` and `journey_step_id` are removed. A model writing `purpose: "journey"` gets no purpose. **Migration 0160 clears** held Journey aims in saved Casual Plans (`learning_aim = null`) rather than converting them, so their step- or Formulation-worded text can't be carried into a Casual call. It also strips `journey_step`, `formulations_said` and `act_ask` from saved forms.
- **Curiosity keeping writes no Journey Curiosity.** Everything the keeping model writes is Life Map, a next Move included; it isn't shown Journeys to target. `CuriosityAim.SHARE_FORMULATION` / `EXPLORE_FORMULATION`, `plan_formulation_curiosities`, `record_formulations_shared`, `list_formulation_curiosities`, `is_sayable` and `pick_to_share` are removed. `formulation_curiosities.py` became `formulation_reactions.py`, which keeps only judging how the User took a Formulation shared in the Conversation (one made at once, or a theory on a Direct ask). Migration 0160 deletes Share/Explore Curiosities and any other Journey Curiosity that isn't an invitation.
- **Settings:** `invitation_lines_start_reflect` and `invitation_lines_start_act` are removed (code, seed, `PlatformSettingsForm`). Migration 0160 logs their stored lines, then deletes them (`grep "retired setting"`). `CasualPlanForm.act_ask` and `_to_act_ask` are removed.
- **Prompts** `casual_planner_prompt` and `curiosity_keeping_prompt` are reloaded with `reload_prompt_unless_edited`.
- **Eval:** the Understanding cases `told-formulation-said-when-asked-why`, `untold-formulation-kept-silent`, `share-curiosity-asked-when-it-fits` and `practice-offered-only-when-not-when-doesnt-apply` are **dropped, not moved**: the Act Stage Planner Eval has no practices harness, and the Casual Planner sees no Formulation. Their stored copies are removed with `reload_eval_case_unless_edited`. The `act_journey`, `formulation_said` and Curiosity `formulation` case fields are removed.
- **Shared Stage Planner module** `core/stage_planner.py`: `PlannedStage`, `read_stage_plan_form`, `stage_moves` (was `understand_moves`), the Journey list, earlier steps, step notes, Gap notes (`describe_journey_gap_notes`, was duplicated in Reflect and Act), the ask to go on, and `ask_stage_planner_model` with `StagePlannerSettings`. The Understand, Reflect and Act calls and `ask_step_check_model` are each one function used by both the reply path and `in_process_companion.py`. `ReplyService._compose_and_deliver` is shared by the stage and Direct-ask replies. Act's own `describe_shared_base` was left as is.
- **`describe_evidence`:** the recognition sum-up (`recognition_rules.summary_aim`) showed Recognition points as bare quotes; it now uses `describe_evidence` (test).

Grep evidence, run on the final branch over `src/` and `web/src` with old migrations left out. Each pattern matched 0 files: `reply_plan|ReplyPlan|Reply Plan`, `start_understanding|Start understanding`, `share_formulation|explore_formulation|SHARE_FORMULATION|EXPLORE_FORMULATION`, `formulations_said`, `LearningAimPurpose.JOURNEY`, `invitation_lines_start`, `formulation_read|formulation_curiosities`, `JourneySteps|TakenJourneyStep|next_steps|journey_step_section`. `describe_evidence(` is the only path for step outcomes (`stage_planner.py`, `reflect_steps.py`, `journey_follow_ups.py`), Step Check evidence (`step_check.py`), Gap notes (`gap_rules.py`), Recognition points (`recognition_rules.py`, both places) and the Change Plan goal and tries (`act_steps.py`).

Tests: `test_planner_split.py` (the Casual call shows no step goal of any stage, no Exit criteria and no Formulation hypothesis, questions or missing evidence; a Stage Planner call carries no Woven-in Check-in), `test_planner_split_cleanup_migration.py`, `test_curiosity_purpose.py::test_curiosity_keeping_writes_no_journey_curiosity` and `::test_a_journey_aim_the_model_writes_has_no_purpose_and_is_not_kept`, and `test_recognition_rules.py::test_the_summary_aim_shows_each_point_with_its_context`.

**`/run` (9 Dec 2026, worktree stack on 8010, migrated to 0160):** real models; only the chat channel was swapped (`CHAT_CHANNEL_ADAPTER=load_test` via a compose override). The User was a Reflect Tier Admin with Check-ins on and an Exploring Formulation ("saying yes before checking") with 3 supporting Observations and its Understand Journey at Validate, seeded by a script in the backend container. Messages were posted to `/telegram/webhook`.
1. Casual chat: `safeguard → understanding → conversation_director → casual_planner → reply → settings_claim_check`. With a Check-in due mid-Conversation, the Casual Planner was offered the Check-in Kinds ("A Check-in with them is due") and the Journeys only as "saying yes before checking: Understand, they're on it": no hypothesis, step goal or Exit criteria. It chose not to weave one in at those moments. Later, quiet hours held the Check-in back; with them moved, it was offered 4 Kinds twice and declined while the User was zoning out.
2. Nudge: "feel like poking at your Journeys for a bit…" (`offered`) → "sure" → `listed` → the User picked the saying-yes one → `accepted`, and the Director moved to Understand at Validate.
3. Understand through recognition: three `understand_stage_planner` turns; the third flagged `check_step_exit`. The `step_check` call found all three Recognition points; the Formulation went to Supported and relevant, with Validate and Recognise reached. The next reply's brief showed each point with "What it shows" and the exchange (the `describe_evidence` fix). The reply told them "it's on your Dashboard now" and offered Reflect. The Understand Stage Planner's input never mentioned a Check-in.
4. Conversation end: `conversation_end, …, curiosities, journey_judging, …` wrote a `guess` and a `life_map` Curiosity (both Life Map) and code wrote the Reflect `journey_invitation`, the only Journey Curiosity. Ignoring the invitation in the sum-up was judged a brush-off and paced back. After resetting it, the next casual reply delivered it ("want to look at what that actually means for your life? … now while the tea's warm, or you pick a day"), and "7pm tomorrow" was agreed. After the review fixes, the rebuilt backend took "let's do the saying yes one now" to `conversation_director → reflect_stage_planner → reply` at Meaning.

Found in the `/run` and filed, not fixed here (shipped issue 11 code): **issue 14**. With one Journey, the nudge's list reply invented two more, because the wording says "name them all … which one".

**For the owner:**
- A Reflect or Act invitation's question still includes the recognised Formulation's hypothesis ("Invite them to look at what this possible reason means…: They may go along…"), and the Casual Planner sees it when the invitation is due (issue 08's design: Casual delivers invitations). The criterion "no Formulation details" holds for everything else. Say if the invitation should use the plain name instead.
- The optional "brought-up check before `JourneyNudger.record`" from issue 11 was not added.
- The prompt edits are first versions for you to polish.

Checks: `uv run ruff check .`, `ruff format --check`, `mypy`; web `pnpm lint`, `format:check` and `typecheck` all clean. Vitest: all 939 pass once the machine isn't overloaded. Under load (average 30 to 120) up to 61 tests in untouched files timed out at 5 s; those files pass alone, and `PlatformSettingsForm` passes 52/52. Full `uv run pytest` on the final code (after the review fixes): **3225 passed** (6 min 10 s).

## Completion

- Completed: 2026-12-09
- Commit: 4331aa1a (merged to main by fast-forward and pushed, 9 Dec 2026). Work commits: 9a7ad1ae "Planner split cleanup: Casual Planner drops Journey steps and Formulations, Learning Aims Casual only, no Journey Curiosities from keeping, retired settings and Eval cases (conversation-director issue 12)", 17dc89e4 "Issue 12: fix tests for the removed Casual Journey path; Curiosity keeping writes no Journey Curiosity (test)", 73e699b1 "Issue 12: shared stage_planner module, one model-call function per planner and the Step Check, shared compose-and-deliver and Gap notes; remove the Share leftovers", 45b28eeb "Issue 12: the recognition sum-up shows each Recognition point through describe_evidence", 8fce7f4f "Issue 12 docs: message pipeline, CONTEXT built notes, ADR-0044 and ADR-0045 built", 44d360b7 "Issue 12: PlatformSettingsForm test uses a remaining invitation lines field", 1300967c "File bug: the nudge's list reply invents Journeys when the User has only one (conversation-director issue 14)", 1497d9e4 "Issue 12 review fixes: stale docstrings, compose-and-deliver recalls in one place, migration clears Journey aims and logs retired lines, tests for a Journey aim and every stage's goals and Exit criteria, docs tidied", acf9fd7e "Issue 12: wrap the migration docstring", 4331aa1a "Issue 12 done: evidence, archive".
