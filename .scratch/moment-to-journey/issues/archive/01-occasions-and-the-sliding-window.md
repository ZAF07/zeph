# 01 — Occasions and the sliding window

Status: completed
Type: feature
Track: B
Blocked by: —
Grill: Q2, Q7 (rules 3 and the window), Q12
PRD stories: 16–18, 21–23, 25, 28

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

A Pattern no longer needs a second Conversation. It needs 2 separate **Occasions**, which may be told in one chat. And a User with many Formulations still gets new ones: only started Journeys are limited.

- **Occasions.** The Observation step writes an `occasion` on each Observation: one separate time it happened (e.g. "when she was sick in March"), or none for a belief ("most people don't care") or a vague line ("they never help"). The prompt carries examples: two people = two Occasions; same person on two dates = two; the same moment told twice in different words = one.
- **Pattern rule.** A new Pattern needs supporting Observations from at least 2 separate Occasions, from any Conversations. This replaces "one from the Conversation that just ended and one from an earlier one". The Pattern step's prompt says which Observations are separate Occasions, and code counts them. It never compares wording.
- **Established** uses the same test: 4+ supporting Observations from 2+ Occasions. This replaces comparing situation words (today "At the gate, as the dogs run up to them." and "At the gate, when the dogs run up." count as 2).
- **Old data.** An Observation with no `occasion` (all of today's) counts as one Occasion per Conversation, so old data keeps working. No backfill.
- **Formulation cap removed.** `formulations_open_per_user` is no longer applied (remove the setting with a migration; the per-Conversation-end check limit stays). A Pattern is marked "checked" only when a Formulation check really ran on it (intelligence-engine issue 13, part 2).
- **Sliding window.** `journeys_active_at_once` (2) stays the only limit. When picking an unstarted Understand Journey as the Due Journey, skip ones whose Pattern has Faded. (Promised Topic and Lead-born priority come in 03 and 06; leave the pick easy to extend.)

## Acceptance criteria

- [x] Each new Observation has an `occasion` or none; migration with its own test; old rows stay empty
- [x] Two Observations from separate Occasions in **one** Conversation start an Emerging Pattern (World test)
- [x] The same occasion told twice doesn't start a Pattern; a belief plus one moment doesn't either
- [x] Old Observations with no occasion count one per Conversation (the existing two-Conversation test still passes)
- [x] Established needs 4+ Observations from 2+ Occasions; the "at the gate" wording case counts as one
- [x] A User with 5+ open Formulations gets a new one at the next Conversation end
- [x] A Pattern with no Formulation check run is not marked checked
- [x] A Faded Pattern's unstarted Journey is never picked as the Due Journey
- [x] Rule tests (seam 2): Occasion counting (two people, same person twice, same moment twice, vague, belief, old per Conversation); the Due Journey pick skipping Faded
- [x] Observation Eval cases for Occasions added (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps if prod's copies are edited
- [x] CONTEXT.md: Pattern and Observation entries updated; Occasion entry marked built; issue 13 updated (part 2 done)
- [x] `/run`: a chat telling two separate let-down moments ends with an Emerging Pattern; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately

## Comments

**11 Dec 2026, implemented** (branch `worktree-occasions-sliding-window`).

Decisions made while building:
- **How "same Occasion" is stored.** Observations get `occasion`, `occasion_judged`, `conversation_id` and `same_occasion_as` (migration 0177). The Observation step writes `occasion` (or `null`). The Pattern step answers a new `same_occasions` list (`{observation, same_as}`) for a new Observation that retells a shown one; code saves it as `same_occasion_as`. `count_occasions` (pure, `core/patterns.py`) groups: a retelling joins what it retells; an unjudged (old) Observation joins the others of its Conversation; a judged one with no Occasion (belief, vague line) is left out. Words are never compared.
- **Old data.** `occasion_judged` is false for every old row (none backfilled), and also when the model's entry leaves the `occasion` key out, so those count one per Conversation. The migration filled `conversation_id` for old rows whose message was still kept; a row whose message is gone counts once per (UTC) day instead.
- **Any Conversations.** A new Pattern needs 2+ Occasions from any Conversations; no Observation from the chat that just ended is required (the code review caught that the first version still asked for one).
- **Act Tier ask Observations** stay unjudged, so they count as before (once per Conversation).
- **Sliding window.** `understand_journey_to_start` in `core/direction_rules.py` is the one place that picks the unstarted Understand Journey; it skips Faded ones (`DueFacts.faded_journey_ids`, filled in `core/due_journeys.py` from `shown_status`). Issues 03 and 06 add their order there.
- **Prompts in prod (read-only check, 11 Dec 2026):** `observation_prompt` and `pattern_prompt` in prod still equal the old seed (hashes `0b6790b3…`, `7ae31963…`; prod at 0174; issue 22's 0175 and issue 13's 0176 do not touch them), so 0177 reloads both. No hand-merge needed. Noted in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- **Eval:** the Observation Eval can check each message's Occasion (`occasion`: `moment` / `none` / `any`); 4 drafted cases in `seed/evals/cases/observation.yaml`. **Not run**: the owner decides (Evals cost money).

Evidence per criterion:
1. Occasion per Observation: `plan_observations` (`core/observations.py`); `tests/test_occasions_migration.py` (old rows: occasion empty, not judged, `conversation_id` filled from its message, empty when the message is gone).
2. One-chat Pattern: `test_two_separate_occasions_in_one_conversation_start_an_emerging_pattern` (`tests/test_observations_and_patterns.py`).
3. `test_one_occasion_in_one_conversation_starts_no_pattern[same-moment-told-twice|belief-and-one-moment]`.
4. `test_two_similar_observations_from_two_conversations_make_one_emerging_pattern` passes unchanged; `test_old_observations_count_one_occasion_per_conversation`.
5. `test_status_by_how_many_support_it_and_from_how_many_occasions`, `test_the_gate_case_told_twice_is_one_occasion_so_not_established` (`tests/test_pattern_rules.py`).
6. `test_a_user_with_five_open_formulations_still_gets_a_new_one` (`tests/test_formulations.py`); `/run` below.
7. `pattern_checked_at` is None after an unreadable answer and for the Pattern left out by the call cap (`tests/test_formulations.py`); `/run` below.
8. `test_an_unstarted_understand_journey_whose_pattern_faded_is_never_due` (rules) and `test_an_unstarted_journey_whose_pattern_faded_is_never_the_due_journey` (World); `/run` below.
9. Rule tests in `tests/test_pattern_rules.py` (two people, same person on two dates, same moment twice, retold in a later chat, vague, belief, old per Conversation, per day) and `tests/test_due_journey_rules.py`.
10. 4 cases added; runner test `test_an_observation_case_checks_each_messages_occasion`; not run.
11. Migration 0177 uses `reload_prompt_unless_edited`; reload and edit-kept tests pass; prod not edited.
12. CONTEXT.md Observation, Occasion (built), Pattern, Formulation and Due Journey entries; intelligence-engine issue 13 (archived by its own work the same day) notes part 2 done here; `docs/message-pipeline/README.md` notes.
13. `/run` below.
14. `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 1506 files already formatted; `uv run mypy src` → no issues in 376 files; related tests: 298 passed (migration, observations-and-patterns, due journey, formulations, formulation sharing, eval runner, eval cases, admin settings) and 58 passed (direct ask, data deletion, intelligence backfill, settings reads, Due Journey Check-ins, overdue). Dashboard: `pnpm typecheck`, `pnpm lint`, `pnpm format:check` pass; `PlatformSettingsForm.test.tsx` 55 passed (one earlier run timed out while other agents' suites loaded the machine; the rerun passed).

**Full suite after the rebase on main (with conversation-director issue 22), 11 Dec 2026:** `uv run pytest` → 3569 passed, 2 failed: two tests pinning old facts (3 seed Observation Eval cases; the old `observations` columns). Both updated and rerun: 48 passed. Not rerun in full, per the one-full-run rule.

**/run, 11 Dec 2026, worktree stack** (real model, Telegram sends logged instead of sent; run User "Fauziah", Asia/Singapore time, Admin so the Model Call Log keeps content; each Conversation end triggered by moving its message times back 3 hours):
- Chat 1 (about 12:45 SGT): "my daughter didn't visit me even once when I was in hospital in March" / "last week my twin forgot my birthday. I've always been there for both of them" / "most people don't really care about anyone but themselves. I'm kind of giving up on them". Observations kept: the two moments with occasions "when they were in the hospital in March" and "last week when their twin forgot their birthday"; the behaviour, belief and intention lines judged with none. The Pattern step was shown each Occasion line and made **"Let down by family, giving up on people"** from this one chat. Its Formulation step ran (`formulation_checked_at` set): 2 Hypothesised Formulations, 2 Understand Journeys. Status came out **Established**, not Emerging: 5 supporting Observations from 2 Occasions meets "4+ Observations from 2+ Occasions" as written (3 of the 5 tell no Occasion). Owner question below.
- Due Journey (real `DueJourneyFinder` run in the backend container): before → "keeping score with family"; after moving the Pattern's last observed time 91 days back → none; after moving it back → "keeping score with family" again.
- Chat 2, after giving the User 4 more open Formulations (6 open): "on monday my manager moved the deadline up and I stayed till midnight without saying a word" / "then thursday the client asked for a whole extra report and I just said yes again…". Occasions "…on Monday" and "…on Thursday"; new Pattern **"Absorbing extra work without protest", Emerging**, checked, 2 new Formulations (8 open). The 4 filler Patterns, never checked by a Formulation call, have no `formulation_checked_at`.

Open question for the owner: should Established need 4+ Observations that each tell an Occasion, so beliefs and vague lines don't push a one-chat Pattern straight to Established? The rule kept here, as the issue wrote it, counts all supporting Observations toward the 4.

Known limit: "the same moment told twice" is one Occasion only when the Pattern step lists it in `same_occasions`. Two different occasion texts for one moment that the step doesn't flag count as two (by design: no word comparing).

## Completion

- Completed: 2026-12-11
- Commit: e64322ac (merge into main; feature commits 7ce5f29e…58ee70dd on `worktree-occasions-sliding-window`)
