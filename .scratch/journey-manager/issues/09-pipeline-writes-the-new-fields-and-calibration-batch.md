# 09 — The pipeline writes examples and look-alike questions; calibration batch

Status: ready-for-agent
Type: feature
Track: C
Blocked by: 08
Grill: Q10, Q11, Q12, Q13
PRD stories: 61, 62, 64, 65

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Work only in `knowledge_pipeline/` (open Claude Code there; read its `CLAUDE.md`, `README.md`, `FLOW.md`).

- **`item-craft` rules** for both fields:
  - Examples: 3 per item, each on a different Understand Move (Explain, Reframe, Challenge, Observe, Synthesise, Ask) and a different situation; a short User line in everyday words; a good reply that teaches the "why" plainly, never names the idea unasked, never breaks a limitation, and asks about their life only if it helps; a bad reply showing a real failure (labelling, lecturing, pinning, asking what they already said); one line of why. A practice's examples only explain, never "try this". No new facts.
  - Look-alike questions: 2–4, each from the item's limitations ("often confused with…", "not the same as…"), an open question about the User's life that tells the two apart, naming what it tells apart from.
- **`item-writer`** writes them; **`item-critic`** checks them against the rules and the item's limitations. The fact-checker is unchanged; the critic flags any example that states a fact.
- **`lint` / `item_rules`** require both fields on every type; templates (`item.example.json`, `type-fields.example.json`) show them.
- **`build-item` "add to an existing item" mode:** adds the two fields to an approved item without new research, sources or fact-checks, shows the owner only the new fields, side by side, and on approval writes the item so the loader publishes a new version.
- **Calibration batch:** Avoidant attachment, Rejection sensitivity, "Should" statements, Mind-reading (the owner's 11–12 Dec friends chat), Dichotomy of control (concept), Self-compassion (practice). The owner reads every example; each note becomes an `item-craft` rule and those items are rewritten until approved.

## Acceptance criteria

- [ ] `./kp lint` refuses an item missing either field, and passes the calibration items (`tests/knowledge_pipeline/`)
- [ ] The "add to an existing item" mode makes no Crossref call and leaves sources and claims unchanged
- [ ] Owner's calibration notes and the `item-craft` rules they became listed under Comments
- [ ] The 6 calibration items approved by the owner
- [ ] `/run`: the approved items load in the worktree as new published versions with both fields (08's loader)
