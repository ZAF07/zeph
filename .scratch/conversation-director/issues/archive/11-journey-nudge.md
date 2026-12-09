# 11 — Journey nudge

Status: completed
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

- [x] Seam 2: who can be nudged (active, brush-off paused after the wait, invitations) and who can't (paused by "no", declined) (tests).
- [x] Seam 1: the owner's example: nudge → "oh yeah sure!" → list by plain names → pick → the next reply is planned by that stage; a paused pick un-pauses.
- [x] At most one nudge per Conversation; none while struggling; it counts toward the weekly cap (tests).
- [x] "Not now" counts nothing (test).
- [x] The nudge wait is a Platform Setting.
- [x] `/run`: with a paused Journey past the wait, casual chat nudges it, and picking it carries it on.

## Blocked by

- 03
- 05

## Comments

### Decisions (9 Dec 2026)

- **Storage:** a new `journey_nudges` table, at most one row per Conversation: `offered` → `listed` → `accepted` (with `picked_journey_id`) or `not_now`, plus the Journeys it could carry on and `direction_id`, the Direction record of the reply that last offered or listed it. A nudge is "pending" only for the User's very next message (the reply before it made it), so a nudge they talk past is let go. Migration 0159 also adds `journeys.paused_at` (set by `apply_brush_off` and `apply_no`, cleared on un-pause; Journeys already paused take `updated_at`), so the wait counts from the pause, not from a later change.
- **Rules (Seam 2, `journey_nudge_rules.py`):** can nudge a Journey that is started or invited (stage invitation waiting or asked), and active, or paused by brush-offs at least `journey_nudge_wait_days` ago (3). Never one `is_out_of_reach` names: ended, paused by a "no", above the Tier, no step left, or a Direct ask Journey off the Act Tier. `is_out_of_reach` is shared with the Director's `may_list`. A declined Journey is deleted (`delete_and_remember_decline`) or ended, so it never appears.
- **When:** offered only when not struggling, no nudge yet in the Conversation, the weekly cap not reached and something to nudge. While struggling, the Casual Planner sees no Journeys at all.
- **Weekly cap (my reading of "not counted"):** a nudge counts once toward `journey_asks_per_week` unless the User said "not now". A "not now" also adds no brush-off and no "no", and records no Journey ask, so Conversation-end judging has nothing to count. An accepted nudge is counted with the picked Journey's Stage Planner asks in that Conversation (one key), so a nudge and the step it leads to count once.
- **Who reads the pick:** the Director, as the PRD's input list says ("a nudge just accepted (with the pick)"). It is shown the pending nudge and its Journeys by number. After an offer, a plain yes is not a pick (the Casual reply lists them); naming one, or "whatever you think" / "you pick", is. After a list, it picks what they pick. A nudged Journey may be picked even past the weekly cap. A pick accepts the nudge and `apply_user_raised` un-pauses a Journey brush-offs paused.
- **Casual Planner:** gets "Their Journeys" (plain name, stage, and "they're on it", "paused for a while" or "invited, not started yet"; never a step) so it can ask lightly how one is going, plus a note saying what it may answer for the new `journey_nudge` field: `offer`, `list`, `not_now` or `none`. An answer it isn't allowed reads as `none`. The Reply Brief gets one line telling the reply to ask the nudge as its one question, to list the names, or to let it go.
- Both prompts are reloaded by 0159 with `reload_prompt_unless_edited`. No new model call or step.

### What the `/run` found and fixed

1. With "Most replies don't offer one" in the prompt and "you may" in the note, the planner never offered, even with "bored on the sofa, got time to chat" (its reasoning: "'may' — optional, so none is fine"). The prompt now says the nudge is there so no Journey sits forgotten, and to offer it at an opening rather than wait for a better moment.
2. The Director (no thinking) picked a Journey on a plain "oh yeah sure!", skipping the list. The rule is now also in the nudge section it is given ("A yes alone is not a pick: answer Casual…"). After that it stayed Casual on a plain yes, as in the owner's example.
3. Once, the planner chose `offer` but the reply asked about a film instead, so the nudge was kept as offered though never asked. The brief line now says the nudge is the reply's one question and to ask no other; the next turn's note says to answer `none` if the last reply never asked (seen working: "none" on the next turn). **Known limit:** there is no check that the reply really asked, as Curiosities and woven Check-ins have. If it happens, that Conversation loses its nudge and the week's cap counts it once. A brought-up check would cost a model call; left out unless the owner wants it.

### Evidence

