# Knowledge pipeline: user manual

How to add psychology, philosophy and mindfulness knowledge to Zeph's knowledge base. The pipeline lives in `knowledge_pipeline/`.

## What you do

Three things: **pick, review, approve.** Everything else is done for you.

| After you approve… | Can Zeph use it? |
|---|---|
| Your local database | Yes, at once |
| Production | Yes, after the next deploy (merge to main, push to `production`) |

## What one item is

Each idea becomes one file, `items/<slug>/item.json`: **one complete package** with everything Zeph needs for that idea.

```
framework (e.g. CBT)
  └── knowledge_item (e.g. mind-reading)      the idea: slug, name, type
        └── knowledge_version (v1, v2, …)     its content: definition, indicators, limitations…
              └── knowledge_claim             short statements Zeph may rely on
                    └── claim_evidence        links each claim to a source
                          └── source          the paper or book (stored once, shared)
```

- **Framework:** the school of thought. Many items share one.
- **Knowledge item:** the idea itself. It never changes; it only gets new versions.
- **Knowledge version:** the item's content at one point in time. Only one is published at a time. Changing an approved item adds a new version and retires the old one. It also holds the fields of the item's type: `origins` (construct, mechanism); `reflection_questions`, `misreadings`, `not_when` (concept); `steps`, `dose`, `signs_its_working`, `obstacles`, `not_when` (practice).
- **Links:** a concept pairs with, and a practice targets, a construct or mechanism. They are written in the item's `links` block by slug, and stored between items, so they stay when an item gets a new version.
- **Claims:** belong to one version. A new version has its own claims.
- **Evidence and sources:** each claim cites one or more sources. A source used by many claims or items is stored once.

What one item adds (e.g. `mind-reading`):

| Table | Rows |
|---|---|
| `frameworks` | 0 (reuses one; a new framework is added only if needed) |
| `knowledge_items` | 1 |
| `knowledge_versions` | 1 |
| `knowledge_links` | 0 for a construct or mechanism; one per linked item for a concept or practice |
| `knowledge_claims` | about 4–8 (`mind-reading`: 8) |
| `claim_evidence` | about 1–2 per claim (`mind-reading`: 10) |
| `sources` | about 3–11, fewer if already stored (`mind-reading`: 11) |

A batch of 20 ideas is 20 of these packages.

## Before you start

1. Start the stack: `make up`.
2. Open Claude Code **inside `knowledge_pipeline/`**, so its own agents, skills and permissions are used:
   ```
   cd knowledge_pipeline
   claude
   ```

## Step by step

### 1. Pick

First, see what Users need: run **`./kp gaps`**. It reads production (read-only) and writes `gap-list.md`: each Pattern Zeph found in a User but had no knowledge item to explain. Only the Pattern's name and description, nothing else about the User. The file is git-ignored: never commit it or paste it anywhere.

Then say: **"find new items"**

You get `batches/<date>.md`: a table of proposed ideas across the three domains, each saying which gaps it would close (by theme, so no User's words go in git), with what was cut and why. The agent's reply names the exact gaps each idea closes, and the gaps it left out (e.g. a steady routine, which isn't a problem to explain). Remove any ideas you don't want.

### 2. Build and review

Say: **"build the batch"** (or **"build mind-reading"** for one).

For each item, agents research it, fact-check every claim and source, write it up and critique it. **An item whose evidence is too thin stops at the fact-check, and you're told why.** One item takes about 15–25 minutes and a fair amount of tokens.

Then you're shown each item's definition, indicators, limitations and claims with sources. Check:
- **Indicators:** would you recognise each one in a friend's message? Zeph matches people against these.
- **Overclaiming:** nothing says "causes" unless the evidence is strong.
- **Limitations:** they say when the item doesn't fit, and what Zeph should not assume.

To change something, edit `items/<slug>/item.json` yourself.

### 3. Approve

Say: **"approved"** (or "approve mind-reading, anxious-attachment").

That's your last step. The agent then:
1. publishes the items in your local database (Zeph uses them from the next message)
2. copies them into the app's seed data (`src/companion/seed/approved_knowledge/`)
3. commits and merges them

On the next deploy, production's backend loads them on start. Nobody writes to the production database by hand.

## Changing things later

| You want to… | Do this |
|---|---|
| Change an approved item | Edit `items/<slug>/item.json`, then say "approve <slug>". It becomes a new version; the old one is retired. |
| Change a framework's text | Edit `src/companion/seed/approved_knowledge/frameworks.json`, then say "approve" again (or run `./kp frameworks`). |
| Change a source's tier | Edit `.claude/skills/source-tiering/tiers.yaml`. |
| Change how items are written | Edit `.claude/skills/item-craft/SKILL.md`. It applies to every future item. |

## Commands (run from `knowledge_pipeline/`)

The agents run these for you. You only need them by hand to check something.

| Command | What it does |
|---|---|
| `./kp lint <slug>` | Checks an item |
| `./kp approve <slug> ...` | Approves items: publishes locally and readies them for production |
| `./kp load --checks` | Shows the database checks and row counts |
| `./kp load <slug>` | Loads a hidden draft locally, to try it out (never reaches production) |
| `./kp tier --audit <slug>` | Re-runs the fact-check gate |
| `./kp gaps` | Reads the gap list from production (read-only) into `gap-list.md` |
| `./kp measure [--since YYYY-MM-DD]` | Runs the measuring queries against production (read-only); default: the last 7 days |

## Is knowledge reaching Users?

About once a week, run `./kp measure`. It's free: no model calls, no evals. It prints four results, each with a "Good:" line saying what to hope for:

| Query | Baseline (6–10 Dec 2026) |
|---|---|
| Casual plans that used an item, out of those shown candidates | 1 of 75 |
| Understand, Reflect and Act plans that used an item | 5 of 24 (all Understand) |
| Gap list size | 74 |
| The 5 most recent turns that used an item, with the reply sent | read them: does the item fit, and did its point reach the reply? |

The last one shows Users' words. Read it on screen only. The queries are in `queries/`; see `README.md`.

## Good to know

- **Safe to re-run.** Approving the same content twice changes nothing; nothing is ever duplicated.
- **Seeded items** (e.g. `perfectionism`) are improved by approving a new version; the seeded one is retired.
- **Local only.** The scripts write only to the database of the folder they run in (its `.env`), and refuse anything that isn't local or is production's. The one exception is `./kp gaps` and `./kp measure`: they only read production, over `ssh zeph-deploy`, refuse any query but a single select, and run it in a read-only transaction.

## If something goes wrong

| Message | Meaning |
|---|---|
| `Refusing host ...` / `this .env is production's` | The safety check stopped a write to a non-local database. Working as intended. |
| `connection refused` | The stack isn't running. Run `make up`. |
| `Refusing: only a select ...` / `'<word>' may write` | The production safety check stopped a query that wasn't a plain select. Working as intended. |
| `The production select failed: ...` | `ssh zeph-deploy` or the query failed; the message after it says why. |
| `FAIL ... does not pass lint; nothing approved` | Fix the item (see the FAIL lines), or ask the agent to. |
| `FAIL ... version.<field> is required for a <type>` | The item was built before each type had its own fields. Ask the agent to build it again. |
| `FAIL ... links <slug>, not approved yet` | The item links one that isn't approved. Approve them together, e.g. `./kp approve body-scan rumination`. |
| An item stopped at fact-check | Its evidence was too thin. Drop it, or narrow the idea and build it again. |
