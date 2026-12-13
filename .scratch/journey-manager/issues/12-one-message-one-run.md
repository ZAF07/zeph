# 12 — One Message, one run

Status: ready-for-agent
Type: task
Track: either
Blocked by: none (owner runs it in parallel with 07's finish, 13 Dec 2026)
Grill: owner decisions taken during 07's replay (13 Dec 2026), below
PRD stories: none (found in 07's replay)

## Parent

`.scratch/journey-manager/PRD.md`; found in issue 07's replay of the owner's 11 Dec chat.

## Problem

People text in bursts: one Message is several texts seconds apart. Zeph gathers them into one Message and answers once the User pauses (`message_wait_*` settings; prod waits 2–12 s after a text and at most 15 s from the first). The owner's gaps are 5–25 s, so the reply often starts mid-burst. Each new text throws that reply away and starts again on everything so far (`ReplyAttempt.drop`, `_start_over_reply_being_written`).

What a thrown-away try already did stays:

- **The Director's decision is saved** (`directions`), and Drift is read from the latest one. In 07's final run, one 7-text burst about the friends and the mentor counted 3 Drifts (17:45:35, 17:45:41, 17:46:10 SGT), went past the limit of 2, asked "go on now or later?" and then went Casual for the rest of the chat.
- **The Journey check's memory updates** (Journey questions answered, matching words, knowledge landed) and state changes may be saved by a try that is later thrown away.
- **Stage Plans and model calls** of thrown-away tries stay (the measures already skip superseded plans).
- The Understanding, Director and planner run 3–4 times per burst (cost and time).
- **The Safeguard runs once per text** as each arrives (`ReplyGate.screen`). It already reads the whole Conversation each time.

## Owner's decisions (13 Dec 2026)

- **The Safeguard runs once per Message**, after the wait, on the whole Conversation, not once per text. Owner accepted that a Crisis Reply then waits for the pause (up to `message_wait_cap_seconds`, 15 s on prod).
- **The Understanding and the rest of the reply path run once per Message, on the whole Conversation.** A try thrown away by a new text leaves no trace: no Direction record counted, no Journey memory or state change, no Stage Plan or Casual Plan kept as if it were a reply.
- **The wait stays as it is.** Admins can raise the `message_wait_*` settings.

## Overlap with issue 07 (still on its branch when this was filed)

Issue 07 (branch `worktree-journey-manager-07-replay-counts`, merging to main soon) changes the same area: `core/direction_rules.py` (`LeaveReason`, `hold_on_journey_talk`, `drift_taken_back`), `core/conversation_director.py`, `core/understand_planner.py` (takes a Drift back after the Journey check via `directions.replace`), `core/journey_check.py` (`spoke_to_it`), `core/journey_memory.py` and the Director prompt (migrations 0197, 0198). Rebase onto main once 07 is merged, before the full test run; renumber migrations then. Keep 07's rules: when a dropped try's Direction record is removed, the Drift take-back must still find this reply's record.

## What to build (to plan in detail with `/implement`)

- Read `docs/message-pipeline/README.md` first (reply gate, Message wait, ReplyAttempt).
- Safeguard: move the crisis check from each text (`screen`) to the Message, once, after the wait, before the house rules; keep "a crisis never counts toward the Daily Message Limit", the Crisis Reply sent at once when found, and Delete My Data cancelled.
- Thrown-away tries: either hold every write until the try is known to be the one sent, or undo a dropped try's writes (Direction records, Journey check updates, plans). Pick the simpler one that has no race with a try still finishing its model call.
- Drift, turns held and natural stops then count once per reply sent.

## Acceptance criteria

- [ ] A burst of texts gets one Safeguard call, after the wait, that sees every text
- [ ] A crisis text in a burst still gets the Crisis Reply, and nothing else is sent for that Message
- [ ] A try dropped by a new text leaves no Direction record, Journey memory change, state change or plan behind
- [ ] A 7-text burst on the Journey's own topic counts at most one Drift
- [ ] `/run`: a burst posted to the worktree's webhook shows one Safeguard call and one counted Direction in the Model Call Log

## Comments

### Prod evidence (owner's pointer; read-only, 13 Dec 2026)

The owner's reply to the 4-text burst at 19:29 SGT on 11 Dec 2026 ("What do you mean?" / "And yes of course" / "He's ALWAYS been like that" / "The few times he actually reaches out was during Covid", sent 19:29:27–19:29:51) made 13 model calls for one answer:

| SGT | Step |
|---|---|
| 19:29:27, 19:29:30, 19:29:36, 19:29:52 | safeguard (one per text) |
| 19:29:35, 19:29:41, 19:30:00 | understanding |
| 19:29:48, 19:30:06 | conversation_director |
| 19:29:52, 19:30:09 | understand_stage_planner |
| 19:30:16 | reply |
| 19:30:20 | settings_claim_check |

The target is one of each: safeguard, understanding, conversation_director, planner, reply (plus the checks after it).

### Plan and owner's choice (13 Dec 2026)

Owner picked the **undo log** (over holding writes, or letting big Journey check changes make the try final). A DB transaction per try was ruled out: it would hold row locks for 20–40 s.

- **Safeguard once per Message.** Each text is only saved as it arrives (`ReplyGate.save`). After the wait, the try asks the Safeguard once about the texts it hasn't passed yet (`PendingMessage.not_checked`), with the rest of the Conversation as context (`Safeguard.assess(conversation_id, snapshot, texts)`; "Latest message to classify" now holds all of them). A crisis is kept on the Message (`crisis_found`) so a try dropped before the Crisis Reply goes out doesn't ask again; the Crisis Reply settles the try (`start_sending`), then `ReplyGate.answer_crisis` sends it (unless one just went out), records the Safeguard Event and cancels Delete My Data. No prompt change, so no migration.
- **Undo log.** `ReplyAttempt.undo_log` (`core/undo_log.py`). Every step that saves before sending notes how to take it back, next to the save: Understanding, Direction record, Stage Plans (`save_stage_plan`), Casual Plan, Journey memory (answers, words, knowledge landed, scope, planned questions), Journey check state changes (Share, Aware with any Reflect Journeys made, Rejected), Formulation revised in place or into a new one (`FormulationReviser._put_back_*`) and its memory move, Reflect's skipped Links. When a new text dropped the try, `IncomingMessageHandler._answer_message` takes it all back, newest first, on the User's line of replies, so the next try (queued behind it) never sees it.
- Not taken back: model calls and their Model Call Log rows, the Woven-in Check-in (already taken back as before), Gap notes and web searches for missing knowledge (true whatever the reply), Albums saved, the Message's count toward the Daily Message Limit (once per Message, as before).
- New repository methods: `delete` on understandings, directions, stage_plans, casual_plans, journeys, formulations; `journey_memory.delete_question`, `delete_words`; `formulations.replace_evidence`.

### Status (13 Dec 2026)

Built on main, before issue 07 merged. Tests: `tests/test_one_message_one_run.py` (Drift counted once over 3 tries; Aware + memory updates taken back; Revised in place and into a new Formulation taken back; all four go red with the take-back switched off), Safeguard tests in `tests/test_messages.py`. Next: wider test run, rebase onto main after 07 merges (check 07's Drift take-back still finds this reply's record), `/run`, review, docs.
