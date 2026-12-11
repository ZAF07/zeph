# 22 — Zeph misses Openings for a Due Journey: the Director waits, and the Stage Planner holds back

Status: ready-for-agent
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

- [ ] Director prompt: prod Opening examples added; "When unsure, pick Casual" replaced for a listed Due Journey
- [ ] All three Stage Planners get the Director's reason
- [ ] `not_now_reason` with the fixed list on all three forms; invalid reasons listed in the prompt with the prod examples
- [ ] Code: a plan with no valid reason that doesn't move the step is retried once, then goes to Casual and is logged as "held back without a valid reason"
- [ ] Earlier-plans wording changed in all three seed prompts
- [ ] A valid "not now" → Casual Planner, with the Journey held (all three stages)
- [ ] Model call log shows Director reason, `not_now_reason`, and the casual plan
- [ ] Tests (scripted model): Director reason in the prompt; valid not-now → Casual; invalid hold-back → retry → Casual + log; a moving plan is used as is
- [ ] Prompt changes ship with a migration using `reload_prompt_unless_edited`, plus hand-merge steps for prod's edited Understand prompt
- [ ] Eval cases from the prod turns above (zaf's 13 + 7087, Fauziah's 3) added to the Director and stage planner Evals. There is no Understand planner Eval kind yet (only Reflect and Act): add the cases where one exists and note the gap. **Ask the owner before running any Eval (they cost money).**
- [ ] Verified in the running app (/run): replay "For sure man" and "One hundred percent" with a Due Journey at Validate. The reply brings the Journey up. "Can we not do this today?" goes to Casual.
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass
