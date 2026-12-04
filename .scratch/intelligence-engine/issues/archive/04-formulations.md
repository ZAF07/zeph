# 04 — Formulations: the seven steps, statuses and limits

Status: completed
Track: A
Blocked by: 02, 03

## Parent

`.scratch/intelligence-engine/PRD.md` (section "Formulations"; user stories 7–9, 17, 23, 31–34, 38).

## What to build

After Patterns (skipped when no new Observations), the Formulation step runs.

- **Tables**: `formulations`, `formulation_evidence` (Detailed ERD), with statuses Hypothesised, Exploring, Supported and relevant, Set aside. Add the foreign keys on `curiosities.formulation_id` and `knowledge_version_id`.
- **Steps 1–3, code**: load the Formulation; gather personal evidence (Observations, Patterns, Memory Items, Life Threads, Day Summaries); search **published** knowledge versions by meaning and keyword, and keep the top N (Admin-set, starting at 5).
- **Steps 4–6, one model call per Formulation**, thinking on, with the past-day tool: consider competing explanations, assess each Observation (supports, contradicts, unclear, with reasoning), and update the hypothesis, `missing_evidence` and `exploration_questions`. New Formulations get one call per Pattern that has none yet. The model picks one of the knowledge entries shown, or none. Code refuses any link to an entry it wasn't shown. No fit means no Formulation. A strong competing explanation becomes its own Formulation.
- **Code rules**: status changes, readiness to share, and limits, all as in the PRD table: 2 open per Pattern (a stronger third replaces the weakest Hypothesised one), 5 open per User, 1 Exploring. At most N Formulation calls per Conversation end (Admin-set, starting at 3), the ones with the most new evidence first. All numbers are Platform Settings.
- **Admin counts**: the Admin User page shows counts of Observations, Patterns, and Formulations per status, never content.
- Delete My Data and Account Deletion clear Formulations and their evidence.
- **Framework text** (added by the owner, 4 Dec 2026): the `frameworks` table now holds a richer `description` (what the framework proposes about behaviour and its mechanisms), `purpose` (what Zeph can understand or investigate through it) and `limitations` (what it can't explain, and what Zeph should avoid assuming). When the Formulation call is shown knowledge entries (step 3), it is also shown each entry's framework description, purpose and limitations, each framework once even when several entries share it. The Formulation prompt tells the model to use the framework text to judge whether that lens fits this person, and to respect its limitations: treat inferred beliefs as hypotheses, and don't assume causes the framework can't establish. The reply path is not changed.

This issue does **not** share anything with the User yet (issue 06 does).

## Acceptance criteria

- [x] With the seed knowledge and an Emerging Pattern, a Conversation end creates a Hypothesised Formulation linked to a published version, with evidence rows, `missing_evidence` and `exploration_questions`
  - Evidence: running app (worktree stack, real model, final code after the rebase, 4 Dec 2026): two Conversations two days apart ("my manager dumped another report on me at 5pm… i just said sure no problem and stayed till 9", then "my flatmate asked if i could cover her share of the rent… what came out was yeah of course dont worry") made the Emerging Pattern "Says yes, then stews" and, in the same Conversation end, a `hypothesised` Formulation linked to the published People-pleasing version, with 2 `supports` evidence rows, 5 `missing_evidence` and 5 `exploration_questions` (read with SQL). The model also gave a strong competing explanation, stored as a second Formulation on Experiential avoidance. Steps in the Model Call Log: `observations → patterns → formulations → curiosities`. Tests: `test_a_conversation_end_writes_a_hypothesised_formulation_grounded_in_knowledge`, `test_the_formulation_call_is_shown_the_pattern_its_evidence_and_knowledge` (a draft version is never shown).
- [x] A model answer naming a knowledge entry it wasn't shown is refused; an answer of "none fits" creates nothing
  - Evidence: running app: with the Formulation prompt edited in the worktree database so the real model answered `"knowledge": 99`, 3 Formulation calls ran, the backend logged "Refused a Formulation linking knowledge it wasn't shown" 3 times and the `formulations` and `formulation_evidence` row counts did not change (2 and 9 before and after). With the prompt edited to answer `"formulation": null`, the calls ran and again nothing was created; each Pattern was marked checked. The prompt was restored after. Tests: `test_a_link_to_a_knowledge_entry_that_was_not_shown_is_refused` (webhook, and 6 shapes of a wrong link in `tests/test_formulation_rules.py`), `test_none_fits_creates_nothing_and_the_pattern_waits_for_new_observations`.
- [x] Status changes, readiness and every limit are covered by plain code tests, including: Set aside reopens on new support but never after a rejection
  - Evidence: `tests/test_formulation_rules.py` (75 passed): every status from evidence and reactions; Set aside by evidence reopens as Hypothesised on new support (`test_set_aside_by_evidence_reopens_as_hypothesised_on_new_support`) and a rejected one never does (`test_a_rejected_formulation_never_reopens_whatever_the_support`); reopening only while the Pattern and User have room; 2 open per Pattern with a stronger third replacing the weakest Hypothesised one, never a shared one; 5 open per User; 1 Exploring; share readiness (published link, 2 supporting, no newer contradiction, the 7-day gap); the Admin-set numbers. Through the webhook: `test_contradicting_evidence_sets_a_formulation_aside_and_support_reopens_it`, `test_a_rejected_formulation_is_never_updated_or_reopened`, `test_no_new_formulation_is_written_for_a_user_who_is_full`.
- [x] The call cap holds, and the rest wait for the next Conversation end
  - Evidence: running app: with "Most Formulation calls per Conversation end" set to 1 on the Dashboard's Platform settings page (saved, read back with SQL), a third Conversation gave a new Observation that both Formulations had not assessed; exactly one Formulation call ran and only People-pleasing was updated. Experiential avoidance waited, and got its call at a later Conversation end (its evidence went from 3 to 5 rows). A Formulation with more new evidence goes first, so in between one call went to a new Pattern instead. Tests: `test_the_call_cap_holds_and_the_rest_wait_for_the_next_conversation_end`, `test_the_call_cap_takes_the_most_new_evidence_first_and_the_rest_wait`.
- [x] The Admin User page shows the counts; the Model Call Log shows the new call in an Admin's own trace
  - Evidence: browser (run-dashboard, signed-in Admin, 1280px and 390px, final build): the Users page's Manage panel showed under "What Zeph holds": Observations 2, Patterns 1, Formulations hypothesised 2, exploring 0, supported 0, set aside 0, with no content and no page errors. The Model call log listed the Conversation end trace with "Patterns → Formulations → Curiosities" and "Formulations" as a step filter; the trace page of the Admin's own Conversation end showed the Formulations call with its full content (the knowledge entries, the frameworks, the `past_day` tool offered). Tests: `test_the_admin_user_page_gets_counts_per_status_and_never_content`, `test_the_formulation_call_shows_in_an_admins_own_trace`, `AdminUsers.test.tsx`.
- [x] The Formulation model input shows each framework's description, purpose and limitations once, and the prompt tells the model to respect them (a test checks the limitations are in the input)
  - Evidence: running app: the stored input of the live Formulation call had "The frameworks these entries come from:" with 3 frameworks for 5 entries, each once (`What it proposes`, `What Zeph can understand through it`, `What it can't explain, and what not to assume`). Test: `test_the_formulation_call_is_shown_each_framework_once_with_its_limitations` (two entries sharing one framework show its limitations once; the prompt says to respect them).
- [x] All checks pass; `/run`: in the running app, two Conversations about the same behaviour produce a Formulation (checked in the database)
  - Evidence: after the rebase onto main: `ruff check`, `ruff format`, `mypy` (287 files) clean; `uv run pytest`: 2324 passed. Web: `pnpm lint`, `format:check`, `typecheck` clean; `pnpm test`: 886 passed. `/run` as above, done twice (before the review fixes on 5 Conversations, and again on the final code with a fresh database); the backend log had no errors.

## Notes

- This is the heart of the PRD. Keep the model call's job to steps 4–6 only.
- Docs: add Formulation to `CONTEXT.md`; add the Formulation step to `docs/message-pipeline/README.md`.
- The framework text reaches a new database through `src/companion/seed/knowledge_base.yaml` (updated on branch `knowledge-pipeline-01`); an existing database gets it from the pipeline's `./kp frameworks`. Expect a small conflict in `knowledge_base.yaml` if both branches touch it (this issue doesn't).

