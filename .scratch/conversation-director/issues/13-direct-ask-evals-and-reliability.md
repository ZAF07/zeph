# 13 — Direct ask: Eval cases and a reliability check

Status: ready-for-agent
Track: B
Blocked by: —

PRD: "Planners and the Reply Brief" (Act, Direct ask). GRILL: Q5, Q10. ADR-0044. Replaces understand-reflect-act issue 14 (`../../understand-reflect-act/issues/archive/14-reply-plan-direct-ask-reliability.md`), closed because issue 09 moved the Direct ask off the Reply Plan.

## Why

Issue 09 (`archive/09-act-stage-planner-and-direct-ask.md`) built the Direct ask through the Director and the Act Stage Planner, but:

- **There are no Eval cases for it.** No case file has `act_ask` or a Direct ask. The Director Eval has no Tier and can't expect a Direct ask, and the Act Stage Planner Eval only covers Journey steps.
- **Reliability was checked once per choice, not 5 times.** Old issue 14 saw the model miss about half the time; nobody has measured the new path.
- **One miss was seen in `/run`:** in a new Conversation after an offer in an earlier one, Eli's "still on the saying yes thing: what can I do about it?" was read as "practices now" without offering again. The planner sees only this Conversation's earlier Direct asks, but sees recent messages across Conversations.
- **Known weak spot:** the answer counts only if the Director picks Direct ask again on it (09 accepted this as is). That is the moment old issue 14 found unreliable.

## What to build

1. **Director Eval: Direct ask cases.** Extend the case shape (`core/evals/case_shapes.py`, `seed/evals/cases/conversation_director.yaml`) with the User's Tier, whether a Direct ask is open in this Conversation, and an expected `direct_ask`. Cases:
   - an Act Tier first ask (both kinds: about a Pattern they have, and with no Formulation) → Act, `direct_ask` true;
   - each of the four answers after an offer ("let's look at why now", "another day, Saturday 9am", "tell me your theory", "just practices") → Act, `direct_ask` true;
   - a general question and a passing mention → not a Direct ask;
   - a Reflect Tier User asking the same → not a Direct ask.
2. **Act Stage Planner Eval: Direct ask mode.** Extend `core/evals/act_planner_eval.py` and `seed/evals/cases/act_stage_planner.yaml` with cases with no Journey, written the way the reply path writes a Direct ask:
   - a first ask → `act_ask` filled with nothing chosen, and the aim offers the choice without naming a practice;
   - each of the four answers → `act_ask` with that choice;
   - a repeat ask in a new Conversation after an offer in an earlier one (the Eli case) → offers again, doesn't take it as "practices now".
3. **The Eli case.** Find why it was read as a choice and fix it (prompt wording or what the planner is shown). Code must never guess the User's choice.
4. An upset User gets no offer: code already skips the Director when they are struggling (`test_a_struggling_act_user_gets_no_offer`). No Eval case is needed; just confirm the test still holds.

Write the Eval cases; **don't run them** (evals cost money, the owner runs them).

## Acceptance criteria

- [ ] Director Eval cases as listed in 1, and the case shape reads Tier, an open Direct ask and `expect_direct_ask` (tests in `tests/test_eval_cases.py` / `tests/test_eval_helpers.py`)
- [ ] Act Stage Planner Eval Direct ask cases as listed in 2 (tests that they load and are written as the reply path writes them)
- [ ] The Eli case fixed, with a webhook test using the scripted model for any code rule
- [ ] `/run` with real models: 5 tries of each moment (ask then "now"; ask then "another time"), at least 4 correct each. Paste the `directions` rows (`direct_ask`) and the `direct_asks` rows. **This costs money: ask the owner before the run.**
- [ ] A changed seed prompt reloads with `reload_prompt_unless_edited`
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest` pass

## Code pointers

- `core/conversation_director.py` (`DIRECT_ASK_OPTION`), `core/direction_rules.py` (`handoff_choice`)
- `core/act_planner.py` (Direct ask mode, `practices_about`), `core/act_ask.py` (`DirectAsk.prepare` / `record`, `next_direction_of`)
- `core/evals/act_planner_eval.py`, `core/evals/understand_planner_eval.py` (shared helpers)

## Comments

- 9 Dec 2026: Made at triage, after closing understand-reflect-act issue 14.
