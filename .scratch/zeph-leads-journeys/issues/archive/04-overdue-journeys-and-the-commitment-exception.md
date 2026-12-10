# 04 — Overdue Journeys and the commitment exception

Status: completed
Type: feature
Track: B
Blocked by: 01
Grill: Q2 ("can delay but can't skip forever"), Q4 (overdue), Q7 (commitment exception)

## What to build

**Overdue:** the Director can delay a Due Journey but can't skip it forever. Code keeps track of how many Conversations a Journey has been due in without being started or carried on. Once that reaches 2, it is **overdue**, and the Director is told to take it at the first calm message. A topic winding down is enough, and it doesn't need a clear lull. Struggling, upset, mid-story and leaving still stay Casual. The count resets when the Journey is worked on, or when it rests.

**The commitment exception:** when a commitment follow-up Curiosity ("did you call your mum?") has an "ask by" day of today in the User's time zone and hasn't been raised in this Conversation, it goes first. The Due Journey waits until the next Opening after it is raised. Every other Curiosity loses to the Due Journey (issue 01).

Update the Director prompt with `reload_prompt_unless_edited`.

## Acceptance criteria

- [x] Rules test: the due-in-Conversations count goes up only for a Conversation where the Journey was due and not worked on. It resets when the Journey is worked on or rests. It is overdue at 2.
- [x] Running-app test: an overdue Journey is taken at a topic winding down, which would not count as an Opening without overdue. An upset message still stays Casual. *Caveat: issue 01's prompt already counts "a topic winding down" as an Opening, so in `/run` a clearly winding-down message started a Journey that was not overdue too. With a subtler calm message still on the topic, the real model was mixed when not overdue; once overdue, after the prompt fix, it was taken 3 times out of 3. The Seam 1 test scripts the Director, so it checks the Overdue note and the flow, not the model's judgement; the Director Eval cases check that (not run). See Comments.*
- [x] Running-app test: a commitment follow-up whose ask-by day is today is asked at the first Opening. The Due Journey starts at the next one.
- [x] Director Eval cases added for overdue. Not run.
- [x] `/run`: shift a Journey's due count to 2 in the DB, then a winding-down message starts it.

## Blocked by

- 01

## Comments

### 10 Dec 2026: built, tests and running-app evidence

Started once issue 01 was archived, merged (b6556fa6) and its worktree torn down. Rebased on issue 02 (merged a7bf53f3); my migration is 0163, after 02's 0162.

**What changed**

