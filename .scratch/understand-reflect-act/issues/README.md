# Understand, Reflect, Act: how to work these issues

Two agents work in parallel, one per **Track**. Read this file, then your issue, before writing any code.

## Order

| # | Issue | Track | Blocked by |
|---|---|---|---|
| 01 | Typed knowledge: fields, links, pipeline, Formulation filter | A | — |
| 02 | Re-run existing knowledge with the new fields (owner) | owner | 01 |
| 03 | Life Map | B | — |
| 04 | Every Curiosity and Learning Aim has a purpose | B | 03 |
| 05 | Tiers, knowledge gating, Plan pages, Pricing Copy | A | 01 |
| 06 | Journey core: tables, rules, invitations, steering, judging | A | 04, 05 |
| 07 | Reflect: steps and Reflections | A | 06 |
| 08 | Journey Follow-ups | B | 06 |
| 09 | Act: Change Plans | A | 07, 08 |
| 10 | Act Tier asks for help directly | B | 08 |
| 11 | Bug: a step the User only reschedules loses its time (needs-triage) | B | — |
| 12 | Bug: the Reply Plan passes over Journey invitations and steps for Life Map Curiosities (needs-triage) | A | — |
| 13 | Bug: at Origins Zeph states the route as the cause (needs-triage) | A | — |
| 14 | The Reply Plan reliably handles an Act Tier User's direct ask for help (wontfix: moved to conversation-director 13) | B | — |
| 15 | A Formulation made at once joins a Pattern when one forms | B | — |

Track A: 01 → 05 → 06 → 07 → 09. Track B: 03 → 04 → (wait for 06) → 08 → 10.
An issue is unblocked only when every issue it lists is `Status: completed`. If yours is blocked, stop and say so.

## Read first (every issue)

1. The issue itself, in full.
2. `../PRD.md`: the sections the issue names.
3. `../GRILL.md`: the decisions (D-numbers) the issue names. They are the owner's words; when the PRD and GRILL differ, GRILL's later decision wins, and say so in the issue's Comments.
4. `CONTEXT.md`, "Journey" and "Knowledge" sections, and ADR-0042. Use those terms in code, tests and docs.
5. `CLAUDE.md` (coding standards, workflow, definition of done). Before planning the reply path or Conversation-end steps: `docs/message-pipeline/README.md`. Before any UI: `web/design/README.md` in full.

## Rules for both tracks

- **Worktree first:** `make worktree-setup`. Your ports are in the worktree's `.env`.
- **Status line:** set `Status: in-progress` when you start; leave `completed` to `/post-implement`.
- **Shared files:** both tracks add migrations and Platform Settings. Before each rebase, check `origin/main` for new migrations and **renumber yours** to follow the newest; fix the `down_revision`. Add settings at the end of their group in the seed YAML to keep conflicts small. Don't touch files outside your issue's scope.
- **Prompts:** a migration that changes a seed prompt uses `reload_prompt_unless_edited`, never a plain delete. Copy reloads only where no Admin edited it.
- **Build prompts on prod's text** (owner, 6 Dec 2026): before changing a prompt, start from the prompt as it is on prod plus the changes of the migrations prod hasn't run yet (prod was at 0137 on 6 Dec 2026). `persona`, `persona_outlook`, `response_prompt` and `understanding_prompt` are Admin-edited on prod: change prod's text (copies in `../prod-prompt-copies/`) and write hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`. The others will match the current seed after deploy. Re-check read-only with `ssh zeph-deploy` on the day. Details are in each open issue's Comments.
- **Existing data stays** (D21): never change or delete existing Formulations, Curiosities or knowledge in a migration unless the issue says so.
- **Tests at the agreed seams** (PRD "Testing Decisions"): the whole app through the Telegram webhook with the existing fakes; plain code rules tested on their own; never test internal calls.
- **Evals cost money.** Write eval cases when the issue asks; **never run** an eval. Ask the owner.
- **Done means `/run` evidence.** Every acceptance criterion gets evidence from the running app (`/run`, `run-dashboard` for pages), plus test names, written under the criterion. No ticking without it.
- **Checks before you finish:** `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; for web work `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`, and the pixel test for changed pages. Paste the real result.
- **Blocked or unsure:** if something in the issue can't be done as written, stop, write what and why under `## Comments`, and ask the owner. Don't invent a different design.
- **Mid-task stop:** append a status note under `## Comments`: where things stand, what's next, open questions.
- **Docs in the same branch:** update `CONTEXT.md` (remove "not built" for what you built), `docs/message-pipeline/README.md` for reply or Conversation-end changes, and ADR-0042's status line.
