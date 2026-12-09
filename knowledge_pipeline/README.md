# Knowledge pipeline

Fills Zeph's shared knowledge base: psychology, philosophy and mindfulness ideas, each with a fact-checked set of claims and sources. Built like the Rabbit Hole pipeline: an orchestrator skill, one agent per stage, a hard fact-check gate, and scripts that check the agents' work.

**You do three things: pick, review, approve.** Everything after "approved" is automatic:
- **Local database:** the item is published at once.
- **Production:** the item is in the app's seed data. On its next deploy the backend loads it on start.

The user manual is `docs/knowledge-pipeline/user-manual.md`.

## How Zeph uses it

- **Replies:** the Casual Plan searches published versions by meaning (`embedding`) and keyword (`search_vector`). The reply draws on the definition, mechanism and claims, in Zeph's own words.
- **Formulations (Understand):** at Conversation end, Zeph matches a User's Patterns against `indicators` to offer a possible *why*. Only `construct` and `mechanism` items are used. The Formulation pins the knowledge version it used.
- **Reflect (planned):** `concept` items help a User reflect on a Formulation they recognised. Reads a construct's or mechanism's `origins`, and a concept's `reflection_questions`, `misreadings` and `not_when`.
- **Act (planned):** `practice` items give a User something to try. Reads `steps`, `dose`, `signs_its_working`, `obstacles` and `not_when`.
- **Links:** a concept `pairs_with`, and a practice `targets`, a construct or mechanism (`knowledge_links`, by item). From a Formulation's item, Zeph follows the links to the concepts and practices that fit it.

Every item has all the fields of its type and none of another's; the rules are in `.claude/skills/item-craft/SKILL.md` and `./kp lint` checks them.

## Run it

Open Claude Code **in this folder** (so `.claude/` here is used), then:

> find new items          → `find-items` writes `batches/<date>.md`
> build the batch         → `build-item` takes every item to your review
> approved                → published locally, committed, ready for production

## Layout

```
knowledge_pipeline/
├── CLAUDE.md, README.md, FLOW.md
├── kp                      run a script: ./kp <tier|lint|load|approve|items|frameworks> ...
├── batches/                proposed batches (you pick)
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
| `./kp load <slug> ...` | Loads a hidden draft into the local database with its fields and links, to try it out. Load the items it links first, or with it. Never reaches production. |
| `./kp load --checks` | Prints only the checks and counts |
| `./kp items` | Lists every item a link may name, with its type, from `items/` and the local database |
| `./kp items --gaps` | Lists each construct and mechanism with no concept or no practice linked |
| `./kp frameworks` | Syncs the frameworks into the local database (`approve` does this too) |

The scripts connect to `localhost:POSTGRES_PORT` from the repo's `.env` (5432 for the main stack, e.g. 5442 for a worktree). They refuse any other host, and a `.env` whose `COMPOSE_PROFILES` includes `prod`. The stack must be running (`make up`).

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
