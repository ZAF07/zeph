# 15 — Share says the possible reason without asking first

Status: needs-triage
Type: bug

## Symptom

At an Understand Journey's Share step, Zeph is meant to ask whether the User wants to hear its possible reason, and only say it after a yes (ADR-0045). Seen instead (10 Dec 2026, `/run` for zeph-leads-journeys issue 01, worktree stack, real models):

1. Formulation ready to share, Director picked Understand, planner planned Share. Its `step_aim` twice said "ask whether they want to hear the theory … without saying the possible reason yet", and the Reply Brief said the same ("Don't say the possible reason Zeph has in mind yet: only ask whether they want to hear Zeph's theory"). The reply answered only the small talk both times ("Hey! Good, thanks…", "Chill and boring is honestly a solid combo sometimes"), and never asked.
2. The User then said "haha yeah". The Director's reason: "They said yes to hearing the theory". The planner set `check_step_exit` true and planned to say the reason. The reply said it ("when someone close to you goes a bit quiet or distant, my guess is you don't chase it…").
3. The Step Check marked Share reached with outcome "haha yeah", and the Formulation became shared and Exploring.

Impact: the possible reason is shared with no permission, and a step is reached on words that answer nothing. Two parts:

- The reply skips the permission ask when the Brief also carries Moves (here Mirror and Get curious).
- The Director and the planner read their own earlier plans as if the ask was sent, so a plain "haha yeah" counts as a yes.

Zeph-leads-journeys makes this more likely: Zeph now leads into Share itself at Openings like "haha yeah".

## Repro

Not deterministic (real models). In a worktree stack with real models: a User with an unstarted Understand Journey whose Formulation is ready to share (e.g. 7 supporting Observations, none exploring). Send "hey! how's your day going", "pretty chill, just work stuff. nothing exciting", "haha yeah". Read `stage_plans`, `directions` and the replies in `conversation_messages`, and the Share step's `status` and `outcome`.

## Acceptance criteria

- [ ] The possible reason is never said on a Share reply unless an earlier reply in that Journey actually asked permission and the User's answer says yes
- [ ] A test covers it (a Share reply that didn't ask, then "haha yeah", doesn't share)
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Comments
