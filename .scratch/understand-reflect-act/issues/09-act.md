# 09 — Act: Change Plans, practices, follow-ups and reviews

Status: in-progress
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

- [ ] A Reflection for an Act User leads to a "start Act" invitation; for a Reflect User it doesn't (webhook test)
- [ ] Pick a practice is shown linked practices with steps, dose and not_when; a practice whose not_when fits the User's situation isn't offered (tests on model input)
- [ ] Pick a practice's model input carries the Reflection and the Origins outcome when they exist, and works without them (tests)
- [ ] The plan stores Follow-up times that 08 sends (webhook + scheduler test)
- [ ] Each Review result moves the Journey as agreed; "unsure" keeps it open and Zeph asks (tests)
- [ ] Home shows Change Plans; deleting works (Vitest + API test + `run-dashboard` 1280/390; pixel test passes)
- [ ] `/run`: a full Act Journey over several Conversations (times shifted in the DB), with a Follow-up delivered and a Review recorded
- [ ] All checks pass (paste output)

## Notes

- Draws on the ERD's `goals` and `intentions` (objective, success criteria, willingness) for the Change Plan's fields; keep it to what the steps above need.
- Docs: CONTEXT.md (Change Plan: built), `docs/message-pipeline/README.md`.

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
