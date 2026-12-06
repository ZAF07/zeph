# 06 — Journey core: tables, rules, stage invitations, steering, judging

Status: in-progress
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

- [ ] Rules module tests cover every rule above (step order, early reach, skip, cap counting only Zeph-raised asks, struggling, brush-offs, first and second "no", limits, Tier, ordering)
- [ ] A Formulation turning Supported for a Reflect User writes a "start Reflect" Curiosity; for an Understand User it doesn't (webhook test)
- [ ] User says yes → a Reflect Journey starts with "meaning" in progress; at the next opening the Reply Plan is shown that step and takes it; at Conversation end a reply that reached it marks it reached (webhook tests with the scripted model)
- [ ] A reached step stores the User's words in `outcome`; Delete My Data removes it (tests)
- [ ] "Not now, Thursday 7pm" stores the time on the step; "no" pauses; a second "no" deletes the Journey (tests)
- [ ] The weekly cap stops a 4th Zeph-raised ask in a week but not a User-raised one (test)
- [ ] No step is shown to the Reply Plan while the User is struggling (test)
- [ ] `/run`: with the DB times shifted (don't wait for the clock), a Supported Formulation for a Reflect User → invitation asked → yes → Meaning step taken and reached, checked in the database and Model Call Log
- [ ] All checks pass (paste output)

## Notes

- Code pointers: `core/formulation_curiosities.py` (Share/Explore and readiness), `core/formulation_rules.py` (style for a rules module), `core/reply_plan.py`, `core/learning_aims.py`, `core/post_conversation.py`.
- Issue 08 (Follow-ups) builds on the scheduled time stored here; keep that field and the "pick a time" flow complete.
- Docs: CONTEXT.md (Journey, Journey Step: built parts), `docs/message-pipeline/README.md`.

## Comments

### Plan (6 Dec 2026, agent on branch `ura-06-journey-core`)

- **When a Journey is made.** Code makes the Journey and its steps (all pending) at the same moment it writes the "start Reflect" invitation Curiosity, so the invitation targets a real Journey Step (the first one, Meaning) and every answer has somewhere to live: a time goes on the step, brush-offs and "no" counts go on the Journey. A Journey is **started** once any step is no longer pending. Steering shows only started Journeys (plus one paused by brush-offs, taken only if the User raises it). The active-at-once limit counts started, active Journeys.
- **Invitation** = new Curiosity aim `journey_invitation` (purpose Journey, target its step). Never in a Check-in (D27: openings only). The Curiosity keeping call never sees it; the Journey judging call judges it. Left out of the due list while the weekly cap is used up or the Tier doesn't include its stage. After a first "no" pause ends, code writes it again ("ask once more, gently").
- **Weekly cap** counts rows in a new small table `journey_asks` (step, Conversation, who raised it: zeph / user / follow_up), one per step per Conversation, plus invitation Curiosities raised in the last 7 days. Only Zeph-raised ones count. Over the cap, steps are still shown but only "if their own latest message raises it".
- **Steering**: a new Reply Plan section lists the ordered next steps (scheduled time come, then closeness to the latest message by embedding, then waiting longest) with goal and the Formulation's knowledge through `format_knowledge_entry` (Tier gated). Form field `journey_step` {number, raised_by_user}. Code keeps only shown numbers and drops an "only if they raise it" step not raised by the User. A taken step becomes the Learning Aim (purpose Journey, its step); such an aim writes no Curiosity at Conversation end (the step itself carries over).
- **Judging**: new Conversation-end step after Curiosities, one model call only when a Journey was raised (invitation raised, or a step asked) in the Conversation. New prompt, model, thinking settings and Model Call Log step `journey_judging`.
- **Tier downgrade**: worked out when read (a Journey whose stage the Tier doesn't include is skipped), nothing written, so an upgrade resumes it.
- Only Reflect "meaning" is offered to the Reply Plan; later steps get wired in 07/09.
