# Knowledge pipeline

Fills Zeph's shared knowledge base: psychology, philosophy and mindfulness ideas, each with a fact-checked set of claims and sources. Built like the Rabbit Hole pipeline: an orchestrator skill, one agent per stage, a hard fact-check gate, and scripts that check the agents' work.

**You do three things: pick, review, approve.** Everything after "approved" is automatic:
- **Local database:** the item is published at once.
- **Production:** the item is in the app's seed data. On its next deploy the backend loads it on start.

The user manual is `docs/knowledge-pipeline/user-manual.md`.

## How Zeph uses it

- **Replies:** the Casual Plan searches published versions by meaning (`embedding`) and keyword (`search_vector`) and may pick some. The reply draws on the definition, mechanism and claims, in Zeph's own words. Today this rarely happens: 1 of 75 Casual plans shown candidates used one (6–10 Dec 2026). The knowledge-steering work (`.scratch/knowledge-steering/`) changes this.
- **Formulations (Understand):** at Conversation end, Zeph matches a User's Patterns against `indicators` to offer a possible *why*. Only `construct` and `mechanism` items are used. The Formulation pins the knowledge version it used. A checked Pattern with no fitting item goes on the gap list (below). When new knowledge is published, old Patterns are checked again, 3 per Conversation end.
- **Understand Journey steps:** the stage planner may pick the Formulation's item; 5 of 24 Understand plans used one (to 10 Dec 2026).
- **Reflect (planned):** `concept` items help a User reflect on a Formulation they recognised. Reads a construct's or mechanism's `origins`, and a concept's `reflection_questions`, `misreadings` and `not_when`.
- **Act (planned):** `practice` items give a User something to try. Reads `steps`, `dose`, `signs_its_working`, `obstacles` and `not_when`.
- **Links:** a concept `pairs_with`, and a practice `targets`, a construct or mechanism (`knowledge_links`, by item). From a Formulation's item, Zeph follows the links to the concepts and practices that fit it.

Every item has all the fields of its type and none of another's, plus `examples` and `look_alike_questions` on every type (read only by the Understand Stage Planner); the rules are in `.claude/skills/item-craft/SKILL.md` and `./kp lint` checks them.

## Gap list

`./kp gaps` lists each Pattern the Formulation step checked and found no fitting item for (checked, no Formulation, not faded). It writes the Pattern's name and description only, never a User id, quote or anything else, to `gap-list.md` (git-ignored). A gap whose Pattern was made from a Lead (a moment Zeph went after until it found a second Occasion) is listed first and marked "(from a Lead)": close those first. `find-items` reads it and proposes items that would close those gaps; the owner still picks. Gaps that aren't problems to explain (e.g. a steady routine) are left out with a reason. Batch files are committed, so they name gaps only by theme; the exact gaps go in the agent's reply.

## Measuring

`./kp measure [--since YYYY-MM-DD]` runs the saved queries in `queries/` against production, read-only, and prints each with what "good" looks like. Each file starts with a title line and a `Good:` line.

| Query | Counts | Baseline (6–10 Dec 2026) |
|---|---|---|
| `1_casual_plans_that_used_an_item.sql` | Casual plans that used an item, out of Casual Planner calls shown candidates (its prompt lists a `[1] Name (type)` entry; failed calls left out), since `--since` | 1 of 75 |
| `2_stage_plans_that_used_an_item.sql` | Understand, Reflect and Act stage plans that used an item, by the stage of the plan's step (not the Journey's stage now), since `--since` | 5 of 24 |
| `3_gap_list_size.sql` | the gap list's size | 74 |
| `4_recent_turns_that_used_an_item.sql` | the 5 most recent turns that used an item: the picked entry names and the planner's knowledge point next to the reply sent | read them |

- Query 1 matches the Casual Planner's knowledge entry line. If that line's format changes, `tests/knowledge_pipeline/test_measure.py` fails; update the query with it.
- Query 4 shows the Casual Planner's knowledge point (from issue 01; empty on plans made before it). Stage plans show none until their planners write one (knowledge-steering issues 04–06): add it then.
- Query 4 shows Users' words: read on screen only.

`gaps` and `measure` are the only commands that touch production. They run over `ssh zeph-deploy`, refuse anything but one select (no second statement, no writing word, no server function with side effects such as `pg_terminate_backend` or `set_config`, no psql backslash command) and run in a read-only transaction. Every other script keeps the local-only guard.

