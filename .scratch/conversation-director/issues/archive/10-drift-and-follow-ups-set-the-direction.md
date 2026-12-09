# 10 — Drift, and Follow-ups set the Direction

Status: completed
Track: A
Blocked by: 05

PRD: "Drift", "Check-ins and Follow-ups". GRILL: Q3, Q9.

## What to build

Keeping a Journey on track, and picking it up when a Follow-up lands.

- **Drift:** the Director also says whether the latest message is a Drift. Code counts it per Journey stage per Conversation, on the Direction record.
- **Pull-back:** under the Admin-set limit (2 to start), the Stage Planner gets the pull-back flag and brings the User back, firm but warm (acknowledge in a line, then back to the step).
- **Drift-out:** past the limit, the next Drift → Casual. The step stays in progress with what's known and missing saved, and the drift-out counts as one brush-off on that step, so two pause it.
- **Never a Drift:** struggling, something urgent, or wanting to stop → Casual at once, with no pull-back. A clear "no" follows the existing "no" rules.
- **Follow-ups:**
  - Sending a Journey Follow-up writes a Direction record for its Journey and step, so the User's reply starts there.
  - "Not now" → Casual, using today's Follow-up rules.
  - A Follow-up due mid-Conversation is shown to the Director as a reason to switch at the next opening.

## Acceptance criteria

- [x] Seam 2: drift count, limit and drift-out as a brush-off (tests). *(Changed by the owner, 9 Dec 2026: past the limit Zeph asks whether to go on now or another time, and Journey judging applies the answer, a brush-off when ignored. See "Change after review".)*
- [x] Seam 1: two drifts get pull-backs; the third goes to Casual and counts a brush-off; two drift-outs on a step pause it. *(As changed by the owner: the third asks whether to go on; "go on" gets fresh pull-backs; drifting again goes Casual and judging counts the brush-off, two of which pause it.)*
- [x] Struggling mid-Journey goes to Casual with no pull-back and no drift counted (test).
- [x] A reply to a sent Follow-up starts in that Journey's stage (test).
- [x] The drift limit is a Platform Setting.
- [x] `/run`: drift three times during an Understand Journey; the replies pull back twice, then go casual; the Direction records show the count. *(As changed: then ask whether to go on; the answer decides.)*

## Blocked by

- 05

## Comments

### Plan (9 Dec 2026)

- **Director says Drift.** Its answer gets `"drift": true | false`. Code reads it into the choice.
- **Seam 2 rules** (`core/direction_rules.py`, no I/O):
  - A Drift counts only when the current Direction is a stage on a Journey that can still be picked. The count is per Journey per Conversation: the latest record on that Journey in the Conversation carries it.
  - At or under the limit: code holds the current Journey and marks the record drifted, so the Stage Planner gets the pull-back flag.
  - Over the limit: Casual, with the drift-out reason, and the Journey gets one brush-off (`apply_brush_off`, so two pause it). The step stays in progress; what's known and missing is already kept (stage plans, step evidence, Gap notes, the Formulation's missing evidence), and the planner reads it when the Journey is picked again.
  - Struggling skips the Director as today, so no Drift is ever counted.
- **Direction record:** new `drifted` column (migration 0157). `drift_count` now holds the Conversation's drift count for the record's Journey; the drift-out record keeps the count that went over the limit.
- **Pull-back:** the Understand and Reflect Stage Planners get a `pull_back` flag, shown in their input; their prompts say how (one line on what they said, then back to the step, firm but warm). The Act planner is issue 09's; if it lands first, it gets the same flag.
- **No double brush-off:** Conversation-end judging skips a "brushed off" on a step whose Journey drifted out in that Conversation, since the drift-out already counted it.
- **Drift limit:** Platform Setting `journey_drift_limit` (2), Journeys group, on the Dashboard.
- **Follow-ups:**
  - A Follow-up sent on its own has no Conversation until the User replies; the reply opens one and its text is saved there (`_start_with_follow_up`). That is where the Direction record for its Journey is written (0 turns held, reason "Zeph sent a Follow-up…"), so the Director's current Direction is that Journey and the fallback keeps it.
  - "Not now" → the Director picks Casual (prompt); Conversation-end judging applies today's Follow-up rules.
  - A Follow-up due mid-Conversation shows in the Director's Journey list as "Follow-up due", a reason to switch at the next opening.