- **Criterion 1, Seam 2** (`tests/test_journey_nudge_rules.py`, 21 tests): active started Journeys (Reflect and Understand) can be nudged; not started and not invited can't; a waiting invitation can; paused by brush-offs only after the wait, counted from `paused_at`, not a later `updated_at`; never started, paused by brush-offs and not invited can't; paused by a first "no" never (even invited); ended never; above the Tier never; at most once per Conversation; none while struggling, past the cap or with nothing to nudge; pending only right after the reply that made it; offer vs list/not-now actions; unknown answers read as none; offer → list → not now; a pick accepts; a paused pick un-pauses and an active one is left alone; the cap counts a nudge but not "not now" or one from last month; an accepted nudge and the ask on its pick count once; the Director may list a nudged Journey past the cap.
- **Criterion 2, Seam 1** (`tests/test_journey_nudge.py`): `test_owners_example_nudge_yes_list_pick_carries_on_the_paused_journey`: the planner sees "Saying yes before checking: Reflect, paused for a while." and the offer note; the brief asks; the nudge is `offered`; "oh yeah sure!" → the Director sees the offered nudge with "[1] Saying yes before checking", the planner sees the offered note, the brief names the Journey, `listed`; "the saying yes one" → Director picks Reflect 1, the Reflect Stage Planner plans the reply (its aim is in the reply's instructions), the nudge is `accepted` with the pick, and the Journey is active, brush-offs 0, `paused_at` empty. Also `test_whatever_you_think_lets_the_director_pick_and_carries_on`, `test_a_pick_past_the_weekly_cap_is_still_allowed`, `test_a_nudge_they_talk_past_is_let_go`, `test_an_active_journey_is_shown_so_casual_can_ask_how_it_is_going`.
- **Criterion 3:** `test_at_most_one_nudge_per_conversation` (after offer and "not now", the next opening shows the Journeys but no offer note, and an `offer` answer is ignored), `test_no_nudge_while_struggling` (no Journeys shown, no nudge kept), `test_a_nudge_counts_toward_the_weekly_cap` (cap 1: after one nudge, the next Conversation gets no offer).
- **Criterion 4:** `test_not_now_counts_nothing`: "nah not now" → `not_now`, the brief says let it go, brush-offs still 2, and with cap 1 the next Conversation may nudge again.
- **Criterion 5:** `journey_nudge_wait_days` (3) at the end of the Journeys group in the seed and on the Admin page ("Days before a nudge on a paused Journey", days, with hint). `test_the_nudge_wait_is_a_platform_setting` (set to 1, a Journey paused a day ago is nudged); `tests/test_journey_nudge_migration.py` (7 tests: starting value, both prompts reloaded where unedited and kept where edited, `paused_at` filled from `updated_at` for paused Journeys only, the table and column go on downgrade); Dashboard Vitest "shows and saves the nudge wait, with its hint".
- **Criterion 6, `/run` (9 Dec 2026, worktree stack on 3010/8010):** real models, only the chat channel swapped (`CHAT_CHANNEL_ADAPTER=load_test` via a compose override), migrated to 0159. A Reflect Tier Admin User seeded by a script in the backend container: a Reflect Journey "Saying yes before checking" started at Meaning then paused by two brush-offs 5 days ago, and an active Understand Journey "Keeping what I think to myself" at Explore. Messages posted to `/telegram/webhook`; Conversations ended by moving their times back.
  - First Conversation: the Casual Planner was shown "Saying yes before checking: Reflect, paused for a while." and "Keeping what I think to myself: Understand, they're on it." with the offer note. Fixes 1 and 2 above came from here.
  - The owner's example, after the fixes: "haha I do accounts for a small design studio… anyway yeah, free evening now" → `offer`; Zeph: "Free evening then. Want to pick up one of your journeys while you've got the time? No worries if you'd rather just switch off." Nudge `offered`. → "oh yeah sure!" → Director **casual** ("A plain yes to the journey offer doesn't pick one; next reply names them and asks which."), planner `list`; Zeph: "So you've got two on the go — the saying yes before you check with yourself one, and the keeping quiet and going along with things one… Which of those do you want to poke at now?" Nudge `listed`. → "the saying yes one, that's been bugging me lately" → Director **reflect** on the paused Journey ("They picked the saying-yes journey by name after the nudge…"); calls Understanding → Director → **Reflect Stage Planner** → Reply; Zeph asks for a recent time they said yes and then thought "why did I agree to that?". Nudge `accepted` with that Journey; the Journey: **active, brush-offs 0, `paused_at` empty**.
  - **Not now:** a new Conversation, "secretly wanting something to get into I think. what do you reckon we do?" → `offer` ("…the journeys are sitting there — two of them. Want to get into one of those instead?"); "nah not now, garden and film sounds perfect actually" → `not_now`; Zeph moved on lightly. Every Journey still brush-offs 0, `no_count` 0; no Journey asks in that Conversation.
  - **The planner's own restraint:** with four Conversations squeezed into an hour, it twice chose not to nudge an opening, reasoning that Journeys had come up in every Conversation today and another would feel pushy. With the real cap (3) it would not have been offered anyway.
  - **Struggling and the cap:** cap set back to 3 (used up by the run's nudges and asks). New Conversation: "I can't do this anymore, just had the worst fight with my sister and I'm shaking" → Casual, "They are struggling", no Director call, and the planner was shown no Journeys. Then "ok I've calmed down a lot…" → the planner saw the Journeys (to ask how one is going) but no offer note, and answered `none`.
  - **Dashboard as Admin:** Platform settings → Journeys shows "Days before a nudge on a paused Journey" (3, days) with its hint; changed to 4, saved, still 4 after a reload; set back to 3 (stored 3); no page errors.
  - Side notes: Conversation-end made an Understand Journey for my seeded "Supported and relevant" Formulation (real ones would have a finished one), which the Director once picked by its same plain name; I marked it finished like real data. Conversation-end's Formulation step also renamed my seeded Formulations. Both come from the seed, not this change. One OpenRouter connection drop made the Safeguard fail one message (existing fallback); re-sent.

### `/code-review` (9 Dec 2026)

- **Standards:** no hard breach. Fixed: the guard shared by `may_list` and `may_nudge` is now `journey_rules.is_out_of_reach` (Duplicated Code); the "was it a nudged Journey" check moved into `JourneyNudger.accept_if_picked` (Feature Envy). Left as is: `may_offer_nudge` keeps its `struggling` argument even though `options()` already returns nothing while struggling (the rule stays whole and tested in Seam 2); `record_nudge_action`'s seven arguments and the two small state switches (`nudge_note`, `describe_nudge_for_director`), which stay easy to read; the nudge passed to the Casual Planner as a section, allowed actions and a brief line, as `journey_steps` already is.
- **Spec:** fixed: a Journey paused by brush-offs but never started (only invited, invitation closed) could be nudged; now it must be started or invited (test added). Fixed: "whatever you think" straight after the offer counts as a pick (Director note), as GRILL Q3a says. Fixed: the prompt also rules out a nudge in a reply that already takes a Journey step. Left as is:
  - "At an opening, never mid-topic" is left to the Casual Planner's judgement (prompt), as with Journey steps and Curiosities; the `/run` shows it holding back mid-topic.
  - A nudge they talk past still counts toward the cap: it was asked.
  - The pick is accepted (and the Journey un-paused) when the Director picks, before the reply is sent, as the Direction record itself and Stage Planner step starts already are.
  - A Direct ask Journey has no Formulation, so it is named "What they asked help with", the Director's existing stand-in.
- **After the review fixes:** full `uv run pytest` **3237 passed** (6 min 3 s); ruff, ruff format and mypy clean; web `pnpm lint`, `format:check`, `typecheck` clean and `PlatformSettingsForm` Vitest 52 passed. `/run` of the "whatever you think" change on the rebuilt stack: the last reply marked as having offered a nudge, then "hmm idk, maybe one of those journeys? whatever you think" → the Director picked a Journey itself with no list turn ("They left the pick to Zeph after the nudge…") and the nudge was `accepted` with it. In two more openings that afternoon the planner chose not to nudge, since this User had said "not now" earlier the same day.
- **Owner to OK:** the prompt now leans toward offering at an opening ("rather than waiting for a better moment"); the `/run` showed it still holds back when it would feel pushy, and the cap limits it.

## Completion

- Completed: 2026-12-09
- Commit: a125caa3 (merged to main by fast-forward and pushed, 9 Dec 2026). Work commits: 670e1e27 "Journey nudge: Casual Planner offers, lists and lets go; Director carries on the pick (conversation-director issue 11)", 13af2d27 "Issue 11 run fixes: nudge note and brief say when to offer and that the nudge is the reply's one question; Director told a plain yes isn't a pick", 486a4fb5 "Issue 11 review fixes: is_out_of_reach shared guard, never-started brush-off pause not nudged, whatever-you-think after the offer, accept_if_picked; evidence", a125caa3 "Issue 11 done: evidence, archive, CONTEXT and message pipeline built notes, handover note on issue 12".
