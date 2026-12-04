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
- **Framework text** (added by the owner, 4 Dec 2026): the `frameworks` table now holds a richer `description` (what the framework proposes about behaviour and its mechanisms), `purpose` (what Zeph can understand or investigate through it) and `limitations` (what it can't explain, and what Zeph should avoid assuming). When the Formulation call is shown knowledge entries (step 3), it is also shown each entry's framework description, purpose and limitations, each framework once even when several entries share it. The Formulation prompt tells the model to use the framework text to judge whether that lens fits this person, and to respect its limitations: treat inferred beliefs as hypotheses, and don't assume causes the framework can't establish. The reply path is not changed.

This issue does **not** share anything with the User yet (issue 06 does).

## Acceptance criteria

- [ ] With the seed knowledge and an Emerging Pattern, a Conversation end creates a Hypothesised Formulation linked to a published version, with evidence rows, `missing_evidence` and `exploration_questions`
- [ ] A model answer naming a knowledge entry it wasn't shown is refused; an answer of "none fits" creates nothing
- [ ] Status changes, readiness and every limit are covered by plain code tests, including: Set aside reopens on new support but never after a rejection
- [ ] The call cap holds, and the rest wait for the next Conversation end
- [ ] The Admin User page shows the counts; the Model Call Log shows the new call in an Admin's own trace
- [ ] The Formulation model input shows each framework's description, purpose and limitations once, and the prompt tells the model to respect them (a test checks the limitations are in the input)
- [ ] All checks pass; `/run`: in the running app, two Conversations about the same behaviour produce a Formulation (checked in the database)

## Notes

- This is the heart of the PRD. Keep the model call's job to steps 4–6 only.
- Docs: add Formulation to `CONTEXT.md`; add the Formulation step to `docs/message-pipeline/README.md`.
- The framework text reaches a new database through `src/companion/seed/knowledge_base.yaml` (updated on branch `knowledge-pipeline-01`); an existing database gets it from the pipeline's `./kp frameworks`. Expect a small conflict in `knowledge_base.yaml` if both branches touch it (this issue doesn't).

## Comments
