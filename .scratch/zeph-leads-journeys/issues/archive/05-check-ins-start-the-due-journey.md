# 05 — Check-ins start the Due Journey

Status: completed
Type: feature
Track: A
Blocked by: 01, 03
Grill: Q4

## What to build

A Check-in can start or carry on the User's Due Journey, at any stage. This is not a Journey Follow-up: Follow-ups are only for a time the User agreed, and they stay as they are.

- **Understand:** the Check-in opens with an Explore-style question about their life where it touches the pattern ("how did things land with your sister?"). It never says the reason.
- **Reflect and Act:** the Check-in carries the stage invitation (unstarted) or re-anchors (started).
- The User's reply starts the Conversation on that Journey. The Director holds it, like a reply to a Follow-up today. "Not now", another time, or a "no" go to Casual and are judged as usual.
- It counts toward the Check-in limits. A start counts toward the weekly cap; carrying on doesn't (issue 02).
- It is never sent while the User's latest state is struggling, never when Check-ins are off, and never inside Quiet Hours or a Check-in Pause.
- The Check-in decision chooses it like any other Kind. Use a fixed-behaviour Check-in Kind for it (Admins can edit the wording but not what it does), in the same way as the existing fixed Kinds.

## Acceptance criteria

- [x] Running-app test: a User with a Due Understand Journey gets a Check-in that asks an Explore-style question with no hypothesis. Their reply starts the Conversation with Direction Understand on that Journey, and Explore is in progress.
- [x] Running-app test: a Due unstarted Reflect Journey gets a Check-in with the invitation. "Now" in the reply starts Meaning.
- [x] Running-app test: no such Check-in while struggling, with Check-ins off, or during a Check-in Pause. The weekly cap counts a start.
- [x] Migration test: the new Check-in Kind is seeded.
- [x] `/run` in the worktree with `CHAT_CHANNEL_ADAPTER=load_test`: the Check-in job sends the Due Journey Check-in, and a reply carries it on.

## Blocked by

- 01
- 03

## Comments

### 10 Dec 2026: plan and decisions (started after 01 and 03 were completed)

- **A fixed-behaviour Kind.** `check_in_kinds.starts_due_journey`, seeded as "Picking up where we left off" (seed file for fresh installs, migration 0166 for existing ones, unless the name is taken). Admins edit its name and description, not what it does; the Admin card shows a locked "Starts the Due Journey" tag. Never woven into a reply (`has_fixed_behaviour`).
- **Same Due Journey as the Director.** The Director's listing and Due Journey code moved to `core/due_journeys.py` (`DueJourneyFinder`), so the Check-in uses the same rules (weekly cap, active limit, rests, agreed times, order). Between Conversations there is no current Direction, natural stop or commitment check.
- **When it is offered.** `decide_check_in` keeps it among the Kinds, so Check-ins off, the pause, Quiet Hours, the Daily Message Limit and the Ignore Threshold all apply first. Check in Now never offers it (it goes past those). The service drops it unless a Due Journey is found and the latest Conversation's newest Understanding isn't struggling; these reads happen only for Users the model is asked for, like the photo and Curiosity reads.
- **What the Check-in model is told.** The Journey's plain name and stage. Understand: a quiet Explore-style question about their life, with the Formulation's exploration questions "for you only", never the reason (the hypothesis is never shown). Reflect or Act not started: the stage invitation in the spirit of the Admin-edited start lines. Started: a one-line re-anchor.
- **The reply.** `check_ins.journey_id` is kept. A reply that opens the Conversation writes a Direction record on that Journey (`CHECK_IN_REASON`, 0 turns, like a Follow-up) and a Journey ask on its next step raised by Zeph, so judging reads "not now", a time or a no at Conversation end. The Director prompt holds it like a Follow-up's and goes Casual on "not now", a time or no, also for an invitation the Check-in carried (the issue's rule; issue 03 holds the stage for an invitation asked in chat).
- **Weekly cap.** Changed after code review (see below): a start counts once the Check-in is sent, answered or not (GRILL Q4: it "counts toward the Check-in limits and the 3 weekly asks").
- **Prompts.** `conversation_director_prompt` and `check_in_prompt` reloaded by 0166 with `reload_prompt_unless_edited`. The Reflect/Act invitation note (code) now says a yes to the Check-in's invitation is a yes to now.

