# 09 — Act: Change Plans, practices, follow-ups and reviews

Status: ready-for-agent
Track: A
Blocked by: 07, 08

## Parent

`../PRD.md`: "Journey" (Act), "Dashboard" (Home); user stories 51–63, 101 (Change Plans part), 103. `../GRILL.md`: D14 (example), D17, D19, D25, D28 (earlier outcomes carried into Act).

## What to build

- **Start Act**: after a Reflection, for an Act Tier User, an invitation (the "start Act" lines from 06) as a Journey Curiosity; yes starts an Act Journey.
- **The Act steps**, each with the knowledge it reads (Act Tier gating from 05):

| Step | Knowledge | Saved on the Change Plan |
|---|---|---|
| choose a change | — | the goal, in their words |
| pick a practice | practices that `target` the Formulation's item (backup: meaning search over practices): `steps`, `dose`, `not_when` | the chosen practice (its knowledge version) |
| plan | `dose` | when, where, how often; Follow-up times (stored on steps, sent by 08) |
| try and follow up | `obstacles` | how each try went |
| review (about 2 weeks in; Admin-set days) | `signs_its_working` | the result |

- 1–2 practices offered; the User chooses. `not_when` is always checked before offering.
- **Pick a practice also reads what they found in Reflect (D28)**: the Reflection and the Origins step's `outcome`, when there is one. Zeph says why a practice fits ("since hurts tend to point back at you, this one…"). An Act Journey with no Reflect behind it (issue 10) has neither, and works without them.
- **Review judged by meaning, never exact words**: made part of life (plan complete), needs adjusting (back to plan), not working (back to pick a practice), unsure (review stays open; Zeph asks). Judged by the Journey judging step.
- **"Practices now" entry point**: an Act Journey can start at "pick a practice", with or without a Formulation (with none: practices found by meaning). Issue 10 calls this.
- **Change Plan** table: user, journey, goal, chosen practice version, plan, follow-up times, tries (with how each went), review result, status. User Memory: the User sees and deletes it; Delete My Data and Account Deletion remove it; Admins see only counts.
- **Home → "Your journey" (second part)**: Change Plans shown and deletable, with existing components. Update the design references; pixel test.
- **Eval cases** (write, don't run): Review by meaning (each of the four results, including unsure when unclear); practice offered only when `not_when` doesn't apply.

## Acceptance criteria

- [ ] A Reflection for an Act User leads to a "start Act" invitation; for a Reflect User it doesn't (webhook test)
- [ ] Pick a practice is shown linked practices with steps, dose and not_when; a practice whose not_when fits the User's situation isn't offered (tests on model input)
- [ ] Pick a practice's model input carries the Reflection and the Origins outcome when they exist, and works without them (tests)
- [ ] The plan stores Follow-up times that 08 sends (webhook + scheduler test)
- [ ] Each Review result moves the Journey as agreed; "unsure" keeps it open and Zeph asks (tests)
- [ ] Home shows Change Plans; deleting works (Vitest + API test + `run-dashboard` 1280/390; pixel test passes)
- [ ] `/run`: a full Act Journey over several Conversations (times shifted in the DB), with a Follow-up delivered and a Review recorded
- [ ] All checks pass (paste output)

## Notes

- Draws on the ERD's `goals` and `intentions` (objective, success criteria, willingness) for the Change Plan's fields; keep it to what the steps above need.
- Docs: CONTEXT.md (Change Plan: built), `docs/message-pipeline/README.md`.

## Comments
