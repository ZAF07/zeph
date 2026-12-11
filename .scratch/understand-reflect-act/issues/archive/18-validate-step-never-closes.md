# 18 — An Understand Journey's Validate step can stay open forever

Status: completed
Blocked by: —

## Symptom

Once Validate is in progress, only the mid-Conversation Step Check can close it. But the Step Check runs only on turns the Conversation Director sends to a stage. When the Director switches to Casual near the end, the User's last messages (often the ones that settle it) are never step-checked. The end-of-Conversation Journey judge does see them and can answer "reached", but `left_to_the_step_check` throws that away for Validate, by design. So the step stays `in_progress` and Zeph keeps carrying the same theory into later Conversations, even after the User has mostly settled it.

Expected: a Validate the User settled during a Conversation ends recognised, revised or rejected by the end of that Conversation.

No error or crash: the wrong result is silent.

## Repro

Seen in prod, read only (10 Dec 2026), User `zaf` (`ee61512c-8fc7-46c2-9e78-204059d1b2d7`), Journey `c63d62c5-de50-4a1b-86bc-c66c056a1cbe` ("when someone they count on seems to pull back").

1. 09:34–09:36 UTC: Explore, then Share reached ("Mm shoot baby"). Validate goes `in_progress`.
2. 09:38–10:17: the Director picks Understand / Validate every turn. The Step Check ran 5 times (model_calls 6660, 6668, 6758, 6773, 6795) and said `not_reached` each time, because the signals were mixed: the anger part fit, the "not wanted" part didn't.
3. 10:19–10:28: the Director switched to `casual` (6812, 6816, 6822, 6830, 6839). Here the User stated their standard and said the talk was going in circles. No Step Check ran.
4. 10:42: `journey_judging` (6853) answered item 1 (Validate) `reached`, with outcome "And when they don't meet the expectations then yes I do get angry". This was not applied.
5. `journey_steps` for the Journey still shows validate `in_progress` (updated 09:38:53). The Director labelled the next Conversation (15:37–15:44) Understand / Journey 4 / Validate again.

Seen again 11 Dec 2026 (read only): `journey_steps` still shows validate `in_progress` (updated 10 Dec 09:38:53 UTC). The Conversation ending 02:10 UTC ran `journey_judging` again (model_call 7130). Zeph spent the whole 00:48–02:10 UTC Conversation on Validate with nothing fresh to ask. The planner kept seeing the old possible reason ("the hurt comes out as sharp anger") and an old "still missing" list, mostly about Zeph's own short replies. Meanwhile Life Thread 1 records that they "held in annoyance at Aly's housewarming", which is the exact "Revised" example in Validate's exit criteria. This is one cause of conversation-director issue 22 (Stage Planner holds back every turn), so do this one first.

Not deterministic (it depends on the Director's choices and the Step Check's reading), but the path that throws the verdict away is fixed code.

The backend was redeployed at 15:24 UTC that day, so the server logs from the morning are gone. The evidence is in `model_calls` and `journey_steps`.

## Suspected location

- `src/companion/core/journey_judging.py` `left_to_the_step_check` (around line 718): the final sweep leaves a "reached" Validate for the Step Check.
- `src/companion/core/reply_service.py`: the Step Check runs only after a stage reply (`_check_step`), so casual turns are never checked.

## Acceptance criteria

- [x] A Validate the User settles in a Conversation (including in turns the Director made Casual) ends recognised, revised or rejected by that Conversation's end
- [x] A test covers it: Validate in progress, Director turns Casual, the User settles it, the Conversation ends, and the step is no longer `in_progress`
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Comments

- 11 Dec 2026: this issue moves into the knowledge-led-replies feature (`.scratch/knowledge-led-replies/grill-decisions.md`, Q9, ADR-0050): Conversation-end Journey judging applies its verdict on any open step, from the whole Conversation, Casual turns included. Build it there, not on its own.
- 11 Dec 2026: built in knowledge-led-replies issue 04 (`.scratch/knowledge-led-replies/issues/04-conversation-end-verdicts-count.md`): `left_to_the_step_check` is gone; Conversation-end Journey judging ends an open Validate recognised, revised or rejected from the whole Conversation, Casual turns included (World test `tests/test_conversation_end_verdicts.py`). Status left to `/post-implement`.
- 11 Dec 2026, evidence (details in the archived knowledge-led-replies issue 04): (1) World test `test_validate_settled_on_casual_turns_is_recognised_with_its_points_at_the_end` (Validate in progress, Director Casual, User settles it, Conversation ends, step `reached`, not `in_progress`); also revised and rejected tests. (2) `/run` in a worktree with real models: a User said "…when Jo didn't reply all weekend I snapped at her on Monday because it felt like she didn't care…" on a Casual turn with no Step Check; at Conversation end judging answered `recognised`; Validate and Recognise `reached`, Journey `ended`, Formulation `supported_and_relevant`. (3) ruff, ruff format, mypy and the full suite (3847 passed) pass.

## Completion

- Completed: 2026-12-11
- Commit: 36b86665 (merge commit "Merge knowledge-led-replies issue 04: Conversation-end verdicts count …"; branch tip 87ea87ed)
