# 06 — Journey core: tables, rules, stage invitations, steering, judging

Status: completed
Track: A
Blocked by: 04, 05

## Parent

`../PRD.md`: "Journey", "Invitation lines"; user stories 25–42. `../GRILL.md`: D2, D8, D11, D24, D27, and "Liked" (ask before each stage).

## Why

Zeph has no destination. This issue gives each Formulation a Journey with fixed steps, so Zeph always knows the next step and steers toward it at openings. It is the tracer bullet: the first Reflect step, **Meaning**, works end to end. Issue 07 adds the rest of Reflect; 09 adds Act.

## What to build

**Tables**
- `journeys`: user, formulation (nullable: an Act goal with no Formulation, issue 09/10), stage (`reflect`, `act`), status (`active`, `paused`, `ended`), pause-until, "no" count, brush-offs since the User last raised it, created/updated.
- `journey_steps`: journey, stage, step, status (`pending`, `in_progress`, `reached`, `skipped`), goal, scheduled time (for Follow-ups, issue 08), reached time, outcome.
- `outcome` is what the User said at that step, in their own words (GRILL D28). Later steps read it (issues 07, 09). It is User Memory: removed with its Journey, by Delete My Data and by Account Deletion; Admins never see it.
- Curiosities with purpose `journey` link to a Journey Step (fill the nullable link from 04). Share/Explore Formulation Curiosities keep working as today.

