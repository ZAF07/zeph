# 11 — Journey nudge

Status: ready-for-agent
Track: A
Blocked by: 03, 05

PRD: "Journey nudge". GRILL: Q3 (owner's example), Q3a.

## What to build

The Casual Planner can invite the User to start or carry on a Journey, so none sits forgotten.

- **The Casual Planner may offer a nudge** at an opening, never while the User is struggling, at most once per Conversation. It counts toward the weekly cap on Journey asks Zeph starts itself.
- **Can nudge:** started Journeys that are active or paused by brush-offs (after an Admin-set wait, 3 days to start), and waiting invitations.
- **Never nudges:** a Journey paused by a first "no" or a declined one.
- **On a yes,** it lists the Journeys by their plain names and lets the User pick. A pick (or "whatever you think") → the next Director turn uses that Journey, and a paused one un-pauses.
- **"Not now"** is a soft no: not a brush-off, and not counted.
- The Casual Planner sees Journeys only at this high level (plain name, stage, that they're on it), so it can also ask lightly how one is going.

## Acceptance criteria

- [ ] Seam 2: who can be nudged (active, brush-off paused after the wait, invitations) and who can't (paused by "no", declined) (tests).
- [ ] Seam 1: the owner's example: nudge → "oh yeah sure!" → list by plain names → pick → the next reply is planned by that stage; a paused pick un-pauses.
- [ ] At most one nudge per Conversation; none while struggling; it counts toward the weekly cap (tests).
- [ ] "Not now" counts nothing (test).
- [ ] The nudge wait is a Platform Setting.
- [ ] `/run`: with a paused Journey past the wait, casual chat nudges it, and picking it carries it on.

## Blocked by

- 03
- 05
