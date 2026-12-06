# 02 — Re-run existing knowledge with the new fields (release gate)

Status: ready-for-human
Track: owner (with a pipeline agent)
Blocked by: 01

## Parent

`../PRD.md`: "Knowledge pipeline", Further Notes; user stories 98–100. `../GRILL.md`: D5 (split rule), D15, D23, D28 (origins from any domain).

## Why

The release must ship with the new fields **filled** for the knowledge already in dev and production, not empty columns. Reflect and Act have nothing to read otherwise.

## What to do

Run in `knowledge_pipeline/` (a Claude Code session opened in that folder), after 01 is merged.

1. **Split review.** For each `concept` item, decide whether it holds a causal "why" to split out as a new `mechanism` item, or should be retyped. Starting list: `bad-faith` (retype), `second-arrow`, `kinds-of-desire`, `non-attachment`, `dichotomy-of-control` (seeded). The owner decides each; record it below. An item's type is on `knowledge_items`, so retyping is a data change the owner decides how to make.
2. **Links.** For every construct and mechanism, at least one linked concept (`pairs_with`) and one linked practice (`targets`). Where none exists, `find-items` proposes new items.
   - **Any domain, every item (D28).** Any field of any item may rest on philosophy or contemplative texts, not only psychology. Such a claim is worded as a proposal ("X proposed…; Y reads it as…"), never as proof. Add this rule, with a good/bad example, to item-craft (once, for all fields), and a matching line to item-critic's checklist.
   - **A finding that does two jobs is split (D5, D28).** For every item: a way of seeing found while researching a construct or mechanism becomes a concept item that `pairs_with` it; something to try becomes a practice item that `targets` it. `find-items` proposes them. (Example: `personalisation`'s Nietzsche origin also gives the lens "not every hurt is a verdict on you".)
3. **Re-run** every existing item through `build-item` so it gets a new version with its per-type fields and links. Owner reviews and approves each (`./kp approve`).
4. **Gate:** every published item has every field its type requires; every link resolves. `./kp lint` clean on all items.

## Acceptance criteria

- [ ] Split decisions recorded for every concept item
- [ ] Every published item has a new version with its type's fields filled to the minimum depth (`./kp lint` output)
- [ ] Every construct and mechanism has at least one `pairs_with` concept and one `targets` practice
- [ ] Across all items, every claim from a philosophical or contemplative source says who proposed it and is worded as a proposal, not proof; every lens or practice found inside another item's research has its own linked item (item-critic checklist ticked)
- [ ] Approved knowledge loads into a fresh worktree database with no errors, and old versions are retired (Formulations keep their pinned version)

## Notes

- Releasing issues 07, 09 and 10 to production waits for this gate.
- Agents 07 and 09 can test against a few items approved early.

## Comments

### Prompts: build on prod's text (owner, 6 Dec 2026)

Before changing any prompt, start from the prompt as it is on prod, plus the changes of the migrations prod hasn't run yet. Prod is at migration 0137 (checked 6 Dec 2026, read-only), so 0138 to 0145 (and anything merged after) haven't run there.

- **Prompts an Admin edited on prod:** `persona`, `persona_outlook`, `response_prompt`, `understanding_prompt`. Copies (read-only, 6 Dec 2026) are in `../prod-prompt-copies/`. The seed differs from them, so change prod's text, not the seed's. A reload migration (`reload_prompt_unless_edited`) keeps prod's edit, so also write hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, with paste spots that exist in prod's text, or bring the seed in line with prod's text first.
- **Prompts on prod still at an old seed:** `reply_plan_prompt` (0139 reloads it), `memory_processing_prompt` and `life_thread_keeping_prompt` (0139), `curiosity_keeping_prompt` (0141). On deploy the unrun migrations reload them, so the current seed (which already has those migrations' changes: Life Map, purpose, Journeys, Follow-ups) is what prod will have. Build on the current seed, and use its hash as the previous seed hash in your migration.
- **Prompts on prod that equal the seed:** all the others. Build on the seed.
- Re-check on the day: `ssh zeph-deploy` read-only, `alembic_version` and each prompt's hash (see the guide, "Before a deploy"). Copy a prompt again if it was edited since.
