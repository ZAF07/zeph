# 05 — Understand: the Formulation's item plus mechanisms from Journey quotes

Status: completed
Blocked by: 04, conversation-director 18

PRD: `.scratch/knowledge-steering/PRD.md`. Decision D2 in `GRILL.md`. ADR-0047, ADR-0045. Read `docs/pattern-pipeline/README.md` first. Conversation-director issue 18 changes the same prompt and planner, so build on top of it.

## What to build

1. **Candidates:**
   - The Formulation's own item, always (as today).
   - Plus **mechanisms only**, found by searching the Journey's recorded quotes together with the latest message (issue 04's stage search text). Up to 2.
   - Never other constructs.
2. **Full items and a knowledge point.** The Understand planner sees candidates through issue 01's formatter and writes a knowledge point into its form. The Reply Brief uses issue 01's builder.
3. **By step:**
   - In **Explore**, the extra mechanisms only shape questions and are never said. This is the existing "don't hint at the reason" rule; code keeps the point out of the Brief here, as it already does for the possible reason.
   - From **Share** on, they may be offered as "could it be…?".
4. `understand_stage_planner_prompt`: the rules above. Reload by migration with `reload_prompt_unless_edited`; check prod's stored copy read-only first (it will include issue 18's change).
5. Update the Understand part of `docs/pattern-pipeline/README.md`.

Example (prod, 10 Dec, Validate): quotes "friends don't ask, so they're not real friends", "they seem uninterested", "I have high expectations of how friends should interact" → Rejection sensitivity + Mind-reading + "Should" statements. Never Avoidant attachment or People-pleasing.

## Acceptance criteria

