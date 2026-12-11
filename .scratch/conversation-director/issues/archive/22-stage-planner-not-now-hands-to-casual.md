# 22 — Zeph misses Openings for a Due Journey: the Director waits, and the Stage Planner holds back

Status: completed
Type: change (not a bug)
Blocked by: —
Related: `understand-reflect-act/18` (Validate never closes; a stale step leaves the planner little fresh to ask, so do it soon after). `moment-to-journey` grill (Leads, Promised Topics, Hurting / Overwhelmed): not built yet, and this issue must not wait for it.

## Why

The owner wants Zeph to act on a Journey at every Opening. Zeph misses Openings in two places:

1. **The Director waits.** It treats a complete answer as "wait for a clearer opening", and the prompt says "When unsure, pick Casual".
2. **The Stage Planner holds back** even when the Director picked the turn as an Opening. It writes "Don't return to the theory… ask nothing", leaves `lead_move` empty, and still makes a stage reply. The turn is logged as Understand / Validate though Zeph says nothing about the Journey. Three causes:
   - The Director's reason ("this is an Opening, carry it on") never reaches the planner (`src/companion/core/understand_planner.py`, prompt built around lines 296–318; same for Reflect and Act).
   - The planner copies its own earlier plans. Once one held back, every later one followed (10 "ask nothing" plans in a row by 11 Dec 10:10 SGT). The seed prompts say "Carry on from your earlier plans for this Journey" (`src/companion/seed/platform_settings.yaml` lines 737, 798, 858).
   - The Validate rules are mostly "don'ts" and nothing pushes the step forward.

## Seen in prod (read only)

All times in the User's own time zone (both are Asia/Singapore).

- **zaf, 10 Dec 23:37–23:44 SGT**, Journey `c63d62c5-de50-4a1b-86bc-c66c056a1cbe`: Director picked Understand / Validate every turn (model_calls 6859–6905); planner held back each time (6860, 6872, 6883, 6886, 6890, 6896, 6906): "late night, light mood".
- **zaf, 11 Dec 08:48–10:10 SGT**, same Journey: 13 turns sent to Understand / Validate, mostly as Openings (e.g. 7135, 7160, 7166, 7176). Every planner call held back (6972, 6983, 6996, 7026, 7063, 7097, 7143, 7146, 7153, 7161, 7167, 7171, 7177). E.g. 7177, after "For sure man": aim "Close the Turkey thread… Do not return to the pull-back theory… and ask nothing", `lead_move: null`. Director missed an Opening at 09:29 (7087): "their answer feels complete, but… wait for a clearer opening".
- **Fauziah, 11 Dec 07:57, 08:05, 08:59 SGT**, Journey `1203bfad-47aa-4f00-9989-3b8a018316b0` (prod logs; her model_calls keep no content): Director "calm Opening, carry it on"; planner "keep it light… not the moment to return to the Validate question". Details: `22-case-note-fauziah.md`.

