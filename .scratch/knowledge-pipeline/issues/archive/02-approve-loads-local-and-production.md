# 02 — Approving an item puts it in the local database now and production on the next deploy

Status: completed
Blocked by: 01 (completed)

## Parent

`.scratch/knowledge-pipeline/issues/archive/01-knowledge-pipeline-first-batch.md`. The owner's feedback (4 Dec 2026): "when I approve a batch, the due diligence should be done for me": the knowledge should already be in the local database, and production should be populated too, with no commands to remember.

## What to build

The owner does three things: pick, review, approve. Everything after "approved" is automatic.

- **Approved knowledge lives in the app's seed data:**
  - `src/companion/seed/approved_knowledge/frameworks.json` (moved from `knowledge_pipeline/frameworks.json`, one copy only)
  - `src/companion/seed/approved_knowledge/items/<slug>.json`: the reviewed item plus `"approval": {"approved_by", "approved_at"}`

  It is built into the backend image like the other seeds.
- **One loader in the app** (`load_approved_knowledge`), run by `prestart` on every start, in every environment, production included:
  1. Sync frameworks (add missing, update text).
  2. For each approved item not yet loaded (matched by file fingerprint), add it as the next version and publish it, retiring the old published version first. `reviewed_by` and `reviewed_at` come from the approval.
  3. One transaction per item. An advisory lock makes it safe when several backends start at once.
- **`./kp approve <slug> ... [--by owner]`**:
  1. Lints.
  2. Writes the approval into the item.
  3. Copies it into the seed folder.
  4. Runs the same loader on the local database.
  5. Prints the checks.
- **The `build-item` skill:** "approved" runs `./kp approve`. Then commit, so production gets it on the next deploy (merge to main, then push to `production`).
- `mind-reading` becomes the first approved item.

## Acceptance criteria

- [x] `./kp approve <slug>` publishes the item in the local database with the owner as reviewer. Running it again adds nothing.
- [x] On start, the backend loads approved items it doesn't have yet (and the frameworks), in one transaction per item. A restart adds nothing.
- [x] A changed approved item becomes a new published version; the old one is retired.
- [x] Two loaders running at once don't duplicate or fail.
- [x] Production gets it with no manual step: approved items are in the image, and `prestart` loads them whatever `LOAD_KNOWLEDGE_SEED` says.
- [x] Tests; `pytest`, `ruff`, `ruff format` and `mypy` pass.
- [x] Running app: a fresh worktree database, started with `LOAD_KNOWLEDGE_SEED=false` (like production), has `mind-reading` published after start, with no command run.

## Notes

- The agent never writes to production. The app loads its own reviewed seed data on start, like every other seed.
- Drafts (`./kp load`) stay for trying things locally; only `approve` reaches production.

## Evidence (4 Dec 2026, worktree stack, DB on 5442)

- **Production-like start** (fresh empty database, `LOAD_KNOWLEDGE_SEED=false`, no command run):
  - the backend log says "The dev knowledge seed is turned off; skipping it", then "Approved knowledge mind-reading: added v1"
  - in the database: `mind-reading` v1 published, `reviewed_by` owner, `reviewed_at` 2026-12-04 05:29:17 UTC, 384-wide embedding; 10 frameworks, 8 claims, 18 evidence rows reviewed, 11 sources
- **Restart:** the log says "Approved knowledge mind-reading: unchanged v1"; still 1 version.
- **`./kp approve mind-reading`** on the same database: all checks OK, nothing added, and `item.json` byte-for-byte unchanged (the first approval kept).
- **Main dev database:** before this change, `mind-reading` was loaded and published there with `./kp frameworks`, `load` and `publish`, at the owner's request. Its fingerprint matches, so the main backend will report it unchanged.
- **Tests** (`tests/test_approved_knowledge.py`, the pipeline tests):
  - published with its approver, evidence reviewed
  - a re-run adds nothing
  - changed content becomes v2 and v1 is retired
  - a seeded item gets v2 and the seed version is retired
  - a draft of the same content is published, not duplicated
  - an earlier draft of other content is replaced
  - 4 loaders at once add it once
  - the repo's approved folder loads cleanly
  - approving records the approval; re-approving unchanged content keeps it
- **Checks:** `pytest` 2384 passed; ruff, ruff format and mypy clean.
- **Docs:** ADR-0041; `DEPLOYMENT_GUIDE.md`; the pipeline README, FLOW and CLAUDE.md; the `build-item` skill; `docs/knowledge-pipeline/user-manual.md`, including a new "What one item is" section.

## Comments

- `./kp publish` is removed: approval is the only way to publish, so production can never miss something published locally. `./kp load` stays, for hidden local drafts.
- The owner's `knowledge_pipeline/.claude/settings.json` still lists `./kp publish` and doesn't allow `./kp approve`. The owner can update it; the agent was blocked from editing permissions.

## Completion

- Completed: 2026-12-04, branch `knowledge-pipeline-02`.
