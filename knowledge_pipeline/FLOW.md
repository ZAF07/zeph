# FLOW: how a knowledge item gets made

## The stages

| # | Stage | Who | Output | Gate |
|---|---|---|---|:---:|
| 0 | Pick | **you** | `batches/<date>.md` | **YOU PICK** |
| 1 | Research | `researcher` | `research.md` | auto |
| 2 | Fact-check | `fact-checker` | `fact-check.md` | **HARD GATE** |
| 3 | Write | `item-writer` | `item.json` | auto |
| 4 | Critique | `item-critic` | `critique.md` | loop (max 3) |
| 5 | Lint | `./kp lint` | — | **HARD GATE** |
| 6 | Review | **you** | your edits to `item.json` | **YOU APPROVE** |
| 7 | Approve | `./kp approve` | published locally + app seed data | auto |
| 8 | Commit and merge | the agent | git | auto |
| 9 | Production | the backend on deploy | published in production | auto |

## Where YOU decide

**1. Picking the batch.** Say *"find new items"*, then cross out any you don't want. Nothing is built until you say *"build the batch"*.

**2. After the fact-check (only if it stops).** If the evidence is too thin, the item stops and you're told why. Thin items don't get pushed forward.

**3. Review and approve.** For each item you see the definition, indicators, limitations and claims with their sources. Check:
- **Indicators:** would you recognise each one in a friend's message? Zeph matches people against these.
- **Overclaiming:** nothing says "causes" unless the evidence is strong.
- **Limitations:** they say when the item doesn't fit, and what Zeph should not assume.
- **The type's own fields** (rules and examples: `item-craft`, "Per-type fields"):
  - construct, mechanism: **`origins`**: would someone recognise their own past in each route, without feeling blamed?
  - concept: **`reflection_questions`**: would you be glad to be asked each one? **`misreadings`**: are these the ways people really get it wrong? **`not_when`**: is anyone missing who this could hurt?
  - practice: **`steps`**: could you do it right now from these alone? **`dose`**: is it realistic? **`signs_its_working`** and **`obstacles`**: do they sound like what a person would say? **`not_when`**: is anyone missing who should not do this?
- **Examples and look-alike questions** (every type): does each good reply sound like you, teach the why without naming the idea, and break none of the limitations? Is each bad reply a mistake Zeph could really make? Would each look-alike question tell the two ideas apart?
- **Links:** does each concept really help someone reflect on, and each practice really help change, the items it links? A wrong link sends a person from a Formulation to something that doesn't fit.

To change something, **edit `items/<slug>/item.json` directly**. Then say *"approved"* (or name the items). That's your last step.

## Adding examples to an approved item

Say *"add examples to <slugs>"*. The writer adds only `examples` and `look_alike_questions`, the critic checks them, and `./kp added` makes sure nothing else changed (no research, no Crossref). You see only the new fields, side by side. Say *"approved"* and they publish as a new version.

## Changing your mind

- **An approved item:** edit `item.json`, then say *"approve <slug>"*. It becomes a new version; the old one is retired, never edited.
- **A source's tier is wrong:** fix `tiers.yaml`. It is the authority for every future item.
- **The writing is off in general** (not just one item): fix `.claude/skills/item-craft/SKILL.md`. Editing one item fixes that item; editing the skill fixes the method.
