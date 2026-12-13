# Journey Manager: how to work these issues

Agents work in parallel, one per **Track** (A, B, and C for the knowledge pipeline). Read this file, then your issue, before writing any code.

**Goal:** on an Understand Journey, Zeph helps the User see something about themselves (explains, reframes, challenges, from knowledge) instead of testing a theory. A Journey Manager owns Journeys; Understand is a state machine with Journey memory. Each knowledge item also carries worked examples and look-alike questions that the planner uses (Q10–Q14). Source: `../PRD.md`, `../GRILL.md` (Q1–Q14), ADR-0051.

## Order

| # | Issue | Track | Blocked by | Size |
|---|---|---|---|---|
| 01 | Understand states and the Journey check | A | — | large |
| 02 | One Formulation per theme and scope | B | — | medium |
| 03 | Journey memory, and Inconclusive | A | 01, 02 | large |
| 04 | Explaining replies need a knowledge item | B | — | medium |
| 05 | Moves for each Understand state | A | 03, 04 | medium |
| 06 | The Journey Manager owns Journeys; Casual stays Casual | B | 01 | medium |
| 08 | Item versions hold examples and look-alike questions | B | — | small |
| 09 | The pipeline writes the new fields; calibration batch | C | 08 | medium |
| 10 | Fill in every other item (owner, in batches) | C | 09 | owner time |
| 11 | The Understand Stage Planner sees how to use each item | A | 05, 08 | small |
| 07 | Replay and prod counts | either | 01–06, 09, 11 | small |
| 12 | One Message, one run (found in 07's replay) | either | 07 | medium |

- Round 1: 01 (A) and 02 (B).
- Round 2: 03 (A) and 04 (B).
- Round 3: 05 (A) and 06 (B).
- Round 4: 08 (B); then 09 (C) and 11 (A).
- Round 5: 07 (one agent). 10 runs whenever the owner has time and never blocks 07.

An issue is unblocked only when every issue it lists is `Status: completed`. If yours is blocked, stop and say so. Track B may finish early; it then waits, it never takes a Track A issue.

## Who owns which shared text

- **Track A owns** the Understand Stage Planner prompt (all of it) and the new Journey check prompt.
- **Track C owns** everything in `knowledge_pipeline/` and touches nothing else.
- **Track B owns** the Formulation prompt, the Casual Planner prompt, the Director prompt and the Journey judging prompt. It never edits Track A's prompts. Issue 04 is code only; its prompt lines land in 05.
- Both Tracks touch the Understand planner's code (A: input, form, states; B in 04: the knowledge check after the form). Different functions; rebase and keep both.
- Migrations: renumber on every rebase (another Track or agent may take your number). Prod is at 0188.

## Read first (every issue)

1. The issue in full.
2. `../GRILL.md`: the Q-numbers the issue names. When the issue and the grill differ, the grill wins; say so under Comments.
3. ADR-0051, and the ADRs it changes (0044, 0045, 0046, 0047, 0050).
4. `CONTEXT.md`: **Journey Manager**, **Journey memory**, **Journey question**, **Scope**, **Inconclusive**, **Journey**, **Journey Step**, **Formulation**, **Move**, **Step Check**, **Recognition points**, **Opening**, **Due Journey**. Use those terms in code, tests and docs.
5. `docs/message-pipeline/README.md`, the Understand parts. Update it for what your issue changes.

## Every issue

- Test at the one seam: a message through the Telegram webhook with scripted model answers (`tests/test_understand_stage_planner.py`, `World`). Extend existing tests; delete the ones that test retired behaviour. Conversation-end tests as in `tests/test_journeys.py`.
- `/run` it: post to `http://localhost:<BACKEND_PORT>/telegram/webhook` in your worktree, with `make db-copy` when real data helps (CHAT_CHANNEL_ADAPTER=load_test past the reply gate). Shift timestamps, don't wait.
- Prompt reloads use `reload_prompt_unless_edited`; prod's Understand planner prompt is Admin-edited, so add hand-merge steps to `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- No evals unless the owner asks.
