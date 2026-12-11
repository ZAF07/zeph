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

### /run evidence (11 Dec 2026, 19:43–19:53 SGT, worktree stack on ports 8020/3020)

Setup: backend with only the chat channel swapped for the logging one (`CHAT_CHANNEL_ADAPTER=load_test`, no Telegram webhook). A fake Admin User "Sam" (Asia/Singapore) on a Validate Journey "getting sharp or going quiet", seeded with prod's Formulation text and 3 of its evidence gaps (its "what Zeph could ask" set to the prod-style "relief, or something sadder?" question, so it would show if still listed). Models as prod (read-only check): Understanding, Director, Understand Stage Planner and Step Check on Claude Haiku 5.5 with thinking; reply and Casual Planner on Claude Sonnet 5.5 with thinking. The Conversation's start (the owner's thanks and Zeph's 13:06:29 housewarming question) was seeded, then the owner's real texts from 13:07 to 13:16 SGT were posted to the webhook in order.

Replies (times are the run's, SGT):
- 13:07 burst ("…accept that they're like that" / "I shouldn't be setting expectations on them" / "Gotta let them be who they are" …) → "Accepting them as they are doesn't mean the sting has to disappear. You can take your friends as they are and still wish they'd reached out after you made the effort. And wanting closer friends isn't the same as demanding it." plus an observation. **No question.** Plan `asks_question` false.
- 13:09 "No no I just meant that I said stuff along those lines" → owns the misread, then one open question: "Outside the housewarming, how are things with the Singapore people in general?" Plan `asks_question` true.
- 13:11 "I'm still inconclusive on whether I am right or wrong… if you can help then great" → the Director went Casual this time (Director unchanged in this issue). **Answered first**: "you don't have to settle right or wrong to use your conclusion…", then practical ideas. No question, no talk of the theory.
- 13:13 "I still want it but stopped expecting…" → "Wanting it is just real… Dropping the expectation means you stop waiting on them to deliver it. It doesn't mean the wish goes away." **No question** (the owner's target shape). Plan `asks_question` false.
- 13:16 "Yeah" / "No 'relief' haha…" → owns that it put a feeling on them, then one open question. `asks_question` true.
- Extra turn, "Honestly I figured they were just busy…" → **no question**. The plan says: "No question; the last reply asked one, so offer the observation and leave room."

Result: 5 Journey replies plus 1 Casual, **never two question-led replies in a row, no either/or anywhere** (prod's chat had 4 either/or questions and 7 of 9 replies ending in a question). The planner kept the rule itself, so the code's retry wasn't needed live; it's covered by `test_two_plans_in_a_row_that_ask_ask_the_planner_again_then_ask_nothing` and `test_a_second_answer_that_asks_nothing_is_used`. The two turns with 2 planner calls were the existing "move the step" retry (`asked_again` stayed false).

Planner input (from the Model Call Log content, last call): "What Zeph could ask" appears 0 times. "What Zeph doesn't know yet (background only: …)" lists the 3 gaps and "Recognition point not yet shown: Understands it / Recognises it in their own experiences / Connects it to specific behaviours, thoughts or emotions". "Recognition points met already" is its own section.

Model Call Log (Dashboard, signed in as an Admin): trace `ebcdc51e…` shows 2 Understand Stage Planner cards; the second reads "Asked a question: Yes · Asked again: No · Told to ask nothing: No". No page errors. `stage_plan_shape` rows: `{"asked_a_question": false, …}` on the plans that didn't ask, `true` on the two that did.

Seen, not in this issue's scope: the Casual reply at 13:11 gave Act-style advice ("start something once a month… coffee Saturday?"). Issue 03 / the Casual knowledge work should look at it. Also, the "move the step" retry fired on 2 of 5 Journey turns (the first plan had no lead Move); worth a look in issue 05's prod counts.
