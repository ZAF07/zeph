# 06 — Retire the Journey nudge, ADR-0046 and docs

Status: ready-for-agent
Type: refactor
Track: B
Blocked by: 01, 03
Grill: Q9 (nudge retired); all Qs for the ADR

## What to build

**Retire the Journey nudge.** Zeph now leads through the Due Journey instead of asking "want to start or carry on one?". Remove the nudge from the Casual Planner, the Director input and prompt, and the weekly cap count. Remove its settings, and drop the `journey_nudges` table with a migration. Open bug 14 in `.scratch/conversation-director/issues/` (the nudge's list reply) becomes `wontfix`; note why in its Comments. Prompts are reseeded with `reload_prompt_unless_edited`.

**ADR-0046: Zeph leads Journeys.** It changes ADR-0044's "the Director holds the Direction unless the Understanding gives a reason". Cover:

- code picks a Due Journey and the Director judges the Opening;
- Understand starts with no invitation;
- invitations leave Curiosities;
- rests instead of waits;
- the share limits are removed;
- the cap counts only starts;
- one Journey per Conversation.

Give the alternatives the grill rejected: prompt-only "start at a calm moment", the nudge, and the share gap.

**Docs:** update `CONTEXT.md`: **Journey**, **Journey Step**, **Journey nudge** (mark retired), **Curiosity** (Journey invitation retired), **Formulation** (share limits) and **Due Journey** (built). Update `docs/message-pipeline/README.md` for the Director's Due Journey, and the Admin docs for the settings removed or renamed in 02 and here.

## Acceptance criteria

- [ ] No code path makes or reads a Journey nudge. The migration test drops the table and settings.
- [ ] Running-app test: a Casual reply never offers a nudge, and the Due Journey still starts at an Opening.
- [ ] `docs/adr/0046-zeph-leads-journeys.md` written, and ADR-0044 points to it.
- [ ] `CONTEXT.md` and `docs/message-pipeline/README.md` match the built behaviour of 01 to 05 (or 01 to 04, plus 05 as agreed, if 05 isn't done yet; say which).
- [ ] Bug 14 set to `wontfix`, with the reason.
- [ ] `/run`: a full chat on a `make db-copy` of the owner's data shows no nudge, and a Journey is led at an Opening.

## Blocked by

- 01
- 03

## Comments
