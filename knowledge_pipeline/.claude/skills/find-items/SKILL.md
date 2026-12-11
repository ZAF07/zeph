---
name: find-items
description: Propose the next batch of knowledge items for Zeph's knowledge base, spread across psychology, philosophy and mindfulness, checked against what is already in items/ and the database, led by the gap list of real Patterns no item fits (gap-list.md), with the links each would have and the link gaps it fills. Writes batches/<date>.md for the owner to pick from. Use when the user says "find new items", "propose a batch" or "what should we add next".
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

Aim for a mix of types: what people are like (`construct`), why (`mechanism`), lenses to reflect with (`concept`), and things they can try (`practice`). A philosophical idea that holds both a "why" and a lens is proposed as two rows: a `mechanism` and a `concept` (see item-craft). Also check every `fact-check.md` and `research.md` for "Spin-off candidates": a lens is proposed as a `concept` row that `pairs_with` the items it came from, something to try as a `practice` row that `targets` them (item-craft, "Spin-offs").

## Method

1. List what exists:
   - `ls items/`
   - the 10 seeded slugs: `perfectionism`, `experiential-avoidance`, `people-pleasing`, `rumination`, `self-compassion`, `values-clarification`, `procrastination-as-mood-repair`, `catastrophising`, `dichotomy-of-control`, `decentering`
   - `./kp items` lists every slug with its type, from `items/` and the local database together
2. **Read the gap list, if `gap-list.md` exists** (written by `./kp gaps`; git-ignored). Each line is a real User's Pattern that the Formulation step found no fitting item for: a name and a description, nothing else. It is the best signal of what to build next. Lines marked "(from a Lead)" come first in the file: propose items for those gaps first.
   - Group gaps that one idea would explain (e.g. "Turning shortfalls into verdicts on themselves" and "Asking for a verdict before starting" may share one mechanism).
   - Leave out gaps that aren't problems to explain, with a short reason: routines, plain preferences, facts of someone's life (e.g. "Anchored by routine tasks": a steady habit, not something to understand or change).
   - Check each group against existing items first: if one already fits, say so (it may need better `indicators`, not a new item).
   - Build the batch mostly from the groups. Each proposed row says which gaps it would close; mark "(partly)" when it explains only part of a gap.
   - **Gap text never goes in a committed file.** `batches/` is in git, so in the batch file describe a group by a general theme in your own words and a count (e.g. "harsh self-judgment after a shortfall, 3 gaps"), never a gap's name or description. A theme names the kind of problem in the field's words, not the User's situation: "self-worth tied to results", not "feels worthless after missing the gym". Name the exact gaps each row closes in your reply to the owner, which stays out of git.
3. Brainstorm about twice the batch size across the three domains (gap groups first), then cut:
   - overlaps
   - anything with thin evidence (one quick search: is there a review, or a primary text?)
   - anything only a clinician would see
4. **Find the link gaps.** Every construct and mechanism should have at least one concept that `pairs_with` it and one practice that `targets` it, so a person who recognises it has somewhere to go next. List the gaps (from `items/` and the local database together):

   ```bash
   ./kp items --gaps
   ```

   Prefer ideas that fill a gap. Put the full list of gaps in the batch file.
5. **Propose links with each item** (rules: item-craft, "Links"). For a concept, name the existing constructs and mechanisms it would pair with; for a practice, the ones it would target; for a new construct or mechanism, name an existing or proposed concept and practice for it, or say it opens a gap.
6. For each survivor, name its framework from `../src/companion/seed/approved_knowledge/frameworks.json`. If none fits, propose a new framework (slug, name, domain, description, purpose, limitations) for the owner to approve; once approved, add it to `../src/companion/seed/approved_knowledge/frameworks.json`.

## Output: `batches/<YYYY-MM-DD>-<name>.md`

```
# Batch: <name> (<date>)

| slug | name | type | framework | domain | links (pairs_with / targets, by slug) | gaps it closes (theme, count) | why it earns a place |
|---|---|---|---|---|---|---|---|

## Gap list
<"read <date>, <N> gaps", then three lists, each theme with a count: closed by a row above; already fit an existing item (by slug: its indicators may need work); left out and why (e.g. "routines: not a problem to explain, 4 gaps"). Or "no gap-list.md: run ./kp gaps">

## Link gaps
<each construct or mechanism with no concept or no practice, and which row above fills it; or "none">

## New frameworks needed
<blocks, or "none">

## Cut, and why
- <idea>: <reason>
```

Then, in your reply (not the file), list for each row the exact gaps it would close and the gaps left out with a short reason. Tell the owner to pick, and to run `build-item` on the batch.
