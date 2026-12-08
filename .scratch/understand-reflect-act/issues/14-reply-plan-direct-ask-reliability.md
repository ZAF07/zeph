# 14 — The Reply Plan reliably handles an Act Tier User's direct ask for help

Status: ready-for-agent
Track: B
Blocked by: —

## Parent

`archive/10-act-tier-direct-ask.md` (built the direct ask). `../PRD.md`: "Act Tier direct ask", user stories 16–24. `../GRILL.md`: D2, D24.

## What to build

Make the Reply Plan dependable at the two moments of a **Direct ask** (CONTEXT.md):

1. **The first ask.** When an Act Tier User asks for help with something about themselves ("what can I do about always saying yes to everyone?"), the Reply Plan fills `act_ask` with the case and nothing chosen, so the reply offers the choice in the spirit of the example lines, instead of going straight to practices.
2. **The answer.** When their next message answers that choice ("let's look at why now", "another day, Saturday 9am", "just practices", "tell me your theory"), the Reply Plan fills `act_ask` again with their choice. Without it no Formulation is made at once, no Understand Journey keeps the time, no Act Journey starts.

In issue 10's `/run` (6 Dec 2026, real models, `deepseek/deepseek-v4.1-flash-1017`) this worked about half the time: once the Reply Plan gave practices on a second topic without offering the choice, and once it answered "I want to understand why, can we work that out now?" with its own questions and `act_ask` null. Issue 10 already shows later Reply Plans the choice offered ("Direct ask for help … Offered them the choice; nothing chosen yet.") and says in the prompt that the answer must be filled; it is still worth checking in real chats.

Find out why it is missed and fix it: prompt wording, what the Reply Plan is shown, or a code backstop where code can tell (e.g. an earlier Reply Plan in the Conversation offered the choice and the reply plan returned none). Code must never guess the User's choice.

## Acceptance criteria

- [ ] Understanding Eval cases (write, never run; evals cost money, the owner runs them): a first ask fills `act_ask` with nothing chosen (both cases); each of the four answers fills its choice; a general question or a passing mention fills none; an upset User fills none
- [ ] Whatever prompt or code change is made has tests (webhook test with the scripted model for any code rule)
- [ ] `/run` with real models: of 5 tries of each moment (ask, then answer "now"; ask, then answer "another time"), at least 4 fill `act_ask` correctly; paste the `reply_plans.form->'act_ask'` rows
- [ ] A changed seed prompt reloads with `reload_prompt_unless_edited`; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest` pass

## Notes

- Related: issue 12 (the Reply Plan passes over Journey invitations and steps for Life Map Curiosities). Same kind of problem, a different form field; whoever takes one should read the other.
- Code pointers: `core/act_ask.py` (section, reading, `describe_earlier_act_ask`), `core/reply_plan.py`, the `### act_ask` section of `reply_plan_prompt`.

## Comments

- 8 Dec 2026: Likely superseded by the Conversation Director release (`.scratch/conversation-director/`): the Direct ask moves from the Reply Plan to the Act Stage Planner. Conversation Director issue 09 checks whether this is covered and says so in its Comments. Don't work this on the old Reply Plan; close or re-file based on issue 09's finding.
