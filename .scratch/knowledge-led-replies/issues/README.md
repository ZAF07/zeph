# Zeph guides with Knowledge: how to work these issues

Two agents work in parallel, one per **Track**. Read this file, then your issue, before writing any code.

**Goal:** on a Journey, Zeph helps the User make sense of what they just said, using the Knowledge that fits the moment, and never pins them to its Formulation. Source: `../PRD.md`, `../grill-decisions.md` (Q1–Q10, the owner's decisions), ADR-0050.

## Order

| # | Issue | Track | Blocked by |
|---|---|---|---|
| 01 | The Understand Stage Planner guides | A | — |
| 02 | The Fit Check reads every Knowledge card | B | — |
| 03 | Offer a perspective, and ideas said at any step | A | 01 |
| 04 | Conversation-end verdicts count | B | — (after 02 on this Track) |
| 05 | Replay, model pairs and prod counts | either | 01, 02, 03, 04, 06 |
| 06 | Casual replies say the substance of an idea | B | — |
| 07 | The question rule compares with plans whose reply was never sent (bug, found by 05) | either | — |
| 08 | Ideas said without an item: the Fit Check misses, the planner doesn't name (found by 05) | either | — |

- Round 1: 01 (A) and 02 (B).
- Round 2: 03 (A) and 04 (B), then 06 (B).
- Round 3: 05 (one agent).

An issue is unblocked only when every issue it lists is `Status: completed`. If yours is blocked, stop and say so.

## Who owns which shared text

Both Tracks edit the seed prompts file. To keep merges clean:

- **Track A owns the Understand Stage Planner prompt, all of it**, its knowledge paragraphs included. Issue 01 writes those paragraphs as they will be once 02 lands ("the possible reason's own item, then up to 3 items of any kind that fit what they are going through").
- **Track B owns** the Knowledge Fit Check prompt, the Casual Planner's knowledge paragraphs and the Journey judging prompts. It never edits the Understand Stage Planner prompt.
- Moment-to-journey issues 04 and 05 edit the Casual Planner's Learning Aim paragraphs. Leave those alone; when rebasing, keep both.
- Both Tracks touch the Understand planner's code (A: the plan form and the question rule; B: which knowledge it is shown). Different functions; rebase and keep both.

## Read first (every issue)

1. The issue itself, in full.
2. `../grill-decisions.md`: the Q-numbers the issue names. When an issue and the grill differ, the grill wins; say so in the issue's Comments.
3. `CONTEXT.md`: **Guiding**, **Formulation**, **Knowledge Item**, **Knowledge Point**, **Knowledge Fit Check**, **Move**, **Exit criteria**, **Step Check**, **Recognition points**, **Opening**, **Hurting**, **Overwhelmed**. Use those terms in code, tests and docs.
4. ADR-0050, and the ADRs it changes (0042, 0045, 0047).
5. `CLAUDE.md` and `docs/message-pipeline/README.md` (steps 4c, 5, 6 and the Conversation-end steps). Update that README for what you change.

## Rules for both Tracks

- **Worktree first:** `make worktree-setup`. Your ports are in the worktree's `.env`.
- **Status line:** set `Status: in-progress` when you start. Leave `completed` to `/post-implement`.
- **Migrations:** other agents (this feature and moment-to-journey) add migrations too. Before each rebase, check `origin/main` for new ones and **renumber yours** to follow the newest, then fix `down_revision`.
- **Prompt changes** are seeded by a migration that uses `reload_prompt_unless_edited`, so an Admin's edit is kept. Prod's Understand Stage Planner prompt is Admin-edited (check read-only: `ssh zeph-deploy`): write hand-merge steps into the issue and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- **Tests:** Seam 1 is the whole app (Telegram webhook, real Postgres, `ScriptedChatModel` scripting each call by its prompt, a controlled clock), as the drift, Understand Stage Planner and recognition tests do. Seam 2 is plain rules in core, with no I/O. Each migration gets its own test. Run only the related tests while working.
- **Evals cost money.** Add Eval cases where the issue says so, but don't run them; ask the owner.
- **Done** means tests, ruff, ruff format and mypy pass, and every criterion is checked in the running app (`/run`) with evidence in the issue's Comments. Then `/code-review` and `/post-implement`.
- **Prod is read-only.** `ssh zeph-deploy` is for selects and logs only.
- **Never passive:** no rule here is a reason for Zeph to hold back. The question rule limits asking twice in a row, not leading.
- **Times:** always in the User's own time zone; name the zone in logs, tests and notes.

## The owner's target behaviour (every issue is judged against it)

> User: "I shouldn't be setting expectations on them."
> Zeph: "You can drop the expectation and keep the wish. Is it like that with your mentor too, or is he different?"
> Next reply: no question. Zeph takes what they said and offers something back.

> User: "I'm still inconclusive on whether I am right or wrong… if you can help then great"
> Zeph: "I don't think it's right or wrong. You've kept the want and dropped the demand, and those are different things. Whether they reach out isn't yours to decide. How much you put in is."
