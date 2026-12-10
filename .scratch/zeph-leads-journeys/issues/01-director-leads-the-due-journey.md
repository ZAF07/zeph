# 01 — The Director leads the Due Journey

Status: ready-for-agent
Type: feature
Track: A
Blocked by: —
Grill: Q1, Q2, Q3, Q6 (active limit), Q9, Q10 (one per Conversation, Opening)

## What to build

Today the Director moves to a Journey only when the User raises it (ADR-0044). In prod on 10 Dec the owner had 5 unstarted Understand Journeys, and the Director picked Casual on all 28 replies. This issue makes Zeph lead.

**The Due Journey (code, plain rules):** before each reply, code picks at most one Due Journey for the User, as follows.

1. A started, active Journey whose next step is waiting (carrying on), before any unstarted one.
2. Then a Reflect or Act Journey with a stage invitation waiting.
3. Then an unstarted Understand Journey with the most supporting Observations, oldest first on a tie.

Code skips Journeys that are:

- above the Tier, ended or declined;
- paused with a rest time still to come (the rests themselves are issue 02);
- unstarted, while the active limit is full. Started Understand Journeys now count toward `journeys_active_at_once`; resting ones don't.

An agreed Follow-up time still wins over everything, as today.

**The Director:** it is shown the Due Journey, marked "Zeph should start or carry this on at the next Opening". It decides only whether the latest message is an **Opening** (see `CONTEXT.md`): a lull, a topic winding down, a short reply like "haha yeah", a hello, or the start of a Conversation. Never mid-story, upset, busy or leaving. Code still forces Casual while the User is struggling or the Safeguard was set off.

At an Opening it picks the Due Journey's stage, and that Stage Planner plans the reply. Because the Casual Planner doesn't run, no Curiosity is asked in that reply. For Understand, Explore starts quietly: questions about their life where it touches the pattern, never the reason. For a started Reflect or Act Journey, the planner briefly re-anchors ("last time we were looking at… shall we carry on?").

**One Journey per Conversation:** once a Journey was worked on in the Conversation and reached a natural stop (a step reached, or "another time" after Drift), no Due Journey is offered for the rest of it, and the chat stays Casual.

Update the Director prompt ("hold unless a reason", "when unsure, pick Casual") so a Due Journey at an Opening is a reason to change. Seed it with `reload_prompt_unless_edited`.

The weekly-cap change (count starts only) is issue 02. Overdue is issue 04. Reflect and Act invitations move in issue 03; until then, a due Reflect or Act Journey with a waiting invitation is still asked by the Casual reply as today.

## Acceptance criteria

- [ ] Rules test: the Due Journey order (carry on > waiting invitation > Understand by most supporting Observations, oldest on a tie), and every skip case above.
- [ ] Rules test: started Understand Journeys count toward the active limit; resting ones don't. No unstarted Journey is due while the limit is full.
- [ ] Running-app test: a User with unstarted Understand Journeys says "haha yeah" in a Casual chat. The Director picks Understand on the Due Journey, Explore moves to in progress, and the reply doesn't say the hypothesis.
- [ ] Running-app test: mid-story and upset messages stay Casual while a Journey is due. A struggling User stays Casual with no Director call.
- [ ] Running-app test: after a Journey's step is reached in a Conversation, the rest of the Conversation is Casual.
- [ ] Running-app test: a started Journey is carried on at the first Opening of the next Conversation.
- [ ] Director Eval cases added for: Opening vs not (lull, wrap-up, "haha yeah", hello, mid-story, upset, leaving), carry on vs start. Not run.
- [ ] `/run` with a `make db-copy` of the owner's data (5 unstarted Understand Journeys): a hello, then a short "haha yeah", and Zeph starts Explore on "when someone they count on seems to pull back" (most supporting Observations).

## Blocked by

None. Can start immediately.

## Comments
