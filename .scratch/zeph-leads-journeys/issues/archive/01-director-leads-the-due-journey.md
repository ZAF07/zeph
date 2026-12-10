# 01 — The Director leads the Due Journey

Status: completed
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

- [x] Rules test: the Due Journey order (carry on > waiting invitation > Understand by most supporting Observations, oldest on a tie), and every skip case above.
- [x] Rules test: started Understand Journeys count toward the active limit; resting ones don't. No unstarted Journey is due while the limit is full.
- [x] Running-app test: a User with unstarted Understand Journeys says "haha yeah" in a Casual chat. The Director picks Understand on the Due Journey, Explore moves to in progress, and the reply doesn't say the hypothesis.
- [x] Running-app test: mid-story and upset messages stay Casual while a Journey is due. A struggling User stays Casual with no Director call.
- [x] Running-app test: after a Journey's step is reached in a Conversation, the rest of the Conversation is Casual.
- [x] Running-app test: a started Journey is carried on at the first Opening of the next Conversation.
- [x] Director Eval cases added for: Opening vs not (lull, wrap-up, "haha yeah", hello, mid-story, upset, leaving), carry on vs start. Not run.
- [x] `/run` with a `make db-copy` of the owner's data (5 unstarted Understand Journeys): a hello, then a short "haha yeah", and Zeph starts Explore on "when someone they count on seems to pull back" (most supporting Observations). *Adapted: the local main stack has no owner data and a full prod dump was refused, so the owner's 5 Journeys were rebuilt from read-only prod counts. Zeph started "when someone they count on seems to pull back" at the hello; with 7 supporting Observations it is ready to share, so code reached Explore at once and Zeph asked to share (Users 1 and 2). With supporting Observations below the share bar, Explore moved to in progress (User 3). See Comments.*

## Blocked by

None. Can start immediately.

## Comments

### 10 Dec 2026: built, tests and running-app evidence

**What changed**