### 10 Dec 2026: running-app evidence

Worktree stack with `CHAT_CHANNEL_ADAPTER=load_test` (override: `LOAD_TEST_RUN`, `TELEGRAM_WEBHOOK_REGISTER=false`, `MODEL_CALL_DEVELOPER_LOGS`), real models, fresh database migrated by the backend at start. Users seeded by SQL and the real repositories (Asia/Singapore, Check-ins on, a Telegram Connection, a past Conversation and Day Summary): `run05_u` with a Formulation (1 supporting Observation) and its Understand Journey at Explore, not started; `run05_r` on the Reflect Tier with a recognised Formulation and its Reflect Journey not started. Due times moved to now; replies posted to `/telegram/webhook`.

- [AC5] The migration ran (numbered 0165 then, 0166 after the rebase); `check_in_kinds` lists "Picking up where we left off" last with `starts_due_journey` true; both prompts stored.
- [AC1] `run05_u`'s Check-in model was offered the Kind and shown: "A Journey of theirs Zeph should start or carry on: when someone they count on seems to pull back (understand)… Your message quietly asks about their life where it touches this… Never say or hint at why you are asking", with the exploration questions "for you only"; no hypothesis. Sent: "Heyy, how did things land with your sister in the end? Been wondering if she came round." (`journey_id` = the Understand Journey, `starts_journey` true). Reply "yeah she texted on sunday, all good now. honestly I just buried myself in work till she did lol": Direction records `understand / 0 turns / "Zeph sent a Check-in to start or carry on this Due Journey: start here."`, then `understand / 1 turn / asked` ("Reply to the Check-in on the Due Journey; calm opening, so carry Explore…"). Reply: "Ha, of course you did. Classic Sam move. / What were those days like though, while she was quiet?…". **Explore `in_progress`**; Journey ask `zeph`, `starts_journey` true; the Check-in marked replied. (First try, with 2 supporting Observations, issue 01's ready-to-share rule moved it straight to Share, so Explore showed reached; reseeded with 1.)
- [AC2] `run05_r` was shown the invitation ("Not started yet: your message invites them to look at what this possible reason means for their life, now or another day… in the spirit of:" + the four Admin lines). Sent: "That saying-yes-to-everything thing has been rattling around my head a bit. Fancy digging into where else it shows up for you? No rush, now or another day is fine." Reply "yeah ok, let's do it now": Director `reflect` ("They agreed to dig into the yes-to-everyone pattern now; start the Reflect Journey's Meaning step"), reply "…where do you notice it most? Like is it work, family, mates…". **Meaning `in_progress`**.
- [AC3] Struggling: `run05_u`'s Conversation ended (times moved back) and its newest Understanding set to struggling; the next Check-in's Kinds had no "Picking up where we left off" and no Journey section (it sent a "wondering" one). Check-in Pause: held back `paused`, no Check-in saved. Check-ins off: no Check-in and no Check-in model call in the tick. Weekly cap (after the review fixes, on a fresh stack): with `journey_asks_per_week` 1, `run05_r`, whose invitation Check-in got no reply, was not offered the Kind (the unanswered start used the cap), while `run05_u`, whose start was answered and whose Journey had started, was still offered it to carry on ("…saying nothing and keeping busy (understand)…").
- [AC4] `tests/test_check_ins_start_the_due_journey_migration.py`: existing installs get the Kind last (unless the name is taken), a fresh install gets it from the seed, `check_ins.journey_id` exists, both prompts reload where unedited and keep an Admin's edit.
- Model judgement seen: with no past chat at all, the model chose a casual hello ("we've never talked — 'picking up where we left off' would feel odd"), and a second Check-in the same afternoon was skipped as pestering. Both are fair, and both came from my seeding.

