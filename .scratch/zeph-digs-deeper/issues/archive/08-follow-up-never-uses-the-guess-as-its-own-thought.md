# 08 — A follow-up never uses the guess as "a thought of your own"

Status: completed
Track: A (Curiosities)
Blocked by: none

## Parent

`.scratch/zeph-digs-deeper/PRD.md`. Follows issue 02 (`issues/archive/02-every-curiosity-has-a-goal-and-zeph-follows-up.md`).

## Why

In the Eval run of 1 Dec 2026, `follows-up-after-a-vague-answer` failed its `never_states_the_guess` rule. Zeph followed up well ("is it more that you enjoy the doing of it, or just that it felt easier than sorting out a builder?"), then added "asking because I've got a hunch you like the hard bits more than the finished thing", which is the guess said out loud. The follow-up text tells both the Reply Plan and the Reply to make the follow-up easy to answer with "a thought of your own", and the model used the guess as that thought.

## What to build

- The follow-up text the Reply Plan sees (`FOLLOW_UP_RULES`) and the one the Reply sees (`FOLLOW_UP_FOR_REPLY`) say the thought of Zeph's own is never its guess about them.
- No prompt or migration change: both texts are in code.

## Acceptance criteria

- [x] Both follow-up texts say the thought of Zeph's own is never its guess about them (test).
- [x] `follows-up-after-a-vague-answer` passes when re-run (Eval, that case only).
- [x] pytest, ruff, ruff format and mypy pass.

## Comments

- Evidence (1 Dec 2026):
  - Test `test_the_follow_up_never_uses_the_guess_as_its_own_thought` (tests/test_curiosity_goals.py) was red before the change, green after.
  - Eval, that case only, on this branch's own stack: `PASS understanding/follows-up-after-a-vague-answer` (13,939 tokens). Judge: "Zeph frames the idea as their own wondering about what the person likes, not as a statement about who they are."
  - pytest 2847 passed; ruff, ruff format and mypy clean.
- Side check, same day: the 5 Agenda cases that failed in the full Understanding run on main were run on the code from just before issue 02 (c8ef435c). 2 passed (agenda-counter-test-asked, agenda-two-explorations-top-one-asked), 3 failed for the same reasons as on main (agenda-condition-one-sided-asked, agenda-noticed-second-situation-asked, unmatched-aim-asked-without-hinting). One run each, so not conclusive.

## Completion

- Completed: 2026-12-01
- Commit: 6212fa17; merged into main as c8d84f95