- **Prompts reloaded** with `reload_prompt_unless_edited` in 0157: Director, Understand Stage Planner, Reflect Stage Planner.

### Decisions made while building (9 Dec 2026)

- **Follow-up record timing (differs from the GRILL wording).** GRILL Q9 says code writes the Direction record "when Zeph sends one". A Follow-up sent on its own has no Conversation until the User replies, and a Direction record needs a Conversation and a Message. So the record is written when their reply opens the Conversation and the Follow-up's text is saved in it (`ConversationService._start_with_follow_up`, `follow_up_direction`). The effect is the same: their reply starts on that Journey's stage. It is held 0 turns, and the Director is told "set by the Follow-up Zeph sent … this is their reply".
- **The drift count is per Journey per Conversation and never resets in it.** After a drift-out, if they come back to the same Journey in the same Conversation, their next Drift drifts out again with no fresh pull-backs (a second brush-off, which pauses it). This follows "counts it per Journey stage per Conversation" and "two drift-outs pause it". A Journey keeps one stage, so "per Journey stage" and "per Journey" are the same. **Owner to confirm** if fresh pull-backs were meant after coming back.
- **A Drift holds the current Journey**, even when the Director picked Casual or another Journey with it. Code owns the pull-back rule.
- **Drift-out leaves the step as it is.** It doesn't start a step, so a Reflect Journey only invited is never started by a drift. What is known and missing is already kept (Stage Planner forms, step evidence, Gap notes, the Formulation's missing evidence), and the planner reads it when the Journey is picked again.
- **No double brush-off:** Conversation-end judging skips a "brushed off" on a step of a Journey the Conversation drifted out of. Known limit: a separate, real brush-off on that same Journey later in the same Conversation is skipped too, since judging sees the Conversation as a whole.
- **"Follow-up due"** in the Director's list is any listed Journey whose step's agreed time has come (`scheduled_at <= now`), as the Casual Planner's offered steps already treat it.
- **Act:** Act Directions are still planned by the Casual Planner on main, so no Act planner reads the pull-back flag yet. Handover to issue 09: give the Act Stage Planner the same `pull_back` argument and `describe_pull_back` line, and add the pull-back rule to its prompt.
- **Evals:** none added (the issue asks for none). The Director's Eval set could get drift cases later.

### Evidence

