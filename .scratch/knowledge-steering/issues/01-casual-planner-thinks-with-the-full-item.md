# 01 — Casual: the planner thinks with the full item, the Composer only voices it

Status: in-progress
Blocked by: —

PRD: `.scratch/knowledge-steering/PRD.md`. Decisions D1, D4, D5 in `GRILL.md`. ADR-0047. Read `docs/message-pipeline/README.md` first.

## What to build

Knowledge becomes something the Casual Planner thinks with. The Response Composer stops deciding about it.

1. **The planner sees each candidate in full.** Today it sees name, type and definition. It now sees name, type, definition, "When it fits" (`applicability`), mechanism and limitations. Tier gating of the Reflect and Act fields stays in the one gating function, and `not_when` is always shown. Version ids stay in the prompt. Write this as a shared formatter, because the stage planners reuse it in issues 04–06.
2. **The planner writes a knowledge point.** The Casual plan form gets a field for the point it wants made (free text), next to the picked entry numbers it already has. Example: *"Ask whether 'friends should ask' feels like a rule to them, so it hurts more when it's broken. Don't call it a flaw."* When the User asked where an idea comes from, it also names the claim(s) to state; code adds their sources and how sure each one is.
3. **The Reply Brief carries the point, not raw entries.** The Brief's knowledge becomes: the point, the "never say" lines (limitations, `not_when`) of each picked item, and, when asked, the chosen claims with sources and how sure each is. Write this as a shared builder, because the stage planners reuse it.
4. **The Composer only voices it.** "Optional extras: Knowledge passages" goes. The point sits with today's guidance. One line tells the Composer to voice it without changing what it says, and never to break a "never say" line.
5. **Struggling guard.** When the Understanding says they're struggling, code drops a point that names an idea. A point that only shapes a question stays.
6. **`casual_planner_prompt` knowledge section rewritten (D1):**
   - Silent lens by default: knowledge shapes the Read and the next question without naming the idea.
   - Name an idea only when asked (why, about an idea, for help), or when the fit is strong and they aren't struggling.
   - The Read comes first; knowledge sharpens it or waits for `next_move`.
   - The type rules stay.
7. The migration reloads `casual_planner_prompt`, `reply_knowledge_intro` (or retires it if nothing reads it) and any Composer prompt text changed, each with `reload_prompt_unless_edited`. Check prod's stored copies read-only first, and write hand-merge steps in Comments if edited.
8. Docs: the Reply Brief and Composer parts of `docs/message-pipeline/README.md`, and the Knowledge and Reply Brief entries in `CONTEXT.md`.

## Acceptance criteria

- [ ] The Casual Planner prompt shows each candidate's definition, "When it fits", mechanism and limitations, with Reflect and Act fields only per Tier and `not_when` always (Seam 2 rules test, Seam 1 prompt check)
- [ ] The Composer's prompt has the planner's point and the "never say" lines, and no raw item text such as the definition or claims (Seam 1, `ScriptedChatModel`)
- [ ] When the User asks where an idea comes from, the Composer gets the chosen claim with its source and how sure it is (Seam 1)
- [ ] A struggling message with a point that names an idea → the point doesn't reach the Composer (Seam 1)
- [ ] The picked version ids are still recorded on the Casual Plan
- [ ] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompts checked read-only and noted in Comments
- [ ] Docs updated
- [ ] Checked in the running app (`/run`, worktree stack, post to `/telegram/webhook`): a message like "friends don't ask about my life, so they're not real friends" gets a reply whose knowledge point appears in it unchanged; the Model Call Log shows the fuller planner input and the slim Composer input; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- What the search looks for (issue 03)
- Stage planners (issues 04–06)

## Comments

### 10 Dec 2026 — prod's stored prompts (read-only, `ssh zeph-deploy`)

- Prod `alembic_version` is 0166.
- `casual_planner_prompt` hash `8c366a22…` = the seed before 0168, which 0168 (not yet deployed) reloads to `fdc9f475…`. Unedited, so this issue's migration reloads it too. No hand-merge.
- `reply_knowledge_intro` (`02dc608f…`) and `response_prompt` (`62eea2ef…`) aren't changed by this issue. The Composer's knowledge wording is a code constant. The stage planners still read `reply_knowledge_intro` until issues 04–06, so it isn't retired yet.