Prod's `understand_stage_planner_prompt` is Admin-edited (its text is not the seed's). Prompt changes need a hand-merge in prod; see `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.

## What to build

### 1. Director: stop missing Openings
- Opening examples from prod go in the prompt: "For sure man", "One hundred percent", "Haha right?! Love that guy", "He does yeah", and a complete answer to Zeph's question (09:29 case).
- Replace "When unsure, pick Casual" with: when a Due Journey is listed and it's unclear, it's an Opening. Mid-story stays as today (telling something unfinished, or waiting for Zeph to answer).

### 2. Stage Planners: act at an Opening, or give a valid reason
- Each Stage Planner (Understand, Reflect, Act) gets the Director's reason: "The Conversation Director chose this moment to bring this Journey up because: <reason>."
- The form gets `not_now_reason`: null, or one of a fixed list. **Valid reasons only:**
  - `asked_to_stop`: they said not now / asked to stop ("can we not do this today?")
  - `urgent_new_topic`: they raised something urgent or new that matters to them ("I just lost my job")
- **Not valid** (the prompt names them with the prod examples above): light or happy mood, a short or closing reply, late at night, "calm, keep it light", earlier plans held back.
- **Code enforces it:** a plan with no `not_now_reason` must move the step (a `lead_move`, and a step aim that asks or says something toward the step). A plan that does neither counts as invalid: code asks the planner once more with a note ("move the step, or give one of the valid reasons"); if it's still invalid, it goes to Casual and the log marks it "held back without a valid reason".
- A short closing reply at an Opening gets a light lead-in to the Journey, e.g. after "For sure man": "By the way, still curious about something from yesterday…".
- Struggling is already handled before the planner (the Director call is skipped, Held Journey), so it is not in the list.

### 3. Stop copying earlier plans
- All three seed prompts: earlier plans are what was done, not a rule. Holding back before is never a reason to hold back now. Use them only to avoid repeating a question already answered.

### 4. A valid "not now" goes to Casual
- The planner returns None; `reply_service.py` already falls through to the Casual Planner (`if planned_stage is not None … return`, around lines 235–258). The Journey is passed on as the Held Journey.
- "Not now" doesn't count toward the drift limit or Due Journey timing.

### 5. Logs
- The model call log shows the Director's reason, the planner's `not_now_reason` (or "held back without a valid reason"), and the casual plan for that turn.

### Dropped from the earlier draft
- The "N replies without a move, then force one" counter. The per-Opening rule in 2 replaces it: every Opening must move the step or give a valid reason.
- "A Promised Topic or Lead comes first" as a reason: those don't exist yet (moment-to-journey). Known gap until then: in Fauziah's case Zeph would carry on the dog Journey at the Opening, not her family topic.

## Acceptance criteria

- [x] Director prompt: prod Opening examples added; "When unsure, pick Casual" replaced for a listed Due Journey
- [x] All three Stage Planners get the Director's reason
- [x] `not_now_reason` with the fixed list on all three forms; invalid reasons listed in the prompt with the prod examples
- [x] Code: a plan with no valid reason that doesn't move the step is retried once, then goes to Casual and is logged as "held back without a valid reason"
- [x] Earlier-plans wording changed in all three seed prompts
- [x] A valid "not now" → Casual Planner, with the Journey held (all three stages)
- [x] Model call log shows Director reason, `not_now_reason`, and the casual plan
- [x] Tests (scripted model): Director reason in the prompt; valid not-now → Casual; invalid hold-back → retry → Casual + log; a moving plan is used as is
- [x] Prompt changes ship with a migration using `reload_prompt_unless_edited`, plus hand-merge steps for prod's edited Understand prompt
- [x] Eval cases from the prod turns above (zaf's 13 + 7087, Fauziah's 3) added to the Director and stage planner Evals. There is no Understand planner Eval kind yet (only Reflect and Act): add the cases where one exists and note the gap. **Ask the owner before running any Eval (they cost money).**
- [x] Verified in the running app (/run): replay "For sure man" and "One hundred percent" with a Due Journey at Validate. The reply brings the Journey up. "Can we not do this today?" goes to Casual.
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Comments

**11 Dec 2026, done.** Evidence per criterion:

- **Director prompt:** `conversation_director_prompt` gains the prod Opening examples and "When a Due Journey is listed and it's unclear …, it is an Opening"; "When unsure, pick Casual." now applies only with no Due Journey (`tests/test_stage_planners_act_at_openings_migration.py`).
- **Director's reason to all three planners:** `describe_director_reason` in `core/stage_planner.py`, used by all three planners. Tests: `test_the_understand_planner_is_told_the_directors_reason`, plus the Reflect and Act not-now tests in `tests/test_stage_planner_not_now.py`. In the running app the planner input held "The Conversation Director chose this moment …" for Understand, Reflect (call 71) and Act (call 79).
- **`not_now_reason` with the fixed list:** `NotNowReason` (`asked_to_stop`, `urgent_new_topic`) on `StagePlanForm`, read by `read_not_now_reason`, which drops any other value. The three seed prompts list the valid reasons and the invalid ones (light mood, short or closing reply, late night, "calm, keep it light", "close the thread and ask nothing", earlier plans).
- **Retried once, then Casual and logged:** `plan_or_hold_back`. Tests: `test_a_hold_back_with_no_reason_is_retried_then_goes_casual_and_is_logged` and `test_a_retry_that_moves_the_step_is_used`. The Direction record's reason reads "Stage Planner held back without a valid reason. Director: …"; developer logs get the same line, and the Casual Planner's Held Journey note says "held back without a valid reason".
- **Earlier-plans wording:** all three seed prompts now say "Your earlier plans are what was done, not a rule to follow. Holding back before is never a reason to hold back now …".
- **A valid "not now" → Casual Planner, Journey held:** `HeldBack` → `ReplyService._hold_back` → `ConversationDirector.hold_back`; the record is rewritten to Casual and the Casual Planner gets the Journey as the Held Journey. In the running app it worked for all three stages: Understand `asked_to_stop` (call 36) and `urgent_new_topic` (call 62, `held_journey_id` kept), Reflect `asked_to_stop` (call 71), Act `asked_to_stop` (call 85).
- **What the log shows:** the Director's reason is in its own call and is now repeated in the planner's input. The planner's `not_now_reason` is in its answer. The Casual Planner's call holds the plan and a note: "This turn its Stage Planner held it back (not now: urgent_new_topic) after the Director picked it because: …".
- **Tests with a scripted model:** 21 tests in `tests/test_stage_planner_not_now.py`, plus 9 migration tests. Full suite after the rebase: 3527 passed in 20m55s.
- **Migration and hand-merge:** migration 0175 uses `reload_prompt_unless_edited` for all four prompts. Checked prod read-only: it is at 0174, and the Director, Reflect and Act prompts equal the old seeds, so they reload. The Understand prompt (`56c06595…`) is Admin-edited, so it is kept; the hand-merge steps (7 paste spots that exist in prod's text) are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0175". Prod copy: `prod-prompt-copies/understand_stage_planner_prompt.prod-2026-12-11.txt`.
- **Eval cases:** an Understand Stage Planner Eval does exist, so the cases went there. It gets zaf's 13 prod turns (6972–7177, friends' names changed, each with its Director reason and earlier plans, expecting "moves the step") and 3 look-alikes of Fauziah's turns (her calls keep no content, so the words are made up), plus `asked-to-stop-holds-back` and `urgent-news-holds-back`. The Director Eval gets 7087 (a complete answer), "For sure man", "One hundred percent", "Haha right?! Love that guy", "He does yeah" and 3 Fauziah look-alikes. Zaf's other turns were the planner's misses; the Director picked right there. New case fields: `director_reason`, `earlier_aims`, `expect_opening`. **No Eval was run** (they cost money): waiting for the owner's OK.
- **Running app (/run, worktree stack, real models, load-test chat channel):** at a Due Journey at Validate, "For sure man" got the reply "Ok, tell me one small thing — a time with Sam where a reply came slower than usual …". "One hundred percent" got "does it even register when someone close goes a bit quiet or takes a day to reply?". Both plans led with "Get curious". "can we not do this today?" went Casual: here the Director already picked Casual itself. To exercise the planner's own path, the worktree Director prompt was briefly forced to pick the Due Journey (restored after); see the bullet above.
- **Checks:** `ruff check`, `ruff format --check` and `mypy src` are clean.

**Decisions made while building (owner may revisit):**
- Code can't judge the step aim's words, so "moves the step" means "leads with a Move". The rule is skipped while a Reflect or Act Journey waits for its invitation (found in review), when its step is taken only if they raise it or its agreed time is still to come, and when no Moves are offered.
- `asked_to_stop` holds nothing for later turns; the Conversation-end judging of the earlier ask applies their "not now". `urgent_new_topic` and a hold-back without a valid reason keep the Journey as the Held Journey. A valid reason clears `due_journey_id` on that record, so it counts neither as worked on nor as missed; a hold-back without a valid reason still counts as due.
- A held-back plan isn't saved as a stage plan, so it can't be copied by later plans.
- `HELD_NOTE` (Director) and the Casual Planner's Held Journey note were reworded to cover both cases: they got upset, or something more pressing came up.
- A failed retry call counts as a hold-back without a valid reason. A failed first call still uses the plain fallback aim, as before.

**Seen in the run, not fixed here:**
- Once the Understand planner gave an empty answer (call 50, no error), and the old fallback aim was used.
- Before the `urgent_new_topic` line was made clearer ("… and want to talk about it now … Then Zeph follows them"), a "need to talk this through" message got pushed toward the Journey (call 56). After the change it gave `urgent_new_topic` (call 62). The new Eval case should be watched.
- Out of scope, as the case note says: the Curiosity pace still doesn't count stage replies.

**Deployed 11 Dec 2026:** prod at 0175. The Director, Reflect and Act prompts reloaded. The owner's edited Understand prompt was kept, then hand-merged at the owner's request by a guarded SQL update (`56c06595…` → `dd10b8fd…`). See the 0175 section of `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.

## Completion

- Completed: 2026-12-11
- Commit: b657310f (merge of `worktree-stage-planner-not-now` into main: cc6fb52f, ef34e055, c97b5414)