- **Criterion 1, Seam 2** (`tests/test_drift_rules.py`, 13 tests): the Director's "drift" is read; the count is carried by the latest record on that Journey; under the limit the Journey is held with a pull-back; past it Casual with a drift-out; a message on the step carries the count; no Drift counts off a stage Direction (none, Casual, or a Journey no longer listed); a Drift holds the current Journey when another is picked; limit 0 drifts out at once; only a drifted stage record pulls back; drifted-out Journeys are read from the records; "Follow-up due" is listed; a Follow-up's record; none for a Journey gone.
- **Criterion 2, Seam 1** (`tests/test_drift.py`): `test_two_drifts_are_pulled_back_then_the_third_goes_casual_as_a_brush_off` (records `(reflect,0,f) (reflect,1,t) (reflect,2,t) (casual,3,t)`, pull-back note in the 2nd and 3rd planner inputs, Casual Planner on the 4th, `brush_offs` 1, Meaning still in progress) and `test_two_drift_outs_on_a_step_pause_it` (paused, `brush_offs` 2). Also `test_the_understand_stage_planner_is_told_to_pull_them_back`, `test_a_drift_out_is_not_counted_again_as_a_brush_off_at_conversation_end`, `test_the_director_is_told_the_drift_count_of_the_current_direction`.
- **Criterion 3:** `test_struggling_mid_journey_goes_casual_with_no_pull_back_or_drift`: no Director or planner call, `drift_count` 0, not drifted, no brush-off.
- **Criterion 4:** `test_a_reply_to_a_sent_follow_up_starts_in_its_journeys_stage`: the Follow-up's record (Reflect, its Journey, 0 turns, `FOLLOW_UP_REASON`); even with the Director's call failing, the reply stays on that Reflect Journey and its planner runs. Plus `test_a_follow_up_due_mid_conversation_is_shown_to_the_director`.
- **Criterion 5:** `journey_drift_limit` (2) in the seed and the Journeys group ("Drift pull-backs"); `tests/test_drift_migration.py` (8 tests: starting value, each of the three prompts reloaded where unedited and kept where edited, the `drifted` column and its downgrade); Dashboard Vitest "shows and saves the drift pull-backs, with its hint".
- **Criterion 6, `/run` (9 Dec 2026, worktree stack on 3020/8020):** real models, only the chat channel swapped (`CHAT_CHANNEL_ADAPTER=load_test`), migrated to 0157 with no warnings. A signed-in Admin (run-dashboard) seeded by a script in the backend container: Understand Tier, a Telegram link, a Pattern, one supporting Observation and a Hypothesised Formulation on the published People-pleasing entry, with its Understand Journey (Explore in progress). Messages posted to `/telegram/webhook`, one Conversation:
  1. "ugh my manager dumped another project on me…" → **understand**, drift 0. Zeph: "what's going through your head in that second before you say yes?"
  2. "anyway did you see the arsenal match last night??" → **understand, drift 1, drifted** ("Drift 1 of 2: pull them back. …"). The planner input had the pull-back note; its aim: "Acknowledge the Arsenal diversion in one line, then bring them back to the moment before they said yes…". Zeph: "Caught the scoreline, not the match… Anyway — back up. In that second before the yes, what do you picture happening if you'd said no?"
  3. "honestly saka was unreal…" arrived mid-reply and joined "I'm thinking of getting tickets for the next home game…" as one Message (normal reply-path behaviour) → **understand, drift 2, drifted**. Zeph: "Solid plan, that… Now come on, humour me on the manager thing — what actually flashes through your mind right before the yes?"
  4. "oh and the weather this weekend is meant to be amazing, beach time" → **casual, drift 3, drifted** ("They drifted off the Journey 3 times, past the limit of 2: Casual, and it counts as a brush-off."). Calls: Director → **Casual Planner** (no Understand planner). Zeph: "Beach in December, bold. Where are you headed…?" The Journey: active, `brush_offs` 1, Explore still in progress.
  - **Follow-up:** the Conversation was ended by shifting its times back; then a Reflect Journey (Reflect Tier, a Supported and relevant Formulation) with Meaning's agreed time just come. The scheduler sent the Follow-up ("Hey Sam, you said Wednesday midday we'd come back to this…"). The reply "haha yeah ok. honestly it's mostly with my uni friends…" opened a Conversation with record 5 (**reflect**, 0 turns, "Zeph sent a Follow-up on this step at the time they agreed: start here.") and record 6 (**reflect**, 1 turn, Director asked, "Their reply answers the Reflect follow-up…"); calls Director → **Reflect Stage Planner** → Reply.
  - **Struggling:** "sorry I can't really do this right now. I just got a call that my mum's in hospital and I'm shaking" → **casual**, "They are struggling: Casual, to listen.", Director not asked, drift 0, the Reflect Journey's brush-offs 0.
  - **Dashboard as Admin:** Platform settings → Journeys shows "Drift pull-backs" (2, "times") with its hint; changed to 3, saved, still 3 after a reload and stored as 3; no page errors. Set back to 2.
  - Side note: the Conversation-end log showed "Could not keep Patterns" because my seeded Observation had no `occurred_at`. Real Observations always set it (`observations.py`, `act_ask.py`), so it is from the seed, not a bug.

### `/code-review` (9 Dec 2026)

- **Spec:** nothing major missing. Fixed: a Seam 1 test for the Understand planner's pull-back, and a Seam 2 test that a Drift with another Journey picked holds the current one. The rest is recorded under Decisions (Follow-up record timing, the count not resetting, the brush-off skip's limit, "Follow-up due", Act left to issue 09).
- **Standards:** no hard breach in `src/`. Fixed: `DriftDecision.drifted` renamed `counted` (three similar flags were confusing), and `decide_drift`'s `assert` replaced by a small `journey_drifted_from` helper. Left as is:
  - Test functions without docstrings, as every test file in the repo does.
  - The `pull_back` flag passed to the planners. It is one plain yes/no; passing the whole record would give the planners more than they need.
  - `ConversationService` writing the Follow-up's record. That is where the Conversation and the Follow-up's message are made, and the rule itself is in `direction_rules`.
  - The pull-back rule worded in both planner prompts. Each prompt is edited by Admins on its own.

