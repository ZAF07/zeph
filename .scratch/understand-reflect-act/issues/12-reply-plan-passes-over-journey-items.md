# 12 — The Reply Plan passes over the "start Reflect" invitation and Journey steps for Life Map Curiosities

Status: needs-triage
Track: A
Blocked by: —

## Symptom

With a Life Map Curiosity due, the Reply Plan almost never takes a Journey item, so Journeys don't move:

- **The "start Reflect" invitation** (a Journey invitation Curiosity) was listed **first** in the due Curiosities, yet over two Conversations (4 replies) the Reply Plan always brought up a Life Map Curiosity or followed a Learning Aim instead (`bring_up: []` for the invitation). It also left the invitation alone when the User raised the topic themselves ("I keep thinking about that thing you said, about me always bracing for the worst. it really fits" / "would you want to dig into it more with me sometime?"). Zeph started the Meaning conversation under its own natural-chat Learning Aim instead, so nothing was recorded and Journey judging never ran.
- **Journey steps**: with Meaning in progress, the Reply Plan wrote `"journey_step": null` on a casual hello, at a winding-down moment, and when the User asked outright ("want to go through where the bracing shows up for me?"), choosing a Life Map Curiosity ("is your brother close by…?") each time.
- With `curiosities_per_conversation` set to 0 in the worktree, it took every Reflect step at the first opening (Meaning, Origins, Costs and gains, What I see now), mostly as `raised_by_user: true`.

Expected: at an opening, a due Journey item (invitation or step) is weighed at least level with Life Map Curiosities, and is taken when the User raises its topic.

No error or crash: Journeys silently stall.

## Repro

Found in the issue 07 /run (6 Dec 2026, worktree stack, real models, `CHAT_CHANNEL_ADAPTER=load_test`, Reply Plan model `deepseek/deepseek-v4.1-flash-1017`, current seed `reply_plan_prompt`, which prod will also run after deploy). Not deterministic (model choice), but it happened every time with Curiosities on.

1. A Reflect Tier Admin User (so the Model Call Log keeps content) with a recognised Formulation (3 supporting Observations) and some Life Map gaps.
2. End a Conversation: the Formulation turns Supported and relevant and a `journey_invitation` Curiosity waits.
3. Open the next Conversation with casual messages ("hey zeph, nothing much going on today, just chilling", "kind of a slow evening, happy to chat about whatever"). Check `reply_plans.form->'bring_up'` and the invitation's `state` (still `waiting`).
4. Mark the Journey started (Meaning `in_progress`) and send openings, including the User asking to go through it. Check `reply_plans.form->'journey_step'` (null) and `journey_asks` (no row).
5. Set `curiosities_per_conversation` to 0 and repeat 4: the step is taken.

Settings at the time: `curiosities_per_conversation` 1, `curiosity_replies_between` 0 (lowered for the run), `journey_asks_per_week` 10 (raised for the run).

## Acceptance criteria

- [ ] At an opening with a Life Map Curiosity also due, a due Journey invitation or step is taken (or a clear, logged reason why not), reliably enough to move a Journey in a normal week of chat
- [ ] When the User's own message raises a Journey's topic, that step (or the invitation) is taken with `raised_by_user: true`
- [ ] Tests cover whatever rule or ordering decides it (webhook test with the scripted model, plus any plain rule)
- [ ] `/run` with real models and Curiosities on: invitation → yes → at least one step taken and judged
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`, `uv run pytest` pass

## Notes

- Likely the same area as issue 11 (a rescheduled step not taken): both are the Reply Plan not choosing `journey_step` / the invitation. Diagnose them together; one fix may close both.
- Context: archived issue 07 (`archive/07-reflect.md`, Evidence "/run" and "Notes for the owner"), archived issue 06 (the invitation was moved into the Share/Explore group of the due list after a similar finding), ADR-0043, `docs/message-pipeline/README.md` ("Journey next steps").
- Prompts: build any prompt change on prod's text plus unrun migrations (see the issues README, "Build prompts on prod's text").

## Comments

- 8 Dec 2026: Likely superseded by the Conversation Director release (`.scratch/conversation-director/`, ADR-0044/0045): Journey items move out of the single Reply Plan into their own Stage Planners, picked by the Director, so a Life Map Curiosity no longer competes with them. Don't fix it on the old Reply Plan. After that release, re-test; close as wontfix if it no longer happens, otherwise re-file against the Director or Stage Planners.
