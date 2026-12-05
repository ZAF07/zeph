---
name: find-items
description: Propose the next batch of knowledge items for Zeph's knowledge base, spread across psychology, philosophy and mindfulness, checked against what is already in items/ and the database. Writes batches/<date>.md for the owner to pick from. Use when the user says "find new items", "propose a batch" or "what should we add next".
---

# Find items

Propose ideas worth adding. **The owner picks; you never start building.**

## What makes a good item

Zeph uses an item by its type (see item-craft): `construct` and `mechanism` to understand *what* a person is like and *why* (Formulations), `concept` to help them reflect on what it means to them, and `practice` to help them act. A good item:

- shows up in **ordinary lives** (work, friends, family, partners, health, money), not only in therapy
- can be spotted from **what people say or do**, so it can carry 3+ everyday indicators
- has **real evidence or a real tradition** behind it: a research literature, or a primary philosophical or contemplative text
- is **not a diagnosis** (no disorders, no syndromes)
- is **distinct** from items already there; or, for a seeded item, the improvement is worth a new version

Aim for a mix of types: what people are like (`construct`), why (`mechanism`), lenses to reflect with (`concept`), and things they can try (`practice`). A philosophical idea that holds both a "why" and a lens is proposed as two rows: a `mechanism` and a `concept` (see item-craft).

## Method

1. List what exists:
   - `ls items/`
   - the 10 seeded slugs: `perfectionism`, `experiential-avoidance`, `people-pleasing`, `rumination`, `self-compassion`, `values-clarification`, `procrastination-as-mood-repair`, `catastrophising`, `dichotomy-of-control`, `decentering`
   - for a database view: `./kp load --checks` shows the counts
2. Brainstorm about twice the batch size across the three domains, then cut:
   - overlaps
   - anything with thin evidence (one quick search: is there a review, or a primary text?)
   - anything only a clinician would see
3. For each survivor, name its framework from `../src/companion/seed/approved_knowledge/frameworks.json`. If none fits, propose a new framework (slug, name, domain, description, purpose, limitations) for the owner to approve; once approved, add it to `../src/companion/seed/approved_knowledge/frameworks.json`.

## Output: `batches/<YYYY-MM-DD>-<name>.md`

```
# Batch: <name> (<date>)

| slug | name | type | framework | domain | why it earns a place |
|---|---|---|---|---|---|

## New frameworks needed
<blocks, or "none">

## Cut, and why
- <idea>: <reason>
```

Then tell the owner to pick, and to run `build-item` on the batch.
