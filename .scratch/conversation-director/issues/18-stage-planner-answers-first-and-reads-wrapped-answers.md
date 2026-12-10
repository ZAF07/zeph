# 18 — Understand Stage Planner answers first and stops chasing examples; planners read wrapped answers

Status: ready-for-agent
Track: A
Blocked by: 17

PRD: "Understand Stage Planner and Step Check". ADR-0045. Same prod chat as issue 17 (owner, 10 Dec 2026 17:35–18:28 SGT); read it read-only with `ssh zeph-deploy`.

## Why

Two problems on the Understand Stage Planner path.

**A. It chased examples instead of helping.** At Validate it asked for "one real moment" or "one specific friend" about 6 times in 20 minutes:

- After the User had already given real moments ("when I haven't seen my friends in a long time…", "I held it…", the housewarming).
- After "Am I wrong?" (17:42): one line of answer, then "think of one specific friend…".
- After "Do I really have to name a specific friend?" (17:53).
- After "Too confusing the way you talk. Keep it simple please" (17:51) and "I don't understand what you're saying" (17:44). The replies used abstract words like "the fast read" and "the example doesn't show what it looked like it showed".

The User never got a lean or a plain answer until code went Casual.

**B. Wrapped answers fall back to nothing.** At 17:55 the model wrote a reply in prose before its JSON, and at 18:14 it wrapped the JSON in ```json marks. `read_stage_plan_form` in `core/stage_planner.py` calls `json.loads` on the whole answer, so both failed. The plan fell back to `FALLBACK_AIM` ("Carry on gently…") with an empty Read. That's 2 of 24 Stage Plans in prod in the last 14 days. `act_planner.py` and `step_check_rules.py` (`read_step_verdict`) read the same way. Every other reader in `core/` first cuts from the first `{` to the last `}`.

## What to build

1. **Reading.** Give the Stage Planners (`stage_planner.py`, `act_planner.py`) and the Step Check (`step_check_rules.read_step_verdict`) the same "cut from first `{` to last `}`" step the other readers use. Prefer one small shared helper used by these three readers only. Don't touch the other readers (the other track works in parallel).
2. **`understand_stage_planner_prompt`, Validate and Recognise:**
   - When they asked a direct question ("am I wrong?", "what should I do?", "what would you advise?"), answer it properly first. A plain view or a small lean is fine; the step's question comes after, or waits.
   - Once they have told one or more real moments, don't ask for another unless it tests a different part. Never ask them to name a person again after they pushed back.
   - When they say they're confused, the next aim is short sentences in their own words: no new terms, no labels like "the fast read".
   - Don't repeat a question they already answered in this Conversation.
3. Give the planner what it needs to follow these: the count of earlier plans in this Journey and this Conversation that asked for a real moment, or just the earlier plans already shown. Use what's there before adding new input.
4. Migration reloads the prompt with `reload_prompt_unless_edited`. Check prod's stored copy read-only first.
5. **Eval cases (don't run them):** Understand Stage Planner cases from this chat: "Am I wrong?" → aim answers it first; "Do I really have to name a specific friend?" after two asks → no further ask for a name or a moment; "Too confusing… keep it simple" → short, plain aim with no new framing.

## Acceptance criteria

- [ ] A Stage Plan answer with prose before the JSON, or wrapped in ```json marks, is read (not the fallback), for the Understand, Reflect and Act Stage Planners and the Step Check (rules tests)
- [ ] Only those three readers change
- [ ] On a direct question, the plan's aim answers it first (Seam 1 test with a scripted plan, plus Eval case)
- [ ] After a pushback on naming someone, no later plan in that Conversation asks for a name (Eval case)
- [ ] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [ ] Eval cases added, not run
- [ ] Checked in the running app (`/run`): at Validate, "am I wrong?" gets an answer first, and a confused message gets a short plain reply; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- The Step Check's Validate rules (issue 17)
- The Casual Planner and what happens when the User is upset (issue 19)

## Comments
