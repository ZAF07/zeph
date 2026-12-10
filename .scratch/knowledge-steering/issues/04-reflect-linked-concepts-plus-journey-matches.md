# 04 — Reflect: linked concepts plus up to 2 matched to Journey quotes

Status: ready-for-agent
Blocked by: 01

PRD: `.scratch/knowledge-steering/PRD.md`. Decision D3 in `GRILL.md`. ADR-0047, ADR-0042. Read `docs/pattern-pipeline/README.md` first.

## What to build

The Reflect Stage Planner stops reusing the Casual candidates.

1. **Candidates:**
   - The concepts linked `pairs_with` to the Formulation's item, always.
   - Plus up to 2 more concepts, found by searching the Journey's recorded quotes (its step evidence) together with the latest message, kept to concepts.
   - Each item once; unpublished ones left out.
   - The cap of 2 is a code constant.
2. **Shared stage pieces, used by issues 05 and 06:**
   - a pure function that builds the stage search text from the Journey quotes, the latest message and, optionally, a change goal
   - a pure function that orders a stage's candidates: anchor or linked items first, then the matched extras up to the cap
3. **Full items and a knowledge point.** The Reflect planner sees candidates through issue 01's formatter and writes a knowledge point into its form. The Reply Brief uses issue 01's builder. The step's lens keeps coming from the links, as today.
4. `reflect_stage_planner_prompt`: the planner writes the point it wants made (a concept shared as a way of seeing, never preached), and the Composer voices it. Reload by migration with `reload_prompt_unless_edited`; check prod's stored copy read-only first.
5. Update the Reflect part of `docs/pattern-pipeline/README.md`.

Example (built from real Understand quotes): Rejection sensitivity → Unconditional self-acceptance (linked). Quotes "friends should…" and "not real friends" → Three kinds of friendship.

## Acceptance criteria

- [ ] Candidate rules: linked concepts first, then at most 2 matched concepts, each once, never another type, unpublished ones left out (Seam 2)
- [ ] Stage search text built from the Journey quotes plus the latest message (Seam 2)
- [ ] A Reflect step with quotes like the example shows the linked concept and a matched one, in full, with no more than 2 extras (Seam 1)
- [ ] The Composer gets the Reflect planner's point and "never say" lines only, no raw item (Seam 1)
- [ ] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [ ] Docs updated
- [ ] Checked in the running app (`/run`, worktree stack, a seeded Reflect Journey with real-looking quotes): the planner's input lists the linked and matched concepts, and the reply carries the point; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Understand and Act (issues 05, 06)

## Comments

### 10 Dec 2026 — from issue 01

- Shared pieces are in `src/companion/core/knowledge_retrieval.py`: `format_knowledge_for_planner(number, entry, tier)` (planner input) and `format_knowledge_for_reply(lookup, entries, struggling)` (Reply Brief knowledge, goes in `ReplyBrief.knowledge_point`). `KnowledgeLookup` carries `point`, `names_idea` and `claims`; the Casual form reader is `read_knowledge_lookup` in `core/casual_planner.py`.
- Left for the stage planners to remove once all three use the point: `format_knowledge_entry_for_choosing`, `KnowledgeRetrieval.recall`, `ReplyBrief.knowledge` (raw entries at level 6 of the Composer) and the `reply_knowledge_intro` setting (retire with `remove_retired_prompt` once nothing reads it, after issue 06).
