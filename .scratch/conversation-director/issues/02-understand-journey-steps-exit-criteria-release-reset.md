# 02 — Understand Journey steps, Exit criteria and the release reset

Status: ready-for-agent
Track: B
Blocked by: —

PRD: "Understand Journey", "Exit criteria", "Release migration". GRILL: Q1, Q1c, Q7, Q11, Q11a. ADR-0045.

## What to build

The data and rules for the new Understand stage. No Planner uses it yet (issue 05 does).

- **Understand steps** are Explore → Share → Validate → Recognise. "Start understanding" is retired. The Understand stage belongs to the **Understand Tier** (every User).
- **An Understand Journey is made with every new Formulation**, at Explore. Each Journey gets a short **plain name** in the User's terms (e.g. "saying yes to everyone"), written by the Formulation call alongside the hypothesis.
- **Exit criteria** for every step in every stage (Understand, Reflect, Act) are Admin-editable prompts, shown and edited on the existing Admin prompts page. Write a solid first version for each step, from the GRILL and PRD. Recognise's must spell out what counts as "understands", "recognises it in their own experiences" and "can connect it to specific behaviours, thoughts or emotions" (Q1), and that a bare "yes, that's me" counts for none. Seed with `reload_prompt_unless_edited`.
- **Release reset migration:**
  - Formulations are kept. Hypothesised → Understand Journey at Explore. Exploring or Supported and relevant → Exploring, with an Understand Journey at Validate. Set aside stays.
  - Wipe Journeys, steps, asks, Follow-ups, Reflections, Change Plans, and Share and Explore Formulation Curiosities.
  - Existing Formulations get a plain name, written by code from the hypothesis's subject if no model is available in the migration. Say how in Comments.
- The Direct ask's "another time" uses the Understand Journey's Follow-up instead of "Start understanding".

## Acceptance criteria

- [ ] Seam 2: step order, the Understand stage's Tier, and the Journey made with a Formulation (tests).
- [ ] A new Formulation at Conversation end has an Understand Journey at Explore with a plain name (Seam 1).
- [ ] Every step has Exit criteria on the Admin prompts page; an Admin edit survives re-running the seed (test).
- [ ] The reset migration maps statuses and wipes exactly what's listed, keeping everything else (migration test on seeded data).
- [ ] The Direct ask "another time" still gets a Follow-up at the given time (existing test updated).
- [ ] `/run` (after `make db-copy`): the migration on a copy of the main database gives each kept Formulation the right Journey step; the Exit criteria are visible and editable in Admin.
- [ ] The owner is told the Exit criteria first versions are ready to edit (Comments).

## Blocked by

None - can start immediately.