**Checks (before the rebase):** full suite 3321 passed. The first two full runs hit "out of shared memory" in the test Postgres while every worker migrated from empty at once; `tests/conftest.py` now starts it with `max_locks_per_transaction=256`. ruff, ruff format, mypy pass. Web: lint, format:check, typecheck, tests (with a new "Starts the Due Journey" tag test).

### 10 Dec 2026: code review and fixes

`/code-review` (Standards and Spec in parallel). Fixed:

- **The weekly cap blocked carrying on** (Spec). Since issue 02 the cap counts only starts, but `may_list` still hid started Journeys once it was reached, so neither the Director nor a Check-in could carry one on (issue 01 had expected issue 02 to fix this). `may_list` now lists a started Journey past the cap. Issue 03's `test_the_invitation_counts_toward_the_weekly_cap` asserted the old behaviour; it now checks the owner's Q10 example (the start counts; carrying on goes on and doesn't add to the count).
- **An ignored invitation Check-in used no weekly ask** (Spec, GRILL Q4: "It counts toward the Check-in limits and the 3 weekly asks"). `check_ins.starts_journey` marks a sent Check-in on a Journey not started yet; `journey_cap_reached` counts those with no reply, and a reply's Journey ask counts an answered one, so never twice.
- **Reply-time check** (Spec): a reply starts on the Check-in's Journey only while it is active with a step left (`answers_check_in`); one resting by then starts Casual.
- Standards: one `opening_direction` builder for the Follow-up and Check-in records; `_start_on_due_journey` finds the Journey once and takes no redundant parameter; `DueJourney.name` from `journey_name`; tidy wrapping.

Kept as is:

- The finder is built inside the Director and the Check-in service rather than injected: it only reads through the repositories they already get, and tests drive it through those.
- The Check-in's invitation text and the Stage Planner's invitation note look alike but tell different callers different things (write one message vs plan a reply).
- The struggling check reads the latest Conversation's newest Understanding only. Every answered message gets one, so none means they haven't written since.
- Each fixed-behaviour flag touches many files; folding the three into one enum is a separate refactor.

### 10 Dec 2026: rebased onto issue 06

Issue 06 merged first with its own 0165 (Journey nudge retired), so this migration is now **0166** (`Revises: 0165`), with the Director prompt's previous seed hash taken from issue 06's seed (`9203a68c…`). My snapshots moved to `tests/seed_prompts_before_0166/`; issue 06's `before_0165` files are untouched. Conflicts kept both sides: the Director uses the shared finder with no nudge (the finder lost `nudged_ids`); `may_list` lists started Journeys past the cap, with no nudge case; the Director prompt keeps issue 06's resting line plus the Check-in line; CONTEXT keeps issue 06's note plus this issue's.

**Checks after the rebase:** full suite `uv run pytest`: 3300 passed (one run first showed 1 failure, an older `test_direction_rules` cap test expecting started Journeys hidden past the cap; updated so the held-back one is a Journey not started yet). ruff, ruff format, mypy (385 files) pass. Web: lint, format:check, typecheck, tests 942/942.

**Running app on the rebased code:** backend rebuilt, then `make db-copy` (the main stack's database). The backend migrated the copy to **0166** on start: the existing Kinds were kept and "Picking up where we left off" was added last with `starts_due_journey`; both prompts carry the new text; no "Kept the stored" warning. (The `DuplicateColumn` errors just before were the old worktree database, which still held the pre-rebase 0165.) Users seeded again: both got a Due Journey Check-in (`run05_u`: "How did things land with your sister in the end?"; `run05_r`: "That thing about saying yes to the shift again — want to look at where else that shows up for you? We could now, or some other day.", both `starts_journey` true). `run05_r` replied "yeah go on then, let's do it now": `reflect / 0 turns / CHECK_IN_REASON`, then `reflect` ("They accepted the Check-in's invitation…"), Meaning `in_progress`.

## Completion

- Completed: 2026-12-10
- Commit: d89a004e (merge into main; work in 1362102b, e5222d2a, fa75cffa, 2858a659, ef5bc001)