## Comments

- 4 Dec 2026 (implementation, branch `intelligence-04-formulations`). Decisions made while building:
  - **Where it lives**: `core/formulations.py` (the step and the model call), `core/formulation_rules.py` (plain rules), migration 0134, tables `formulations` and `formulation_evidence`.
  - **Beyond the ERD**: `formulations.shared_at`, `recognised_at`, `rejected_at` (code sets the status from them; issue 06 writes them), and `patterns.formulation_checked_at` (so a Pattern nothing fitted is only looked at again after new Observations or newly published knowledge).
  - **A linked knowledge version can't be deleted** (`ON DELETE RESTRICT`), so a Formulation can always be traced (user story 38). A Curiosity goes with its Formulation; its knowledge link is emptied if the version goes.
  - **Which calls**: an update for each Formulation (not rejected) whose Pattern has Observations it hasn't assessed; a first Formulation for a Pattern (not Faded) with none. Most new evidence first, then updates, then the oldest.
  - **Knowledge shown**: the top N by meaning and keyword. Entries another Formulation of the same Pattern links are left out, so an explanation isn't written twice and a rejected one never comes back. An update also shows the Formulation's own entry, so up to N+1.
  - **A new Formulation** needs at least one supporting Observation and no more contradicting than supporting. "Stronger" means supporting minus contradicting. The replaced weakest Hypothesised one is deleted.
  - **A refused or "none fits" update** stores the new Observations as unclear, so the same call isn't made at every Conversation end.
  - **Settings** (all new, so the seed loads them and no prompt-reload migration was needed): `formulation_prompt`, `formulation_model`, `formulation_thinking`, `formulation_calls_per_conversation_end` (3), `formulation_knowledge_entries` (5), `formulations_open_per_pattern` (2), `formulations_open_per_user` (5), `formulations_exploring_at_once` (1), `formulation_share_gap_days` (7). Model Call Log step `formulations`.
  - Docs: `CONTEXT.md` (Formulation), `docs/message-pipeline/README.md` (step c3), `docs/developer/model-calls.md`, `docs/developer/user-memory.md`, ADR 0039 status.
