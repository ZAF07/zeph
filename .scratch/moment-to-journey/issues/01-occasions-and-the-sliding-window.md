# 01 — Occasions and the sliding window

Status: ready-for-agent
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

- [ ] Each new Observation has an `occasion` or none; migration with its own test; old rows stay empty
- [ ] Two Observations from separate Occasions in **one** Conversation start an Emerging Pattern (World test)
- [ ] The same occasion told twice doesn't start a Pattern; a belief plus one moment doesn't either
- [ ] Old Observations with no occasion count one per Conversation (the existing two-Conversation test still passes)
- [ ] Established needs 4+ Observations from 2+ Occasions; the "at the gate" wording case counts as one
- [ ] A User with 5+ open Formulations gets a new one at the next Conversation end
- [ ] A Pattern with no Formulation check run is not marked checked
- [ ] A Faded Pattern's unstarted Journey is never picked as the Due Journey
- [ ] Rule tests (seam 2): Occasion counting (two people, same person twice, same moment twice, vague, belief, old per Conversation); the Due Journey pick skipping Faded
- [ ] Observation Eval cases for Occasions added (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps if prod's copies are edited
- [ ] CONTEXT.md: Pattern and Observation entries updated; Occasion entry marked built; issue 13 updated (part 2 done)
- [ ] `/run`: a chat telling two separate let-down moments ends with an Emerging Pattern; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately
