# FLOW: how a knowledge item gets made

## Before you start: no list?

Say *"find new items"*. `find-items` writes `batches/<date>.md`: a table of proposals across the three domains, with the cut list. **You pick.** It never starts a build itself.

## Start it

> "build the first batch" (or "build mind-reading")

## The stages

| # | Stage | Who | Output | Gate |
|---|---|---|---|:---:|
| 1 | Research | `researcher` | `research.md` | auto |
| 2 | Fact-check | `fact-checker` | `fact-check.md` | **HARD GATE** |
| 3 | Write | `item-writer` | `item.json` | auto |
| 4 | Critique | `item-critic` | `critique.md` | loop (max 3) |
| 5 | Lint | `./kp lint` | — | **HARD GATE** |
| 6 | Review | **you** | your edits to `item.json` | **YOU APPROVE** |
| 7 | Load | `./kp load` | `draft` rows in the local database | checks pass |
| 8 | Publish | `./kp publish` | `published` | **YOU ASK** |

## Where YOU decide

**1. Picking the batch.** What gets built at all.

**2. After the fact-check (only if it stops).** If the evidence is too thin, the item stops there and you're told why. That is a valid outcome. Thin items don't get pushed forward.

**3. Review (stage 6).** For each item you see:
- the definition
- the indicators
- the limitations
- each claim, with its epistemic status and sources

**Edit `items/<slug>/item.json` directly** rather than describing changes. Then say which items to load.

Things worth checking:
- **Indicators.** Would you recognise each one in a friend's message? Zeph matches people against these.
- **Overclaiming.** Does anything say "causes" where the claim's status is `emerging` or `contested`?
- **Look-alikes.** Is the closest confusable idea named in `limitations`?

**4. Publish.** Drafts are invisible to Zeph. Say *"publish <slug>"* when you're ready, and it is published with your name as `reviewed_by`.

## Changing your mind

- **Item content:** edit `item.json`, then say *"load <slug>"*. The earlier draft is replaced, not duplicated.
- **After publishing:** edit, load (a new draft version), publish. The old version is retired, never edited.
- **A source's tier is wrong:** fix `tiers.yaml`. It is the authority for every future item.
- **The writing is off in general** (not just one item): fix `.claude/skills/item-craft/SKILL.md`. Editing one item fixes that item; editing the skill fixes the method.
