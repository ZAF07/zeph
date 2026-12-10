# 17 — Validate revises the possible reason when their words keep not fitting

Status: ready-for-agent
Track: A
Blocked by: —

PRD: "Understand Stage Planner and Step Check" (Validate). ADR-0045. Builds on archived issue 05.

## Why

Prod, owner's own chat, 10 Dec 2026 17:35–18:28 SGT (Journey `c63d62c5…`, Formulation `3e97dec2…`). Read it read-only with `ssh zeph-deploy` (`conversation_messages`, `stage_plans`, `model_calls` step `step_check`).

The possible reason: "when someone they count on seems to pull back, they quickly read it as not being wanted, and the hurt comes out as sharp anger". Over 40 minutes the User's own words went against parts of it, again and again:

- "I held it I guess. I never said anything to them." (no sharp anger)
- "I think it's just how they are really" (culture, not "not wanted")
- Friends who reach out back "It doesn't really come up with them" (the sting is about one-way effort)

The Stage Planner saw it each time ("a part that may not fit … ready to judge") and set `check_step_exit` true 6 times. The Step Check said `not_reached` all 6 times, with notes like "they haven't said whether the theory fits". It waits for the User to say "it fits" or "it doesn't", which they never say in so many words. So the revise path in `core/step_check.py` (`_revise`, `revised_in_place`, `revised_into_new`) never ran. Zeph kept asking for examples to test a reason that had already failed. The User said "we're going in circles".

The revise code already works. The problem is the Exit criteria and the Step Check reading them too narrowly, plus what Zeph says straight after a revise.

## What to build

1. **Exit criteria for Validate (`exit_criteria_validate` in the seed Platform Settings).** Make Revised count when a real moment the User told goes against a named part of the possible reason, in their own words. They don't need to say "that's not me". Keep Rejected strict (they say clearly it isn't them). Keep "unsure" and "moved on" as not reached. Add a plain example taken from this chat: after telling a real moment, "I held it, I never said anything to them" against "the hurt comes out as sharp anger" → Revised, quote that line.
2. **Step Check prompt (`step_check_prompt`), only if the criteria alone don't do it:** when two or more of their own quotes go against the same part, judge Revised, not not reached.
3. **The reply right after a revise.** When the Step Check revises, the Journey goes back to Explore (in place) or a new Journey starts. On the next reply in the same Conversation, Zeph says plainly, in one or two short lines, which part didn't fit, using the User's words (e.g. "ok so it's not about feeling unwanted — it's that the effort only goes one way"). It does not say a new possible reason (Explore rules still hold) and does not ask for another example in that reply. Give the Understand Stage Planner a short "just revised: <what didn't fit, in their words>" line in its input for that one reply, and one line in `understand_stage_planner_prompt` saying what to do with it.
4. Migrations reload the changed prompts with `reload_prompt_unless_edited`. Check prod's stored copies first, read-only (see `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`), and write hand-merge steps in Comments if prod's text was edited.
5. **Eval cases (don't run them, Evals cost money):** Step Check cases for (a) this chat's "held it in" moment → Revised, (b) "just how they are" plus the Kris/Curtis contrast → Revised, (c) "hmm not sure" → not reached, (d) "that's me, like last week when…" → Recognised.

## Acceptance criteria

- [ ] A Validate Step Check on a transcript like the one above (a real moment that goes against one part) returns Revised with a word-for-word quote, and the Formulation is rewritten through the existing revise path
- [ ] "hmm not sure" and a topic change still stay not reached; a bare "yes" is still not Recognised
- [ ] The reply right after a revise names what didn't fit in their words, says no new possible reason and asks for no new example (Seam 1 test with `ScriptedChatModel`)
- [ ] Migrations use `reload_prompt_unless_edited`, each with its own test; prod's stored prompt checked read-only and noted in Comments
- [ ] Eval cases added, not run
- [ ] Checked in the running app (`/run`, worktree stack): a User at Validate whose moment goes against one part gets Revised and the plain "that part didn't fit" reply; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- How the Stage Planner asks questions at Validate (issue 18)
- Reading model answers wrapped in text (issue 18)
- What happens when the User is upset mid-Journey (issue 19)

## Comments
