# 01 — Casual: the planner thinks with the full item, the Composer only voices it

Status: completed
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

- [x] The Casual Planner prompt shows each candidate's definition, "When it fits", mechanism and limitations, with Reflect and Act fields only per Tier and `not_when` always (Seam 2 rules test, Seam 1 prompt check)
- [x] The Composer's prompt has the planner's point and the "never say" lines, and no raw item text such as the definition or claims (Seam 1, `ScriptedChatModel`)
- [x] When the User asks where an idea comes from, the Composer gets the chosen claim with its source and how sure it is (Seam 1)
- [x] A struggling message with a point that names an idea → the point doesn't reach the Composer (Seam 1)
- [x] The picked version ids are still recorded on the Casual Plan
- [x] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompts checked read-only and noted in Comments
- [x] Docs updated
- [x] Checked in the running app (`/run`, worktree stack, post to `/telegram/webhook`): a message like "friends don't ask about my life, so they're not real friends" gets a reply whose knowledge point appears in it unchanged; the Model Call Log shows the fuller planner input and the slim Composer input; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- What the search looks for (issue 03)
- Stage planners (issues 04–06)

## Comments

### 10 Dec 2026 — prod's stored prompts (read-only, `ssh zeph-deploy`)

- Prod `alembic_version` is 0166.
- `casual_planner_prompt` hash `8c366a22…` = the seed before 0168, which 0168 (not yet deployed) reloads to `fdc9f475…`. Unedited, so this issue's migration reloads it too. No hand-merge.
- `reply_knowledge_intro` (`02dc608f…`) and `response_prompt` (`62eea2ef…`) aren't changed by this issue. The Composer's knowledge wording is a code constant. The stage planners still read `reply_knowledge_intro` until issues 04–06, so it isn't retired yet.

### 10 Dec 2026 — built (tests)

- Seam 2 (`tests/test_knowledge_for_planners.py`, pure): the planner formatter shows definition, "When it fits", mechanism, limitations, numbered claims and version id, no explanation or sources; Reflect fields from Reflect Tier, Act fields only at Act; `not_when` at every Tier. The reply builder gives the point, "never say" lines and chosen claims with sources and how sure, never the definition, mechanism or unchosen claims; a point naming an idea is dropped while struggling (by flag or by the entry's name, ignoring quotes), claims asked about still go; a point that only shapes a question stays.
- Seam 1 (`tests/test_casual_knowledge_point.py`, webhook + Postgres + `ScriptedChatModel`, the real "Should" statements item): planner prompt shows the full item; Composer gets the point in "## 3. Today's guidance" and no raw text; claim "[1.3]" reaches the Composer with how sure and the sources; a struggling naming point never reaches it; the picked version id and the point are saved in `casual_plans.form.knowledge` and shown to the next planner.
- `tests/test_tiers.py` now checks Tier gating in the Casual Planner's prompt (Seam 1 prompt check).
- Migration 0171 (renumbered from 0170 after rebasing on conversation-director issue 18) + `tests/test_casual_planner_knowledge_migration.py` (reloads where unedited, keeps an Admin edit).
- Code review: Standards had no hard breaches; Spec found nothing missing. Fixed: struggling guard drops only the point (claims stay), shared entry header, docstrings, `readable_status` reuse, unused `step_reads` param removed, CONTEXT body.

### 10 Dec 2026 — /run (worktree stack, real models)

Backend with `CHAT_CHANNEL_ADAPTER=load_test` (override file), Admin run Users seeded by SQL, updates posted to `http://localhost:8020/telegram/webhook`. Migration 0170 ran (alembic 0170; renumbered 0171 after the rebase), new `casual_planner_prompt` loaded, 63 items published.

- Run 1 (Sam): "friends dont ask about my life, so they are not real friends". Candidates (search unchanged, issue 03): Avoidant attachment, Eudaimonia, Rejection sensitivity, each shown in full. Planner rightly chose none. Second message ("a real friend should ask… its a rule for me") brought "Should" statements; planner chose it with a silent point, **but the reply didn't voice it**: the planner's own `guidance` asked a different question, and the Composer followed the guidance. Fix: prompt says the point is what this reply says, and `guidance` must agree.
- Run 2 (Alex): planner held the idea for later in `next_move_why` and on a "why does it get to me" turn chose none, reasoning "Selecting is optional… keep it simple". Fix: prompt says "Silent still means chosen": when an entry shapes the Read or question, choose it and write the point.
- Run 3 (Jo), same three messages:
  - Turn 1: candidates didn't include "Should" statements → none (correct).
  - Turn 2: point "Ask what these friends would need to do to actually pass the rule — what they'd want them to ask — and treat the rule as something that matters to them, not as a thinking error to correct." Reply: "Yeah. It's not a small thing either, having someone actually want to know how you are." / "So what would they have to do to pass the rule? Like, what would you want them to ask about?"
  - Turn 3 ("why does it get to me this much though?"): point "Offer it as a possibility: when something like this is a rule rather than a wish, each time it's missed doesn't register as a gap, it registers as a rule being broken — ask gently whether that's what makes it land so hard. Don't call the rule a thinking error or defend the friends." Reply: "Here's a thought. When something's a rule rather than a wish, each time a friend doesn't ask it doesn't land as a missed question — it lands as the rule being broken. That's a different kind of weight." / "So it's not really "they forgot to ask", it's "they broke something that should hold". Does that feel closer to it?" **The point appears unchanged.** `point_names_idea` false; the idea is never named.
  - Model Call Log, turn 3: `casual_planner` 16,874 tokens in, its input has "What it is:", "When it fits:", "How it works:", claim "[3.1]" and "knowledge version 8744eecc…". `reply` 5,734 tokens in, its input has "What you know that bears on this…", the point and "Never say:" (the item's limitations), and none of "What it is:", "How it works:", "When it fits:", the version id, claims or "Knowledge passages".
  - Turn 4 ("is that an actual idea from psychology? where does it come from and how sure are people"): planner `names_idea` true, `knowledge_claims` 6 claims; saved in `casual_plans.form.knowledge.claims`. Reply named REBT and Karen Horney, said "the description is well documented… the evidence that rigid shoulds are the root of distress is only modest, and pretty contested", and "it came out of her clinical work and no study has tested it".
- Note: the planner picked 6 claims on turn 4; the prompt doesn't cap it. Fine for now; watch it in prod.
- Struggling (run 3, turn 5): "…nobody even messaged. im actually crying. why do i always do this… what is wrong with me". Understanding `struggling` true; the real planner chose no knowledge by itself (silent lens). Reply: "Oh no. That's genuinely awful…", "Nothing's wrong with you…", no idea named. To show the code guard in the running system, a script inside the backend container read turn 4's saved naming lookup through the real repositories and built the reply's knowledge with `format_knowledge_for_reply`: not struggling → the point is there; struggling → the point is dropped, the claims they asked about stay.
- Checks (10 Dec 2026, after `git rebase origin/main` onto conversation-director issue 18): `uv run ruff check .` all passed; `uv run ruff format --check .` 1405 files formatted; `uv run mypy` no issues in 392 files; `uv run pytest` 3377 passed, 6 errors, all in issue 18's migration test, because my folder rename after the rebase had moved its frozen prompt file. Moved back; `tests/test_stage_planner_answers_first_migration.py` and `tests/test_casual_planner_knowledge_migration.py` then 4 passed.

## Completion

- Completed: 2026-12-10
- Commit: 3cf3270d (merge of branch worktree-ks-issue-01, head 3c90fe4d, into main)
