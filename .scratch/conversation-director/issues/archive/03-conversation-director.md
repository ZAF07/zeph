# 03 — Conversation Director

Status: completed
Track: A
Blocked by: 01

PRD: "Conversation Director". GRILL: Q2, Q6, Q8 and the Q6 clarification table. ADR-0044.

## What to build

The step after the Understanding that picks the **Direction** for each reply.

- A model call with its own prompt, Admin-set model and Model Call Log step.
- **Input:**
  - the Understanding,
  - the current Direction, turns held and drift count (drift is filled in by issue 10),
  - and the short Journey list (plain name, stage, step, status, whether it's ready or invited). Only options code allows are listed.

  It never gets step details, Curiosities or Learning Aims.
- **Output:** a Direction (Casual, or stage + Journey) and a one-line reason.
- **Code guards:**
  - Struggling or Safeguard → Casual, with no call.
  - No Journey that could be picked, and Casual already → Casual, with no call.
  - A stage above the Tier, a paused-by-"no" or declined Journey, or one over the weekly cap is never listed.
  - A failed call keeps the current Direction (or Casual).
- A **Direction record** is saved per reply (Direction, Journey, reason, turns held), and the Director sees the Conversation's earlier ones.
- Until the Stage Planners exist, a stage Direction still goes to the Casual Planner (with its Journey section). The record shows what the Director picked.
- Add Eval cases for the Director (don't run them).

## Acceptance criteria

- [x] Seam 2: each guard and each skip case (tests).
- [x] Seam 1: a User with no Journeys makes no Director call; a User with an active Journey does, and the Direction record holds its pick and reason; a struggling User skips the call.
- [x] The Director's call is never shown step details, Curiosities or Learning Aims (test on what the scripted call received).
- [x] The Admin can set the Director's model; its prompt is on the prompts page; its step shows in the Model Call Log.
- [x] `/run`: a Conversation with and without Journeys; the Model Call Log shows the Director step only when expected, with its reason.

## Blocked by

- 01

## Comments

**8 Dec 2026: what was built**

- **Rules (Seam 2)** in `core/direction_rules.py`, plain code:
  - `journeys_to_list` lists what the Director may pick. A Journey is left out when it is ended, paused after a "no", above the Tier, or has no step left.
  - A Reflect or Act Journey that hasn't started is listed only while its invitation is waiting or asked, or while brush-offs pause it.
  - A Formulation's Understand Journey is listed from Explore, with no invitation.
  - `skip_reason`, `read_director_choice`, `fallback_choice` and `turns_held` are the other rules.
- **Service** `ConversationDirector` (`core/conversation_director.py`). It runs in `ReplyService` right after the Understanding, the step the issue names; the PRD's diagram puts it after Recall.
  - Prompt `conversation_director_prompt`, model `conversation_director_model`, thinking `conversation_director_thinking`.
  - Model Call Log step `conversation_director`, with the web label "Conversation Director".
  - A "Conversation Director" core service on Prompts & models.
- **Direction records** go in table `directions` (migration 0151, with its own test in `tests/test_directions_migration.py`). Each holds:
  - the Direction and its Journey (set to null when the Journey is deleted);
  - the reason;
  - turns held;
  - the drift count (0 until issue 10);
  - `asked_director`.

  A record goes with its Message, Conversation and User.
- **Choices I made, for the owner to check:**
  - **Weekly cap.** With the cap reached, the current Direction's Journey and a Journey whose agreed time has come are still listed. Carrying on, or a Follow-up, isn't a new ask Zeph raises; this matches how `offered_step_of` treats a due Follow-up.
  - **Empty list.** With no Journey listed, the call is skipped even when the current Direction was a stage whose Journey can no longer be picked. Casual is then the only choice, so a call would add nothing.
  - **Safeguard.** "Safeguard → Casual" means a Safeguard Event since this Conversation started. A crisis text itself never reaches the reply path.
  - **Thinking off by default** for the Director: GRILL Q8 asks for a small, fast call. It is on the "thinking off" list in `tests/test_model_defaults.py`, and an Admin can switch it on.
  - **No direction line in the reply's instructions yet.** Issue 01's notes said issue 03 would add one, but issue 03 doesn't ask for it, and every Direction still goes to the Casual Planner. Adding it now would change the reply prompt for nothing. It belongs with the Stage Planners (issue 05).
- **Eval set "Conversation Director"** with 8 seed cases in `src/companion/seed/evals/cases/conversation_director.yaml`, **not run**. A case builds the Director's real input with `describe_for_director` and passes when the Direction, and the Journey for a stage, match. The cases cover:
  - small talk, which stays Casual;
  - they raise the Journey themselves;
  - holding the Direction while they answer;
  - tired, which goes Casual;
  - ready to share, and they talk about it;
  - invited, and they talk about something else;
  - invited, and they say yes;
  - paused, and they don't raise it.

**Evidence**

- **Seam 2:** `tests/test_direction_rules.py`, 19 tests. They cover:
  - each guard: struggling, Safeguard, no Journey;
  - each listing rule: Tier, paused by "no", ended, invited only, brush-off pause, weekly cap;
  - reading and refusing picks;
  - the fallback;
  - turns held.
- **Seam 1:** `tests/test_conversation_director.py`, 10 tests on the running app with real Postgres:
  - no Journeys → no Director call, and the record is Casual with "No Journey could be picked";
  - an active Reflect Journey → one call, and the record holds the pick (`reflect`, that Journey) and the reason;
  - turns held count on, and the second call sees the earlier record;
  - struggling → no call;
  - Safeguard set off in the Conversation → no call;
  - a failed call keeps Reflect;
  - an off-list pick → Casual;
  - an Admin sets the model and thinking, and the call uses them; the core service lists its prompt, model and thinking keys.
- **Never shown step details, Curiosities or Learning Aims:**
  - One test checks that the scripted Director call's input holds neither the step goal, the hypothesis nor the Learning Aim's text.
  - Another seeds a real "start Reflect" invitation Curiosity. The Journey is listed as invited, and the Curiosity's question isn't in the input.
- **`/run`** on the worktree stack, with the main stack's data copied in by `make db-copy`, the real models, and only the chat channel swapped (`CHAT_CHANNEL_ADAPTER=load_test`):
  - **Without Journeys** ("just got home from the gym"): the steps were Safeguard → Understanding → Casual Planner → Reply, with no Director. The record was `casual`, "No Journey could be picked: Casual.", `asked_director` false.
  - **With a Journey:** I seeded the Reflect Tier, a Formulation "Saying yes to extra work" and a Reflect Journey at Meaning with SQL. Then I sent "my manager asked me to take on another project today and of course I said yes again". The steps were Safeguard → Understanding → **Conversation Director** → Casual Planner → Reply.
    - The Director picked `reflect` on that Journey: "They've flagged the automatic-yes pattern themselves, which fits the Reflect Journey on saying yes to extra work."
    - Its input had only "[1] Saying yes to extra work: Reflect, step Meaning, active.", with no step goal, hypothesis, Curiosity or Learning Aim. It also had the earlier Casual record.
  - **Next message** ("it's like the word gets stuck"): `reflect` was held, turns held 2.
  - **A struggling message:** no Director call; the record was `casual`, "They are struggling: Casual, to listen."
  - **Dashboard, as an Admin:**
    - The Model Call Log lists "Conversation Director" only in the two traces for messages sent with the Journey.
    - The trace page has a "Conversation Director" card whose response shows the direction, journey and reason.
    - Prompts & models has a "Conversation Director" section, "Every Message with a Journey to pick · after the Understanding".
  - **Side note, not from this change:** messages 3 and 4 share one log trace, because I sent message 4 before message 3's reply had gone out. Each still got its own Direction record.
- **`/code-review`:**
  - Spec found no missing requirement. It found the Curiosity test weak, since no Curiosity was seeded; that is fixed with the invitation test. It also flagged the cap and empty-list choices above, which are now noted.
  - Standards found no hard breaks. The repeated "turn/turns" wording, a dead branch in the listing and one packed expression are fixed. Reading JSON from an answer is a pattern already copied across the repo, so it is left as it is.
- **Checks:**
  - ruff, ruff format and mypy (329 files) are clean.
  - Web lint, format, typecheck and vitest: 931 passed.
  - The first full `uv run pytest` gave 2961 passed and 4 failed. All four were lists in older tests that needed the new step (the thinking-defaults list, and the tables a cancelled Delete My Data leaves alone). They are fixed. The rerun after the review fixes: **2967 passed** (6 min 54 s).

## Completion

- Completed: 2026-12-08
- Commit: 386f3fc2 (merged to main; work in 9c81605c, 1d5ac62f, 386f3fc2)
