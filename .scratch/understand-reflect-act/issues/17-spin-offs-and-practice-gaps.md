# 17 — Build picked spin-offs and fill the last practice gaps

Status: needs-triage
Blocked by: 02

## Parent

Issue 02 (`02-rerun-existing-knowledge.md`). Owner decisions (2026-12-06): spin-off ideas are not built in issue 02, but collected for the owner to pick later as a new issue; held-back extra links are noted for a later pass.

## Why

1. **Spin-offs.** Every fact-check in issue 02 listed new ideas found along the way. They are gathered, de-duplicated and marked for overlap in `knowledge_pipeline/batches/2026-12-06-spin-offs.md` (64 concepts, 76 practices). None is built yet.
2. **Practice gaps.** Every construct/mechanism should have at least one practice that `targets` it. Two have none at the end of issue 02:
   - `intolerance-of-uncertainty`: both planned practices (breathing-space, decentering) dropped it at fact-check (no source support). Owner (2026-12-06): accepted as a gap in issue 02; try to fill it here.
   - `personalisation`: accepted gap (owner, 2026-12-06). `items/personalisation/practice-gap-search.md` found no controlled test of a fitting practice. Keep as an exception unless something new turns up.
3. **Held-back extra links** (owner, 2026-12-06), each a new version of an approved concept: non-attachment → trying-to-control-the-uncontrollable; unconditional-self-acceptance → people-pleasing, social-comparison; akrasia → should-statements, shame-and-guilt; ideal-self → shame-and-guilt, people-pleasing.

## What to do

1. **intolerance-of-uncertainty first.** One search for a practice that fits, across psychology, philosophy and mindfulness. Leads from the spin-offs batch: P13 (sorting worries into "act now" and "what if"), P22 (test the fear, Seneca Letter 13), P12 (worry postponement), C15 (Stoic caution versus fear). If one clears: full build (research → fact-check with gates → writer → critic → lint → owner approves). If nothing clears, record that here and keep it as an accepted gap. Never keep a weak link to fill a gap.
2. **Owner picks spin-offs** from the batch file (skip rows marked ALREADY BUILT or likely skip). Build each pick with `build-item`.
3. **Held-back links:** for each, fact-check the link; if it clears, writer → critic → lint → owner approves a new version.
4. Gate: `./kp lint` on every changed item; `./kp items --gaps` lists only accepted gaps.

## Rules

- Same per-item procedure and rules as issue 02 (its HANDOFF sections).
- Research covers psychology, philosophy and mindfulness.
- A practice-gap build follows the issue 02 gap conditions: be clear what we know and don't, and go wider than one protocol.
- Spin-offs found while building go back into a batch file, never into an item.

## Acceptance criteria

- [ ] intolerance-of-uncertainty has an approved practice that targets it, or a recorded search showing none clears (then listed as an accepted gap).
- [ ] Owner's spin-off picks recorded here; each pick built and approved, or dropped with a reason.
- [ ] Each held-back link added in an approved new version, or dropped with a reason.
- [ ] `./kp lint` passes on every changed item; `./kp items --gaps` lists only accepted gaps.

## Comments

- 2026-12-06 (from issue 02 merge): issue 02 had asked Reflect to **skip** the origins step for an item with 0 origins. Main's archived issue 07 instead has Zeph **ask openly, with no route**, when no route is close. Owner chose to keep main's rule. Both never invent a cause. Revisit only if open asking misbehaves for 0-origin items (all-or-nothing-thinking has 1; mind-reading, safety-behaviours, personalisation have 0).
