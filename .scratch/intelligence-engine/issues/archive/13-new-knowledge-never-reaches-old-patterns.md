# 13 — New knowledge never reaches a User's old Patterns, and a full User's Patterns look like gaps

Status: completed

> **11 Dec 2026:** part 2 (a full User's check marked "checked") moves to `.scratch/moment-to-journey/` (grill Q7: `formulations_open_per_user` is removed, so no User is ever "full"). Parts 1 and 3 stay here. Note for part 1: moment-to-journey adds "a Pattern made from a Lead goes first" to the same 3-per-Conversation-end queue, so the starving gets worse unless part 1 gives re-checks a bounded wait. **Done 11 Dec 2026** in moment-to-journey issue 01 (migration 0177): the cap is removed.

## Symptom

When new knowledge goes live, a Pattern that was checked before and got no Formulation should be checked again at the User's next Conversation end (`knowledge_is_newer` in `list_work`, `src/companion/core/formulation_rules.py`). In prod this almost never happens for an active User. Their gap list (`./kp gaps`) also counts Patterns as "no fitting item" when the real reason may be that the User had no room for a new Formulation.

Found on 11 Dec 2026 while reviewing the gap list in the knowledge pipeline (read-only selects on prod):

1. **Re-checks starve under the cap.** `formulation_calls_per_conversation_end` is 3. `pick_work` puts work with the most new evidence first. A re-check that is due only because knowledge is newer has `new_evidence = 0`, so it sorts last. One active User has 31 live Patterns and 29 gaps, and **all 29 are due a re-check** (checked before the last publish). The cap was hit at each of their last 7 Conversation ends (3 checks each). "Can't get past the hurt" was checked on 4 Dec, `rumination` went live on 6 Dec, and the Pattern has never been checked again.
2. **A full User's checks still count as "checked".** `formulations_open_per_user` is 5. The same User has had 5 open (Hypothesised) Formulations since 4 Dec. `admit` gives no new Formulation to a User who is full, yet `_work_on` still calls `mark_formulation_checked` for the Pattern. So the Pattern is marked checked with no Formulation, which is exactly what the gap list reads as "no fitting item". Every first-Formulation check for this User since 4 Dec may have been dropped this way. Not proven: this User's `model_calls` rows for the `formulations` step have no `content`, so the model's answers can't be read.
3. **"Last published" is the approval time, not the go-live time.** `last_published_at` (`src/companion/adapters/postgres/knowledge_base.py`) uses `coalesce(reviewed_at, created_at)`. Approved knowledge carries the owner's local approval time, which can be hours before deploy. For example, `rumination` was approved on 6 Dec at 03:50 but its `knowledge_items.created_at` in prod is 09:30. A Pattern checked in between would never be re-checked for it.

Impact: new knowledge items don't reach the Patterns they were built for, and the gap list keeps showing gaps that items already close (14 of 77 on 11 Dec), so the knowledge pipeline picks its next items from wrong data. No crash or error is logged.

## Repro

Read-only, on prod (`ssh zeph-deploy`, or `knowledge_pipeline/scripts/prod_select.py`):

- the gap list query in `knowledge_pipeline/scripts/gaps.py`
- for one User: count Patterns that are not faded, have no Formulation, and have `formulation_checked_at` before `max(coalesce(reviewed_at, created_at))` of published `knowledge_versions`
- `formulation_checked_at` grouped by hour for that User: at most 3 per Conversation end
- their open Formulations: 5, all from 4 Dec

Locally: a unit test on `list_work` + `pick_work` with 3 Patterns that have new evidence and 1 that is due only to newer knowledge, cap 3. The knowledge-only one is never picked. Do the same over several Conversation ends while new evidence keeps arriving.

## Suspected location

- `pick_work` and `list_work` in `src/companion/core/formulation_rules.py` (ordering, cap)
- `_work_on` in `src/companion/core/formulations.py` (marks checked even when `admit` refused the Formulation)
- `last_published_at` in `src/companion/adapters/postgres/knowledge_base.py` (approval time vs go-live time)

## Decisions (grill, 11 Dec 2026)

Scope: parts 1 and 3. Part 2 moved to `.scratch/moment-to-journey/`.

1. **Go-live time (part 3).** New column `knowledge_versions.published_at`, set by the database to `now()` in both publish paths of `approved_knowledge.py` (new version added as published, and draft flipped by `publish_version`). `last_published_at` reads `max(published_at)`. `reviewed_at` stays as the approval record. Migration fills existing published rows with `greatest(reviewed_at, created_at)`: a later time can only cause an extra re-check, never a missed one.
2. **Only re-check when new knowledge would be shown.** For a knowledge-only re-check (Pattern with no Formulation, `new_evidence = 0`, checked before a publish), code first runs the same search the Formulation call uses (`_find_knowledge`: meaning + words, constructs and mechanisms, top N). If any result has `published_at` after the Pattern's `formulation_checked_at`, the re-check is due and makes a model call. If none does, `mark_formulation_checked` with no model call. Example: after `rumination` went live, "Can't get past the hurt" is due; "Gym every morning" is marked checked.
3. **Bounded wait.** Order at each Conversation end, under `formulation_calls_per_conversation_end` (3): (a) Patterns made from a Lead (moment-to-journey rule), (b) **one** due knowledge re-check, the one with the oldest `formulation_checked_at`, (c) the rest by most new evidence, as today. The slot is used only when a re-check is due. Fixed at 1, no new Admin setting.
4. **New versions count.** Any version published after the Pattern's check counts, new item or new version of an existing item (e.g. `people-pleasing` v2). The filter in 2 still applies.
5. **Proof.** A seeded `/run` in a worktree with shifted timestamps (see the last criterion), not a gap list on a prod copy (`db-copy` copies the local stack, and prod is read-only).

Notes for implementation: `list_work` and `pick_work` stay pure (`formulation_rules.py`); the search filter needs the knowledge base and the embedder, so it lives in the Formulation keeper (`formulations.py`), between `list_work` and `pick_work`. The uncapped backfill (`keep_all_for`) applies the filter too. `FormulationWork` needs to tell a knowledge-only re-check apart (e.g. a flag) so `pick_work` can give it the slot.

## Acceptance criteria

- [x] `knowledge_versions.published_at` is set at go-live in both publish paths; existing rows are filled with `greatest(reviewed_at, created_at)`; `last_published_at` reads it
- [x] Knowledge that goes live after a Pattern's check makes it due, whatever its approval time, for a new item or a new version
- [x] A knowledge-only re-check makes a model call only when a version published since the Pattern's check is in its search results; otherwise the Pattern is marked checked with no call
- [x] At each Conversation end, after Lead Patterns, one slot goes to the due re-check waiting longest, even while other Patterns keep getting new evidence
- [x] Tests cover each of the above (incl. `pick_work` over several Conversation ends with steady new evidence)
- [x] `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` pass
- [x] `/run` in a worktree: seed a User with 4 gap Patterns checked 6 Dec 05:00 ("Can't get past the hurt", "Replays arguments", "Gym every morning", "Walks the dog") and 3 Patterns with new evidence; set `rumination`'s `published_at` to 6 Dec 09:30; end a Conversation via the webhook. "Can't get past the hurt" gets a model call (`model_calls`, step `formulations`); "Gym" and "Dog" are marked checked with no call; the other 2 slots go to new-evidence Patterns; "Replays arguments" is called at the next Conversation end. If a Formulation is made, `./kp gaps` on the worktree database shows one less gap.

## Comments

- 11 Dec 2026 (implementation): `knowledge_versions.published_at` (migration 0176; trigger off while existing rows are filled), set with `func.now()` in both publish paths of `approved_knowledge.py` and with the seed clock in `knowledge_base_seed.version_row` (a third publish path, used by the dev seed and evals). `last_published_at` reads `max(published_at)`; `KnowledgeEntry.published_at` carries it to the search. `FormulationWork.knowledge_recheck` is a property (`formulation is None and new_evidence == 0`). `FormulationKeeper._mark_rechecks_with_nothing_new_checked` runs the call's own search (`_search_knowledge`, now shared with `_prepare_call`) for **every** waiting re-check, so ones with nothing new are marked checked at once (first version only searched as many as could get a slot; changed so "Gym"/"Dog" are settled at the first end). `pick_work`: longest-waiting re-check first (ties: older Pattern first), then today's order, then the other re-checks. The backfill shares `_keep`, so it applies the filter too. Lead Patterns are not built (moment-to-journey issue 06); they go in front of `pick_work`'s list there.
- Code review (Standards + Spec sub-agents): no hard violations, no spec gaps. Fixed: shared search method (no duplicated search), derived `knowledge_recheck`, honest name for the method that marks Patterns, no docstring note about unbuilt Leads, test helper docstrings. Not done: a keeper-level test with several Patterns at once; the /run below covers it.
- **Evidence per criterion:**
  1. Go-live time: `tests/test_knowledge_published_at.py` (approved load, draft published, new version, `last_published_at` reads `published_at` not `reviewed_at`, search entries carry it, migration fills `greatest(reviewed_at, created_at)` and leaves drafts empty). Run: worktree db at 0176 after migration; prod-like `rumination` approved 6 Dec 03:50, live 09:30.
  2. Due whatever the approval time, new item or new version: `test_a_pattern_nothing_fitted_is_asked_again_when_new_knowledge_would_be_shown[Rumination / People-pleasing]`. Run round 1: rumination approved 03:50, before the 05:00 check, still made "Can't get past the hurt" due through its 09:30 go-live; the call was shown rumination and wrote a Formulation linking it.
  3. Call only when shown: `test_a_pattern_is_marked_checked_with_no_call_when_new_knowledge_wouldnt_be_shown`, `test_only_knowledge_published_since_the_check_makes_a_recheck_due`. Run round 2: "Gym every morning" and "Walks the dog" marked checked at 04:46:07 UTC with no `formulations` model call for them.
  4. One slot for the longest-waiting re-check: `test_the_recheck_waiting_longest_gets_the_first_slot`, `test_every_recheck_is_reached_while_new_evidence_keeps_coming` (4 Conversation ends, 3 fresh-evidence Patterns each), `test_rechecks_checked_together_go_older_pattern_first`. Run rounds 1 and 4 (below).
  5. Tests: as listed; 85+ rule tests and 2 new keeper tests (one parametrized).
  6. Checks: `uv run ruff check .` all passed, `ruff format --check .` 1509 files formatted, `mypy src` no issues in 377 files. Full `uv run pytest` after the rebase: 3541 passed, 1 failed (`test_recognition_points_migration.py::test_a_bare_recognition_from_before_is_cleared`, caused by this change: it published knowledge after going back to 0154, and the seed now writes `published_at`). Fixed by publishing before the downgrade; that file then passed (8 passed). The other tests that downgrade and publish already published first and passed in the full run.
  7. /run (worktree stack `knowledge-recheck`, real model and embedder, chat channel swapped for the load-test one; admin run User, time zone Asia/Singapore, all times below UTC). Seed: 4 gap Patterns checked 6 Dec 05:00 ("Can't get past the hurt", "Replays arguments", "Gym every morning", "Walks the dog"), 3 Patterns with new evidence, every published version live 1 Dec except `rumination` live 6 Dec 09:30. Ended each Conversation via the webhook by shifting its times back 2 hours.
     - Round 1 (end 04:42): `formulations` calls for "Can't get past the hurt" (first), "Says yes to extra work", "Avoids hard conversations"; "Checks work over and over" waited. "Can't get past the hurt" got a Formulation (rumination).
     - **Deviation:** "Gym" and "Dog" were **not** marked checked in round 1. With the real embedder and this library (about 25 constructs and mechanisms), `rumination` is in the top 5 of their search too (checked by running each Pattern's search in the container), so they were rightly due and waiting. To prove the no-call branch I then moved rumination's go-live to 1 Dec and made `self-silencing` go live at 6 Dec 09:30 (in "Replays"' top 5, not in "Gym"/"Dog"'s).
     - Round 2 (end 04:46): "Gym" and "Dog" marked checked at 04:46:07 with no call. "Replays arguments" was called, but my message about replaying an argument linked new evidence to it, so that call was not a pure re-check.
     - Round 3 was void ("Replays" had Formulations from round 2, so it was no longer a gap).
     - Round 4 (end 04:52): "Replays" made a gap again (its Formulations removed, checked 6 Dec 05:00) while 3 other Patterns each had fresh evidence. Calls: "Replays arguments" first, then "Avoids hard conversations" and "Checks work over and over"; "Says yes to extra work" waited. That is the bounded wait holding while others keep getting new evidence.
     - Gap list: `./kp gaps` reads prod only, so its exact query (`GAP_LIST_SQL`) was run on the worktree database: before, 4 gaps ("Can't get past the hurt", "Replays arguments", "Gym every morning", "Walks the dog"); after, "Gym every morning", "Walks the dog", "Says yes to extra work" (the model found no fitting item for that one). "Can't get past the hurt" left the list once its Formulation was made.
- Docs: `CONTEXT.md` (Formulation and Knowledge Version: built notes), `docs/message-pipeline/README.md` (which calls, re-check filter, order).
- Prod, what to expect after deploy: migration 0176 fills `published_at` with the later of approval and writing times, which for items loaded on deploy is the deploy time. Every gap Pattern checked before that is a knowledge re-check: at its User's next Conversation end, each runs one search (local embedding, no model call); the ones with nothing new are marked checked, and one due re-check per Conversation end gets a call.

## Completion

- Completed: 2026-12-11
- Commit: ee0231df "Merge intelligence-engine issue 13: new knowledge reaches old Patterns (go-live time, re-check only when new knowledge would be shown, one slot for the longest-waiting re-check)" (branch worktree-knowledge-recheck: 1e963f70 "Issue 13: re-check old Patterns when new knowledge would be shown", 5d81d518 "Issue 13: search every waiting re-check, share the search with the call, review fixes", 49519dbe "Issue 13: renumber migration to 0176 after rebase", fc1f2154 "Issue 13: publish test knowledge before downgrading; docs: Formulation call order, CONTEXT built notes", 627eb00b "Issue 13: evidence, criteria ticked, issue archived; pointer for moment-to-journey 06")

