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
   - **Origins from any domain (D28).** An origin may come from philosophy or contemplative texts, not only psychology. Its `finding` claim is worded as a proposal ("Nietzsche proposed…; X and Y read it as…"), never as proof. Add this rule, with a good/bad example, to item-craft's `origins` section, and a matching line to item-critic's checklist.
   - **An origin that also gives a lens is split (D5, D28).** When the origins research turns up a way of seeing (e.g. "not every hurt is a verdict on you"), `find-items` proposes a concept item that `pairs_with` the construct or mechanism.
3. **Re-run** every existing item through `build-item` so it gets a new version with its per-type fields and links. Owner reviews and approves each (`./kp approve`).
4. **Gate:** every published item has every field its type requires; every link resolves. `./kp lint` clean on all items.

## Acceptance criteria

- [ ] Split decisions recorded for every concept item
- [ ] Every published item has a new version with its type's fields filled to the minimum depth (`./kp lint` output)
- [ ] Every construct and mechanism has at least one `pairs_with` concept and one `targets` practice
- [ ] Every origin's claim says who proposed it and is worded as a proposal, not proof; origins that carried a lens have a paired concept item (item-critic checklist ticked)
- [ ] Approved knowledge loads into a fresh worktree database with no errors, and old versions are retired (Formulations keep their pinned version)

## Notes

- Releasing issues 07, 09 and 10 to production waits for this gate.
- Agents 07 and 09 can test against a few items approved early.

## Comments
