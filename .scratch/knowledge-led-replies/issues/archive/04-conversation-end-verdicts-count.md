# 04 — Conversation-end verdicts count

Status: completed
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

- [x] Validate in progress, the Director goes Casual, the User settles it, the Conversation ends → the step is recognised, revised or rejected, not `in_progress` (World test; issue 18's test)
- [x] A revised verdict at Conversation end rewrites the Formulation and sends the Journey back to Explore (World test)
- [x] A rejected verdict Sets the Formulation aside and ends the Journey (test)
- [x] A verdict whose quote is not in the User's own messages word for word is dropped (test)
- [x] A Recognition point shown on a Casual turn is kept at Conversation end with its quote and context (World test)
- [x] A step already settled mid-Conversation is not judged or applied twice (test)
- [x] "Hmm, not sure" at the end leaves Validate open (test)
- [x] Rule tests (seam 2): which verdicts are applied to which Understand step
- [x] Journey judging Eval cases: the 10 Dec case above → recognised or revised; an unsure ending → not reached (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps if prod's copy is edited
- [x] CONTEXT.md **Step Check** and **Recognition points** updated; `docs/message-pipeline/README.md` step d2 updated; ADR-0045 status line notes ADR-0050
- [x] Issue 18 marked as built here (a Comments line; leave its status to `/post-implement`)
- [x] `/run`: with a fake User on a Validate Journey, chat until the Director goes Casual, say a line that settles it, end the Conversation (shift timestamps, don't wait); show the step and Formulation rows; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately (on Track B, do 02 first)

## Comments

- 11 Dec 2026, how it was built: Conversation-end Journey judging gives the three Validate endings and the Recognition points itself (the grill, Q9: "Journey judging … its verdict on any open step is applied"), shown Share's and Validate's Admin-written Exit criteria and, at Validate, Recognise's Exit criteria and the points met and missing. Code applies an ending with the Step Check's own functions, moved to `core/validate_rules.py`, and the revise step moved to `core/formulation_revision.py` (`FormulationReviser`), which the Step Check uses too. `left_to_the_step_check` is replaced by one rule, `understand_answer_applied`: Explore "no" or a time; Share "reached", a time, "no" or a brush-off; Validate an ending (only with their words), a time, "no" or a brush-off; Recognise never "reached" (its points decide). No double work: an Understand step no longer its Journey's next step (a Validate a revise sent back to Explore) is not judged (`settled_before_judging`). Points are read only with "recognised", as in the Step Check. Migration 0188 (renumbered from 0186 after issues 03 and 06) reloads `journey_judging_prompt`; prod's copy was unedited (read-only hash check, 11 Dec 2026, prod at 0183), so no hand-merge.
- Default taken: only Understand steps raised in the Conversation are judged (every stage reply records a Journey ask, so a Validate asked once and then left on Casual turns is judged). A Validate never raised in the Conversation is not, because "no" or a brush-off there would be wrong. Share keeps today's rule (reached with or without a quote).
- Tests: `tests/test_conversation_end_verdicts.py` (World: Validate settled on Casual turns recognised with its points kept with quote and context; revised rewrites and goes back to Explore; rejected Sets aside and ends; a quote not in their words dropped; "hmm, not sure" left open; settled mid-Conversation not judged again), `tests/test_conversation_end_verdict_rules.py` (seam 2: which answer applies to which Understand step, points only with recognised, a step no longer next), and one Eval runner test for the new Validate Eval check. With the new apply path switched off, the 5 World tests that expect a change fail. No migration test (CLAUDE.md: prompt reloads get none).
- Eval: Journey judging cases may now take `step: validate` (reached = recognised or revised). Added, not run (Evals cost money; ask the owner): `validate-settled-on-a-casual-turn-10-dec` (expect reached) and `validate-left-open-when-unsure` (expect not reached).
- /run, 11 Dec 2026, worktree stack with real models (`CHAT_CHANNEL_ADAPTER=load_test` override, sends logged), times in Asia/Singapore (the run Users' zone). Each run User was seeded with a shared Formulation (Rejection sensitivity, 3 supporting Observations) and its Understand Journey at Validate in progress. Conversations ended by shifting their times back 3 hours.
  - **User 3 (the issue's case).** Directions: understand, understand, understand, casual, casual. On the Casual turn (21:59 SGT) they wrote "ugh yes fine it fits, when Jo didn't reply all weekend I snapped at her on Monday because it felt like she didn't care. but we keep going in circles on this, can we please talk about something else now". No Step Check ran all Conversation (0 `step_check` calls); Validate stayed `in_progress`. At Conversation end (22:02 SGT) `journey_judging` answered `recognised`, outcome "when Jo didn't reply all weekend I snapped at her on Monday because it felt like she didn't care.", with all three points. Rows after: `journey_steps` validate `reached` (that outcome, note "Ties the possible reason to a real moment with Jo…", 6 messages of context), recognise `reached`; `journeys.status` `ended`; `formulations.status` `supported_and_relevant`, `recognised_at` set; `recognition_points` understands, recognises and connects, each with its quote and note.
  - **User 2, first Conversation.** Directions: understand, casual, understand (unflagged), casual. The 10 Dec line ("…And when they don't meet the expectations then yes I do get angry") was said with no Step Check. Judging was shown Validate's Exit criteria, Recognise's, "Recognition points still missing: …" and the whole Conversation, Casual turns included, and answered `not_reached` (no real moment named, a fair reading of the Exit criteria). Validate stayed `in_progress`, Formulation `exploring`: the "not sure / not settled leaves it open" path. Whether a model should call that line recognised is what the 10 Dec Eval case checks.
  - **No double work, twice.** User 1: the mid-Conversation Step Check revised the Formulation at "I don't think I feel unwanted" (Journey back to Explore, Validate `pending`); its Conversation end made no `journey_judging` call. User 2, second Conversation: the Step Check recognised Validate mid-Conversation; its Conversation end made no `journey_judging` call either.
  - Seen, not from this change: one Casual reply got `400 Bad Request` from OpenRouter in the Response Composer (`reply` step, deepseek-v4.1-flash, User 1, 21:39 SGT); later Casual replies worked. Not filed; worth watching.
- Checks (11 Dec 2026): `uv run ruff check .` all passed; `uv run ruff format --check .` 1597 files formatted; `uv run mypy src` no issues in 400 files; related tests passed (rule tests 53, Journey suites 149, new World and rule tests 30, Eval cases and runner 40 + 6).
- 11 Dec 2026, `/code-review` (Standards and Spec): fixed the one real finding, double work with the final sweep. When judging recognised Validate with fewer than 3 points, the sweep judged Recognise again over the same messages and could keep the same points twice. `JourneyJudge.judge` now returns the Journeys it recognised and `StepCheck.final_sweep` skips them (World test `test_recognised_at_the_end_is_not_swept_at_recognise_again`). Also: `AppliedJudgement.revise` became `needs_revision`, plus `keeps_points`; the rule table was trimmed to its branches; the Eval check uses `step_of`. Kept on purpose: only steps raised in the Conversation are judged; points are read only with "recognised" (the Step Check's rule; points at Recognise are the final sweep's); Recognise is never "reached" by judging; a revise whose rewrite call gives nothing leaves Validate open, as in the Step Check.
- 11 Dec 2026, rebased onto issues 03 and 06 (doc conflicts kept both sides), migration renumbered to 0188; the judging prompt's previous hash is unchanged on main. Full suite after the first rebase: 3847 passed in 7:25; after the second (onto issue 06): 3845 passed in 7:14.

## Completion

- Completed: 2026-12-11
- Commit: 36b86665 (merge commit "Merge knowledge-led-replies issue 04: Conversation-end verdicts count …"; branch tip 87ea87ed)
