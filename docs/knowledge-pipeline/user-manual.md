# Knowledge pipeline: user manual

How to add psychology, philosophy and mindfulness knowledge to Zeph's knowledge base. The pipeline lives in `knowledge_pipeline/`.

## What it does

For each idea (e.g. `mind-reading`), agents research it, fact-check every claim, and write it up as `knowledge_pipeline/items/<slug>/item.json`. **You review the JSON.** Then a script loads it into the database as a hidden draft, and you publish it when you're ready.

| State | Where | Can Zeph use it? |
|---|---|---|
| `item.json` | a file | No |
| Loaded (`draft`) | database | No, drafts are hidden |
| Published | database | Yes, from the next message |

## Before you start

1. Start the stack: `make up`. The pipeline writes to **your local database only**. It refuses any other host, and refuses a production `.env`.
2. Open Claude Code **inside `knowledge_pipeline/`**, so its own agents, skills and permissions are used:
   ```
   cd knowledge_pipeline
   claude
   ```

## Step by step

### 1. Pick ideas

Say: **"find new items"**

You get `batches/<date>.md`: a table of proposed ideas across the three domains, with what was cut and why. Remove any you don't want. Nothing is built yet.

### 2. Build them

Say: **"build the batch"**, or **"build mind-reading"** for one.

For each item, these run on their own:

| Stage | What happens | File |
|---|---|---|
| Research | Finds papers, books and primary texts | `research.md` |
| Fact-check | Re-checks every claim and source, checks DOIs are real and not retracted. **Stops the item if the evidence is too thin.** | `fact-check.md` |
| Write | Turns the cleared claims into the item | `item.json` |
| Critique | Checks for overclaiming, jargon and weak indicators; sends it back to the writer, up to 3 rounds | `critique.md` |
| Lint | Checks the JSON against the database rules | — |

One item takes about 15–25 minutes and a fair amount of tokens, mostly in research and fact-check.

### 3. Review

For each item you're shown the definition, indicators, limitations and claims with their sources. Check:

- **Indicators:** would you recognise each one in a friend's message? Zeph matches people against these.
- **Overclaiming:** nothing says "causes" unless the evidence is strong.
- **What not to assume:** the limitations say when it doesn't fit and what it's confused with.

To change something, **edit `items/<slug>/item.json` yourself**, then say "lint <slug>".

### 4. Load as drafts

Say: **"load mind-reading, anxious-attachment"** (only the ones you approve).

Everything (the item, its claims, evidence and sources) goes into the database as a hidden draft. It prints checks and row counts; every check should say `OK`.

### 5. Publish

Say: **"publish mind-reading"**. It is published with `owner` as the reviewer, and Zeph can use it from the next message.

## Changing things later

| You want to… | Do this |
|---|---|
| Fix a draft | Edit `item.json`, then "load <slug>". The draft is replaced, not duplicated. |
| Fix a published item | Edit `item.json`, "load <slug>" (a new draft version), then "publish <slug>". The old version is retired automatically. |
| Change a framework's text | Edit `frameworks.json`, then run `./kp frameworks`. |
| Change a source's tier | Edit `.claude/skills/source-tiering/tiers.yaml`. |
| Change how items are written | Edit `.claude/skills/item-craft/SKILL.md`. It applies to every future item. |

## Commands (run from `knowledge_pipeline/`)

The agents run these for you. You only need them by hand to check something.

| Command | What it does |
|---|---|
| `./kp lint <slug>` | Checks an item |
| `./kp load <slug> ...` | Loads items as drafts |
| `./kp load --checks` | Shows the checks and row counts only |
| `./kp publish <slug> ... --reviewer owner` | Publishes drafts |
| `./kp frameworks` | Copies `frameworks.json` into the database |
| `./kp tier --audit <slug>` | Re-runs the fact-check gate |

## Good to know

- **Safe to re-run.** Loading the same file twice adds nothing; nothing is ever duplicated.
- **Seeded items** (e.g. `perfectionism`) are improved by loading a new version; the seeded one stays until you publish.
- **Main stack vs worktree.** The scripts use the database from the `.env` of the folder they run in: port 5432 for the main stack, or the worktree's own port.
- **Never production.** To get knowledge into production, that's a separate, deliberate step outside this pipeline.

## If something goes wrong

| Message | Meaning |
|---|---|
| `Refusing host ...` / `this .env is production's` | The safety check stopped a write to a non-local database. Working as intended. |
| `connection refused` | The stack isn't running. Run `make up`. |
| `FAIL ... does not pass lint; nothing loaded` | Fix the item (see the FAIL lines), or ask the agent to. |
| An item stopped at fact-check | Its evidence was too thin. Drop it, or narrow the idea and build it again. |
