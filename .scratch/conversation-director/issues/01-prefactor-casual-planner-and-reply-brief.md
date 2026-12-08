# 01 — Prefactor: Reply Plan becomes the Casual Planner, and the Composer reads a Reply Brief

Status: ready-for-agent
Track: A
Blocked by: —

PRD: "Reply path", "Planners and the Reply Brief". GRILL: Q5, Q6. ADR-0044.

## What to build

A rename and reshape with **no change in behaviour**, so the next issues can add the Director and Stage Planners cleanly.

- The Reply Plan step becomes the **Casual Planner**: the same inputs, prompt text and output, under the new name everywhere (code, its saved records, its Model Call Log step, its Admin prompt and model setting, Evals, tests). Admin edits to the prompt are kept.
- Add the **Reply Brief**: one shape built by code from a Planner's form (Direction, aim, Read, Knowledge, Moves, tone, plus the Casual extras: Threads, Curiosity, Learning Aim, Woven-in Check-in, photo, Journey items). The Response Composer reads only the Reply Brief, never a Planner's form.
- For now the Casual Planner still carries today's Journey section, so Journeys keep working until issues 05, 08 and 09 move them out.

## Acceptance criteria

- [ ] No "Reply Plan" name is left in code, prompts, Admin pages or the Model Call Log (apart from migrations and history notes); the Admin's edited prompt text is kept by the rename migration (test).
- [ ] The Composer is built from a Reply Brief; a test shows a Casual form turned into a Reply Brief carries every field the reply used before.
- [ ] Every existing reply-path test passes, renamed where needed, with no change to what they check.
- [ ] `/run`: a casual Conversation and a Journey step on the worktree stack reply as before; the Model Call Log shows the "Casual Planner" step.

## Blocked by

None - can start immediately.
