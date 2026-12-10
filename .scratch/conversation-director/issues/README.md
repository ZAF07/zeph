# Conversation Director: how to work these issues

Two agents work in parallel, one per **Track**. Read this file, then your issue, before writing any code.

## Order

| # | Issue | Track | Blocked by |
|---|---|---|---|
| 01 | Prefactor: Reply Plan becomes the Casual Planner, and the Composer reads a Reply Brief | A | — |
| 02 | Understand Journey steps, Exit criteria and the release reset | B | — |
| 03 | Conversation Director | A | 01 |
| 04 | Evidence keeps its Conversation context | B | 02 |
| 05 | Understand Stage Planner and Step Check (Explore, Share, Validate) | A | 02, 03, 04 |
| 06 | Gap Match: casual chat fills Journey gaps | B | 03, 04 |
| 07 | Recognition mid-Conversation | A | 05 |
| 08 | Reflect Stage Planner | B | 05 |
| 09 | Act Stage Planner and Direct ask | B | 08 |
| 10 | Drift, and Follow-ups set the Direction | A | 05 |
| 11 | Journey nudge | A | 03, 05 |
| 12 | Cleanup and docs | A | 01–11 |
| 13 | Direct ask: Eval cases and a reliability check | B | — |
| 14 | Bug: the nudge's list reply invents Journeys when the User has only one | A | — |
| 15 | Bug: Share says the possible reason without asking first | — | — |
| 16 | Formulation plain name cut from the hypothesis opening | — | — |
| 17 | Validate revises the possible reason when their words keep not fitting | A | — |
| 18 | Understand Stage Planner answers first; planners read wrapped answers | A | 17 |
| 19 | Being upset mid-Journey holds the Journey instead of dropping it | B | — |
| 20 | Research: a possible reason built mostly on chats with Zeph got shared | B | — |
| 21 | Reactions to Zeph don't count toward "ready to share" (needs triage) | — | — |

Track A: 01 → 03 → 05 → 07 → 10 → 11 → 12. Track B: 02 → 04 → 06 → (wait for 05) → 08 → 09.

Second round (owner's prod chat, 10 Dec 2026): Track A: 17 → 18. Track B: 19 → 20.
An issue is unblocked only when every issue it lists is `Status: completed`. If yours is blocked, stop and say so.

Merging to `main` is fine: prod deploys only when `main` is merged into `prod`, which the owner does once this whole release is done.

## Read first (every issue)

1. The issue itself, in full.
2. `../PRD.md`: the sections the issue names.
3. `../GRILL.md`: the decisions (Q-numbers) the issue names. They are the owner's words; when the PRD and GRILL differ, GRILL wins, and say so in the issue's Comments.
4. `CONTEXT.md`, the "Conversation Director" and "Journey" sections; ADR-0044 and ADR-0045 (and ADR-0021, 0042, 0043 they change). Use those terms in code, tests and docs.
5. `CLAUDE.md` (coding standards, workflow, definition of done) and `docs/message-pipeline/README.md` before touching the reply path or Conversation-end steps. Before any UI: `web/design/README.md` in full.

## Rules for both tracks

- **Worktree first:** `make worktree-setup`. Your ports are in the worktree's `.env`.
- **Status line:** set `Status: in-progress` when you start; leave `completed` to `/post-implement`.
- **Shared files:** both tracks add migrations, prompts and Platform Settings. Before each rebase, check `origin/main` for new migrations and **renumber yours** to follow the newest; fix the `down_revision`. Add settings at the end of their group in the seed YAML. Don't touch files outside your issue's scope.
- **New prompts** are seeded by a migration that uses `reload_prompt_unless_edited`, and get their own Model Call Log step and Admin-set model.
- **Tests:** Seam 1 is the running app (Telegram webhook, real Postgres, `ScriptedChatModel` scripting each call by its prompt), as the Journey tests do. Seam 2 is plain rules in core, with no I/O. Each migration gets its own test.
- **Evals cost money.** Add Eval cases where the issue says so, but don't run them; ask the owner.
- **Done** means tests, ruff, ruff format and mypy pass, every criterion is checked in the running app (`/run`) with evidence in the issue's Comments, and then `/code-review` and `/post-implement`.
