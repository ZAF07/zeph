# 10 — Fill in every other item

Status: ready-for-human
Type: task
Track: C
Blocked by: 09
Grill: Q12, Q13, Q14
PRD stories: 65

## Parent

`.scratch/journey-manager/PRD.md`

## What to do

The owner runs this in Claude Code in `knowledge_pipeline/`, one batch at a time, when they have time. It doesn't block 07 or release.

- "Add guidance to the next batch": the "add to an existing item" mode (09) takes the next ~10 items without the new fields, writer then critic, and shows the owner only the new fields side by side.
- The owner approves the batch or sends items back. Approved items are committed and ship on the next deploy.
- About 8 batches for the other ~83 items. Constructs and mechanisms first (Formulations rest on them), then concepts, then practices.

## Acceptance criteria

- [ ] Every approved item has `examples` and `look_alike_questions` (`./kp lint` passes on all items; run `--offline` first)
- [ ] Batches and what was sent back listed under Comments
