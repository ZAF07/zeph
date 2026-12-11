# 01 — The Understand Stage Planner guides

Status: in-progress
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

## Comments

### Decisions taken while building (11 Dec 2026)

- **The question rule is pure code** in `core/question_rules.py`: `breaks_the_question_rule` (the latest Stage Plan for the same Journey in this Conversation asked a counted question, and the new plan does too) and `hold_to_one_question` (ask once more with `ONE_QUESTION_NOTE`; if the second answer can't be read, holds back or doesn't move the step, the first plan stays; if the plan used still asks, it is saved with `asks_question` false and the Brief says ask nothing). The Brief also drops Moves that ask a question (Get curious) on an ask-nothing reply, as the Casual path does.
- **Exempt asks:** Share's permission ask is "at Share and not flagged for the Step Check"; the drift ask is `ASK_TO_GO_ON_AIM` (code-written, saved with `asks_question` false anyway). A Reflect or Act invitation is on another Journey, so it never counts against an Understand reply (tested as such). The PRD also lists "a reply to a question the User asked that needs one back"; the issue doesn't, and code can't tell, so it isn't exempt. The prompt says to answer their question first instead.
- **Only the Understand Stage Planner is held to the rule.** Reflect and Act prompts are out of scope (grill "Defaults taken"), and they don't ask for `asks_question`, so their plans never count.
- **"What Zeph doesn't know yet"** sits under the possible reason: the evidence gaps, then "Recognition point not yet shown: …" for each missing point at Validate and Recognise. The points met stay as their own section. The Step Check's input is unchanged (`describe_points` still builds it).
- **Log:** a new `stage_plan_shape` on `model_calls` and `eval_model_calls` (`asked_a_question`, `asked_again`, `told_to_ask_nothing`), shown on the Dashboard's call card. It lands on the trace's newest planner call, so after a retry it is on the second call.
- **The knowledge heading in code** (`KNOWLEDGE_HEADING`, "up to 2 mechanisms") is Track B's (issue 02 changes the search); this issue changes only the prompt's paragraphs, written as they'll be after 02.
- **Migration tests:** none. The owner's new test rules (11 Dec 2026, mid-task) say a migration that only adds a column and reloads a prompt gets no test; `reload_prompt_unless_edited` has its own tests. This replaces the criterion's "with its own test".
- **Eval check:** `expect_no_either_or` adds "Asks no either/or": the aim must not "ask … whether/if … or …" nor hold a question with "or" in it (`asks_either_or`). Tested with the owner's guiding and pinning examples.
