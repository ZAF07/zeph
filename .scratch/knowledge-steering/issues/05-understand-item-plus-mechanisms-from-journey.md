# 05 — Understand: the Formulation's item plus mechanisms from Journey quotes

Status: in-progress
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

- [ ] Candidate rules: the Formulation's item first, then at most 2 mechanisms, never another construct (Seam 2)
- [ ] At Validate with quotes like the example, the planner sees Rejection sensitivity, Mind-reading and "Should" statements in full, and no other construct (Seam 1)
- [ ] At Explore, no knowledge point reaches the Composer (Seam 1)
- [ ] From Share on, the Composer gets the planner's point and "never say" lines only (Seam 1)
- [ ] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [ ] Docs updated
- [ ] Checked in the running app (`/run`, worktree stack, an Understand Journey at Validate with the example's quotes): the planner's input and the reply; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Conversation-director 18's own changes (answering first, wrapped JSON)
- Reflect and Act

## Comments

### 10 Dec 2026 — started (worktree `ks-issue-05`)

- Blockers done: issue 04 merged (400cc211), conversation-director 18 merged (3dc93489).
- **Prod (read-only, 10 Dec 2026):** `alembic_version` 0171. Stored `understand_stage_planner_prompt` hash `f29d264d…`, `updated_by` the owner, 13:08 today: the owner's own rewrite (PURPOSE / CORE PRINCIPLES / … / ANSWER FORMAT) with issue 17 and 18's rules hand-merged in. It differs from the seed, so the new migration keeps it: hand-merge steps go in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` and here.
- Default taken: the knowledge point reaches the Composer only when the reply may say the possible reason (`says_the_reason`): never at Explore, never on Share's "want to hear my theory?" reply, never on the reply right after a revise. From the Share reply that shares it on, it does.
