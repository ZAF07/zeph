# 01 — The Understand Stage Planner guides

Status: ready-for-agent
Type: feature
Track: A
Blocked by: —
Grill: Q1, Q6, Q8
PRD stories: 1, 4, 5, 19–27, 34, 36

## Parent

`.scratch/knowledge-led-replies/PRD.md`

## What to build

On an Understand Journey the planner stops testing its Formulation on every turn. Each reply helps the User make sense of what they just said, and Zeph never asks two questions in a row.

- **The job (prompt).** The reply's aim comes from what the User just said. Four rules: (1) answer what they said or asked first; (2) say what a fitting idea means for their situation, in plain words; (3) no talk of "my theory" outside the Share step unless they ask; (4) ask only a real, open question. The Read answers "what are they going through, and what explains it?", not "does the theory fit?".
- **What's missing stays, as background.** The evidence gaps and the Recognition points not yet shown stay in the planner's input under the heading "What Zeph doesn't know yet". The prompt says they never set the reply's job and may shape one open question about the User's life. The Formulation's "What Zeph could ask" list is no longer shown.
- **Guiding, not pinning (prompt).** No either/or with two prepared answers. Carry examples. Pinning: "Is accepting them more that you've stopped wanting it, or stopped expecting it?". Guiding: "What does accepting them change for you, day to day?".
- **Lead-in at an Opening.** About their life, never the theory's gap: "I've been thinking about what you said yesterday, that you expected too much from the Singapore friends. How's that sitting with you today?".
- **Steps stay.** The step, its goal and Exit criteria stay in the input and the planner still flags the Step Check. After sharing, one honest "where does that ring true, and where doesn't it?"; at Recognise, guiding questions like "how would you put it in your own words?".
- **Knowledge paragraphs.** Write them as they will be once issue 02 lands: the possible reason's own item, then up to 3 items of any kind that fit what they are going through. (Track A owns this whole prompt; see the README.)
- **No two question-led replies in a row on a Journey (code).** The plan form gains one field: whether the reply asks a question. Code looks at the previous Stage Plan for the same Journey in this Conversation. If it asked and the new plan asks too, the planner is asked once more with a note. If it still asks, the Reply Brief tells the Response Composer to ask nothing. Not counted: Share's "want to hear what I've noticed?", the drift ask "carry on now or later?", and a Reflect or Act invitation. The Casual rule for Moves that ask a question is unchanged.
- **Logs.** The Model Call Log shows whether the plan asked a question and whether the planner was asked again.
- The Director, Openings, the Due Journey and Drift are not changed.

## Acceptance criteria

- [ ] The planner's input shows "What Zeph doesn't know yet" (evidence gaps and Recognition points not yet shown) and no "What Zeph could ask" list (World test)
- [ ] The seed prompt has the four rules, the new Read, the pinning and guiding examples, the life-first lead-in and the new knowledge paragraphs
- [ ] The plan form saves whether the reply asks a question; older saved plans still read (test)
- [ ] Two plans in a row that ask → the planner is asked once more → the second reply's Brief says ask nothing (World test)
- [ ] Share's permission ask, the drift ask and a stage invitation are never blocked by the rule (tests)
- [ ] Rule tests (seam 2): previous asked or not; the exempt asks; another Journey; a new Conversation
- [ ] The existing drift, Opening and "not now" tests still pass unchanged
- [ ] The Model Call Log shows "asked a question" and "asked again" (test)
- [ ] Understand Stage Planner Eval cases from the owner's chat (11 Dec 2026, 13:07 and 13:11 SGT): a guiding aim passes, an either/or evidence question fails (not run; ask the owner)
- [ ] Prompt migration uses `reload_prompt_unless_edited`, with its own test; hand-merge steps for prod's edited prompt in Comments and the prompt edits guide
- [ ] `docs/message-pipeline/README.md` step 4c updated
- [ ] `/run`: replay the owner's 13:06–13:11 SGT messages with a fake User on a Validate Journey; no two question-led replies in a row, no either/or, and the 13:11 ask is answered first; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately
