---
name: build-item
description: End-to-end pipeline to turn one idea (or a batch from batches/) into a fact-checked knowledge item JSON for Zeph, and, when the owner approves, publish it in the local database and ready it for production. Use when the user says "build <item>", "run the batch", "make a knowledge item about X", "approved", or "approve <slug>".
---

# Build item

Orchestrate the pipeline for one item, or for each item in a batch. You are the director. You delegate each stage to its agent, hold the gates and run the scripts. You do not do any stage's work yourself.

Everything is a file under `items/<slug>/`, so the pipeline can resume and any stage can be run alone.

## Setup (once per item)

1. Find the item in the batch file (`batches/*.md`), or take it from the user: slug, name, type, framework (a slug in `frameworks.json`), and why.
2. Create `items/<slug>/brief.md` with those fields. If `items/<slug>/` already exists, read it and resume from the first missing file.
3. If the slug is one of the 10 seeded items, say so. Loading it adds a new version; the seeded one stays as it is.

## The stages

| # | Stage | Runs | Writes | Gate |
|---|---|---|---|---|
| 1 | Research | `researcher` | `research.md` | — |
| 2 | Fact-check | `fact-checker` | `fact-check.md` | **HARD**: `./kp tier --audit <slug>` and `./kp tier --dois <slug>` exit 0 |
| 3 | Write | `item-writer` | `item.json` | — |
| 4 | Critique | `item-critic` | `critique.md` | loops to 3 (max 3 rounds) |
| 5 | Lint | you | — | **HARD**: `./kp lint <slug>` exits 0 |
| 6 | Owner review | the owner | edits `item.json` | **OWNER APPROVES** |
| 7 | Approve | you, as soon as the owner approves | local database + app seed data | `./kp approve <slug> ...` exits 0 |
| 8 | Commit | you | git | the approved files are committed |

Delegate each agent stage with the Agent tool, giving the exact folder `items/<slug>/`. Items in a batch are independent: run up to 4 at a time through stages 1–5, then bring them to the owner together.

## The gates

**Stage 2: fact-check (hard).** Run both commands yourself; don't trust the agent's report. If they fail, send the failures back to the fact-checker, once. If the fact-checker says the evidence is too thin, STOP that item and tell the owner why. Never push a thin item forward.

**Stage 4: critique loop.** On `REVISE`, hand `critique.md` back to the item-writer, then critique again. On `BLOCKED`, stop and tell the owner what's missing upstream. After 3 rounds without PASS, stop and escalate.

**Stage 5: lint (hard).** Run `./kp lint <slug>` yourself. It must exit 0.

**Stage 6: owner review.** For each item, show:
- the definition
- the indicators
- the limitations
- the claims, each with its epistemic status and sources
- every per-type field of the item's type, in full (item-craft, "Per-type fields")
- the links: each linked slug with one line on why it fits
- the tier spread
- any WARNs from the audit or lint

Tell the owner they can **edit `items/<slug>/item.json` directly** rather than describe changes. After an edit, run `./kp lint <slug>` again.

**The owner's approval is the last thing they do.** When they say "approved" (all, or named items), do stages 7 and 8 at once, without asking anything else.

**Stage 7: approve.** Run `./kp approve <slug> ...`. It:
- lints again (nothing is approved if any item fails)
- checks every item it links is approved already or in the same command; if it stops on this, approve the linked items together with it
- records the approval (`approved_by: owner`, the time) in `item.json`
- copies it to `../src/companion/seed/approved_knowledge/items/<slug>.json`, the app's seed data
- publishes it in the local database, with the same loader the backend runs on every start (frameworks synced, old version retired first)
- prints the checks and counts per table

Report the output as it is. Re-approving unchanged items changes nothing.

**Stage 8: commit.** Commit the item folders and the approved files on your branch, then follow the repo's git workflow (rebase, checks, push, merge). **Production gets the items on its next deploy**: the backend loads approved knowledge on start. Never write to production yourself.

`./kp load <slug>` (a hidden draft in the local database) is only for trying an item out before approval. It never reaches production.

## Add to an existing item (examples and look-alike questions)

Use this when the owner asks to add examples and look-alike questions to items that are **approved already** (their file is in `../src/companion/seed/approved_knowledge/items/`). No research, sources or fact-checks: the claims and sources stay as they are, so nothing calls Crossref.

| # | Stage | Runs | Writes | Gate |
|---|---|---|---|---|
| A1 | Write | `item-writer`, told **add mode** | the two fields in `item.json` | — |
| A2 | Critique | `item-critic`, told **add mode** (checks 22 and 23 only) | `critique.md` | loops to A1 (max 3 rounds) |
| A3 | Check | you | — | **HARD**: `./kp added <slug> ...` exits 0 |
| A4 | Owner review | the owner | edits `item.json` | **OWNER APPROVES** |
| A5 | Approve and commit | you | local database + app seed data, git | as stages 7 and 8 |

- Run up to 4 items at a time through A1–A3.
- **A3:** `./kp added` lints without Crossref and fails if anything but `version.examples` and `version.look_alike_questions` differs from the approved file, down to whitespace or the order of a list. A changed definition, indicator, applicability or mechanism would make every User's Patterns be checked again.
- **A4: show the owner only the new fields**, as `./kp added` prints them: one table per item with each example's Move, User line, good and bad reply side by side and the why, then its look-alike questions. Don't show the rest of the item.
- **A5:** `./kp approve <slug> ...` as in stage 7. The approved file changes, so the loader publishes a new version and retires the old one.

## Rules

- **Local database only.** `kp` refuses anything else. Never try to get around it. Never point it at production.
- **Never create, alter or drop tables, columns or enums.** If a table is missing, stop and say so.
- **Never edit or delete seeded rows**, except framework text. Improve a seeded item by loading a new version. Frameworks live in `../src/companion/seed/approved_knowledge/frameworks.json`; `./kp approve` syncs them.
- **English only. No diagnoses.**

## When finished

A table, one row per item: slug, stage reached, claims, indicators, audit, lint, approved (yes/no). Then anything that needs the owner (thin items, tiers to add to `tiers.yaml`, frameworks to add to `frameworks.json`).
