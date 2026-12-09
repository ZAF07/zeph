# 12 — Cleanup and docs

Status: ready-for-agent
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

- [ ] The Casual Planner's call shows no step goals, Exit criteria or Formulation details (test).
- [ ] No Learning Aim with purpose Journey can be made or is left in the database (tests, migration test).
- [ ] Curiosity keeping writes no Journey Curiosity (test).
- [ ] A Stage Planner's call never carries a Woven-in Check-in (test).
- [ ] The full test suite, ruff, ruff format and mypy pass; no dead references (grep evidence in Comments).
- [ ] The docs are updated.
- [ ] `/run`: a full pass on the worktree stack: casual chat with a Check-in → nudge → Understand through recognition → Reflect invitation. The Model Call Log shows the expected steps.
- [ ] No model call is shown a bare Journey quote: every step outcome, Step Check evidence, Gap note, Recognition point and Change Plan goal or try goes through `describe_evidence` (grep evidence in Comments; issue 04, GRILL Q4a).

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
