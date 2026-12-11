# 04 — Conversation-end verdicts count

Status: ready-for-agent
Type: feature
Track: B
Blocked by: — (second on Track B, after 02)
Grill: Q9
PRD stories: 28–32

## Parent

`.scratch/knowledge-led-replies/PRD.md`. Takes in `.scratch/understand-reflect-act/issues/18-validate-step-never-closes.md` (read it: it has the prod evidence and the suspected code).

## What to build

What a User recognises about themselves is recorded when they say it, even if Zeph didn't ask and even on a Casual turn. Today the mid-Conversation Step Check runs only on a flagged stage reply, and the Conversation-end judge's verdict on Validate is thrown away by design, so a settled Validate stays open and Zeph carries a stale Formulation into the next chats.

- **Conversation-end Journey judging applies its verdict** on any open Understand step, from the whole Conversation, Casual turns included. The rule that leaves a reached Validate to the Step Check is removed. Explore stays code's "ready to share" rule.
- **Same rules as the Step Check:** the Admin-written Exit criteria, quotes word for word in the User's own messages, kept with their exchange and note. For Validate the verdict is recognised, revised or rejected.
- **Revised** runs the Formulation rewrite as the Step Check's does (same knowledge → rewritten, back to Explore; other knowledge → a new Formulation with its own Journey, the old one Set aside as revised). **Rejected** Sets it aside and ends the Journey.
- **Recognition points** shown anywhere in the Conversation are kept at its end, with quote and context, and a Formulation with all three and 3 or more supporting Observations is recognised then.
- **No double work:** a step the mid-Conversation Step Check already settled is not judged again.
- **Prompts (Track B's):** the Journey judging prompt, if it needs the three Validate endings spelt out.

Case (prod, read-only, 10 Dec 2026): the User said "And when they don't meet the expectations then yes I do get angry" on a Casual turn; judging answered Validate reached; it was not applied.

## Acceptance criteria

- [ ] Validate in progress, the Director goes Casual, the User settles it, the Conversation ends → the step is recognised, revised or rejected, not `in_progress` (World test; issue 18's test)
- [ ] A revised verdict at Conversation end rewrites the Formulation and sends the Journey back to Explore (World test)
- [ ] A rejected verdict Sets the Formulation aside and ends the Journey (test)
- [ ] A verdict whose quote is not in the User's own messages word for word is dropped (test)
- [ ] A Recognition point shown on a Casual turn is kept at Conversation end with its quote and context (World test)
- [ ] A step already settled mid-Conversation is not judged or applied twice (test)
- [ ] "Hmm, not sure" at the end leaves Validate open (test)
- [ ] Rule tests (seam 2): which verdicts are applied to which Understand step
- [ ] Journey judging Eval cases: the 10 Dec case above → recognised or revised; an unsure ending → not reached (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps if prod's copy is edited
- [ ] CONTEXT.md **Step Check** and **Recognition points** updated; `docs/message-pipeline/README.md` step d2 updated; ADR-0045 status line notes ADR-0050
- [ ] Issue 18 marked as built here (a Comments line; leave its status to `/post-implement`)
- [ ] `/run`: with a fake User on a Validate Journey, chat until the Director goes Casual, say a line that settles it, end the Conversation (shift timestamps, don't wait); show the step and Formulation rows; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately (on Track B, do 02 first)
