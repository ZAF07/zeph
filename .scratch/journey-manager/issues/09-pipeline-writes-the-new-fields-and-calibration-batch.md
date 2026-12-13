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

## Comments

### From issue 08 (13 Dec 2026, merged as bcca2765)

What 08 built, and what this issue must match:

- **The JSON shape the app reads.** Both fields go in the item's `version` block, as lists, on any type:
  - `examples`: each `{"move", "user", "good", "bad", "why"}`, all strings.
  - `look_alike_questions`: each `{"question", "tells_apart_from"}`, both strings.
  - Leave a field out, or give `[]`, and the app reads it as empty. The database only checks that each is a list (migration 0194).
- **Lint must check every key.** The loader stores whatever the approved file holds. Reading (`typed_fields` in `src/companion/adapters/postgres/knowledge_base.py`) expects every key above. One example missing `why`, or one look-alike question missing `tells_apart_from`, makes every read of that item fail, which breaks replies wherever it is shown. So `./kp lint` should refuse a missing or empty key and a value that isn't a string, not just a missing field.
- **Don't touch the fit fields in "add to an existing item" mode.** A new version re-checks the User's Patterns (one Formulation call each, at the next Conversation end) when its `definition`, `indicators`, `applicability` or `mechanism` differs from the version before, compared exactly (`KNOWLEDGE_FIT_FIELDS`). A reordered indicator or a whitespace change counts as a change. The mode should copy those four fields byte for byte, so adding examples to all 89 items doesn't set off Formulation calls for every User.
- **Draft loads carry the fields too.** `knowledge_writer.load_item` uses the same `add_version` (`TYPED_FIELDS` in `approved_knowledge.py` now includes both), so a draft loaded for review holds them. Nothing to change there.
- **`/run` recipe that worked in 08:** edit the item's JSON in the backend container (`/app/src/companion/seed/approved_knowledge/items/<slug>.json`) and `docker restart` the backend. The start-up loader adds the next published version and retires the old one. Check it with `SELECT version, status, jsonb_array_length(examples), jsonb_array_length(look_alike_questions) FROM knowledge_versions ...`. In this issue, use the real approved files instead.
- **Field names are fixed.** The app reads `move`, `user`, `good`, `bad`, `why`, `question` and `tells_apart_from`. Renaming any of them needs a matching change in the app (models `KnowledgeExample` and `LookAlikeQuestion`), which is outside `knowledge_pipeline/`, so raise it rather than change it.
