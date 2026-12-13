# 02 — One Formulation per theme and scope

Status: ready-for-agent
Type: feature
Track: B
Blocked by: —
Grill: Q7
PRD stories: 9, 53–57

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **Scope** on the Formulation: a short text ("this group of friends, not Kris"), written by the Formulation call (and the one made at once), shown wherever the Formulation is shown to a model. Migration adds the column; old ones have none.
- **The Formulation call sees all the User's open Formulations** with plain name, hypothesis and scope, not only its Pattern's. It may answer "adds to Formulation X": code then adds the new evidence to X, may update X's wording and scope, and makes nothing new. A Formulation shown that it doesn't name stays as is. The per-Pattern limit stays.
- Same theme, different scope (friends vs girlfriend) stays separate, or one Formulation with both scopes when the cause is the same (prompt guidance, with that example).
- **Owner-run merge script** (not a migration): for one User or all, a model call groups open Formulations with the same theme and scope. `--dry-run` (default) prints each group, which one is kept and which Journeys would end, in plain words. `--apply` keeps the strongest (most supporting Observations), moves the evidence, Sets the others aside as merged and ends their Journeys. Writes only to the database it is run against; refuses production unless run on the server by the owner.

## Acceptance criteria

- [ ] A Conversation end whose new Observations match an open Formulation of another Pattern adds to it instead of making a new one (Conversation-end test)
- [ ] A genuinely different one is still made (test)
- [ ] Scope is written and shown to the Understand planner (test)
- [ ] Merge script: dry run changes nothing and lists groups; apply keeps one, moves evidence, ends the others' Journeys (test)
- [ ] Formulation prompt reloaded with `reload_prompt_unless_edited`; docs updated
- [ ] `/run` with `make db-copy`: the dry run on the copied owner data groups the friends Formulations; paste its output under Comments for the owner