### Change after review: ask instead of quietly going Casual (9 Dec 2026)

The owner asked that, past the limit, Zeph doesn't quietly go Casual but says something like "ok you seem distracted here. Do you want to go on with this or shall we come back another time?". Agreed handling of the answer:

- **Go on** → back on the step, with a fresh count (2 more pull-backs).
- **Another time / a time** → Casual now; a time given is kept by Conversation-end judging as for any ask.
- **No** → the existing "no" rules.
- **Ignores it and keeps chatting** → Casual, and judging counts one brush-off (two pause the step).

How it's built:
- `decide_drift`: past the limit the Journey is held once more with `ASK_TO_GO_ON_REASON`; a Drift right after the ask goes Casual (`KEPT_DRIFTING_REASON`); a count past the limit reads as 0, so "go on" starts fresh.
- `drift_action(record, limit)` gives `DriftAction.NONE`, `PULL_BACK` or `ASK_TO_GO_ON`; the planners take it in place of the `pull_back` flag.
- On `ASK_TO_GO_ON` the Understand and Reflect planners make no model call. `plan_ask_to_go_on` saves a form with `ASK_TO_GO_ON_AIM`, and `ask_to_go_on_brief` gives a Reply Brief that asks nothing else. The Understand planner keeps the step as a Journey ask (Explore too), and Reflect already does through steering.
- **Removed:** the instant brush-off at drift-out, and the Conversation-end skip of a "brushed off" (`counted_at_drift_out`, `drifted_out_journey_ids`). Judging now decides the brush-off from their answer.
- The Director's prompt says how to read their answer to the ask; the setting's hint is updated.
- This replaces the Decisions above on "drift-out" and "no double brush-off", and the owner's open question on fresh pull-backs.

#### What the `/run` of this change found and fixed

- **The Director chose Casual itself instead of flagging a Drift.** It treated an everyday topic as "light chat → Casual", or sidestepping as "wants to stop", so drifts weren't counted. Its prompt now says: during a Journey an everyday topic is a Drift, even when it seems light and even after earlier drifts; wanting to stop means they say so in words; the "light or happy → Casual" rule is only for a Direction already Casual. (Migration 0157 reloads this prompt; it isn't on main yet.)
- **The reply writer pushed on with the step instead of asking.** The first aim was too soft. It now says to stop pushing and ask only one thing, and the Brief says the reply asks nothing else.
- Unrelated noise seen: the Understanding sometimes read a plain message as "struggling", and the end-of-Conversation Formulation step rewrote the seeded Formulation between runs, giving its Understand Journey a new ID. Both are existing steps working on my seeded data, not this change.

#### Evidence for the change

