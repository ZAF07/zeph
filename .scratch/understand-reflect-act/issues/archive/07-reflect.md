# 07 — Reflect: the steps, concepts as a lens, and Reflections

Status: completed
Track: A
Blocked by: 06

## Parent

`../PRD.md`: "Journey" (Reflect), "Dashboard" (Home); user stories 43–50, 101 (Reflections part), 103. `../GRILL.md`: D14 (example), D16, D25, D28 (origins).

## What to build

- **The remaining Reflect steps**, each with the knowledge it reads (through issue 05's gating, Reflect Tier and above):

| Step | Knowledge | From the User's memory |
|---|---|---|
| meaning | item's `applicability` | Life Map areas it touches |
| origins (optional, high sensitivity) | item's `origins`, with the claims behind them | Life Threads, family, history |
| costs and gains | item's `mechanism` | Observations: what happened when they did it |
| links (skipped with no other Formulation) | their other Formulations' items | their other Patterns |
| what I see now | a linked concept | the earlier Reflect steps' outcomes |

- **How Origins uses `origins` (D28)**: code picks the one route closest in meaning to the User's Life Threads and shows only that route; with no close one, Zeph asks openly with no route. Zeph offers it as a question ("has it always felt like…?"), never as a cause. A linked concept that fits can come in straight after, as the lens. What the User says is kept in the step's `outcome` (issue 06).

- **A concept as lens at any step**: candidates are concepts linked to the Formulation's item (`pairs_with`), backed up by a meaning search filtered to concepts; any framework (D6). The step gets the concept's `reflection_questions`, `misreadings` and `not_when`.
- **Origins** is asked only when things are calm and dropped at the first sign they don't want to go there; skipped if avoided.
- **Reflection**: when "what I see now" is reached, the judging step stores what the User said they see, in their own words (one per Journey). User Memory: the User sees and deletes it; Delete My Data and Account Deletion remove it; Admins see only a count. The Reflect Journey ends as done.
- **Home → "Your journey" (first part)**: using existing components and today's design, Home shows active Journeys (stage and next step, in plain words), recognised Formulations and Reflections (deletable). Update the design references so the pixel test checks Home. Dashboard API endpoints through the one API client.
- **Eval cases** (write, don't run): Reflect judging (step reached or not; Reflection kept in the User's words; nothing reached when the User changed topic).

## Acceptance criteria

- [x] Each step's model input carries exactly its knowledge fields and memory (webhook tests); a Reflect User never sees Act fields
- [x] A linked concept is offered as the lens; with no link, a concept found by meaning is (test)
- [x] Origins is skipped after the User avoids it, and is never taken while struggling (test)
- [x] The Origins step's model input carries one route (the closest to their Life Threads) and its claim; with no close route it carries none; the User's answer is saved in `outcome` (tests)
- [x] "What I see now" model input carries the earlier Reflect steps' outcomes (test)
- [x] Reaching "what I see now" stores a Reflection in the User's words and ends the Journey (webhook test)
- [x] Home shows active Journeys, recognised Formulations and Reflections; deleting a Reflection works (Vitest + API test + `run-dashboard` 1280/390; pixel test passes)
- [x] `/run`: a full Reflect Journey over several Conversations (times shifted in the DB) ends with a Reflection shown on Home
- [x] All checks pass (paste output)

## Notes

- Needs some knowledge with the new fields for `/run`: approve a few items early through issue 02, or load test fixtures into the worktree database.
- Docs: CONTEXT.md (Reflection, Journey Step: built), `docs/message-pipeline/README.md`.

## Evidence (6 Dec 2026)

- **Each step reads exactly its fields and memory; no Act fields for Reflect**: webhook tests in `tests/test_reflect_steps.py`: `test_meaning_reads_the_items_applicability_and_the_life_map_only`, `test_origins_offers_the_one_route_closest_to_their_life_threads_and_its_claim`, `test_costs_and_gains_reads_the_mechanism_and_what_happened_when_they_did_it`, `test_links_reads_their_other_recognised_formulations_and_patterns`, `test_what_i_see_now_reads_the_lens_and_the_earlier_steps_outcomes` (each also asserts the other steps' fields are absent, and no `Steps:`/`Dose:`/`Signs it's working:`/`Obstacles:`). The one gating function now takes a field list: `test_a_step_gets_only_the_fields_it_reads_and_not_when_always`, `test_a_field_above_the_users_tier_never_passes_even_when_a_step_reads_it` (`tests/test_tiers.py`). Links skipped with no other Formulation: `test_links_is_skipped_when_they_recognised_no_other_formulation`, rule tests in `tests/test_journey_rules.py`.
- **Lens**: `test_a_linked_concept_is_offered_as_the_lens_at_any_step`, `test_with_no_linked_concept_one_found_by_meaning_is_the_lens`, `test_with_no_concept_close_enough_there_is_no_lens`.
- **Origins skipped when avoided, never while struggling**: `test_origins_is_skipped_when_they_avoid_it_and_costs_and_gains_comes_next[avoided|brushed_off]` (skipped, no brush-off counted, Costs and gains offered next), `test_origins_is_never_offered_while_they_are_struggling`.
- **Origins: one route and its claim, none when not close, answer in `outcome`**: `test_origins_offers_the_one_route_closest_to_their_life_threads_and_its_claim` (the family route and FC-001 claim only; the reply's instructions carry the route too), `test_origins_with_no_close_life_thread_offers_no_route_and_asks_openly`, `test_the_origins_answer_is_kept_in_their_words`. The loader writes each claim's `fact_check_id` and the entry carries routes' IDs and `applicability`: `test_the_loader_writes_each_types_fields_and_the_links` (`tests/test_typed_knowledge.py`).
- **What I see now reads earlier outcomes**: `test_what_i_see_now_reads_the_lens_and_the_earlier_steps_outcomes`.
- **Reflection kept, Journey ended**: `test_reaching_what_i_see_now_keeps_a_reflection_in_their_words_and_ends_it`, `test_what_i_see_now_not_in_their_words_is_not_reached_and_keeps_nothing`, `test_a_reflection_stays_when_its_journey_is_deleted`; Delete My Data removes it (`tests/test_data_deletion.py` seeds one); Admins see only a count (`test_admins_see_only_a_count_of_reflections`). Journey and Reflection are saved in one transaction (code review fix).
- **Home**: API `test_home_shows_active_journeys_with_their_next_step_and_recognised_ones`, `test_home_shows_reflections_and_a_user_can_delete_one`, `test_a_user_cannot_delete_another_users_reflection`; Vitest (`DashboardHome.test.tsx`, 24 tests incl. journey card, recognised and reflections with days, delete and reload, delete failed, empty states, Copy-only text). Pixel test (fixture server, signed-in sessions from `design-sessions.sh`, a copy of `compare.cjs` in the git-ignored `design/.diff/` that aborts Clerk's `protect.clerk.com` probes, see memory): `PASS Dashboard 0.00%`, `PASS Dashboard--menu-folded 0.00%`, `PASS M-Dashboard 0.00%`, `PASS M-Menu 0.00%`, heights equal. The four references got the new cards and their baselines were rebuilt with a filtered `shoot.cjs` (as issue 03 did). `run-dashboard` (real data, Admin session) at 1280 and 390: "What you’ve recognised" shows Sam's Formulation with "Recognised 1 Dec"; "Your journey" shows the active Journey with "Reflect · Next: what you see now"; "Your reflections" shows the Reflection with "Kept 6 Dec"; clicking "Delete this reflection" emptied the card ("No reflections yet") and `reflections` had 0 rows; no page errors.
- **/run** (worktree stack, real models, backend with `CHAT_CHANNEL_ADAPTER=load_test`; quiet gap passed by moving `conversations.last_message_at` back): seeded a Reflect Admin User "Sam" with a recognised Catastrophising Formulation (3 supporting Observations), a "Mum, the worrier" Life Thread, and the pipeline template's mechanism (2 `origins` routes, claim FC-004) and concept (`pairs_with` it) loaded through the real loader (claims got `fact_check_id`). C1 end: Formulation `supported_and_relevant`, Reflect Journey (5 pending), invitation waiting. C2–C3: the Reply Plan was shown the invitation first in its list but kept choosing Life Map Curiosities, even when Sam raised the topic, so I marked the invitation accepted in the DB (Meaning in progress), as judging does for "yes, now" (that path was verified in issue 06's /run). It also kept preferring Life Map Curiosities over Journey steps, so I set `curiosities_per_conversation` to 0 in the worktree DB for the rest of the run (and `journey_asks_per_week` 10, Curiosity spacing 0). C4: Meaning input had `When it fits:` (applicability), the Dichotomy of control lens (questions, misreadings, not right when) and the Life Map; taken (raised by Sam); judged reached, outcome word for word. C5: Origins input had the "High sensitivity" note, only the route "Growing up around a lot of worry" (the one near the Thread) and only the FC-004 claim; the reply's instructions carried the route and Zeph drew on mum; judged reached. C6: Costs and gains input had `How it works:` (mechanism) and the Pattern's Observations (situation → what they did → what came of it, their words); reached. C7: Links skipped automatically (no other recognised Formulation); What I see now input carried the three earlier outcomes in Sam's words and no item fields; Sam: "I think I see it now: I learned that bracing keeps me safe, but it mostly just steals my sleep, and I can let some of it go" → judged reached, `reflections` row with exactly that text, Journey `ended`. Model Call Log: 4 `journey_judging` calls.
- **Checks**: `uv run pytest` 2745 passed; `uv run ruff check .` All checks passed!; `uv run ruff format --check .` 1135 files already formatted; `uv run mypy src` Success: no issues found in 314 source files; web `pnpm lint` clean, `pnpm format:check` All matched files use Prettier code style!, `pnpm typecheck` clean, `pnpm test` 134 files, 926 tests passed. After rebasing on issue 08 (main `4b17b1f2`): `uv run pytest` 2791 passed, 2 failed, both from this issue meeting 08: `test_no_step_is_due_once_reached_or_not_wired_to_prompts` assumed Origins isn't offered (now every Reflect step is; the test now expects Origins due and uses an Act step for "not wired"), and `test_the_follow_up_migration_reloads_judging_and_reply_plan_prompts_if_unedited` broke because renumbering the migration moved 08's `tests/seed_prompts_before_0145/` (restored; mine is `seed_prompts_before_0146/`). Both green after the fix (`tests/test_journey_follow_up_rules.py`, `tests/test_journeys_migration.py`, `tests/test_reflections_migration.py`: 27 passed). ruff, format, mypy (317 files), lint, format:check, typecheck clean; `pnpm test` 134 files, 926 tests passed.
- **Evals**: no Journey judging Eval existed, so a lean one was added (step alone, code checks, no Judge) with 5 cases (`seed/evals/cases/journey_judging.yaml`): Meaning reached, What I see now kept in their words, only agreeing (not reached), changed topic (nothing reached), Origins avoided. Not run (they cost money).
- **Code review** (standards + spec): fixed: Journey and Reflection saved in one transaction; Home Journeys carry their id (React key); one Reflect step list; one stage-fields helper; `is_recognised` moved to `formulation_rules`; clearer names. Left as judgement calls: the per-step `if` cascades in `reflect_steps.py`; Links skipped (and saved) during steering; Reflections shown only on Home (not Memories), as the PRD asks.

## Comments

### Prompts: build on prod's text (owner, 6 Dec 2026)

Before changing any prompt, start from the prompt as it is on prod, plus the changes of the migrations prod hasn't run yet. Prod is at migration 0137 (checked 6 Dec 2026, read-only), so 0138 to 0145 (and anything merged after) haven't run there.

- **Prompts an Admin edited on prod:** `persona`, `persona_outlook`, `response_prompt`, `understanding_prompt`. Copies (read-only, 6 Dec 2026) are in `../prod-prompt-copies/`. The seed differs from them, so change prod's text, not the seed's. A reload migration (`reload_prompt_unless_edited`) keeps prod's edit, so also write hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, with paste spots that exist in prod's text, or bring the seed in line with prod's text first.
- **Prompts on prod still at an old seed:** `reply_plan_prompt` (0139 reloads it), `memory_processing_prompt` and `life_thread_keeping_prompt` (0139), `curiosity_keeping_prompt` (0141). On deploy the unrun migrations reload them, so the current seed (which already has those migrations' changes: Life Map, purpose, Journeys, Follow-ups) is what prod will have. Build on the current seed, and use its hash as the previous seed hash in your migration.
- **Prompts on prod that equal the seed:** all the others. Build on the seed.
- Re-check on the day: `ssh zeph-deploy` read-only, `alembic_version` and each prompt's hash (see the guide, "Before a deploy"). Copy a prompt again if it was edited since.

### Plan (6 Dec 2026, agent on branch `ura-07-reflect`)

- **Every Reflect step is offered** to the Reply Plan (issue 06 offered only Meaning). Each step's input is built from a list of the knowledge fields it reads, through the one gating function in `knowledge_retrieval` (which gains a field list; Act fields never pass for a Reflect step, `not_when` always passes):
  - Meaning: item `applicability` (added to `KnowledgeEntry`) + Life Map (as today).
  - Origins: one route and its claim, or none + "ask openly". Code embeds each route and finds the closest Life Thread (new Life Thread port method that also returns how close); the closest route wins if it clears a new Admin setting `journey_origins_closeness_percent` (Journeys group). The route's claim is found by `fact_check_id`: a new nullable `knowledge_claims.fact_check_id` column written by the loader, and `KnowledgeOrigin.fact_check_id`. Memory: that Life Thread + the Life Map's family area. Marked high sensitivity: only when calm, drop at the first sign.
  - Costs and gains: item `mechanism` + the Pattern's supporting Observations (what they did → what came of it).
  - Links: auto-skipped when the User has no other recognised Formulation; else the other recognised Formulations with their items, and the User's other Patterns.
  - What I see now: the lens concept + the earlier Reflect steps' outcomes.
  - **Lens at every step**: the first concept linked `pairs_with` the item; with none, the closest concept by meaning to the Formulation (knowledge closeness bar). Shown with `reflection_questions`, `misreadings`, `not_when`.
- **Judging**: new answer `avoided` (Origins only). On Origins, `avoided` or a brush-off skips the step (not a brush-off count). Reaching "What I see now" with an outcome in the User's own words stores a **Reflection** (new table `reflections`: user, journey (set null when the Journey goes), text, created_at; one per Journey) and ends the Journey as done (open steps skipped). Reached with no outcome in their words counts as not reached, so a done Journey always has its Reflection. Prompt reloaded with `reload_prompt_unless_edited`.
- **User Memory**: Delete My Data and Account Deletion remove Reflections; Admin Users panel shows a count only.
- **Home**: `/home` gains `journeys` (active: stage, next step), `recognised` (recognised Formulations) and `reflections`; `DELETE /reflections/{id}`. Two `HomeCard`s ("Your journey", "Your reflections") in a new row, existing parts only; Copy seeded; fixtures; Dashboard references (`Dashboard`, `Dashboard--menu-folded`, `M-Dashboard`, `M-Menu` if it shows Home) updated and baselines rebuilt with `shoot.cjs` (as issue 03 did).
- **Evals**: there is no Journey judging Eval yet, so a lean one is added (runs the judging step alone, code checks only, no Judge: each item's answer, and the outcome/Reflection word for word), with the three Reflect cases. Not run.
- Migration 0145 (renumbered 0146 after issue 08 took 0145): `knowledge_claims.fact_check_id`, `reflections`, the new setting, prompt reload.

### Notes for the owner (6 Dec 2026)

- **Reply Plan picks Life Map Curiosities over Journey items.** In /run it left the "start Reflect" invitation (first in its list) and the Journey steps alone for Life Map Curiosities, even when the User raised the topic; with Curiosities off it took every step. That balance is issue 06's prompt; worth a look before release (`curiosities_per_conversation` 1, one question per reply). Filed as issue 12.
- **Origins wording.** Zeph offered the route close to a statement ("That's how it becomes normal weather") rather than a question; the step input says "as a question, never as the cause". Watch it in the Eval or prompt. Filed as issue 13.
- **Not built, by reading**: "Life Map areas it touches" (Meaning gets the whole Life Map, as in 06: items have no area tags) and "history" for Origins beyond the closest Life Thread and the family area.
- **Prod prompts**: prod's stored `reply_plan_prompt` is the unedited pre-0139 seed (hash `e5d5eab1…`, listed in 0139), and prod is at 0137, so 0139 → 0141 → 0144 reload it on deploy. Prod has no `journey_judging_prompt` yet, so 0146's reload is a no-op there and the new seed loads. The judging prompt change is built on the current seed (with issue 08's edit), whose hash `d65e1b95…` is 0146's previous seed hash.
- **Design files**: the four Dashboard references and baselines were edited here, as the issue asks (precedent: issues 03 and 05).

## Completion

- Completed: 2026-12-06
- Commit: merged to `main` by fast-forward on 6 Dec 2026 and pushed (`4b17b1f2..95e48548`). Code: `491bd9de` (Reflect steps, lens, Origins route and claim, Reflections, Home cards, Journey judging Eval, docs; the branch was squashed into this one commit to rebase on issue 08), `45e5fa13` (migration renumbered 0146, deploy guide entry), `eb98f7e9` (format), `95e48548` (after the rebase: 08's seed prompt copies restored, Origins Follow-ups due; bugs 12 and 13 filed).
