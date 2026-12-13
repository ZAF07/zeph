# 08 — Item versions hold examples and look-alike questions

Status: ready-for-agent
Type: feature
Track: B
Blocked by: —
Grill: Q10, Q12, Q14
PRD stories: 66 (and the storage for 61–64)

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Code only, no prompt changes (11 shows the fields to the planner).

- **Two JSON columns on `knowledge_versions`**, like `origins`: `examples` (list of `move`, `user`, `good`, `bad`, `why`) and `look_alike_questions` (list of `question`, `tells_apart_from`). Allowed on every type. Loaded from approved knowledge (`approved_knowledge.py`) and carried on `KnowledgeEntry`. Versions without them load as empty lists.
- **Current version, not only the pin:** the Understand Stage Planner's own item is the Formulation's item at its **current** published version (today `published([formulation.knowledge_version_id])` returns nothing once the pin is retired). `formulations.knowledge_version_id` is unchanged and stays the record.
- **Re-check only on fit changes:** `shows_newer_knowledge` counts a version as new only when its definition, indicators, applicability or mechanism differ from the item's version before it. A version that only added examples or look-alike questions re-checks nothing.

## Acceptance criteria

- [ ] An approved item with `examples` and `look_alike_questions` loads them onto its version and its `KnowledgeEntry`
- [ ] A Formulation whose pinned version was retired still shows its item, at the current version, to the Understand Stage Planner (World test)
- [ ] A new version that only adds the new fields doesn't re-check Patterns; one that changes `indicators` does (Conversation-end test)
- [ ] `/run`: load an item twice (second time with examples added) in the worktree; an open Journey on that item still shows it in the Model Call Log, and the next Conversation end makes no re-check call
