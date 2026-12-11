# 13 — New knowledge never reaches a User's old Patterns, and a full User's Patterns look like gaps

Status: needs-triage

> **11 Dec 2026:** part 2 (a full User's check marked "checked") moves to `.scratch/moment-to-journey/` (grill Q7: `formulations_open_per_user` is removed, so no User is ever "full"). Parts 1 and 3 stay here. Note for part 1: moment-to-journey adds "a Pattern made from a Lead goes first" to the same 3-per-Conversation-end queue, so the starving gets worse unless part 1 gives re-checks a bounded wait.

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

## Acceptance criteria

- [ ] A Pattern due a re-check only because of newer knowledge gets checked within a bounded number of Conversation ends, even while other Patterns keep getting new evidence
- [ ] A Pattern whose Formulation was refused because the User is full is not counted as "checked, no fitting item" (or the gap list can tell the two apart)
- [ ] Knowledge that goes live after a Pattern's check triggers a re-check, whatever its approval time
- [ ] Tests cover each of the above
- [ ] `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` pass
- [ ] `/run`: after the fix, the gap list on a copy of the data shrinks once the waiting re-checks run

## Comments
