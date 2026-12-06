# 15 — A Formulation made at once joins a Pattern when one forms

Status: ready-for-agent
Track: B
Blocked by: —

## Parent

`archive/10-act-tier-direct-ask.md` ("It joins a Pattern later when one forms"; see its Comments, "Notes for later issues"). `../GRILL.md`: D3, D4.

## What to build

A Formulation **made at once** (CONTEXT.md, Formulation) is tied to one Observation with no Pattern, so the Formulation step never updates it: it stays as first written however much the User later says.

When the Pattern step links that Observation to a Pattern as supporting evidence (a new Pattern, or an existing one), the Formulation joins that Pattern: it gets the Pattern, keeps its Observation, and from the next Formulation step on it is updated like any other (its new Observations assessed, its status set from its evidence). Its status, `shared_at` and reactions are kept, so it stays told (Exploring) and its "this is me" rule is unchanged.

Rules to settle and test:
- Only a supporting link joins it; a contradicting or unclear one doesn't.
- If the Pattern already has the most open Formulations (`formulations_open_per_pattern`), the Admin-set rule decides (a stronger one replaces the weakest Hypothesised one); one already told is never deleted.
- A Formulation whose Observation supports two Patterns joins the first linked.
- Deleting the Pattern then deletes it, as for any Pattern's Formulation.

## Acceptance criteria

- [ ] Webhook test: an Act Tier User's Formulation made at once → a later Conversation's Pattern step links its Observation as supporting a Pattern → the Formulation has that Pattern and keeps its Observation, status and `shared_at` → at the next Conversation end with new Observations on that Pattern, the Formulation step updates it
- [ ] Plain-rule tests for the cases above (supporting only, the per-Pattern limit, two Patterns)
- [ ] `/run`: database rows before and after showing the Formulation joining the Pattern and then being updated
- [ ] CONTEXT.md (Formulation) and `docs/message-pipeline/README.md` (c2. Patterns, c3. Formulations) updated
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest` pass

## Notes

- Code pointers: `PatternKeeper` in `core/patterns.py` (where links are saved), `list_work` in `core/formulation_rules.py` (only Formulations with a Pattern are worked on), `admit` and `has_room` for the limits.
- Words kept at once already count as their Conversation's own Observations at Conversation end (issue 10), so they can be linked to Patterns like any other.

## Comments
