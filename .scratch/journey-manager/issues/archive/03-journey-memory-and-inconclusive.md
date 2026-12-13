# 03 — Journey memory, and Inconclusive

Status: completed
Type: feature
Track: A
Blocked by: 01, 02
Grill: Q2, Q3 (memory updates, after-send), Q4 (Inconclusive)
PRD stories: 6–11, 19–20, 33–39, 51

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Zeph remembers what happened on a Journey and sees it every turn.

- **Journey questions** (new table, User Memory): question, why, state, status `queued` / `asked` / `answered` / `held`, held reason, asked at, the answer in their words with context. Not Curiosities.
- **Matching words:** each kept quote is marked `fits` / `does_not_fit` / `unclear` with the part of the Formulation it speaks to (extend the existing quote-with-context store).
- **Knowledge offered** (per Journey): item version, what Zeph said, `landed` / `did_not_land` / `no_reaction`.
- **The planner's form** says its question, if any, and whether it is asked now or queued (with why). **After the send**, code moves an asked question from queued to asked; a planned reply that was never sent leaves it queued. Knowledge offered is logged after the send.
- **The Journey check** (from 01) also answers `memory_updates`: questions answered (with quote), words that fit or don't, how offered knowledge landed, and a sharper scope. Code applies them under the word-for-word rule.
- **"Journey so far" block** in the planner's input: Formulation and scope, matching words, asked and answered, queued, knowledge offered. Replaces the "earlier plans" guessing for these things.
- **Inconclusive:** the check may answer `inconclusive` (explored, still unsure, the talk has stopped moving; never a counter). Zeph's next reply says so plainly and leaves it; the Journey rests and is not Due until new words matching the Formulation are kept, then it is active again.
- Delete My Data and Account Deletion remove all of it; Admins see counts only.

## Acceptance criteria

- [x] A question asked is shown as asked, and once answered as answered with their words; the planner is not shown it as open (World test)
- [x] A queued question whose reply was never sent stays queued (World test)
- [x] Knowledge offered is logged after the send, and the check's "landed" is kept (World test)
- [x] "Didn't I already tell you this?" case: an answered question is in the block, so the planner sees it (World test)
- [x] Inconclusive rests the Journey; new matching words make it Due again (tests)
- [x] Delete My Data removes Journey questions and knowledge offered (test)
- [x] `/run`: a scripted 6-turn chat shows the block growing turn by turn in the planner's logged input

## Comments

### 13 Dec 2026: decisions