- `core/direction_rules.py`: `due_journey` picks the one Due Journey among the Journeys the Director may pick (carry on, oldest first > a Reflect or Act Journey with its invitation waiting > a Formulation's unstarted Understand Journey with the most supporting Observations, oldest on a tie). Skips paused (resting) Journeys, a step waiting for an agreed time still to come, and unstarted ones while the active limit is full; none while an agreed Follow-up time has come. `mark_due` shows it as "Due Journey: Zeph should start or carry this on at the next Opening". `reached_natural_stop` (a step reached since the Journey was first picked in the Conversation, or the ask to go on after Drift) stops any Due Journey for the rest of the Conversation, and the Director gets `NATURAL_STOP_NOTE`.
- `core/journey_rules.counts_toward_active`: started Understand Journeys count; resting ones don't. `core/home.py` still leaves Formulation Understand Journeys off Home, so no hypothesis shows there during Explore.
- `core/stage_planner.re_anchor_note`: a started Reflect or Act Journey with no plan yet in this Conversation gets a re-anchor line in its Brief.
- Director prompt: Opening rules, "a Due Journey at an Opening is a reason to change", "a calm moment while a Due Journey is listed is not unsure". Migration 0161 reloads it with `reload_prompt_unless_edited` (prod's stored prompt hash is the old seed's, `39dae1dd…`, checked read-only, so prod gets the new one).
- Director Eval: `due` on case Journeys (also in the case shape) and 8 cases: haha yeah, hello, lull, wrap-up, mid-story, upset, leaving, carry on before start. **Not run** (Evals cost money).

**Decisions (where the issue left room)**

- A due Reflect or Act Journey with a waiting invitation wins the slot but is not marked for the Director (`mark_due`), as the issue says: the Casual reply still asks it until issue 03.
- One Journey per Conversation is shown to the Director as a note, not forced in code: the Director may still hold that Journey when their latest message carries on its work or answers what Zeph just asked (e.g. reacting to a just-shared reason at Validate). Otherwise the chat stays Casual.
- "Oldest first" for carrying on, too.

**Checks:** `uv run pytest` full suite 3249 passed, 2 failed before the fix (both pinned the Director Eval case list; fixed, then 100/100 in those files). `ruff check`, `ruff format --check`, `mypy` (381 files) pass.

**Running app (`/run`, worktree stack, real models, chat channel logged, not sent).** A full prod copy was refused by the permission check (it holds the friend's data too), so the owner's situation was rebuilt: 5 unstarted Understand Journeys with the owner's names and supporting counts read read-only from prod (7, 5, 2, 2, 1), made-up quotes, Act Tier, `journeys_active_at_once` and `journey_asks_per_week` 5 as in prod.

- User 1, "hey! how's your day going": the Director's list marked only "[3] when someone they count on seems to pull back: Understand, step Explore, active, ready to share, Due Journey: …". It picked it: "First reply, a calm greeting is an Opening; Due Journey 3 should start quietly." With 7 supporting Observations the Formulation was ready to share, so code reached Explore at once and planned Share (ADR-0045 rule, unchanged).
- User 1 after Share was reached in the Conversation, "lol maybe. anyway what should I get for lunch": no Due marker in the list, the natural-stop note shown, Casual ("the Journey already reached a natural stop").
- User 1, Conversation ended by moving its times back 2 hours (processed by the scheduler), then "heyy back from lunch": "Current Direction: none yet", "[3] … step Validate, active, Due Journey: …", picked "First reply of a new conversation is an Opening, and Journey 3 is the Due Journey; carrying it on at Validate."
- User 2, "ok so my sister called me last night and … she's moving overseas and": Due marker shown, Director asked, Casual: "They're mid-story about their sister's news, not an Opening".
- User 2, "honestly I'm so upset …" and "it's fine, I'll talk to her this weekend …": struggling, so Casual with no Director call (`asked_director` false, "They are struggling: Casual, to listen.").
- User 2, "haha yeah": "Their wry 'haha yeah' is a calm lull wrapping the sister topic; the Due Journey … is an Opening to start quietly." Reply: "That wry little laugh is very familiar. Want to hear my theory about what happens when someone close to us pulls back? No pressure if you'd rather leave it." The reason was not said.
- Explore moving to in progress (a Formulation not yet ready to share) is covered by the Seam 1 test `test_a_short_reply_in_a_casual_chat_starts_explore_on_the_due_journey`; in the owner-like data every lead Formulation was already ready to share, so Explore was reached at once.

**Found, not caused by this issue:** with User 1 the reply twice ignored the Share planner's "ask whether they want to hear it", then "haha yeah" was read as a yes and the reason was shared and Share reached on "haha yeah". Filed as conversation-director issue 15. Zeph leading into Share makes it more likely; worth fixing before or with issue 03.

**Note for the owner:** in prod the owner's "pull back" Formulation is ready to share, so the first Opening will go straight to asking whether they want to hear it, not to quiet Explore questions. Issue 02 removes the share limits, so after it all ready Formulations behave this way.

### 10 Dec 2026: code review and fixes

`/code-review` against main (Standards and Spec in parallel). Fixed:

- Natural stop was too eager: a step code reaches with no words of the User (Explore on a ready Formulation) counted as a stop, so the Journey stopped being due after its first reply. Now only a step reached with an outcome counts.
- "Another time" after Drift: the stop now needs a Casual record after the ask to go on, not the ask alone, so a User who says "go on" is not stopped.
- Evidence counts are read once per Director turn (`_list` marks the Due Journey); one name, `natural_stop`, for the flag.
- Tests added: `re_anchor_note` on its own and in the Act Brief; the two stop rules above.

Kept as decided (not changed):

- A Reflect or Act Journey with a waiting invitation takes the Due slot and is not marked, so while it waits no Understand Journey is due. The issue sets this order until issue 03, which moves invitations to the Director; issue 03 should check it.
- With the weekly cap reached, started Journeys aren't listed, so none is carried on. Issue 02 changes the cap to count starts only, which fixes this.
- The re-anchor note shows for any started Reflect or Act Journey with no plan yet in this Conversation (also after a Follow-up or when the User raises it). Harmless: it says only where they left off.
- One Journey per Conversation is a note to the Director, not forced in code (see above).

**Running app after the fixes** (backend rebuilt, User 3 like the owner but no Formulation ready to share: supporting 1, 0, 0, 0, 0). "hey, just finished work": "First reply of the Conversation is an Opening, and Journey 4 is Due; … Zeph can quietly start it." Then "yeah not bad, quiet day" and "haha yeah", both held on it ("their vague 'haha yeah' is an Opening …"). Explore is `in_progress`, Share pending; the three plans ask about what they do when someone close pulls back, and no reply says the possible reason.

## Completion

- Completed: 2026-12-10
- Commit: b6556fa6 (merge into main; work in a7283d61, 66fe1f69, 5374427b, a57f35c3, 6dcbe3b8, cc0b1c88)
