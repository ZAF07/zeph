# 04 — Every Curiosity and Learning Aim has a purpose

Status: completed
Track: B
Blocked by: 03

## Parent

`../PRD.md`: "Curiosity purpose"; user stories 78–81. `../GRILL.md`: D10, D22.

## Why

In production, 84 look-backs have 6 Goals; 22 guesses have 4; none links to a Formulation except 3 Share ones. Zeph asks without direction.

## What to build

- **Curiosity fields**: `purpose` (`life_map`, `journey`) and `target` (a life area, or later a Journey Step: make the target able to hold either; Journey Steps arrive in issue 06, so add the Journey side as a nullable link 06 will fill). **Goal is required.**
- **Code check** at save: a new Curiosity missing purpose, Goal or target is not saved (logged). The prompt is told the rule, but code enforces it.
- **Mapping of today's aims** (D22): look-back, commitment → Life Map (names its area); guess → Life Map (names its area and the missing point it fills); next move → Life Map or Journey (names one, or isn't saved); share / explore a Formulation → Journey (target: the Formulation; 06 moves it to a step); Life Map Curiosity (from 03) → Life Map.
- The keeping step's model answer gains purpose and area for the aims it writes; the prompt reloads with `reload_prompt_unless_edited`.
- **Learning Aims** gain a purpose: `life_map`, `journey` or `natural_chat`; the Reply Plan names it when it sets an aim. A Learning Aim not learned by Conversation end becomes a Curiosity only when its purpose is Life Map or Journey (natural chat ones are not saved).
- The Reply Plan's list of due Curiosities shows each one's purpose and target.
- **Existing Curiosities are left as they are** (D21): no backfill of purpose; old ones without a purpose still work until they close.

## Acceptance criteria

- [x] A model answer giving a look-back without an area, or any Curiosity without a Goal, saves nothing for that one and logs it (webhook test)
  - `tests/test_curiosity_purpose.py::test_a_look_back_without_an_area_or_any_curiosity_without_a_goal_is_not_saved`: only the third Curiosity is saved; log lines "A new look_back Curiosity was not saved: it has no target" and "A new commitment Curiosity was not saved: it has no goal". Also `test_a_life_map_aim_without_an_area_is_not_kept`. Plain rules: `tests/test_curiosity_purpose_rules.py` (13 cases). With the check switched off, 3 of these tests fail (checked).
- [x] Each of today's aims is saved with the purpose and target from the mapping (webhook tests)
  - `test_look_backs_commitments_and_guesses_are_saved_for_the_life_map`: look-back → life_map/work (even when the model wrote "journey"), commitment → life_map/family, guess → life_map/family with missing point.
  - `test_a_next_move_is_saved_with_the_purpose_and_target_it_names_or_not_at_all`: life_map+area saved; journey+journey number saved with the told Formulation's ID; no purpose → not saved; the keeping input lists only told Formulations as Journeys.
  - `test_share_and_life_map_curiosities_are_saved_with_their_purpose_and_target`: Share → journey + formulation_id; Life Map → life_map + area. `test_formulation_sharing.py::test_an_exploring_formulation_gets_an_explore_curiosity_after_the_wait`: Explore → journey.
- [x] A Learning Aim with purpose natural_chat isn't turned into a Curiosity at Conversation end; one with Life Map purpose is (test)
  - `test_a_natural_chat_aim_is_not_kept_but_life_map_and_journey_aims_are`: natural_chat → none; life_map → Curiosity life_map/money; journey (Formulation [1]) → journey + its Formulation.
- [x] The Reply Plan input shows purpose and target for each due Curiosity (model input test)
  - `test_the_reply_plan_sees_each_due_curiositys_purpose_and_target`: "Purpose: Life Map (work: Work and career)." and "Purpose: Journey (a possible reason not told yet)." (a Share Curiosity's Formulation isn't told yet, so it is never hinted at; a told one reads "possible reason [n]"), plus the life areas by key for the aim.
