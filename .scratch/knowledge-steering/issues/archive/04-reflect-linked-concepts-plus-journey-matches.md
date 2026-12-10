# 04 — Reflect: linked concepts plus up to 2 matched to Journey quotes

Status: completed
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

- [x] Candidate rules: linked concepts first, then at most 2 matched concepts, each once, never another type, unpublished ones left out (Seam 2)
- [x] Stage search text built from the Journey quotes plus the latest message (Seam 2)
- [x] A Reflect step with quotes like the example shows the linked concept and a matched one, in full, with no more than 2 extras (Seam 1)
- [x] The Composer gets the Reflect planner's point and "never say" lines only, no raw item (Seam 1)
- [x] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [x] Docs updated
- [x] Checked in the running app (`/run`, worktree stack, a seeded Reflect Journey with real-looking quotes): the planner's input lists the linked and matched concepts, and the reply carries the point; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Understand and Act (issues 05, 06)

## Comments

### 10 Dec 2026 — from issue 01

- Shared pieces are in `src/companion/core/knowledge_retrieval.py`: `format_knowledge_for_planner(number, entry, tier)` (planner input) and `format_knowledge_for_reply(lookup, entries, struggling)` (Reply Brief knowledge, goes in `ReplyBrief.knowledge_point`). `KnowledgeLookup` carries `point`, `names_idea` and `claims`; the Casual form reader is `read_knowledge_lookup` in `core/casual_planner.py`.
- Left for the stage planners to remove once all three use the point: `format_knowledge_entry_for_choosing`, `KnowledgeRetrieval.recall`, `ReplyBrief.knowledge` (raw entries at level 6 of the Composer) and the `reply_knowledge_intro` setting (retire with `remove_retired_prompt` once nothing reads it, after issue 06).

### 10 Dec 2026 — implemented (worktree `ks-issue-04`)

**What changed**

- `core/stage_knowledge.py` (new, shared with 05 and 06): `journey_quotes`, `stage_search_text(quotes, latest_message, change_goal="")`, `stage_candidates(anchored, matched, extra_types, cap=STAGE_EXTRAS_CAP)` (pure) and `StageKnowledgeSearch.candidates(snapshot, anchored, search_text, extra_types)` (meaning search with the Admin bar plus word search, each kept to the types, merged). `STAGE_EXTRAS_CAP = 2`.
- `ReflectStagePlanner._concepts_to_think_with`: concepts linked `pairs_with` to the Formulation's item (kept to concepts), then up to 2 concepts matched to the Journey quotes plus the latest message. Shown in full through `format_knowledge_for_planner` under "Concepts you may think with".
- `StagePlanForm` gains `knowledge_point`, `point_names_idea`, `knowledge_claims` (saved in `stage_plans.form`, no table change). The shared `read_stage_plan_form` reads them with the Casual `read_knowledge_lookup`; `knowledge_lookup` passes them on; earlier plans show their point.
- `ReplyService`: for the stages in `STAGES_WITH_OWN_KNOWLEDGE` (Reflect only) the reply gets `recall_point` (point, never-say lines, claims; a naming point dropped while struggling), and the Casual search isn't run for them.
- `reflect_stage_planner_prompt` gains the knowledge rules and the three fields; migration **0172** reloads it with `reload_prompt_unless_edited` (test: `tests/test_reflect_planner_knowledge_migration.py`).
- Docs: `docs/message-pipeline/README.md` 4d, new "Knowledge" bullet. `docs/pattern-pipeline/README.md` was not changed: it is marked "Replaced (4 Dec 2026) … kept only as history", and the live Reflect docs are in the message pipeline README.

**Decisions taken (sensible defaults, say if you want them changed)**