**Rules module (plain code, tested exhaustively)**
- Steps fixed in code per stage. Reflect: meaning, origins, costs and gains, links, what I see now. Act: choose a change, pick a practice, plan, try and follow up, review. (Only Reflect "meaning" is wired to prompts here.)
- Next step, moving on, skipping, reaching a step early.
- Pacing (D27): steps move only at an opening or in a Follow-up; **weekly cap** on Journey asks Zeph raises itself (Follow-ups agreed and topics the User raises don't count); never while struggling (same fixed rule as Curiosities); 2 brush-offs on a step pause the Journey until the User raises the topic; "not now" is not a brush-off (Zeph asks when; store the time on the step for 08); first "no" pauses for an Admin-set time then Zeph asks once more; second "no" ends the Journey and deletes it and its steps (any Reflection or Change Plan is kept).
- Limits: active Journeys at once; Formulations Exploring at once (today's setting, kept). Tier: no step above the User's Tier starts; steps above it pause on a downgrade.
- **Ordering** each reply's next steps: a scheduled time that has come, then closest in meaning to the latest message (fake embedder in tests), then waiting longest.
- All numbers are Platform Settings: active Journeys, weekly cap, pause after first "no" (days), plus the existing Exploring limit.

**Stage invitation**
- When a Formulation becomes Supported and relevant and the User's Tier includes Reflect, an invitation is due: a Journey Curiosity "start Reflect".
- Invitation lines (D24): Platform Settings lists, Admin-editable, one per moment: Act ask with no Formulation, Act ask with open Formulations, start Reflect, start Act, pick a Follow-up time. 3–5 starting lines each, from the owner's examples in GRILL D2. Shown to the Reply Plan as examples to word in Zeph's voice. (This issue uses "start Reflect" and "pick a Follow-up time"; the others are seeded now and used by 09/10.)

**Steering in replies**
- The Reply Plan is shown the ordered next steps of active Journeys (each with goal and the step's knowledge through issue 05's gating function), names the one it takes or none; code keeps only steps it was shown. A taken step becomes the Learning Aim with purpose `journey`.

**Judging at Conversation end**
- One Journey judging call for Journeys raised in the Conversation: invitation answer (now, a time, not now, no), step reached or not, brush-off, "no". Code applies it. New prompt, model setting, Model Call Log step.

**Admin**: the Admin Users page shows counts of Journeys per status and steps reached, never content.

## Acceptance criteria

- [x] Rules module tests cover every rule above (step order, early reach, skip, cap counting only Zeph-raised asks, struggling, brush-offs, first and second "no", limits, Tier, ordering)
- [x] A Formulation turning Supported for a Reflect User writes a "start Reflect" Curiosity; for an Understand User it doesn't (webhook test)
- [x] User says yes → a Reflect Journey starts with "meaning" in progress; at the next opening the Reply Plan is shown that step and takes it; at Conversation end a reply that reached it marks it reached (webhook tests with the scripted model)
- [x] A reached step stores the User's words in `outcome`; Delete My Data removes it (tests)
- [x] "Not now, Thursday 7pm" stores the time on the step; "no" pauses; a second "no" deletes the Journey (tests)
- [x] The weekly cap stops a 4th Zeph-raised ask in a week but not a User-raised one (test)
- [x] No step is shown to the Reply Plan while the User is struggling (test)
- [x] `/run`: with the DB times shifted (don't wait for the clock), a Supported Formulation for a Reflect User → invitation asked → yes → Meaning step taken and reached, checked in the database and Model Call Log
- [x] All checks pass (paste output)

## Notes

- Code pointers: `core/formulation_curiosities.py` (Share/Explore and readiness), `core/formulation_rules.py` (style for a rules module), `core/reply_plan.py`, `core/learning_aims.py`, `core/post_conversation.py`.
- Issue 08 (Follow-ups) builds on the scheduled time stored here; keep that field and the "pick a time" flow complete.
- Docs: CONTEXT.md (Journey, Journey Step: built parts), `docs/message-pipeline/README.md`.

## Evidence (6 Dec 2026)

- **Rules module tests**: `tests/test_journey_rules.py` (34 tests: step order per stage, new Journey pending, yes and yes-at-a-time, moving on, early reach, skip, ending, brush-offs per step and pause until raised, first and second "no", ask once more, active limit counting started ones, weekly cap counting only Zeph-raised asks and invitations, struggling, Tier, wired steps, agreed time used up, ordering, who raised it) and `tests/test_journey_planning_rules.py` (invitation planning, judging reader and apply, form step reading).
- **Invitation for Reflect only**: `test_a_formulation_turning_supported_invites_a_reflect_user_to_start_reflect`, `test_an_understand_user_gets_no_invitation_and_no_journey` (webhook).
- **Yes → Meaning taken → reached**: `test_yes_starts_meaning_which_is_taken_at_the_next_opening_and_reached` (webhook, scripted model; checks `journey_asks`, the form's `journey_step` and Learning Aim, reply instructions, judging input, Model Call Log rows).
- **Outcome in the User's words; Delete My Data**: same test stores `outcome` copied from the User's message; `test_an_outcome_not_in_the_users_own_words_is_not_kept`; `test_delete_my_data_removes_the_steps_and_their_outcomes`; `tests/test_data_deletion.py` seeds a Journey, step, ask and declined row and checks all go. Admin test checks no outcome text in the admin API.
- **Not now Thursday 7pm / no / second no**: `test_not_now_with_a_time_stores_the_time_on_the_step` (scheduled_at 2026-12-10 19:00 UTC), `test_not_now_without_a_time_asks_again_later_and_isnt_a_brush_off`, `test_a_first_no_pauses_the_journey_and_a_second_deletes_it` (paused 30 days, asked once more, deleted, never re-invited).
- **Weekly cap**: `test_the_weekly_cap_stops_a_fourth_zeph_raised_ask_but_not_a_user_raised_one` (invitation + 2 Zeph asks, the 4th dropped, a User-raised one kept), `test_the_invitation_counts_toward_the_weekly_cap`.
- **Struggling**: `test_no_journey_step_is_shown_while_the_user_is_struggling`.
- **/run** (worktree stack, real models, `CHAT_CHANNEL_ADAPTER=load_test`, quiet gap passed by moving `conversations.last_message_at` back; Curiosity spacing set to 0 in the worktree DB to skip filler messages): seeded a Reflect Admin User with a recognised People-pleasing Formulation (3 supporting Observations). Conversation 1 end: Formulation `supported_and_relevant`, Reflect Journey with 5 pending steps, `journey_invitation` Curiosity (purpose journey, targets Meaning). Zeph first followed older Curiosities; found that the invitation sorted last behind Life Map ones and moved it into the Share/Explore group (`8f850411`). Next opening Zeph asked: "that thing we landed on last time, about keeping people happy feeling safer than saying no. Any of that show up in your week? Could poke at it today, or pick another day". User: "yeah sure, let's do it now actually" → judging (Model Call Log step `journey_judging`) answered `now`: Meaning `in_progress`, invitation closed (reaction engaged). Next Conversation: Reply Plan shown "[1] Reflect, step Meaning … The knowledge it rests on: People-pleasing (construct …)"; took it (`journey_step` {raised_by_user: false}, Learning Aim purpose journey with the step id, `journey_asks` raised_by `zeph`); Zeph asked "where does the yes usually happen?"; User answered about Dave and their mum → judged `reached`. The worktree DB still had the first-start judging prompt, whose paraphrased outcome code rightly refused; after reloading the new prompt and re-opening Meaning, the User raised it themselves (`raised_by` `user`) and judging stored the outcome word for word from their message. Admin Users panel (browser) showed Journeys active 1, paused 0, ended 0, steps reached 1; Platform settings showed the Journeys section (3 numbers, 5 line lists); saving "Journey asks per week" 4 stored 4, set back to 3.
- **Checks**: `uv run pytest` 2710 passed; `uv run ruff check .` All checks passed; `uv run ruff format --check .` 1130 files already formatted; `uv run mypy src` no issues in 311 files; web `pnpm lint`, `pnpm format:check`, `pnpm typecheck` clean, `pnpm test` 134 files, 920 tests passed.
- **Code review** (standards + spec): three bugs fixed with tests red before, green after (agreed time used up when the step is taken, brush-offs per step, a second brush-off closes an ask-once-more invitation); cleanups applied. Left as judgement calls: splitting `core/journeys.py`, a shared JSON-reading helper, a `DeclinedJourney` type.

## Comments

### Plan (6 Dec 2026, agent on branch `ura-06-journey-core`)

- **When a Journey is made.** Code makes the Journey and its steps (all pending) at the same moment it writes the "start Reflect" invitation Curiosity, so the invitation targets a real Journey Step (the first one, Meaning) and every answer has somewhere to live: a time goes on the step, brush-offs and "no" counts go on the Journey. A Journey is **started** once any step is no longer pending. Steering shows only started Journeys (plus one paused by brush-offs, taken only if the User raises it). The active-at-once limit counts started, active Journeys.
- **Invitation** = new Curiosity aim `journey_invitation` (purpose Journey, target its step). Never in a Check-in (D27: openings only). The Curiosity keeping call never sees it; the Journey judging call judges it. Left out of the due list while the weekly cap is used up or the Tier doesn't include its stage. After a first "no" pause ends, code writes it again ("ask once more, gently").
- **Weekly cap** counts rows in a new small table `journey_asks` (step, Conversation, who raised it: zeph / user / follow_up), one per step per Conversation, plus invitation Curiosities raised in the last 7 days. Only Zeph-raised ones count. Over the cap, steps are still shown but only "if their own latest message raises it".
- **Steering**: a new Reply Plan section lists the ordered next steps (scheduled time come, then closeness to the latest message by embedding, then waiting longest) with goal and the Formulation's knowledge through `format_knowledge_entry` (Tier gated). Form field `journey_step` {number, raised_by_user}. Code keeps only shown numbers and drops an "only if they raise it" step not raised by the User. A taken step becomes the Learning Aim (purpose Journey, its step); such an aim writes no Curiosity at Conversation end (the step itself carries over).
- **Judging**: new Conversation-end step after Curiosities, one model call only when a Journey was raised (invitation raised, or a step asked) in the Conversation. New prompt, model, thinking settings and Model Call Log step `journey_judging`.
- **Tier downgrade**: worked out when read (a Journey whose stage the Tier doesn't include is skipped), nothing written, so an upgrade resumes it.
- Only Reflect "meaning" is offered to the Reply Plan; later steps get wired in 07/09.

### Decisions made while building (6 Dec 2026)

- `declined_journeys` (no content) remembers a second "no", so the next Conversation end doesn't invite again (found in tests).
- A Journey invitation weighs with Share/Explore Curiosities in the due list (found in /run).
- A step's outcome is kept only when it appears word for word in the User's messages (GRILL D28).
- Journey judging runs even when Curiosities don't work for the User; only new invitations need Curiosities.

## Completion

- Completed: 2026-12-06
- Commit: merged to `main` by fast-forward on 6 Dec 2026 and pushed. Code: `141b7056` (Journeys and steps, rules, invitation, steering, judging, admin counts and settings), `fb90fff0` (code review fixes, CONTEXT.md, ADR-0043, message pipeline docs), `3f6fb629` (invitation weighed with Formulation Curiosities, found in /run), `c6b21598` (outcome in the User's own words, GRILL D28). Close-out: `2e714aca` (evidence, criteria ticked, issue archived).
