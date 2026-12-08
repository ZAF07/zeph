# 02 — Understand Journey steps, Exit criteria and the release reset

Status: in-progress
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

## Comments

**Decisions made while building (8 Dec 2026):**

- **Plain name** lives on the Formulation (`formulations.plain_name`), not the Journey: the Formulation call writes it as `plain_name` next to the hypothesis (prompt reloaded). The Formulation made at once writes one too. If the model gives none, code takes the hypothesis's subject.
- **How the migration names existing Formulations (no model):** take the hypothesis, cut at the first "because", "since", comma or semicolon, drop a "They/You may/might/could/can/seem to/tend to" opening and the full stop, keep at most 8 words, lower case. E.g. "They may say yes to everyone because displeasure feels worse." → "say yes to everyone". The rule is copied into the migration so later code changes don't change it.
- **Understand Journey made by code, not by the model call:** after the Conversation-end Formulation calls and statuses, every open Formulation with no Understand Journey gets one (Explore if Hypothesised, Validate if already shared, none if Set aside). A Formulation that already has an Understand Journey (even an ended one) doesn't get a second: when issue 05 ends a Journey on Set aside, it must decide what a reopened Formulation gets. The one made at once gets its Journey at Validate, since it is told in the reply.
- **Until issue 05,** a Formulation's Understand Journey is not offered to the Reply Plan, never gets a Follow-up, doesn't count toward "active at once" and doesn't show on Home. The Formulation limits (1 shared at a time, 5 open) already hold it. The old Share and Explore Curiosities still run until issue 05 retires them, so a Formulation shared that way keeps its Journey at Explore until then (issue 05 to sync them).
- **Direct ask "another time"** still makes an Understand Journey with no Formulation: Explore in progress with what they asked help with as its goal, the other three steps skipped, so reaching Explore ends it as "Start understanding" did. Its Follow-up comes at the time they gave (existing test updated). Saying yes later ends it and the Formulation made at once gets its own Understand Journey at Validate. Issue 09 may fold these together.
- **Exit criteria** are 14 prompts (`exit_criteria_<step>`), shown in three groups ("Exit criteria: Understand / Reflect / Act") on the Journey judging card of Admin → Prompts & models. They are new keys, so the seed loads them where not stored; nothing to reload, and an Admin edit survives re-seeding (test). No Dashboard code change was needed. No model reads them yet; the Step Check (issue 05) will move them to its own card if it wants.
- **Release migration 0149:** also clears `recognised_at` on Formulations sent back from Supported and relevant to Exploring, or the next Conversation end would set them Supported again under the old bar. It **keeps `declined_journeys`** (a stage the User said a second "no" to), so a "no" still means no (user stories 7, 21); the issue didn't list it for wiping. Every Curiosity tied to a Journey step (the stage invitations and any held Learning Aim with purpose Journey) goes with its Journey (cascade). Reply Plans are left for issue 01/12.
- **Explore's Exit criteria** describe code's existing "ready to share" rule in plain words (GRILL Q1 clarification: "Explore's exit stays code's existing 'ready to share' rule"), with no extra bar; a first draft that added bars was cut back in code review.
- **Plain names by code are verb phrases** ("say yes to everyone"), not the "-ing" form of the example; the model writes the "-ing" form for new ones.
- **Code review (8 Dec 2026):** Standards found no hard violations; fixed the unused `exit_criteria_of` (removed; issue 05 reads `EXIT_CRITERIA_SETTINGS`), the `plain_name_from` docstring and one variable name. Spec found no gaps; added Observation links and an old "Start understanding" Journey to the migration test. Left as is: the 14 Exit criteria settings are written out one by one like the rest of the file.
- **Shared files touched:** migration 0149, `platform_settings.yaml` (new Exit criteria after `journey_review_after_days`; `plain_name` in the two Formulation prompts; "Start understanding" → "Explore" in one line of `reply_plan_prompt`, which issue 01 is also reworking), `copy.yaml` (`home.journey.step.start_understanding` → `home.journey.step.explore`).

**Owner to-do:** the first versions of the Exit criteria for every step are ready to edit on Admin → Prompts & models → Journey judging card (three "Exit criteria" groups). Recognise's spells out "understands", "recognises it in their own experiences" and "can connect it", and that a bare "yes, that's me" counts for none.