## Run it

Open Claude Code **in this folder** (so `.claude/` here is used), then:

> ./kp gaps               → `gap-list.md`: Patterns no item fits (read-only, from production)
> find new items          → `find-items` writes `batches/<date>.md`, led by the gap list
> build the batch         → `build-item` takes every item to your review
> approved                → published locally, committed, ready for production

## Layout

```
knowledge_pipeline/
├── CLAUDE.md, README.md, FLOW.md
├── kp                      run a script: ./kp <tier|lint|added|load|approve|items|frameworks|gaps|measure> ...
├── batches/                proposed batches (you pick)
├── queries/                read-only measuring queries for `./kp measure`
├── gap-list.md             git-ignored; written by `./kp gaps`
├── items/<slug>/           brief.md, research.md, fact-check.md, item.json, critique.md
├── templates/              item.example.json, type-fields.example.json and fact-check.example.md: the exact shapes
├── scripts/                the Python behind kp (tested in tests/knowledge_pipeline/)
└── .claude/
    ├── agents/             researcher, fact-checker, item-writer, item-critic
    └── skills/             build-item, find-items, source-tiering (+ tiers.yaml), item-craft

src/companion/seed/approved_knowledge/   the app's copy, loaded on every start
├── frameworks.json         every framework; items copy their block from here
└── items/<slug>.json       approved items, with who approved them and when
```

## Scripts

| Command | What it does |
|---|---|
| `./kp tier <url> ...` | Looks up a source's tier in `tiers.yaml` |
| `./kp tier --dois <slug>` | Checks each DOI in the ledger with Crossref: real, right title, not retracted |
| `./kp tier --audit <slug>` | The fact-check gate: exits 1 on any FAIL |
| `./kp lint <slug> ...` | Checks `item.json` against the note's field rules, the per-type fields and their minimum depth, the links (each slug in `items/` or the local database), the ledger, the frameworks and Crossref (`--offline` skips Crossref) |
| `./kp approve <slug> ... [--by owner]` | Lints, checks every linked item is approved too, records the approval, copies the item into the app's seed data, publishes everything approved in the local database with its links, prints the checks |
| `./kp added <slug> ...` | "Add to an existing item" mode: lints without Crossref, fails if anything but `examples` and `look_alike_questions` differs from the approved file, and prints the two fields for the owner, good and bad replies side by side |
| `./kp load <slug> ...` | Loads a hidden draft into the local database with its fields and links, to try it out. Load the items it links first, or with it. Never reaches production. |
| `./kp load --checks` | Prints only the checks and counts |
| `./kp items` | Lists every item a link may name, with its type, from `items/` and the local database |
| `./kp items --gaps` | Lists each construct and mechanism with no concept or no practice linked |
| `./kp frameworks` | Syncs the frameworks into the local database (`approve` does this too) |
| `./kp gaps` | Reads the gap list from production, read-only, into `gap-list.md` |
| `./kp measure [--since YYYY-MM-DD]` | Runs `queries/*.sql` against production, read-only (default: the last 7 days) |

The scripts connect to `localhost:POSTGRES_PORT` from the repo's `.env` (5432 for the main stack, e.g. 5442 for a worktree). They refuse any other host, and a `.env` whose `COMPOSE_PROFILES` includes `prod`. The stack must be running (`make up`). `gaps` and `measure` are the read-only exception (see "Measuring").

## How production gets it

The backend's `prestart` runs `load_approved_knowledge` on every start, in every environment. It syncs the frameworks, then publishes each approved item it doesn't have yet:
- one transaction per item
- the old version retired first
- `reviewed_by` and `reviewed_at` taken from the approval
- then each item's links, so two new items can link whatever their order
- a link to an item that doesn't exist stops the load before anything is written (`./kp approve` refuses such a link first)
- an advisory lock, so several backends starting at once are safe

Merging to main and pushing to `production` is the whole deploy. No one writes to the production database by hand.

## Safe to re-run

- Frameworks and items are found by slug, sources by DOI (else URL). Nothing is added twice.
- Each version stores a fingerprint of its content, so the same content is never loaded twice. A changed approved item becomes a new published version, and the old one is retired.
- A seeded item (e.g. `perfectionism`) gets a new version, and the seeded one is retired.
