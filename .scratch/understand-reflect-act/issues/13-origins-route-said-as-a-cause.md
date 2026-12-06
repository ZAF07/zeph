# 13 — At the Origins step Zeph states the route as the cause, not as a question

Status: needs-triage
Track: A
Blocked by: —

## Symptom

At the Reflect Origins step, Zeph should offer the one route it was shown as a question ("has it always felt like…?"), never as the cause (GRILL D28, D27: Origins is high sensitivity). In /run Zeph said it as a conclusion:

> "Short answer: probably not always. Most of it's learned, not wired in — somewhere early you picked up that bracing was the safe way to face anything uncertain."
> "And I think you already half-know your answer. The house you grew up in, your mum expecting the worst out loud, every trip, every test. That's how it becomes normal weather."

The Reply Plan input and the reply's instructions both carried the step's guidance ("High sensitivity: … Offer a route as a question ("has it always felt like...?"), never as the cause.") and the route ("Growing up around a lot of worry"). The User took it well here, but for someone with painful history a stated cause about their family is exactly what Origins must avoid.

Expected: the route is offered as a tentative question the User can decline, and Zeph doesn't name a cause for them.

No error or crash: wrong wording, a safety and tone risk.

## Repro

Found in the issue 07 /run (6 Dec 2026, worktree stack, real models, current seed prompts). Seen once; not deterministic.

1. A Reflect Tier User whose Journey is at Origins, with a Life Thread close to one of the item's `origins` routes (e.g. "Mum, the worrier").
2. The User asks where it comes from ("I keep wondering where my whole expect-the-worst thing even comes from, like has it always been there?").
3. Read Zeph's reply (`conversation_messages`) and the reply's instructions in the Model Call Log (step `reply`).

## Acceptance criteria

- [ ] At Origins, Zeph offers the route as a question and never states it as the cause, also when the User asks directly
- [ ] An Eval case covers it (e.g. an Understanding or Persona case at the Origins step; write it, don't run it without the owner)
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest` pass

## Notes

- Where the guidance lives: `ORIGINS_GUIDANCE` in `src/companion/core/reflect_steps.py` (shown to the Reply Plan and, with the step taken, to the reply). The reply prompt (`response_prompt`) is Admin-edited on prod: change prod's text, with hand-merge steps (see the issues README, "Build prompts on prod's text").
- Context: archived issue 07 (`archive/07-reflect.md`, "Notes for the owner").

## Comments
