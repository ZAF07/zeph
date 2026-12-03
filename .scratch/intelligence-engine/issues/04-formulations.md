# 04 — Formulations: the seven steps, statuses and limits

Status: ready-for-agent
Track: A
Blocked by: 02, 03

## Parent

`.scratch/intelligence-engine/PRD.md` (section "Formulations"; user stories 7–9, 17, 23, 31–34, 38).

## What to build

After Patterns (skipped when no new Observations), the Formulation step runs.

- **Tables**: `formulations`, `formulation_evidence` (Detailed ERD), with statuses Hypothesised, Exploring, Supported and relevant, Set aside. Add the foreign keys on `curiosities.formulation_id` and `knowledge_version_id`.
- **Steps 1–3, code**: load the Formulation; gather personal evidence (Observations, Patterns, Memory Items, Life Threads, Day Summaries); search **published** knowledge versions by meaning and keyword, and keep the top N (Admin-set, starting at 5).
- **Steps 4–6, one model call per Formulation**, thinking on, with the past-day tool: consider competing explanations, assess each Observation (supports, contradicts, unclear, with reasoning), and update the hypothesis, `missing_evidence` and `exploration_questions`. New Formulations get one call per Pattern that has none yet. The model picks one of the knowledge entries shown, or none. Code refuses any link to an entry it wasn't shown. No fit means no Formulation. A strong competing explanation becomes its own Formulation.
- **Code rules**: status changes, readiness to share, and limits, all as in the PRD table: 2 open per Pattern (a stronger third replaces the weakest Hypothesised one), 5 open per User, 1 Exploring. At most N Formulation calls per Conversation end (Admin-set, starting at 3), the ones with the most new evidence first. All numbers are Platform Settings.
- **Admin counts**: the Admin User page shows counts of Observations, Patterns, and Formulations per status, never content.
- Delete My Data and Account Deletion clear Formulations and their evidence.

This issue does **not** share anything with the User yet (issue 06 does).

## Acceptance criteria

- [ ] With the seed knowledge and an Emerging Pattern, a Conversation end creates a Hypothesised Formulation linked to a published version, with evidence rows, `missing_evidence` and `exploration_questions`
- [ ] A model answer naming a knowledge entry it wasn't shown is refused; an answer of "none fits" creates nothing
- [ ] Status changes, readiness and every limit are covered by plain code tests, including: Set aside reopens on new support but never after a rejection
- [ ] The call cap holds, and the rest wait for the next Conversation end
- [ ] The Admin User page shows the counts; the Model Call Log shows the new call in an Admin's own trace
- [ ] All checks pass; `/run`: in the running app, two Conversations about the same behaviour produce a Formulation (checked in the database)

## Notes

- This is the heart of the PRD. Keep the model call's job to steps 4–6 only.
- Docs: add Formulation to `CONTEXT.md`; add the Formulation step to `docs/message-pipeline/README.md`.

## Comments
