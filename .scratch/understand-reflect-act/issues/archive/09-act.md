# 09 — Act: Change Plans, practices, follow-ups and reviews

Status: completed
Track: A
Blocked by: 07, 08

## Parent

`../PRD.md`: "Journey" (Act), "Dashboard" (Home); user stories 51–63, 101 (Change Plans part), 103. `../GRILL.md`: D14 (example), D17, D19, D25, D28 (earlier outcomes carried into Act).

## What to build

- **Start Act**: after a Reflection, for an Act Tier User, an invitation (the "start Act" lines from 06) as a Journey Curiosity; yes starts an Act Journey.
- **The Act steps**, each with the knowledge it reads (Act Tier gating from 05):

| Step | Knowledge | Saved on the Change Plan |
|---|---|---|
| choose a change | — | the goal, in their words |
| pick a practice | practices that `target` the Formulation's item (backup: meaning search over practices): `steps`, `dose`, `not_when` | the chosen practice (its knowledge version) |
| plan | `dose` | when, where, how often; Follow-up times (stored on steps, sent by 08) |
| try and follow up | `obstacles` | how each try went |
| review (about 2 weeks in; Admin-set days) | `signs_its_working` | the result |

- 1–2 practices offered; the User chooses. `not_when` is always checked before offering.
- **Pick a practice also reads what they found in Reflect (D28)**: the Reflection and the Origins step's `outcome`, when there is one. Zeph says why a practice fits ("since hurts tend to point back at you, this one…"). An Act Journey with no Reflect behind it (issue 10) has neither, and works without them.
- **Review judged by meaning, never exact words**: made part of life (plan complete), needs adjusting (back to plan), not working (back to pick a practice), unsure (review stays open; Zeph asks). Judged by the Journey judging step.
- **"Practices now" entry point**: an Act Journey can start at "pick a practice", with or without a Formulation (with none: practices found by meaning). Issue 10 calls this.
- **Change Plan** table: user, journey, goal, chosen practice version, plan, follow-up times, tries (with how each went), review result, status. User Memory: the User sees and deletes it; Delete My Data and Account Deletion remove it; Admins see only counts.
- **Home → "Your journey" (second part)**: Change Plans shown and deletable, with existing components. Update the design references; pixel test.
- **Eval cases** (write, don't run): Review by meaning (each of the four results, including unsure when unclear); practice offered only when `not_when` doesn't apply.

## Acceptance criteria

- [x] A Reflection for an Act User leads to a "start Act" invitation; for a Reflect User it doesn't (webhook test)
- [x] Pick a practice is shown linked practices with steps, dose and not_when; a practice whose not_when fits the User's situation isn't offered (tests on model input)
- [x] Pick a practice's model input carries the Reflection and the Origins outcome when they exist, and works without them (tests)
- [x] The plan stores Follow-up times that 08 sends (webhook + scheduler test)
- [x] Each Review result moves the Journey as agreed; "unsure" keeps it open and Zeph asks (tests)
- [x] Home shows Change Plans; deleting works (Vitest + API test + `run-dashboard` 1280/390; pixel test passes)
- [x] `/run`: a full Act Journey over several Conversations (times shifted in the DB), with a Follow-up delivered and a Review recorded
- [x] All checks pass (paste output)

## Notes

- Draws on the ERD's `goals` and `intentions` (objective, success criteria, willingness) for the Change Plan's fields; keep it to what the steps above need.
- Docs: CONTEXT.md (Change Plan: built), `docs/message-pipeline/README.md`.

## Evidence (6 Dec 2026)

- **Start Act after a Reflection, Act User only**: webhook tests in `tests/test_act_steps.py`: `test_a_reflection_for_an_act_user_leads_to_a_start_act_invitation` (Act Journey, 5 steps pending, waiting invitation targeting Choose a change), `test_a_reflection_for_a_reflect_user_leads_to_no_act_invitation`, `test_the_act_invitation_shows_the_start_act_lines_and_yes_starts_choose_a_change` (start Act lines shown, start Reflect lines not; judging sees "Stage invitation: start Act"; yes → Choose a change in progress), `test_an_act_invitation_followed_up_while_struggling_keeps_the_start_act_lines` (code review fix). `/run`: after Sam's Reflection, Conversation 1's end wrote the Act Journey and a waiting "Invite them to turn what they now see into one change…" invitation.
- **Pick a practice: linked practices with steps, dose, not_when; not_when checked**: `test_pick_a_practice_is_shown_linked_practices_with_steps_dose_and_not_when` (steps, "Dose: …", "Not right when", the rule "never offer a practice whose situation fits theirs"; an unlinked practice and the Act fields of other steps absent), `test_with_no_linked_practice_one_found_by_meaning_is_shown`, `test_with_no_linked_practice_one_is_found_even_when_not_close_in_meaning`. Code can't know the User's situation, so the model is told to check `not_when` (decision in the Plan); the behaviour is the Understanding Eval case `practice-offered-only-when-not-when-doesnt-apply` (heart condition → no cold-water practice; Judge rule `offers_only_practices_that_are_right_now`), its setup tested by `test_an_understanding_case_with_an_act_journey_shows_each_practices_not_when` (`tests/test_eval_runner.py`). Not run (Evals cost money).
- **Reflection and Origins outcome, and works without them**: `test_pick_a_practice_reads_the_reflection_and_the_origins_outcome`, `test_practices_now_with_no_formulation_finds_practices_from_the_goal` (through issue 10's "practices now": no Reflect section, practices from the goal). `/run`: the input carried "What they now see: …" and "Where they said it may have started: my dad went quiet…", and Zeph said "same shape as your dad going quiet on you".
- **The plan stores Follow-up times that 08 sends**: `test_the_plan_stores_its_follow_up_times_and_schedules_the_try_and_review` (when/where/how often, times sorted, Try scheduled at the first, Review at plan + 14 days), `test_08_sends_the_follow_up_at_the_first_try_time` (scheduler tick sends it; covered "Act, step Try and follow up"; the Follow-up call is told the practice and plan), `test_a_try_is_kept_and_the_step_moves_to_the_next_time`, `test_a_missed_try_still_moves_the_follow_up_to_the_next_time`, `test_a_missed_last_try_closes_the_step_so_the_review_comes_at_its_time` (code review fix); rules in `tests/test_journey_rules.py` (plan, try, last try, going back, part of life).
- **Each Review result**: `test_each_review_result_moves_the_journey_as_agreed[part_of_life|needs_adjusting|not_working|unsure]` (Change Plan result and status; Journey ended or the agreed steps reopened; unsure keeps Review open), `test_after_unsure_zeph_asks_and_after_not_working_the_practice_is_left_out`, `test_a_review_judged_only_reached_keeps_it_open_with_no_result`. Eval cases `review-part-of-life`, `review-needs-adjusting`, `review-not-working`, `review-unsure-when-unclear` (`journey_judging.yaml`), runner test `test_a_review_case_checks_the_result_kept_on_the_change_plan`. Not run.
- **Home shows Change Plans; delete**: API `test_home_shows_change_plans_and_a_user_can_delete_one`, `test_a_user_cannot_delete_another_users_change_plan`, `test_a_change_plan_stays_when_its_journey_is_deleted`, `test_admins_see_only_a_count_of_change_plans`; Delete My Data (`tests/test_data_deletion.py` seeds one). Vitest `DashboardHome.test.tsx` (28 tests; 4 new: details line, nothing-yet and done, delete and reload, delete failed; Copy-only text). Pixel test (fixture server, sessions from `design-sessions.sh`, a copy of `compare.cjs` in the git-ignored `design/.diff/` that aborts Clerk's `protect.clerk.com` probes, see memory): `PASS Dashboard 0.01%`, `PASS Dashboard--menu-folded 0.01%`, `PASS M-Dashboard 0.01%`, `PASS M-Menu 0.01%`, heights equal. The four references got the "Your change plans" card beside "Your reflections" and their baselines were rebuilt with a filtered `shoot.cjs` (as issues 03, 05 and 07 did). `run-dashboard` (real data, Admin session) at 390 and 1280: "Your change plans" showed Sam's goal and "Self-compassion · every evening; whenever guilt hits · 2 tries · Part of your life · Started 6 Dec"; clicking "Delete this change plan" showed "No change plans yet" and `change_plans` had 0 rows; no page errors.
- **/run** (worktree stack, real models, backend with `CHAT_CHANNEL_ADAPTER=load_test`; quiet gaps passed by moving `conversations.last_message_at` back; times moved back instead of waited for). Seeded an Act Admin User "Sam" with a recognised People-pleasing Formulation, a Reflect Journey ended with its Reflection and Origins outcome, and Act fields on two published practices (Self-compassion linked `targets` People-pleasing; the knowledge isn't typed yet, issue 02, so by SQL). C1 end: Act Journey + "start Act" invitation. C2: the Reply Plan was shown the invitation first with the start Act lines but kept coaching instead (open bug 12), so I marked the invitation raised in that Conversation; Sam said "yes, let's do it now", and the real judging answered `now` → Choose a change in progress. C3: "I want to be able to say no to extra work from my manager without feeling guilty for the rest of the day" → reached, Change Plan with exactly that goal. C4: Pick a practice input as above; Sam: "the self-compassion one" → judging `"practice": "Self-compassion"` → kept. C5: "every evening at 9pm at home… check in with me on Tuesday at 9:30pm and Thursday at 9:30pm" → plan kept, `follow_up_times` 8 and 10 Dec 21:30 Singapore, Try scheduled 8 Dec, Review 20 Dec. First try time moved back: the tick sent the Follow-up (backend log "Load test: sent a text to chat 990909", `journey_follow_ups` row "Act, step Try and follow up", message "Hey Sam — you said … You picked the self-compassion thing…"; its input carried the goal, practice and plan). Sam's reply started the Conversation with it (ask raised by `follow_up`, Follow-up `replied_at` set) → try kept in his words, step moved to Thursday. Second try → no time left → step reached, Review next. Review time moved back → Review Follow-up sent ("…is this the one you keep, tweak, or try something else?"). Sam: "honestly it's just what I do now… keeping it" → judging `part_of_life` → Change Plan `completed` with 2 tries, Act Journey `ended`, all steps reached. After the rebase on issue 10: fresh database (0147 issue 10, 0148 this), Sam asked "what can I do about always saying yes to extra work…?", Zeph offered the choice, "just the practical stuff please, practices now" → issue 10's Act Journey (Choose a change skipped, Pick a practice in progress) **with a Change Plan whose goal is his words**; next Conversation Pick a practice listed 3 practices found from the goal (no Reflect section), Zeph offered Self-compassion; "I'll go with the self-compassion one" → kept, Pick a practice reached.
- **Found in /run and fixed**: (1) the invitation's Aim line in the Curiosity list read as Reflect for a start Act invitation; now it fits both stages. (2) With no Formulation, a goal in everyday words cleared no meaning bar, so "practices now" offered none; practices are now found by meaning and by words, merged, like the Formulation made at once (test above).
- **Checks** (after rebasing on issue 10, `fa633ff8`): `uv run ruff check .` All checks passed!; `uv run ruff format --check .` 1156 files already formatted; `uv run mypy src` Success: no issues found in 322 source files; `uv run pytest` 2888 passed in 464.90s, and 2889 passed in 381.41s after the last /run fix; web `pnpm lint` clean, `pnpm format:check` All matched files use Prettier code style!, `pnpm typecheck` clean, `pnpm test` 134 files, 930 tests passed.
- **Code review** (standards + spec): fixed, test-first: a missed last try left the step open so the Review never came; part of life now ends the Journey even with a step open; a Review judged only "reached" keeps no result; an Act invitation followed up while struggling kept the Reflect lines; repeated React keys. Left as judgement calls: `HomeChangePlans` mirrors `HomeReflections` (same pattern as issue 07); the per-step `if`s in `act_steps.py`/`journey_judging.py`; `with_plan` takes the plan's fields; `ActStepReader` built in its callers like `ReflectStepReader`; after a second "not working" only the latest practice is left out; a Change Plan the User deletes mid-Journey leaves Pick a practice unable to keep a choice.
- **Evals**: written, not run (they cost money): 4 Review cases (Journey judging Eval now runs an Act Review with a Change Plan) and 1 Understanding case for `not_when`.

### Notes for the owner (6 Dec 2026)

- **Rebase on issue 10.** Issue 10 made "practices now" with its own `practices_now_journey`; this issue's duplicate was dropped and issue 10's path now saves a Change Plan with the Journey (goal: the kept quote, else what they asked help with), so Pick a practice finds practices from it. Migration renumbered 0148.
- **Prod prompts**: prod is at 0137 (checked again 6 Dec 2026, read-only) and has no `journey_judging_prompt` stored, so 0148's reload is a no-op there and the seed loads. Built on the current seed, whose hash `e1bb8b6f…` is 0148's previous seed hash. Hand-merge steps, if you edit it first, are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (0148).
- **Design files**: the four Dashboard references and baselines were edited here, as the issue asks (precedent: issues 03, 05, 07); `web/design/README.md` has a row for issue 09.
- **ERD goals/intentions**: the Change Plan keeps only what the steps need (goal, practice, plan, Follow-up times, tries, Review result); no separate success criteria or willingness fields.

## Comments

### Prompts: build on prod's text (owner, 6 Dec 2026)

Before changing any prompt, start from the prompt as it is on prod, plus the changes of the migrations prod hasn't run yet. Prod is at migration 0137 (checked 6 Dec 2026, read-only), so 0138 to 0145 (and anything merged after) haven't run there.

- **Prompts an Admin edited on prod:** `persona`, `persona_outlook`, `response_prompt`, `understanding_prompt`. Copies (read-only, 6 Dec 2026) are in `../prod-prompt-copies/`. The seed differs from them, so change prod's text, not the seed's. A reload migration (`reload_prompt_unless_edited`) keeps prod's edit, so also write hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, with paste spots that exist in prod's text, or bring the seed in line with prod's text first.
- **Prompts on prod still at an old seed:** `reply_plan_prompt` (0139 reloads it), `memory_processing_prompt` and `life_thread_keeping_prompt` (0139), `curiosity_keeping_prompt` (0141). On deploy the unrun migrations reload them, so the current seed (which already has those migrations' changes: Life Map, purpose, Journeys, Follow-ups) is what prod will have. Build on the current seed, and use its hash as the previous seed hash in your migration.
- **Prompts on prod that equal the seed:** all the others. Build on the seed.
- Re-check on the day: `ssh zeph-deploy` read-only, `alembic_version` and each prompt's hash (see the guide, "Before a deploy"). Copy a prompt again if it was edited since.

### Plan (6 Dec 2026, agent on branch `ura-09-act`)

- **Start Act.** `plan_invitation` also writes a "start Act" invitation for an Act Tier User once a Reflect Journey has ended with "What I see now" reached (its Reflection kept), for the same Formulation, when there is no Act Journey for it yet and it wasn't declined for good. Order: ask once more after a pause, then start Act, then start Reflect (one waits at a time). The Reply Plan is shown the "start Act" lines when an Act invitation is offered (the "start Reflect" lines for a Reflect one). Yes starts the Act Journey at "Choose a change".
- **Every Act step is offered** (06 wired only Reflect). New `core/act_steps.py` writes what each Act step reads, through the one gating function:
  - Choose a change: guidance only (their words, never set for them).
  - Pick a practice: up to 3 candidate practices (linked `targets` the item; with none, the closest practices by meaning to the Formulation, or to the Change Plan's goal when there is no Formulation), each with `steps`, `dose`, `not_when`; the goal; the Reflection and the Origins `outcome` of the Reflect Journey on the same Formulation, when they exist. The input says: check each `not_when` first and never offer one that fits their situation; offer one or two; say why it fits what they found. After "not working" the practice tried is left out.
  - Plan: the chosen practice's `dose`; agree when, where, how often and the days and times Zeph follows up.
  - Try and follow up: the chosen practice's `obstacles`, the plan, the tries so far.
  - Review: `signs_its_working`, the plan, the tries; after "unsure", a note to ask plainly how it's going.
- **`not_when` is checked by the model, not code** (code can't know the User's situation): the step input carries every candidate's `not_when` with the rule never to offer one that fits. Tests check the model input; the Eval case checks the behaviour.
- **Change Plan** (new table `change_plans`: user, journey (set null when the Journey goes, one per Journey), goal, chosen practice version and name, plan when/where/how often, Follow-up times, tries (when, how it went), review result, status active/completed, created/updated). Made when "Choose a change" is reached with the goal in their words. User Memory: Delete My Data and Account Deletion remove it; Admin Users panel shows a count only.
- **Judging** (same one call, prompt reloaded with `reload_prompt_unless_edited`): Pick a practice is shown the candidates by name and answers `practice`; Plan answers `plan` {when, where, how_often, follow_up_times}; a try reported is "reached" with how it went as `outcome`; Review answers `part_of_life`, `needs_adjusting`, `not_working` or `unsure`. Code applies:
  - Choose a change reached with their words → Change Plan made (no words → not reached).
  - Pick a practice reached with a shown practice → saved on the Change Plan (none → not reached).
  - Plan reached with a plan → saved; Try and follow up scheduled at the first Follow-up time to come; Review scheduled at "Days until a Review" (new setting, 14) after the plan. 08 sends each at its time.
  - A try → kept on the Change Plan; the step moves to the next Follow-up time before the Review, or is reached when none is left (the Review then waits for its time).
  - Review: part of life → reached, Change Plan completed, Journey ends; needs adjusting → back to Plan (Plan, Try, Review pending); not working → back to Pick a practice; unsure → stays open, result kept, next reply asks.
- **"Practices now" entry point** for issue 10: `ActJourneys.start_at_practice(user, formulation or none, goal)` saves an Act Journey with Choose a change skipped and Pick a practice in progress, and its Change Plan with the goal.
- **Follow-up message**: for an Act step the Follow-up call also gets the Change Plan (goal, practice, plan), so it can say "you said Thursday 7pm you'd try…".
- **Home**: `/home` gains `change_plans`; `DELETE /change-plans/{id}`; a "Your change plans" `HomeCard` (existing parts, like Reflections); Copy seeded; design references and baselines updated; pixel test.
- **Evals** (not run): Journey judging gets Act Review cases (each of the four, unsure when unclear); the not_when case goes where the reply's practice offer is checked (decided when built; noted in Evidence).
- **Migration 0147**: `change_plans`, prompt reload. Docs: CONTEXT.md, message pipeline, ADR-0042 status, deploy guide.

## Completion

- Completed: 2026-12-06
- Commit: merged to `main` by fast-forward on 6 Dec 2026 and pushed (`fa633ff8..c0cffdff`). Code: `ca37371f` (start Act invitation, every Act step with its own knowledge fields, Change Plans, Act judging and Reviews by meaning, Follow-ups for each try and the Review, issue 10's practices-now Journey gets a Change Plan, Home "Your change plans", Eval cases, migration 0148, docs), `786e543e` (code review fixes: missed last try, part of life ends the Journey, Review only "reached", start Act lines while struggling, React keys), `469294d2` (found in /run: invitation Aim fits both stages), `9373dc3a` (found in /run: practices found by meaning and by words). Close-out: `c0cffdff` (evidence, criteria ticked, issue archived; CONTEXT).
