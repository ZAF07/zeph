# Journey core: made with its invitation, steered by the Reply Plan, judged at Conversation end

Status: accepted (understand-reflect-act issue 06, 6 Dec 2026). Builds on ADR-0042 (Journeys, Tiers) and ADR-0041 (the ERD's moves are Curiosities).

ADR-0042 gives each Formulation a Journey with fixed steps. This records how the first part is built: the tables, when a Journey is made, how a stage invitation and each step reach the User, and how answers are judged.

- **Tables.** `journeys` (user, Formulation (nullable for a later Act goal with none), stage, status `active` / `paused` / `ended`, pause end, "no" count, brush-offs), `journey_steps` (the stage's fixed steps in order: status `pending` / `in_progress` / `reached` / `skipped`, goal, agreed time, reached time, outcome in the User's own words), `journey_asks` (one row per step raised per Conversation, with who raised it: `zeph`, `user` or `follow_up`) and `declined_journeys` (a Formulation and stage the User said a second "no" to; no content). `curiosities.journey_step_id` now has its foreign key. Deleting a Formulation deletes its Journeys; deleting a Journey deletes its steps, asks and any Curiosity about them.
- **A Journey is made with its invitation.** When a Formulation becomes Supported and relevant and the User's Tier includes Reflect, code makes the Reflect Journey (every step pending) and a `journey_invitation` Curiosity targeting the first step. Every answer then has a home: a time goes on the step, brush-offs and "no" counts on the Journey. A Journey is **started** once any step is no longer pending; only started, active Journeys count toward the active limit and are steered.
- **The invitation is a Curiosity; steps are not.** The invitation reuses Curiosity delivery (offered at openings, the asked check, pacing), but is never asked in a Check-in (openings only, D27), is never shown to the Curiosity keeping call, and is judged by the Journey judging call. Steps are shown to the Reply Plan in their own ordered list, and a step taken becomes the Learning Aim (purpose Journey, its step), which writes no Curiosity at Conversation end: the step carries over.
- **One Journey judging call** at Conversation end, only when an invitation or step was raised: now, a time (in the User's time zone, stored on the step), not now (asked again from tomorrow; not a brush-off), no, brushed off, reached (with the outcome: what they said at the step, in their own words, kept only when it appears word for word in their messages, GRILL D28) or not reached. Code applies it with the rules in `core/journey_rules.py`.
- **The weekly cap** counts, over 7 days, the invitations raised plus the steps Zeph raised itself (`journey_asks.raised_by = 'zeph'`). Over it, steps are still listed but marked "take it only if their own latest message raises it", so a topic the User raises is never blocked; invitations aren't offered.
- **A second "no" is remembered without content.** The Journey and its steps are deleted, and `declined_journeys` keeps the Formulation and stage so the next Conversation end doesn't invite again.
- **Tier pause is worked out when read.** A Journey whose stage is above the User's Tier is skipped by steering and invitations; nothing is written, so an upgrade carries it on where it was.

## Considered Options

- **Make the Journey only when the User says yes.** Rejected: "not now, Thursday 7pm", a first "no" and brush-offs on the invitation would have nowhere to be stored.
- **Show the invitation as a Journey step instead of a Curiosity.** Rejected: the PRD says the invitation is a Journey Curiosity, and Curiosities already give delivery and the asked check.
- **Count the cap from Reply Plan forms.** Rejected: reading forms across a week per reply is slower and harder to follow than a small indexed table.
- **Keep the declined Journey with status `ended`.** Rejected: the owner asked for it and its steps to be deleted; only the bare fact of the refusal is kept.

## Consequences

- Each Conversation end in which a Journey was raised adds one model call. Judging runs even while Curiosities don't work for the User (a step taken still needs judging); only new invitations need Curiosities.
- Migration 0144 clears `curiosities.journey_step_id` before adding its foreign key; no code wrote it before Journey Steps existed, so nothing is lost.
- The cap counts each invitation once a week by its last `raised_at`: an invitation asked twice in one week counts once. Acceptable while only one waits at a time.
- Brush-offs count per step: reaching a step clears them. A step taken at its agreed time uses the time up, so it isn't a due Follow-up again.
- Only Reflect Meaning is offered to the Reply Plan; issues 07 and 09 wire the other steps. Issue 08 sends Follow-ups at the time stored on a step.
- A Journey invitation and a step can't both start in one Conversation: a yes starts the Journey at Conversation end, and its first step is offered from the next one.
- *Built (6 Dec 2026, issue 08):* Follow-ups live in their own `journey_follow_ups` table, never in `check_ins`, so no Check-in count sees them. A step taken before its agreed time keeps the time (the User may be moving it). A time that comes during a Check-in Pause is held, never sent late, and the next reply asks for a new one. Journey judging's `time` answer covers steps and moved times, not only invitations.
