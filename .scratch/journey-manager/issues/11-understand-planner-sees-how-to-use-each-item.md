# 11 — The Understand Stage Planner sees how to use each item

Status: ready-for-agent
Type: feature
Track: A
Blocked by: 05, 08
Grill: Q10, Q11, Q12
PRD stories: 61, 62, 63, 64

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **The planner's knowledge entries** (`format_knowledge_for_planner`, or an Understand-only variant so Casual is unchanged) add `indicators` ("Everyday signs"), `components` ("Its parts"), the whole `explanation` ("More about it"), `examples` (by Move: User, good, bad, why) and `look_alike_questions` (with what each tells apart from). Fields an item doesn't have yet are left out.
- **Prompt lines** (Track A owns the planner prompt): the examples show the shape of a Move with this idea, not the words to copy; check the User's words against the everyday signs, and when two ideas could fit, ask a look-alike question in their own terms before running with one. Reload with `reload_prompt_unless_edited`; hand-merge steps for prod's Admin-edited prompt in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- The reply still gets only the planner's point and the "never say" lines (ADR-0047).

## Acceptance criteria

- [ ] The planner is shown an item's indicators, components, explanation, examples and look-alike questions; an item without examples shows none and still works (World test)
- [ ] The Casual Planner's input is unchanged (extend its existing test)
- [ ] `/run`: with the calibration items (09) loaded, send a friends-chat message on a Journey; the Model Call Log shows the new fields, and paste Zeph's reply under Comments for the owner