- [x] Candidate rules: the Formulation's item first, then at most 2 mechanisms, never another construct (Seam 2)
- [x] At Validate with quotes like the example, the planner sees Rejection sensitivity, Mind-reading and "Should" statements in full, and no other construct (Seam 1)
- [x] At Explore, no knowledge point reaches the Composer (Seam 1)
- [x] From Share on, the Composer gets the planner's point and "never say" lines only (Seam 1)
- [x] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [x] Docs updated
- [x] Checked in the running app (`/run`, worktree stack, an Understand Journey at Validate with the example's quotes): the planner's input and the reply; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Conversation-director 18's own changes (answering first, wrapped JSON)
- Reflect and Act

## Comments

### 10 Dec 2026 — started (worktree `ks-issue-05`)

- Blockers done: issue 04 merged (400cc211), conversation-director 18 merged (3dc93489).
- **Prod (read-only, 10 Dec 2026):** `alembic_version` 0171. Stored `understand_stage_planner_prompt` hash `f29d264d…`, `updated_by` the owner, 13:08 today: the owner's own rewrite (PURPOSE / CORE PRINCIPLES / … / ANSWER FORMAT) with issue 17 and 18's rules hand-merged in. It differs from the seed, so the new migration keeps it: hand-merge steps go in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` and here.
- Default taken: the knowledge point reaches the Composer only when the reply may say the possible reason (`says_the_reason`): never at Explore, never on Share's "want to hear my theory?" reply, never on the reply right after a revise. From the Share reply that shares it on, it does.
- Default taken: each stage search (meaning and words) asks for `STAGE_SEARCH_POOL` (10) more than the anchored items before merging, instead of 3 (`stage_knowledge.py`, shared with Reflect). Found in the running app: with 3, "Should" statements (4th by meaning, 3rd by words) was cut before the merge and Labelling (top by words only) took its place.

### 10 Dec 2026 — running app (worktree stack)

Worktree stack (backend 8010, my migration applied (numbered 0173 then; renumbered 0174 after issue 06 took 0173), 77 published items), real models, chat channel `load_test` (sends go to the log; replies read from `conversation_messages`). Made-up Admin Users "Run05" seeded by a script in the backend container: a Formulation on Rejection sensitivity, its Understand Journey, observations from the quotes.

**Validate** (Explore quote "friends don't ask, so they're not real friends", Share quote "they seem uninterested", Formulation shared). Message: "I have high expectations of how friends should interact, honestly. like they should at least ask how I'm doing".
- First run (search pool 3): Director → Understand, step Validate. Planner input: `[1] Rejection sensitivity (construct …)`, `[2] Mind-reading (mechanism …)`, `[3] Labelling … (mechanism …)`. Ranking checked in the container: by meaning Mind-reading, The loneliness loop, Social comparison, "Should" statements…; by words Labelling, Safety behaviours, "Should" statements, Bad faith, All-or-nothing thinking, Mind-reading… → the pool fix above (test `test_an_item_high_in_both_searches_beats_one_top_in_only_one`, red then green).
- After the fix, a fresh User, same message: planner input under "Knowledge you may think with": `[1] Rejection sensitivity (construct, … v1, Interpersonal and personality psychology)`, `[2] Mind-reading (mechanism, … Cognitive behavioural therapy)`, `[3] "Should" statements (mechanism, … Cognitive behavioural therapy)`, nothing else, each with "When it fits", "How it works" and claims. No Avoidant attachment, no People-pleasing.
- Planner answer: `"knowledge": [3]`, `knowledge_point`: "Ask, warmly, for one real recent time a friend didn't ask how they were doing: what they noticed, and what they did next — did they go quiet with that friend, keep reaching out, or say something? Keep it about the moment, not about the rule being wrong.", `point_names_idea: false`.
- Reply call instructions: "What you know that bears on this, as you planned it. Voice it in your own words without changing what it says…" + that point + "Never say:" with "Should" statements' limitation lines. No definition ("What it is:" absent), no "Knowledge passages".
- Zeph sent: "Yeah, that's a pretty basic one honestly. Asking how you're doing is like the bare minimum of being a friend." / "What's the last time it actually didn't happen? Like a real moment with someone where you noticed they didn't ask — what did you do after that?"

**Explore** (fresh Journey, Formulation hypothesised, one observation). Calm opener: "hey! had dinner with my uni group last night, it was fine. funny, nobody really asked what I'm up to these days, they mostly talked about their stuff".
- Director → Understand, step Explore. Planner input: `[1] Rejection sensitivity`, `[2] Labelling …`, `[3] Rumination` (mechanisms only).
- Planner chose `[1]` with a point ("Ask, without naming any pattern, about a person who does ask them…").
- Reply call instructions: no knowledge point, no "Never say" lines, no "Knowledge passages". Zeph sent: "Ha, the classic dinner where everyone's got a headline except you…" / "Is there anyone in that group, or outside it, who actually asks?…" (asks about their life, names nothing).
- An earlier Explore try with an upset opener was read as struggling and went Casual with no Director call (known behaviour, not this issue).
- Caveat: at Explore the matched mechanisms (Labelling, Rumination) are only loosely related. That's issue 07 (the real embedder scores most items close); the cap of 2 keeps it small, and nothing reaches the reply at Explore.

### 10 Dec 2026 — done

**Review** (`/code-review`, standards and spec): no hard violations, no blocking spec gaps. Fixed: the "build the Journey search text, then search" step was copied in both planners; it is now `StageKnowledgeSearch.candidates_for_journey`, used by Understand and Reflect (issue 06 can reuse it). Left as noted: the unused `knowledge_candidates` argument on `plan` (remove in issue 06, once Act stops using it); no Understand Eval case checks the knowledge point.

**For issue 06:** call `StageKnowledgeSearch.candidates_for_journey` (it does not take a change goal yet: add one there for Act), add `Direction.ACT` to `STAGES_WITH_OWN_KNOWLEDGE`, then remove issue 01's leftovers (`format_knowledge_entry_for_choosing`, `KnowledgeRetrieval.recall`, `ReplyBrief.knowledge`, `reply_knowledge_intro`) and the unused `knowledge_candidates` argument. Note `STAGE_SEARCH_POOL` (10) now applies to every stage.

**Deploy:** prod keeps the owner's own `understand_stage_planner_prompt`, so do the three hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (### 0174) after deploying. Until then, prod's Understand planner sees its item and mechanisms in full but writes no point, so no knowledge reaches Understand replies (they no longer get raw entries). Nothing changes for the friend's data.

**Checks (worktree, after the review fix; main had not moved, so no rebase):** `uv run ruff check .` all passed; `uv run ruff format --check .` 1480 files already formatted; `uv run mypy` no issues in 398 files; `uv run pytest` 3459 passed in 8m19s.

### 10 Dec 2026 — after rebasing on issue 06

Issue 06 merged first (483a5021). Rebased; conflicts resolved keeping both sides: issue 06 also used migration number 0173, so this issue's migration is now **0174** (`Revises: 0173`, test `BEFORE = "0173"`, saved prompt in `tests/seed_prompts_before_0174/`, guide entry `### 0174`); `reply_service.py`, the message-pipeline README, `CONTEXT.md` and ADR-0047 now say all three stages find their own knowledge.

The "For issue 06" note above is overtaken: 06 is done. After the merge every Stage Planner found its own knowledge, so the unused `knowledge_candidates` argument was removed from the Understand, Reflect and Act `plan` methods, the reply path no longer runs the Casual search for them, and `STAGES_WITH_OWN_KNOWLEDGE` (now every stage) became `voices_point=True` on Journey replies. The Act Direct ask is unchanged (still raw practices). Still left from issue 01: `format_knowledge_entry_for_choosing`, `KnowledgeRetrieval.recall`, `ReplyBrief.knowledge` and `reply_knowledge_intro`, which the Act Direct ask still uses.

**Checks after the rebase:** `uv run ruff check .` all passed; `uv run ruff format --check .` 1483 files already formatted; `uv run mypy` no issues in 399 files; `uv run pytest` 3467 passed in 7m21s.

**Running app after the rebase** (fresh worktree stack on the merged code, migration 0174, same seed and message as above): planner input `[1] Rejection sensitivity`, `[2] Mind-reading`, `[3] "Should" statements`, in full, nothing else; it chose `[1]` with the point "Ask, as a could-it-be, what happens with a friend who does check in: do they let them in, or do they keep something back as if bracing to be let down?…"; the reply instructions held that point and the "Never say" lines only (no "What it is:", no "Knowledge passages"); Zeph sent "Yeah, that's fair. Wanting to be asked how you're doing is a pretty low bar, honestly. That's like friendship basics." and a follow-up question.

## Completion

- Completed: 2026-12-10
- Commit: 7197639e (merge into main; branch commits e478041d implementation, c3047233 search pool and run evidence, b4669fb0 review fix, 316611b7 CONTEXT and ADR-0047, df9477dd close-out, aa4b525c unused argument removed, 073231b9 post-rebase evidence)
