# 06 — Act: linked practices plus up to 2 matched to Journey quotes and the change goal

Status: ready-for-agent
Blocked by: 04

PRD: `.scratch/knowledge-steering/PRD.md`. Decision D7 in `GRILL.md` (provisional: no Act Journey in prod yet). ADR-0047, ADR-0042. Read `docs/pattern-pipeline/README.md` first.

## What to build

1. **Candidates:**
   - The practices linked `targets` to the Formulation's item, always (today's step practices).
   - Plus up to 2 practices, found by searching the Journey's quotes, the change goal and the latest message (issue 04's stage search text with the goal).
   - For a Direct ask with no Formulation, keep today's behaviour.
   - Each once; unpublished ones left out.
2. **`not_when` unchanged:** a practice whose "not right when" fits is never offered.
3. **Full items and a knowledge point.** The Act planner sees candidates through issue 01's formatter and writes a knowledge point. The Reply Brief uses issue 01's builder. The Act fields stay gated to the Act Tier.
4. `act_stage_planner_prompt`: the point is written by the planner and voiced by the Composer. Reload by migration with `reload_prompt_unless_edited`; check prod's stored copy read-only first.
5. Update the Act part of `docs/pattern-pipeline/README.md`.

Example (imagined): Rejection sensitivity → Self-compassion (linked). Goal "tell a friend when something bugs me" → Behavioural experiments, Affect labelling.

## Acceptance criteria

- [ ] Candidate rules: linked practices first, then at most 2 matched practices, each once, never another type (Seam 2)
- [ ] The stage search text includes the change goal (Seam 2)
- [ ] An Act step with the example's goal shows the linked practice and matched ones in full (Seam 1)
- [ ] The Composer gets the planner's point and "never say" lines only (Seam 1)
- [ ] A Direct ask with no Formulation still gets practices as today (Seam 1)
- [ ] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [ ] Docs updated
- [ ] Checked in the running app (`/run`, worktree stack, a seeded Act Journey with a change goal): the planner's input and the reply; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Understand and Reflect

## Comments
