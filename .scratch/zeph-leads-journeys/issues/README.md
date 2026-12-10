# Zeph leads Journeys: how to work these issues

Two agents work in parallel, one per **Track**. Read this file, then your issue, before writing any code.

**Goal:** Zeph starts and carries on Journeys of every stage itself, at an Opening, and never waits for the User to raise them. Casual chat still matters, because it is how Zeph gets to know the person. There is no PRD. `../GRILL.md` is the source, with decisions Q1 to Q10 in the owner's words.

## Order

| # | Issue | Track | Blocked by |
|---|---|---|---|
| 01 | The Director leads the Due Journey | A | — |
| 02 | No more waiting: rests and share limits | B | — |
| 03 | Reflect and Act invitations move to the Director | A | 01 |
| 04 | Overdue Journeys and the commitment exception | B | 01 |
| 05 | Check-ins start the Due Journey | A | 01, 03 |
| 06 | Retire the Journey nudge, ADR-0046 and docs | B | 01, 03 |

- Round 1: 01 (A) and 02 (B).
- Round 2: 03 (A) and 04 (B).
- Round 3: 05 (A) and 06 (B).

An issue is unblocked only when every issue it lists is `Status: completed`. If yours is blocked, stop and say so.

## Read first (every issue)

1. The issue itself, in full.
2. `../GRILL.md`: the Q-numbers the issue names. They are the owner's decisions. When an issue and GRILL differ, GRILL wins; say so in the issue's Comments.
3. `CONTEXT.md`: **Opening**, **Due Journey**, **Journey**, **Journey Step**, **Journey nudge**, **Curiosity**, **Formulation**. ADR-0044 (which this changes) and ADR-0045. Use those terms in code, tests and docs.
4. `CLAUDE.md` (coding standards, workflow, definition of done) and `docs/message-pipeline/README.md` before touching the reply path or Conversation-end steps.

## Rules for both tracks

- **Worktree first:** `make worktree-setup`. Your ports are in the worktree's `.env`.
- **Status line:** set `Status: in-progress` when you start. Leave `completed` to `/post-implement`.
- **Shared files:** both tracks touch `core/journey_rules.py`, migrations and Platform Settings. Before each rebase, check `origin/main` for new migrations and **renumber yours** to follow the newest, then fix `down_revision`. Don't touch files outside your issue's scope.
- **Prompt changes** are seeded by a migration that uses `reload_prompt_unless_edited`, so an Admin's edit is kept. A settings value changes only when prod still has the old default.
- **Tests:** Seam 1 is the running app (Telegram webhook, real Postgres, `ScriptedChatModel` scripting each call by its prompt), as the Journey tests do. Seam 2 is plain rules in core, with no I/O. Each migration gets its own test.
- **Evals cost money.** Add Eval cases where the issue says so, but don't run them; ask the owner.
- **Done** means tests, ruff, ruff format and mypy pass, and every criterion is checked in the running app (`/run`) with evidence in the issue's Comments. Then `/code-review` and `/post-implement`.
- **Prod is read-only.** `ssh zeph-deploy` is for selects and logs only.
