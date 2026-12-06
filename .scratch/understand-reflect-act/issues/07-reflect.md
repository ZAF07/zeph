# 07 — Reflect: the steps, concepts as a lens, and Reflections

Status: ready-for-agent
Track: A
Blocked by: 06

## Parent

`../PRD.md`: "Journey" (Reflect), "Dashboard" (Home); user stories 43–50, 101 (Reflections part), 103. `../GRILL.md`: D14 (example), D16, D25, D28 (origins).

## What to build

- **The remaining Reflect steps**, each with the knowledge it reads (through issue 05's gating, Reflect Tier and above):

| Step | Knowledge | From the User's memory |
|---|---|---|
| meaning | item's `applicability` | Life Map areas it touches |
| origins (optional, high sensitivity) | item's `origins`, with the claims behind them | Life Threads, family, history |
| costs and gains | item's `mechanism` | Observations: what happened when they did it |
| links (skipped with no other Formulation) | their other Formulations' items | their other Patterns |
| what I see now | a linked concept | the earlier Reflect steps' outcomes |

- **How Origins uses `origins` (D28)**: code picks the one route closest in meaning to the User's Life Threads and shows only that route; with no close one, Zeph asks openly with no route. Zeph offers it as a question ("has it always felt like…?"), never as a cause. A linked concept that fits can come in straight after, as the lens. What the User says is kept in the step's `outcome` (issue 06).

- **A concept as lens at any step**: candidates are concepts linked to the Formulation's item (`pairs_with`), backed up by a meaning search filtered to concepts; any framework (D6). The step gets the concept's `reflection_questions`, `misreadings` and `not_when`.
- **Origins** is asked only when things are calm and dropped at the first sign they don't want to go there; skipped if avoided.
- **Reflection**: when "what I see now" is reached, the judging step stores what the User said they see, in their own words (one per Journey). User Memory: the User sees and deletes it; Delete My Data and Account Deletion remove it; Admins see only a count. The Reflect Journey ends as done.
- **Home → "Your journey" (first part)**: using existing components and today's design, Home shows active Journeys (stage and next step, in plain words), recognised Formulations and Reflections (deletable). Update the design references so the pixel test checks Home. Dashboard API endpoints through the one API client.
- **Eval cases** (write, don't run): Reflect judging (step reached or not; Reflection kept in the User's words; nothing reached when the User changed topic).

## Acceptance criteria

- [ ] Each step's model input carries exactly its knowledge fields and memory (webhook tests); a Reflect User never sees Act fields
- [ ] A linked concept is offered as the lens; with no link, a concept found by meaning is (test)
- [ ] Origins is skipped after the User avoids it, and is never taken while struggling (test)
- [ ] The Origins step's model input carries one route (the closest to their Life Threads) and its claim; with no close route it carries none; the User's answer is saved in `outcome` (tests)
- [ ] "What I see now" model input carries the earlier Reflect steps' outcomes (test)
- [ ] Reaching "what I see now" stores a Reflection in the User's words and ends the Journey (webhook test)
- [ ] Home shows active Journeys, recognised Formulations and Reflections; deleting a Reflection works (Vitest + API test + `run-dashboard` 1280/390; pixel test passes)
- [ ] `/run`: a full Reflect Journey over several Conversations (times shifted in the DB) ends with a Reflection shown on Home
- [ ] All checks pass (paste output)

## Notes

- Needs some knowledge with the new fields for `/run`: approve a few items early through issue 02, or load test fixtures into the worktree database.
- Docs: CONTEXT.md (Reflection, Journey Step: built), `docs/message-pipeline/README.md`.

## Comments

### Prompts: build on prod's text (owner, 6 Dec 2026)

Before changing any prompt, start from the prompt as it is on prod, plus the changes of the migrations prod hasn't run yet. Prod is at migration 0137 (checked 6 Dec 2026, read-only), so 0138 to 0145 (and anything merged after) haven't run there.

- **Prompts an Admin edited on prod:** `persona`, `persona_outlook`, `response_prompt`, `understanding_prompt`. Copies (read-only, 6 Dec 2026) are in `../prod-prompt-copies/`. The seed differs from them, so change prod's text, not the seed's. A reload migration (`reload_prompt_unless_edited`) keeps prod's edit, so also write hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, with paste spots that exist in prod's text, or bring the seed in line with prod's text first.
- **Prompts on prod still at an old seed:** `reply_plan_prompt` (0139 reloads it), `memory_processing_prompt` and `life_thread_keeping_prompt` (0139), `curiosity_keeping_prompt` (0141). On deploy the unrun migrations reload them, so the current seed (which already has those migrations' changes: Life Map, purpose, Journeys, Follow-ups) is what prod will have. Build on the current seed, and use its hash as the previous seed hash in your migration.
- **Prompts on prod that equal the seed:** all the others. Build on the seed.
- Re-check on the day: `ssh zeph-deploy` read-only, `alembic_version` and each prompt's hash (see the guide, "Before a deploy"). Copy a prompt again if it was edited since.
