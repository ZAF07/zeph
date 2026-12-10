# 03 — Reflect and Act invitations move to the Director

Status: ready-for-agent
Type: feature
Track: A
Blocked by: 01
Grill: Q1, Q8

## What to build

Today the "start Reflect" and "start Act" invitations are Journey invitation Curiosities that the Casual Planner asks. Curiosity rules hold them back: spacing, the per-Need treatment and the brush-off back-off. After issue 01, a Due Journey skips the Casual Planner, so the invitation must move.

The Director becomes the one starter for every stage:

- When the Due Journey is an unstarted Reflect or Act Journey and the message is an Opening, the Director picks that stage. Its Stage Planner's reply **opens with the invitation**, worded from the Admin-edited invitation lines ("want to look at what it means for you, now or another day?").
- The User's answer (now, a time, not now, no) is judged and applied as today. With "now", the planner goes straight into the first step.
- The Journey invitation Curiosity is retired. Code no longer writes one, the Casual Planner no longer sees or asks one, and its Curiosity-rule special cases are removed.
- Waiting invitation Curiosities: a migration closes them. Their Journeys stay unstarted Reflect or Act Journeys, which the Due Journey order (issue 01) already ranks next after carrying on.
- Only Journey rules apply now: never while struggling, the weekly cap, and the rests.

Update the Reflect and Act Stage Planner prompts and the Director prompt with `reload_prompt_unless_edited`.

## Acceptance criteria

- [ ] Running-app test: a User with an unstarted Reflect Journey says "haha yeah". The Director picks Reflect and the reply opens with the invitation. "Now" starts Meaning in the same Conversation.
- [ ] Running-app test: "another day" stores the time, "not now" is due from tomorrow, and a "no" rests it (issue 02 rules).
- [ ] Running-app test: no Journey invitation Curiosity is written when a Formulation becomes Supported and relevant, or after a Reflection for an Act Tier User. The Journey is still made.
- [ ] Migration test: waiting invitation Curiosities are closed, and their Journeys stay as they were.
- [ ] Eval cases added for the Reflect and Act Stage Planners opening with the invitation. Not run.
- [ ] `/run`: a worktree User with a Supported and relevant Formulation gets the invitation at an Opening and says "now".

## Blocked by

- 01

## Comments
