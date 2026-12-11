# 03 — Offer a perspective, and ideas said at any step

Status: ready-for-agent
Type: feature
Track: A
Blocked by: 01
Grill: Q5, Q7
PRD stories: 2, 3, 6–10, 14–18, 33

## Parent

`.scratch/knowledge-led-replies/PRD.md`

## What to build

Zeph may say what an idea means for the User's situation, plainly, at any Understand step. Only its own possible reason about them waits for permission. And it gets a Move that names this.

- **The guard narrows (code).** Today every Knowledge Point is kept out of the reply at Explore and on Share's "want to hear my theory?" reply. Now only the Formulation itself, and a point drawn from the Formulation's own item, are held back until Share's permission is given. A point from any other item may reach the reply at every step, Explore included. The plan's chosen items say which item a point draws on; a plan that chooses the Formulation's own item together with another is held back.
- **Say the substance (prompt, the Understand Stage Planner's).** One idea per reply, in a line or two, in their words, never mid-story. Zeph names the idea or its school only when the User asks where it comes from or asks to learn more (the existing "point names idea" flag and claims). A practice explains only: "wanting something and demanding it are different things" yes; "try rewriting your musts as preferences this week" no (that is Act).
- **Overwhelmed** still drops the point; **Hurting** keeps it.
- **New Move "Offer a perspective".** When it fits: they are working something out, and a fitting idea would let them see it from another side. How to do it: say what the idea means for their situation in a line or two, in their words, as a way of looking at it, not a verdict; no jargon; leave it with them. It does not ask a question.
- **Offered to** the Understand Stage Planner (the Admin setting of its Moves) and the Casual Planner (through the Needs that allow it; rule it out only where Reframe is ruled out).
- **Mirror tightened.** Its wording gains: repeating their words back is not a Mirror.
- **Migration** adds the Move, edits Mirror and adds the Move to the Understand Moves setting, keeping an Admin's edits to each (prod's Moves and settings may be edited; check read-only). Move Outcomes track it like any other Move.

Target (owner, Q5):

> User: "I shouldn't be setting expectations on them. Gotta let them be who they are."
> Zeph: "Letting them be who they are doesn't mean you have to stop wanting friends who show up. You can drop the expectation and keep the wish."

## Acceptance criteria

- [ ] At Explore, a point from an item other than the Formulation's own reaches the reply's Brief (World test)
- [ ] At Explore and on Share's ask, a point from the Formulation's own item, alone or with another, does not (tests)
- [ ] Rule tests (seam 2): which points are held back, by step, by item and after a revise
- [ ] Overwhelmed drops the point; Hurting keeps it (tests)
- [ ] The Move exists after the migration, with the wording above; Mirror has the new line; an Admin's edited Mirror or Moves setting is kept (migration test)
- [ ] Offer a perspective is offered to the Understand and Casual planners, saved on the plan and gets a Move Outcome at Conversation end (World test)
- [ ] The planner prompt has the "say the substance" rules and the practice-explains-only examples
- [ ] Eval cases: a point that explains passes; one that gives a thing to do in Understand fails; one that names the school unasked fails (not run; ask the owner)
- [ ] Prompt migration uses `reload_prompt_unless_edited`; hand-merge steps for prod's edited Understand Stage Planner prompt, and for prod's Moves, in Comments and the prompt edits guide
- [ ] CONTEXT.md **Move** and **Knowledge Point** updated; `docs/message-pipeline/README.md` step 4c updated; ADR-0047 status line notes ADR-0050
- [ ] `/run`: on an Explore Journey with a fake User, send "I shouldn't be setting expectations on them. Gotta let them be who they are."; the reply says what an idea means for them, names no school and reveals no possible reason; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/knowledge-led-replies/issues/01-understand-stage-planner-guides.md`