- Left for issue 06 (nothing here shares with the User):
  - Calling `ready_to_share`, writing `shared_at`, `recognised_at` and `rejected_at`, the "next is shared only after a reaction or after 14 days" rule and the 2 brush-offs rule (both need reactions).
  - A recognised Formulation that was set aside by evidence reopens as Hypothesised; check there how it should come back.
- Caveats for the owner:
  - **The Admin Users page now differs from `web/design/reference/AdminUsers.html`**: "What Zeph holds" has 6 more rows (Observations, Patterns, Formulations per status), built with the existing row. The design files were not edited, as `web/design/README.md` says only the owner does. The pixel test for `AdminUsers` was not run and is expected to fail on page height until the reference and baseline are updated.
  - Formulations are written only for Patterns. The ERD also allows a Formulation of one Observation; none is made.
  - The step only runs when a Conversation gave new Observations (PRD), so calls that waited run at the next such Conversation end. A Formulation with little new evidence can keep waiting while others have more.
  - A call shows at most 20 of a Pattern's Observations; an unreadable answer is asked again once, so the cap of 3 can mean up to 6 model requests.
  - A local knowledge pipeline run that deletes a knowledge version a Formulation links will now fail; retire the version instead.
  - Code review: Spec found that a Formulation replaced in the same call that started it was still saved (fixed, with a test), that a refused update was asked again forever (fixed) and that new Formulations left unassessed Observations without a row (fixed). Standards found a misplaced TSDoc and a delete that didn't recheck the status (fixed); left as they are: short local names, `ready_to_share` having no caller until issue 06, helpers borrowed from `life_threads.py` and `patterns.py`.
- **To revisit (the owner, 4 Dec 2026):** the rule that says when a Formulation is ready to share: it is Hypothesised, its knowledge version is still published, at least 2 Observations support it, no contradicting Observation is newer than its newest supporting one, no other Formulation was shared in the last 7 days, and only 1 is being explored at a time (`ready_to_share` in `core/formulation_rules.py`; the numbers are the Platform Settings `formulation_share_gap_days` and `formulations_exploring_at_once`). The owner wants to look at this rule again once all the intelligence-engine issues are complete.

## Completion

- Completed: 2026-12-04
- Commit: c32dd60a (merge "Merge branch 'intelligence-04-formulations': Formulations at Conversation end, the seven steps, statuses and limits (intelligence-engine issue 04)"); work in b780f225 "Intelligence engine issue 04: Formulations at Conversation end (tables, the seven steps, statuses, limits, Admin counts)", 42901bb3 "Intelligence engine issue 04: the Formulation call is shown each framework's description, purpose and limitations", 7f075faf "Intelligence engine issue 04: docs (Formulation in CONTEXT.md, step c3 in the message pipeline), shorter Admin panel label", b4669820 "Intelligence engine issue 04: review fixes (a Formulation replaced in the call that started it is not saved; a refused or none-fits update is not asked again; unassessed Observations stored as unclear; a shared Formulation is never removed)", 402cebd6 "Intelligence engine issue 04: migration renumbered to 0134 after the rebase onto main", close-out 09ee67c1 "Intelligence engine issue 04: evidence, criteria ticked, issue archived"

