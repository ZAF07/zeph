# 14 — Bug: the nudge's list reply invents Journeys when the User has only one

Status: wontfix
Type: bug
Track: A
Blocked by: —

Found during the issue 12 `/run` (9 Dec 2026, worktree stack, real models).

## What happens

A Reflect Tier User with one Journey ("saying yes before checking") said yes to the Journey nudge ("haha sure, why not"). The Casual Planner answered `list` correctly, and the Reply Brief named only that one Journey. The reply named **two Journeys that don't exist**: "figuring out how work and the gym actually fit together…" and "being easier on yourself when a day doesn't go to plan", then asked "which one do you want to poke at?".

## Why (likely)

The list wording assumes several Journeys. The nudge note in the Casual Planner input says "name them all by the plain names above and ask which one", and the Reply Brief line says "Name their Journeys in their own terms, saying yes before checking, and ask which one they'd like to explore now". With one Journey, "which one" pushes the reply model to make up others. The code is in `core/journey_nudges.py` (`nudge_brief`, the list note) from issue 11.

## Expected

With one Journey, the list turn names it and asks whether they'd like to explore it now, with no "which one". The reply never names a Journey that isn't listed.

## Acceptance criteria

- [ ] With one nudgeable Journey, the list note and the Reply Brief ask about that Journey alone, with no "which one" (test).
- [ ] `/run`: a User with one Journey says yes to a nudge, and the reply names only that Journey.

## Comments

- 10 Dec 2026, wontfix: the Journey nudge is retired (zeph-leads-journeys issue 06, GRILL Q9, ADR-0046). Zeph no longer asks whether the User wants to explore their Journeys or lists them; it starts or carries on the Due Journey itself at an Opening. The list reply this bug is about no longer exists, so there is nothing left to fix.