- `core/direction_rules.py`: `next_due_count` (0 when the ended Conversation worked on the Journey, i.e. a reply's Direction was its stage, or it rests (paused); one more when it was a reply's marked Due Journey and not worked on; else the same), `is_overdue` (at `OVERDUE_AFTER` = 2), `due_is_overdue`, `marked_due_id`, `commitment_goes_first` (a waiting commitment Curiosity whose `not_after` is today and whose `not_before` has come) and `DueFacts.commitment_first`, which makes `due_journey` return none. `mark_due` marks an overdue Due Journey with `OVERDUE_NOTE` as well as `DUE_NOTE`.
- Storage: `journeys.due_conversations` and `directions.due_journey_id` (the Due Journey marked for that reply). Migration 0163 adds both and reloads `conversation_director_prompt` with `reload_prompt_unless_edited` (previous seed hash `3efe9ad7…`, the seed after 0161; issue 02 didn't change this prompt).
- `core/journeys.count_due_conversations`, run at Conversation end in `_keep_journeys` after judging and the final sweep, saves only changed counts through a new narrow port `set_due_conversations` (one bulk update, no whole-Journey save).
- Director: records the marked Due Journey; asks the `CuriosityRaiser` (now one instance shared with the reply path) what it would offer now, and holds the Due Journey back only while a commitment follow-up due today is among them.
- Prompt: an overdue Due Journey is taken at the first calm message; a topic winding down is enough, calm talk still on the topic is not mid-story; struggling, upset, mid-story and leaving stay Casual.
- Director Eval: `overdue` on case Journeys (reader, case shape, Eval listing) and 4 cases: topic winding down (understand), upset, mid-story, leaving (casual). **Not run** (Evals cost money).
- Docs: `CONTEXT.md` (Due Journey), `docs/message-pipeline/README.md`.

**Decisions where the issue left room**

- "Worked on" = any reply in the Conversation whose Direction was the Journey's stage.
- An invited Reflect or Act Journey that `mark_due` doesn't mark (until issue 03) is not recorded as due, so its count doesn't go up. Issue 03 makes it marked, and then it counts.
- While the commitment exception holds, no Journey is due, so that reply doesn't add to the count.
- The exception holds only while the Casual reply may actually ask the follow-up (Curiosities Feature on, per-Conversation limit, pace and back-off allow it, via `CuriosityRaiser.due`), so a follow-up that can't be asked never blocks the Journey for a whole Conversation. Not covered: a Need set to "never" for Curiosities, which is only known once the Casual Planner picks the Need; the follow-up is then not asked and the Journey waits until the per-Conversation limit or the end of the day. Nor is the Casual Planner forced to ask the commitment rather than another Curiosity; it is first in its list (the "last day today" group). If it asks another, the commitment still holds the Journey until it is asked or the limit is reached.

**Tests:** `tests/test_overdue_journey_rules.py` (12, Seam 2), `tests/test_overdue_journeys.py` (5, Seam 1: count up per Conversation and overdue at 2 then taken at a winding-down message and reset after; overdue still Casual on upset; commitment asked first then the Journey starts at the next Opening; a commitment due tomorrow doesn't hold it back; one the Casual reply may not ask doesn't either), `tests/test_overdue_journeys_migration.py` (3), `tests/test_eval_helpers.py` (case list pinned; overdue shown in an Eval listing). Full suite before rebase: 3274 passed. ruff, ruff format, mypy (361 files) pass.

**Code review** (Standards and Spec in parallel). Standards: no hard violations. Fixed: the "2" in the Eval form text is built from `OVERDUE_AFTER`; the overdue decision and the marked-due lookup moved into the rules. Kept: `commitment_goes_first` in `direction_rules` (it is the Director's rule about the Due Journey, not a Curiosity rule). Spec: fixed the main finding, that the exception ignored pace and back-off and could block the Journey for a whole Conversation (see above). Not forcing the commitment as the only Curiosity offered is noted above.

**Running app (`/run`, worktree stack, real models, chat channel logged not sent, Users seeded by SQL with one unstarted Understand Journey "when someone they count on seems to pull back", 1 supporting Observation, Act Tier, Singapore time).**

- Overdue (due count set to 2 in the DB), "so I finally moved flat this weekend and the movers were 3 hours late, and then": Casual, "Mid-story, first message; not an Opening for the Due Journey", `due_journey_id` recorded. Then "yeah the move is mostly sorted now, just a few boxes left": Understand on the Journey, "Overdue Due Journey, and their message is the move story winding down — a calm Opening to start it quietly". The Director's list read "… Due Journey: Zeph should start or carry this on at the next Opening, Overdue: it was due for 2 Conversations and not taken, so take it at the first calm message (a topic winding down is enough)."
- Same two messages with a count of 0: Understand too. Issue 01's prompt already counts "a topic winding down" as an Opening, so this message alone doesn't show the difference.
- A subtler, calm message still on the topic ("anyway they showed up eventually and got it all in. the new place is nice though, way more light than the old one"): first try, the overdue User stayed Casual ("still talking about the move, so let them finish") while a count-0 User was taken: model variance, against the overdue rule. I made the prompt say that calm talk still on the topic is not mid-story (commit "the Director prompt says calm talk…"). After reloading it, two fresh overdue Users were both taken at that message ("The moving story is winding down calmly, so the overdue Journey gets its first Opening"; "Overdue Journey, and their message winds the moving story down into a calm, settled note — an Opening").
- Upset, overdue: "my sister just texted that she's moving overseas, over TEXT. kinda stings tbh" → Casual, "Fresh, raw news that landed hard; they're mid-feeling, not a calm opening for the overdue Journey" (Overdue shown). Two stronger upset messages were read as struggling: Casual with no Director call.
- Commitment follow-up "Did you call your mum like you planned?", ask-by today: "hey! just got home" → Director shown no Due Journey (`due_journey_id` empty), Casual; Zeph: "Heyyy welcome home 😄 / Did you end up calling your mum like you were planning?", Curiosity marked raised. Then "haha yeah I did, she was happy" → Understand, "Due Journey at an Opening: their update winds down the call topic"; Explore in progress; Zeph: "Love that. Those calls land better than we expect, usually. / Random one — when a friend you count on goes quiet, like slow to reply or just... off for a bit. What happens in you?" The reason was not said.
- Conversation end (times moved back 2 hours, the scheduler processed them): a User due twice and never taken went 2 → 3, the User whose Journey was taken 2 → 0, the upset User 2 → 3 (about 40 s after `processed_at`, once the Formulation step finished).

### 10 Dec 2026: after rebasing on issue 02, `/run` again

Worktree DB rebuilt from scratch (migrations up to 0163), same seeded Users, real models.

- Overdue, mid-story "…the movers were 3 hours late, and then" → Casual ("Mid-story about the move, not an Opening; the overdue Journey waits."). Then the calm still-on-topic message → Understand ("Overdue Journey due; their message winds the mover story down into a calm closing, an Opening to start it quietly.").
- Overdue, "my sister just texted … kinda stings tbh" → read as struggling: Casual, no Director call.
- **Found and fixed:** commitment User, "hey! just got home": no Due Journey was marked, but the Director still picked the listed unstarted Understand Journey ("First reply … an Opening"), so the follow-up wasn't asked first. Before the rebase the model happened to pick Casual. Now code decides: while a commitment follow-up goes first, a pick that would start or move to a Journey other than the current one becomes Casual (`hold_for_commitment`, `COMMITMENT_FIRST_REASON`); a Direct ask and holding a Journey already under way are kept. Rules tests and the Seam 1 test (the Director scripted to pick the Journey on the hello) cover it.
- Rerun with a fresh commitment User: "hey! just got home" → Casual, "A commitment follow-up to ask by today goes first: Casual, so it is asked; the Journey waits for the next Opening."; Zeph: "Heyy welcome back! 😄 / How'd it go — and did you end up calling your mum like you were planning to?"; Curiosity raised, Explore pending. "haha yeah I did, she was happy" → Understand, "Due Journey at an Opening: their reply winds down the call topic calmly…"; Explore in progress; Zeph: "Aw good, glad it landed well… / Random one — when a mate goes quiet on you for a few days, no reply, does that get to you or are you easy about it?" (reason not said).
- Conversation end: overdue User whose Journey was taken 2 → 0; a count-0 User who stayed Casual mid-story 0 → 1; the struggling User's Journey stayed at 2 (no Due Journey is recorded while struggling). That User also got a second Understand Journey from a new Formulation the Conversation-end models wrote (count 0), as normal.

## Completion

- Completed: 2026-12-10
- Commit: 07aaf8ff (merge into main; work in c0b7d0c6, a2aba8ce, 212de950, 26b9c308, 54e5d106, 9c68c931, 16265d09)