- **Three new tables, each deleted with its Journey:** `journey_questions`, `journey_matching_words`, `journey_knowledge_offered` (migration 0192, renumbered from 0191 after issue 04 landed). Matching words reuse the quote-with-context format (`EvidenceContext`, `evidence_context_for`) in their own table, since a step keeps only one quote. Old step quotes are **not** copied in: Share's is a "yes", not words about the Formulation; they still show under "What they said at earlier states".
- **Question statuses:** `queued` = planned for later, or its reply was never sent; `asked` = only once the reply was sent; `answered` = with their words and the exchange; `held` = the question rule told the reply to ask nothing.
- **"What Zeph said"** for knowledge offered is the planner's knowledge point (the instruction the reply was given), logged only when the point reached a sent reply.
- **The check's `memory_updates`** are applied before the state change, each under the word-for-word rule. A sharper Scope and "landed" carry no quote (they are a description and a verdict, not the User's words).
- **Inconclusive:** a quote is optional (must be theirs when given). The Journey rests only once the reply saying so was sent (as Share does); stored as `paused` with no end time and `journeys.inconclusive_at`. It is never listed, never Due, not judged at Conversation end, and a User raising the topic doesn't wake it. It wakes at Conversation end when an Observation supporting its Formulation was said after it was left.
- **A revise into a new Formulation** moves the memory to the new Journey, so asked and answered questions carry over (not in the issue; needed for "never ask twice").
- **Admins see counts only:** no Admin page shows Journey memory at all (Dashboard changes are out of the PRD's scope). The "Journey so far" block is in the planner's and the check's logged input, like the rest of what those calls read.
- **Not done:** a plan that holds the Journey back ("not now") is not saved, so its question isn't kept either. An unreadable state change still drops that answer's memory updates.

### 13 Dec 2026: code review (two reviewers, standards and spec)

Fixed: Inconclusive was saved before the send (now after); Conversation-end judging could still judge an Inconclusive Journey (now skipped) and waking left `pause_until` set (now cleared); the reply wasn't told the planned question (the Brief now carries it); `read_number` could crash on odd digit characters; a queued question's reason was shown twice in the block. Left as is: `StagePlanForm` gains five flat question fields (matches how the form already holds its other fields).

### 13 Dec 2026: checks

- ruff, ruff format and mypy (`src/`, 412 files) pass. Full suite once, after the rebase onto issue 04: **3782 passed** (11 min 35 s).
- `tests/test_journey_memory.py` (4 World tests) and the existing `tests/test_data_deletion.py` (which fails for any per-User table without test data, so the three new tables were added to it).

### 13 Dec 2026: run evidence

Worktree backend, real models (DeepSeek Flash for every step, the Journey check included, as the owner asked: no Sonnet), load-test chat channel, texts posted to `/telegram/webhook`, about 13:50 to 14:30 SGT (Asia/Singapore). Seeded: Admin Users "Sam" on the Understand Tier, each with a shared Formulation on People-pleasing whose Journey is at Explore it together.

**Chat A (run User 1).**
1. "…I said yes before he even finished the sentence" → check: `none`, words kept `fits (the automatic yes)`. Planner's block had that line. Reply asked "What had you actually been planning to do with it?" → `journey_questions`: `asked`, `asked_at` set. `journey_knowledge_offered`: People-pleasing, `no_reaction`.
2. "…I was going to sleep in and finally fix my bike. that's all gone now" → block: `Questions asked and answered (never ask these again): - "What were you going to do with the weekend?" They said: "I was going to sleep in and finally fix my bike"`, `asked, not answered yet: None`, `[K1] People-pleasing … (no reaction yet)`. The plan queued a new question for later ("Is it mostly work…", with why it waits).
3. "huh. yeah the worry thing is true actually…" → check: `aware`; knowledge marked **`landed`**; the summary reply followed (Dashboard line) and the Journey ended, so turns 4 to 6 were Casual.

**Chat B (run User 2), six turns, the User stays unsure.** The block in the planner's logged input (`model_calls.content`), turn by turn:
- Turn 1: 1 line of words; questions none; knowledge none. Check sharpened the Scope: "at work" → "weekend cover requests from their manager".
- Turn 2: 2 lines of words; `queued: [Q1] "Does this come up outside work too…"`; `[K1] People-pleasing … (no reaction yet)`.
- Turn 3: 3 lines of words; `asked, not answered yet: [Q1] "What was it like telling him you'd come another time?"`; `queued: [Q2] …`; `[K1] … (didn't land)` after "not sure about that. I like the overtime money too".
- Turn 4: 4 lines of words. Its reply was dropped (the next text arrived first): the knowledge it planned to offer (item 2) was **not** logged.
- Turn 5: "…I still can't tell. maybe it's pleasing him, maybe it's just money" → check: **`inconclusive`**. No planner call. Reply: "Honestly? I think this stays a "depends" for you, and that's fine. You've turned it over properly and it hasn't resolved into one clean answer, so I'll leave it here." Journey: `paused`, `inconclusive_at` set, `pause_until` null.
- Turn 6: calls were safeguard, understanding, knowledge fit check, Casual Planner, reply: no Director call, the Journey isn't listed.

**New matching words wake it (run User 2).** A supporting Observation said after `inconclusive_at` was added with SQL and the Conversation aged 3 hours; the scheduler ended it (all Conversation-end steps ran, real model). Journey: `active`, `inconclusive_at` null. Next text ("morning. he asked me to cover again today") → Director: `{"direction": "understand", "journey": 1, "reason": "Due Journey at the first message of the conversation…"}`.

**A reply never sent leaves the question queued (run User 3).** First text → the plan kept "Is it just work where this happens…" as `queued` (`question_now` true on the Stage Plan), 0 replies sent; a second text sent at once dropped that reply. At the end the question is still `queued`, `asked_at` null, and the replies sent don't ask it.

**Delete My Data (run User 1).** `delete_user_data` on the real repositories in the backend container (the API route needs a Clerk sign-in the worktree stack doesn't have): journeys 1, questions 2, matching words 3, knowledge offered 1 → all 0.

**Seen, not part of this issue:** in chat B's turn 6 the Casual reply asked a Journey-like question ("Is it just this manager, or other people too?"). Casual never asking Journey questions is issue 06.

## Completion

- Completed: 2026-12-13
- Commit: 61092ad9 (merge to main; work in d5c2cb69 and 8d538d6b)
