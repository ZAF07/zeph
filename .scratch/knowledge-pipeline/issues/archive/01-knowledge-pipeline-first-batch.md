# 01 — Knowledge pipeline: agents, skills, fact-check gate, JSON review, draft loader

Status: completed
Blocked by: none

## Parent

- Guide: `/Users/zaffere/projects/ai-chat-companion-assets/knowledge_pipeline_note.md`
- Schema: "Detailed ERD" page of `/Users/zaffere/projects/ai-chat-companion-assets/Zeph_database_schema.drawio` (built by migration `0132_knowledge_base`)
- Context: `.scratch/intelligence-engine/issues/archive/02-knowledge-base-replaces-knowledge-documents.md`
- Example to copy the shape of: `/Users/zaffere/rabbit-hole-content-creation` (orchestrator skill, one agent per stage, a hard fact-check gate, scripts that check the agents' output)

## What to build

A self-contained pipeline in `knowledge_pipeline/` at the repo root that researches psychology, philosophy and mindfulness ideas and writes one JSON file per idea for the owner to review. A script then loads reviewed files into the six knowledge tables of a **local** database as `draft`. A second script publishes them later.

- `knowledge_pipeline/.claude/agents/`: `researcher`, `fact-checker`, `item-writer`, `item-critic`
- `knowledge_pipeline/.claude/skills/`:
  - `find-items`: proposes a batch; the owner picks
  - `build-item`: the orchestrator, which holds the gates
  - `source-tiering`: tiers, how much evidence a claim needs, verdict → `epistemic_status`; holds `tiers.yaml`
  - `item-craft`: plain English, everyday indicators, no diagnoses, claim rules
- `knowledge_pipeline/scripts/` (Python, run with `uv run python -m ...` from the repo root):
  - `tier`: looks up a source's tier and runs `--audit` on a fact-check ledger (the hard gate)
  - `lint`: checks an item JSON against the enums and the note's field rules
  - `load`: embeds with fastembed `BAAI/bge-small-en-v1.5` (`passage_embed`). Writes each item in one transaction as `draft` and never duplicates (slug, DOI, URL). Refuses any non-local database. Runs the note's final checks.
  - `publish`: sets `reviewed_by` and `reviewed_at`, retires the old published version first, then publishes
- `knowledge_pipeline/items/<slug>/`: `research.md`, `fact-check.md`, `item.json` (the reviewed output)
- `knowledge_pipeline/README.md` and `FLOW.md`: how to run it, and where the owner decides

Stages for each item:

1. Research
2. Fact-check (hard gate: `tier --audit` exits 0)
3. Write
4. Critique (loops, max 3 rounds)
5. `lint` (hard gate)
6. Owner reviews the JSON
7. `load` as draft
8. `publish` later

## First batch (20)

New frameworks: `emotion-regulation-research`, `attachment-theory`, `virtue-ethics`, `existentialism`. All others reuse the seeded ones.

- Psychology:
  - CBT: `all-or-nothing-thinking`, `mind-reading`, `behavioural-activation`, `intolerance-of-uncertainty`, `learned-helplessness`
  - emotion-regulation-research: `emotional-suppression`, `cognitive-reappraisal`
  - attachment-theory: `anxious-attachment`, `avoidant-attachment`
  - interpersonal-psychology: `impostor-phenomenon`
- Philosophy:
  - Stoicism: `negative-visualisation`, `view-from-above`, `amor-fati`
  - virtue-ethics: `eudaimonia`
  - existentialism: `bad-faith`
- Mindfulness: `urge-surfing`, `body-scan`, `loving-kindness`, `equanimity`, `beginners-mind`

## Acceptance criteria

- [x] `knowledge_pipeline/` holds the agents, skills, scripts, README and FLOW above; its `.claude/` is self-contained (run Claude Code from that folder)
- [x] `tier --audit` fails a ledger with an unsourced, tier 5–6-only or retracted-source claim, and passes a good one
- [x] `lint` fails a JSON breaking any field rule in the note (enums, <3 indicators, no limitation, no definition/limitation claim, claim without `supports`, claim or excerpt ≥300 chars, bad slug, retracted source) and passes a good one
- [x] `load` writes an item as `draft` in one transaction with a 384-wide embedding. A re-run adds nothing. It refuses a non-local database host. It never edits seeded rows. It prints the note's checks and counts.
- [x] `publish` retires the old published version, then publishes the new one with `reviewed_by` and `reviewed_at`
- [x] Tests for the scripts; `pytest`, `ruff`, `ruff format`, `mypy` pass
- [x] Running app: one batch item goes end to end through the pipeline, is loaded as draft into the worktree database (checked with SQL), then published, and Zeph's reply uses it

## Notes

- Scripts import the app's `FastEmbedEmbedder`, tables and settings, so the embedding model can't drift from what Zeph searches with.
- `pyproject.toml`: add `knowledge_pipeline` to mypy's files (shared config; mention it in the PR).
- Never touch production. The loader checks the host.

## Evidence (4 Dec 2026, worktree stack, DB on 5442)

- **Tests:** `tests/knowledge_pipeline/` (51 tests) cover the audit fails (no sources, T5–6 only, wrong tier, Solid without independent sources, verdict vs status, DO NOT USE green-lit, no green-lit limitation, finding without T1), each lint rule, the Crossref check (unknown, wrong title, retracted), the local-DB guard (non-local host, prod `.env`), load (draft, unreviewed evidence, 384-wide embedding, re-run adds nothing, own draft replaced, seeded item gets v2 with v1 untouched), publish (retire first, evidence reviewed, no draft refused) and `update_frameworks`.
- **`mind-reading` end to end:**
  - Research: 14 candidate claims from 19 sources.
  - Fact-check: 20 claims, 19 green-lit; `./kp tier --audit` PASS and `--dois` (16 DOIs) PASS, re-run by the orchestrator.
  - Write: 8 claims, 6 indicators.
  - Critique: REVISE, REVISE, then PASS on round 3.
  - Lint: PASS. The Leahy chapter year (1997) was checked against Open Library.
- **Load:** `./kp load mind-reading` gave "added mind-reading v1 (draft)" with all checks OK (11 items, 38 claims, 48 evidence, 23 sources). A second load gave "unchanged".
- **Publish:** `./kp publish mind-reading --reviewer owner` gave "published mind-reading v1"; all checks OK; versions by status: published 11.
- **Zeph reply** (load-test chat channel, real model, Admin test User):
  - First message (venting about a friend's "ok"): the Reply Plan was offered "[1] Mind-reading" and, in its reasoning, held it back because the message was venting.
  - Second message ("why do I always assume people think badly of me…"): the reply instructions contain "Mind-reading (knowledge version 2474f382-…, v1, Cognitive behavioural therapy)", which is the loaded version's id. Zeph replied: "There's a name for this — mind-reading, in the CBT sense. Your mind fills a silence with the least friendly guess…".
  - No backend errors.
- **Frameworks:** `./kp frameworks` updated the 6 seeded frameworks and added 4. The seed file `src/companion/seed/knowledge_base.yaml` was updated to match.
- **User manual:** `docs/knowledge-pipeline/user-manual.md`.

## Comments

### 2026-12-04 — progress

Built (branch `knowledge-pipeline-01`, worktree `../ai-chat-companion-knowledge-pipeline`, DB on 5442):
- Scripts `tier` (lookup, `--dois`, `--audit`), `lint`, `load`, `publish`, behind `./kp`. 49 tests in `tests/knowledge_pipeline/` pass; ruff, ruff format, mypy clean (`knowledge_pipeline` added to mypy files in `pyproject.toml`).
- Agents `researcher`, `fact-checker`, `item-writer`, `item-critic`; skills `build-item`, `find-items`, `source-tiering` (+ `tiers.yaml`), `item-craft`; README, FLOW, CLAUDE.md, `batches/2026-12-04-first-batch.md`, `frameworks.json`, templates.
- Verdicts map one-to-one to `epistemic_status` (Solid, Supported, Contested, Thin, Myth).
- Lint also requires an item's framework block to equal `frameworks.json`.
- `./kp load --checks` against the worktree DB: all checks OK, seed counts (6 frameworks, 10 items). Non-local host refused.

Owner feedback (same day): framework, item, version and claim fields must be operational: when Zeph should use the knowledge, what to investigate, what not to assume. Two levels: frameworks help Zeph choose a lens; items give the specific concept and method. Applied in `frameworks.json` (all 10 rewritten; CBT is the owner's text) and `item-craft` (a per-field table for each table), the critic checklist and the example item.

Open:
- Zeph reads only the framework **name** today; description, purpose and limitations reach no prompt yet. Issue 04 (Formulations) is the natural place to use them.
- The 6 seeded frameworks in dev and worktree DBs hold the old text, and the loader never edits existing rows. Decision needed from the owner.
- `.claude/settings.json` permissions for `./kp` not written (the agent was blocked from writing it).
- Not done yet: one item end to end, then load, publish and a Zeph reply.

## Completion

- Completed: 2026-12-04
- Branch `knowledge-pipeline-01`; merged into main by the agent at the owner's request.
- The other 19 first-batch items are built by a separate agent (see `knowledge_pipeline/batches/2026-12-04-first-batch.md`).
