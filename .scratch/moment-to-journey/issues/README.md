# From one strong moment to a Journey: how to work these issues

Two agents work in parallel, one per **Track**. Read this file, then your issue, before writing any code.

**Goal:** Zeph goes after a strong moment (a **Lead**) until it finds a second **Occasion**, carries it through to a Journey, keeps every **Promised Topic**, takes every **Opening**, and holds back only when a User is **Overwhelmed** or gives a listed reason. Source: `../PRD.md`, `../grill-decisions.md` (Q1–Q15, the owner's decisions), ADR-0048, ADR-0049.

## Order

| # | Issue | Track | Blocked by |
|---|---|---|---|
| 01 | Occasions and the sliding window | B | — |
| 02 | Hurting vs Overwhelmed | A | conversation-director 22 |
| 03 | Promised Topic in chats | B | conversation-director 22 |
| 04 | Casual Planner takes every Opening | A | conversation-director 22 |
| 05 | Lead in the chat | B | conversation-director 22 |
| 06 | Lead → Pattern → Journey | A | 01, 05 |
| 07 | Check-ins and named times | B | 03, 05 |

- Round 0: conversation-director issue 22 (A) and 01 (B).
- Round 1: 02 (A) and 03 (B).
- Round 2: 04 (A) and 05 (B).
- Round 3: 06 (A) and 07 (B).

An issue is unblocked only when every issue it lists is `Status: completed`. If yours is blocked, stop and say so.

## Read first (every issue)

1. The issue itself, in full.
2. `../grill-decisions.md`: the Q-numbers the issue names. When an issue and the grill differ, the grill wins; say so in the issue's Comments.
3. `CONTEXT.md`: **Lead**, **Occasion**, **Promised Topic**, **Hurting**, **Overwhelmed**, **Opening**, **Due Journey**, **Held Journey**, **Learning Aim**, **Curiosity**, **Observation**, **Pattern**, **Formulation**. Use those terms in code, tests and docs.
4. ADR-0048 and ADR-0049, and the ADRs they change (0033, 0037, 0038, 0046).
5. `CLAUDE.md` (coding standards, workflow, definition of done) and `docs/message-pipeline/README.md` before touching the reply path or Conversation-end steps. Update that README for what you change.

## Rules for both tracks

- **Worktree first:** `make worktree-setup`. Your ports are in the worktree's `.env`.
- **Status line:** set `Status: in-progress` when you start. Leave `completed` to `/post-implement`.
- **Shared files:** both tracks touch the seed prompts file (`platform_settings.yaml`), migrations and Platform Settings. Before each rebase, check `origin/main` for new migrations and **renumber yours** to follow the newest, then fix `down_revision`. Round 2: 04 and 05 both edit the Casual Planner's Learning Aim text (different paragraphs); merge keeping both. Don't touch files outside your issue's scope.
- **Prompt changes** are seeded by a migration that uses `reload_prompt_unless_edited`, so an Admin's edit is kept. Write hand-merge steps for prompts Admins edited in prod (check read-only: `ssh zeph-deploy`; the Understand Stage Planner prompt is edited there) into the issue and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- **Times:** always in the User's own time zone; name the zone in logs, tests and notes.
- **Tests:** Seam 1 is the running app (Telegram webhook, real Postgres, `ScriptedChatModel` scripting each call by its prompt, a controlled clock), as the drift, Journey and observations-and-patterns tests do. Seam 2 is plain rules in core, with no I/O. Each migration gets its own test. Run only the related tests while working.
- **Evals cost money.** Add Eval cases where the issue says so, but don't run them; ask the owner.
- **Done** means tests, ruff, ruff format and mypy pass, and every criterion is checked in the running app (`/run`) with evidence in the issue's Comments. Then `/code-review` and `/post-implement`.
- **Prod is read-only.** `ssh zeph-deploy` is for selects and logs only.
- **Never passive:** any rule you add must not become a way for Zeph to hold back. Prefer code-enforced rules to prompt wishes.