- **Journey quotes = every Journey on the same Formulation.** A Reflect Journey is its own row and starts with no quotes, so `journey_quotes` reads the reached-step quotes of the Understand Journey too (oldest Journey first). A Journey with no Formulation (an Act goal) reads only its own.
- The linked concepts are always all shown (no cap); only the matched extras are capped at 2.
- The unused `knowledge_candidates` argument stays on `ReflectStagePlanner.plan` (passed `[]`) so the three Stage Planners are called alike; drop it in 05/06.

**Prod (read-only, 10 Dec 2026):** `alembic_version` 0170. Stored `reflect_stage_planner_prompt` is exactly the seed (hash `5a4df4a5…`, `updated_by` empty, no Admin edit), so 0172 reloads it on deploy. No hand-merge needed. No Reflect Journey exists in prod yet, so nothing changes for the friend until one starts.

**Running app** (worktree stack, real models, chat channel `load_test`, migration 0172 applied, 63 published items; User "Run04" seeded by SQL as an Admin on the Reflect Tier: a recognised Formulation on Rejection sensitivity, an ended Understand Journey with quotes "friends should ask about my life, it's the bare minimum" / "if they never ask then they're not real friends" / …, and a started Reflect Journey whose Meaning quote is "it's mostly my uni friends, the group chat goes quiet and I spiral"; made-up data):

- Two first messages were read as struggling, so the Director rightly went Casual; a third went to the owed recognition summary (the seed had left `recognition_summed_up_at` empty, then set).
- "yep, let's carry on with it" → Director: Reflect, Origins. Planner input, "Concepts you may think with": `[1] Unconditional self-acceptance (concept …)` (linked), `[2] The ideal self and the "tyranny of the should"`, `[3] Amour-propre` (matched), nothing else, each with "When it fits" etc. It chose none (`"knowledge": []`), right for Origins.
- After moving Origins and Costs and gains to reached (as the Step Check would), "hm yeah. it's weird, I've never really asked myself whether I'd matter even if nobody asked about me" → planner at What I see now: `[1] Unconditional self-acceptance`, `[2] Beginner's mind`, `[3] Amor fati`; it picked `[1]` with the point "Ask, as one way of looking at it, what their sense of being worth something seems to hang on right now — being asked, being included — and what it would be like if mattering didn't have to be proven that way…", `point_names_idea: false`.
- The reply call's instructions held that point and the item's "Never say" lines only: no definition text, no "Knowledge passages". Zeph sent: "So go on then. If being asked isn't the only proof, what does it actually hang on for you? What makes you matter to someone, if it's not them coming to find you."
- Caveat: the matched extras at What I see now (Beginner's mind, Amor fati) are only loosely related. That is issue 07 (the real embedder scores almost every item 60–70% close); the cap of 2 keeps the noise small, and the planner ignored them.

**Tests:** `tests/test_stage_knowledge.py` (Seam 2: order, cap, each once, types, search text, quotes), `tests/test_reflect_stage_knowledge.py` (Seam 1 with the real seed items: linked + matched in full, quotes alone find a match, cap and no mechanism or draft, Composer gets point and never-say lines only, point kept and shown to the next plan, struggling drops a naming point, claims with sources). Under load (~17) some unrelated `test_act_tier_direct_ask.py` tests timed out once and passed on rerun.

**Checks (after rebasing on main with issue 03):** `uv run ruff check .` all passed; `uv run ruff format --check .` 1477 files already formatted; `uv run mypy` no issues in 397 files; `uv run pytest` 3450 passed in 8m09s.

**For issues 05 and 06:** reuse `StageKnowledgeSearch` and `stage_candidates` (anchored = the Formulation's item for Understand, the `targets` practices for Act), pass `change_goal` for Act, add the Direction to `STAGES_WITH_OWN_KNOWLEDGE`, then remove the leftovers listed in issue 01's note and the unused `knowledge_candidates` argument.

## Completion

- Completed: 2026-12-10
- Commit: 400cc211 (merge into main; branch commits b95c5c04 implementation, dcc10a7e review fixes, 0f4e2d4d close-out)