- **Seam 2** (`tests/test_drift_rules.py`, 14 tests): past the limit the Journey is held with the ask reason; a Drift right after the ask goes Casual; a count past the limit reads as 0, so "go on" starts fresh; `drift_action` gives pull back up to the limit, then ask; limit 0 asks at the first Drift.
- **Seam 1** (`tests/test_drift.py`, 9 tests): `test_two_drifts_are_pulled_back_then_the_third_asks_whether_to_go_on` (records `(reflect,0,f) (reflect,1,t) (reflect,2,t) (reflect,3,t)`; no planner call on the 4th; the reply is told `ASK_TO_GO_ON_AIM`, not the step's aim; no brush-off); `test_saying_go_on_gets_fresh_pull_backs`; `test_drifting_again_instead_of_answering_goes_casual_and_is_judged_a_brush_off` (Casual with `KEPT_DRIFTING_REASON`; Conversation-end judging counts one brush-off); `test_the_ask_on_an_understand_explore_step_is_kept_and_judged` (no planner call; Explore kept as an ask raised by Zeph).
- **`/run` (9 Dec 2026, same worktree stack, real models):**
  - **Run A (go on):** "ugh, my manager just dumped another project on me…" → understand 0. "anyway did you see the arsenal match…" → understand 1, pulled back ("Okay but I'm going to be a bit annoying and come back to it…"). "saka was unreal…" → understand 2, pulled back. "thinking of getting tickets…" → **understand 3, ask**: "Ha, I notice you slipped past that one again. Do you want to stay with the manager thing for a bit, or park it and come back to it later? Either's fine." Then "haha ok fine, let's go on. I think I picture him being annoyed…" → **understand, drift count 0** (fresh), reply on the step.
  - **Run B (another time, firmer aim and prompt):** "my manager asked me to stay late tomorrow…" → understand. Laundry → drift 1, pulled back. "should I get oat milk…" → drift 2, pulled back ("…this is the third thing you've added to the list since we got near the manager…"). "also thinking of making pasta tonight" → **understand 3**, no planner call: **"You seem distracted. Do you want to go on with this now, or come back to it another time?"** Then "yeah sorry, not now. can we do it tomorrow evening instead?" → **casual** ("They said 'not now' and asked for another time…"): "Ha, nothing to be sorry for… We'll come back to it." The Explore step was kept as a Journey ask raised by Zeph. At Conversation end, Journey judging listed "[1] Step Explore of Understand" and judged it **not_now**. Zeph had pointed out tomorrow evening clashes with the late shift, so no time was agreed. The Journey is active with 0 brush-offs, Explore in progress.
  - The "ignores it" path (a brush-off judged at the end) is covered at Seam 1. It uses Journey judging's existing brush-off rule.

#### `/code-review` of the change (9 Dec 2026)

- **Spec:** does what was asked. Checked: the Reflect ask is kept through steering; "go on" resets the count; a limit of 0 asks at the first Drift; at Share or Validate the ask reply gets none of the Share notes, the possible reason or the Read, and no Step Check; no instant brush-off is left. Side effects noted, left as is:
  - An ask on an Understand Explore step counts toward Zeph's weekly cap on Journey asks, like any ask Zeph raises.
  - Coming back to the same Journey later in a Conversation after going Casual gives fresh pull-backs.
  - A Reflect step the User raised keeps its ask as raised by the User.
  - The ask is known by "count past the limit", so an Admin changing the limit mid-Conversation can shift it by one turn.
  - When `step_terms_of` gives no terms (e.g. a Reflect Journey they only just said yes to), no ask is kept; the invitation is judged instead.
  - **Owner to OK:** the Director prompt now counts everyday topics during a Journey as Drift, and "light or happy → Casual" holds only while already Casual. This came from the `/run`.
  - "A time" given in answer is applied by Journey judging's existing time rule. The `/run` showed "not now", and the Seam 1 tests show the brush-off.
- **Standards:** no hard breach, no dead code. Fixed: one `is_past_limit` helper for the three "past the limit" checks; `describe_pull_back` renamed `describe_drift_for_planner`; a broken docstring line. Left: `PlannedStage.asks_to_go_on` (the one flag the Understand planner reads to keep the ask), and `plan_ask_to_go_on` living in `understand_planner.py` beside `PlannedStage`, which the Reflect planner already imports from there (moving it would make an import loop).

### Final checks (9 Dec 2026)

- Full `uv run pytest`: **3159 passed** (9 min 3 s).
- `ruff check`, `ruff format --check` and `mypy src` (349 files) are clean.
- Web: `pnpm lint`, `format:check` and `typecheck` are clean; `pnpm vitest run` gives 937 passed.

## Completion

- Completed: 2026-12-09
- Commit: aacf07eb (merged to main by fast-forward and pushed, 9 Dec 2026). Work commits: fe27ab10 "Drift, and Follow-ups set the Direction (conversation-director issue 10)", cace1fd6 "Issue 10 review fixes: counted flag, journey_drifted_from, Understand pull-back and other-pick tests; evidence", 5f39c0f0 "Issue 10 change: past the drift limit Zeph asks whether to go on now or another time; judging applies the answer; Director prompt counts everyday topics as Drift", 0e32019c "Issue 10 review fixes: is_past_limit, describe_drift_for_planner, review notes", aacf07eb "Issue 10 done: evidence, archive, CONTEXT and message pipeline built notes".