- [x] Existing Curiosities without purpose still load and can be asked (migration test)
  - `tests/test_curiosity_purpose_migration.py::test_an_existing_curiosity_without_a_purpose_still_loads_and_can_be_asked`: a row inserted at 0140 is offered as [1] with no "Purpose:", brought up and marked raised; purpose and life_area stay null. Same file: prompts reload where unedited, an Admin's edit is kept.
- [x] `/run`: a Conversation end in the running app saves only Curiosities with purpose, Goal and target (checked with SQL)
  - 6 Dec 2026, worktree stack (migration 0141 applied), real models, chat channel swapped for the load-test one (sends go to the log), fake Telegram chat linked by SQL, Conversation times moved back instead of waiting. Two texts (board pitch on Thursday, nervous; promised sister Mei a call; unsure about staying at the company). Each Reply Plan's `learning_aim` had `"purpose": "life_map", "life_area": "work"`. The keeping model answered with `area` on each new Curiosity. Saved rows: `commitment | life_map | family`, `look_back | life_map | work`, `learning_aim | life_map | work`, `life_map | life_map | family`, all with a Goal. SQL for any row with no purpose, no Goal or no target: `0`. Next message (look-back moved due): the Reply Plan's due line read "… Sensitivity: medium. Purpose: Life Map (work: Work and career). Last day to ask: in 8 days …", and the input listed "Life areas, by key, for a Life Map learning aim's area".
- [x] All checks pass (paste output)
  - `uv run pytest`: `2607 passed in 305.81s`. `uv run ruff check src tests`: `All checks passed!`. `uv run ruff format --check src tests`: `511 files already formatted`. `uv run mypy src`: `Success: no issues found in 303 source files`. No web changes.

## Notes

- Code pointers: `core/curiosities.py`, `core/learning_aims.py`, `core/held_learning_aims.py`, `core/reply_plan.py`, `core/formulation_curiosities.py`.
- Docs: CONTEXT.md (Curiosity, Learning Aim, Curiosity purpose).

## Comments

- 6 Dec 2026 (implementer): decisions and notes.
  - Before Journey Steps (issue 06), a Journey Curiosity's target is its Formulation (`formulation_id`); `journey_step_id` is added nullable with no foreign key for 06 to fill. The keeping model is shown only Formulations the User was told that may still be said (sayable) as numbered Journeys, so a new Curiosity never hints at an untold one.
  - Since a Journey next move or Learning Aim Curiosity can now carry `formulation_id`, `list_formulation_curiosities` and `formulations_brought_up` pick Share and Explore by aim instead of "has a formulation_id" (same result for existing data).
  - `missing_point` is saved for a guess but not code-checked: D22's code rule is purpose, Goal and target only, so naming the missing point rests on the prompt.
  - Release note: a Learning Aim held before the deploy (a live Conversation, carried over a break, or a Check-in's aim) has no purpose, so its Curiosity is dropped and logged once at that Conversation's end.
  - Shared file: `tests/conftest.py` now empties `life_areas` between tests. Issue 03 left it out, so an Admin's area edit leaked into later tests on the same worker (red in that order before the fix, green after).
  - Prompts: migration 0141 reloads `curiosity_keeping_prompt` and `reply_plan_prompt` with `reload_prompt_unless_edited`. Prod is at 0137 (read-only check): its keeping prompt equals the seed 0141 replaces, and its Reply Plan prompt equals the seed 0139 replaces, so both reload and nothing needs merging by hand. Steps are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
  - Docs: CONTEXT.md (Curiosity purpose, Learning Aim, Goal), `docs/message-pipeline/README.md`, ADR-0042 status line.

## Completion

- Completed: 2026-12-06
- Commits (merged into main by fast-forward, pushed 6 Dec 2026):
  - `57f2963e` Curiosity purpose: every new Curiosity has a purpose, a Goal and a target; Learning Aims name theirs (URA issue 04)
  - `cd275df1` Curiosity purpose: code review fixes (one life area reader, clearer names, an untold Formulation's due line still names a target, Explore saved as Journey) (URA issue 04)
  - `9247e7c7` Tests: empty life_areas between tests so an Admin's area edit can't leak into later tests (URA issue 04)
  - `6c81ca6e` Curiosity purpose issue 04: evidence, criteria ticked, issue archived
