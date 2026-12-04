# Knowledge pipeline

Fills Zeph's shared knowledge base: psychology, philosophy and mindfulness ideas, each with a fact-checked set of claims and sources. Built like the Rabbit Hole pipeline: an orchestrator skill, one agent per stage, a hard fact-check gate, and scripts that check the agents' work.

**Output is JSON first.** Each idea becomes `items/<slug>/item.json` for you to review. Only what you approve is loaded into the local database, as a `draft`. Publishing is a separate step you ask for.

## How Zeph uses it

- **Replies:** the Reply Plan searches published versions by meaning (`embedding`) and keyword (`search_vector`). The reply draws on the definition, mechanism and claims, in Zeph's own words.
- **Formulations:** at Conversation end, Zeph matches a User's Patterns against `indicators` to offer a possible *why*. The Formulation pins the knowledge version it used.

## Run it

Open Claude Code **in this folder** (so `.claude/` here is used), then:

> find new items                     → `find-items` writes `batches/<date>.md`
> build the first batch              → `build-item` runs every item to your review
> build mind-reading                 → one item
> load mind-reading, anxious-attachment   → after you approve
> publish mind-reading               → when you're ready

## Layout

```
knowledge_pipeline/
├── CLAUDE.md, README.md, FLOW.md
├── kp                      run a script: ./kp <tier|lint|frameworks|load|publish> ...
├── frameworks.json         every framework; items copy their block from here
├── batches/                proposed batches (you pick)
├── items/<slug>/           brief.md, research.md, fact-check.md, item.json, critique.md
├── templates/              item.example.json and fact-check.example.md: the exact shapes
├── scripts/                the Python behind kp (tested in tests/knowledge_pipeline/)
└── .claude/
    ├── agents/             researcher, fact-checker, item-writer, item-critic
    └── skills/             build-item, find-items, source-tiering (+ tiers.yaml), item-craft
```

## Scripts

| Command | What it does |
|---|---|
| `./kp tier <url> ...` | Looks up a source's tier in `tiers.yaml` |
| `./kp tier --dois <slug>` | Checks each DOI in the ledger with Crossref: real, right title, not retracted |
| `./kp tier --audit <slug>` | The fact-check gate: exits 1 on any FAIL |
| `./kp lint <slug> ...` | Checks `item.json` against the note's field rules, the ledger, `frameworks.json` and Crossref (`--offline` skips Crossref) |
| `./kp load <slug> ...` | Lints, embeds (fastembed `BAAI/bge-small-en-v1.5`), writes each item as a `draft` in one transaction, then prints the checks and counts |
| `./kp load --checks` | Prints only the checks and counts |
| `./kp frameworks` | Adds missing frameworks and gives existing ones (seeded too) the description, purpose and limitations in `frameworks.json` |
| `./kp publish <slug> ... --reviewer "<name>"` | Retires the old published version, then publishes the draft |

`load` and `publish` connect to `localhost:POSTGRES_PORT` from the repo's `.env` (5432 for the main stack, e.g. 5442 for a worktree). They refuse any other host, and a `.env` whose `COMPOSE_PROFILES` includes `prod`. The stack must be running (`make up`).

## Safe to re-run

- Frameworks and items are found by slug, sources by DOI (else URL). Nothing is added twice, and existing rows are never edited (except framework text, by `./kp frameworks`).
- Loading the same `item.json` again adds nothing. Loading a changed one replaces its own earlier draft.
- A seeded item gets a new version; its published version is untouched until you publish.
