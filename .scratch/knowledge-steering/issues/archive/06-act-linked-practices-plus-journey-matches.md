# 06 — Act: linked practices plus up to 2 matched to Journey quotes and the change goal

Status: completed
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

- [x] Candidate rules: linked practices first, then at most 2 matched practices, each once, never another type (Seam 2)
- [x] The stage search text includes the change goal (Seam 2)
- [x] An Act step with the example's goal shows the linked practice and matched ones in full (Seam 1)
- [x] The Composer gets the planner's point and "never say" lines only (Seam 1)
- [x] A Direct ask with no Formulation still gets practices as today (Seam 1)
- [x] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [x] Docs updated
- [x] Checked in the running app (`/run`, worktree stack, a seeded Act Journey with a change goal): the planner's input and the reply; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Understand and Reflect

## Comments

### 10 Dec 2026 — implemented (worktree `ks-issue-06`)

**What changed**

- `core/act_steps.py`: `ActStepReader.practices_for(snapshot, journey, step, formulations)` gives a step's practices: the step's own (at Pick a practice the linked `targets` ones, else the closest, as before; at Plan, Try and follow up and Review the one they chose), then up to 2 more practices (`STAGE_EXTRAS_CAP`) found by issue 04's `StageKnowledgeSearch` on `stage_search_text(journey_quotes(...), latest_message=(), change_goal=<Change Plan goal>)`. Each once, practices only, published only; a practice found "not working" left out (`not_working_practice`). `practices_to_offer` is the Pick a practice list; `practices_shown_at` is what the Step Check and Conversation-end judging use, so they accept a matched practice the User picks.
- `core/act_planner.py`: practices shown in full through `format_knowledge_for_planner` (Act fields gated by Tier, "Not right when" always shown) under "Practices you may use, each in full (the step's own first…; then up to 2 matching what they said on this Journey and their goal)". The search runs once per reply (the list is passed into `ActStepReader.describe`). The Direct ask sees its practices in full too, under its own heading.
- `core/reply_service.py`: `Direction.ACT` added to `STAGES_WITH_OWN_KNOWLEDGE`, so an Act Journey reply gets only the planner's point, the "never say" lines and claims asked about (`recall_point`), and the Casual search isn't run for it. `_compose_and_deliver` takes `voices_point`; the Direct ask passes `False`.
- `act_stage_planner_prompt`: "Knowledge on a Journey" rules (choose only when "When it fits" matches; never offer one whose "Not right when" fits; while struggling, don't offer or plan one; the point carries the practice's steps or dose when the step needs them, and the step aim says the same) and the `knowledge_point`, `point_names_idea`, `knowledge_claims` fields; on a Direct ask the point stays null. Migration **0173** reloads it with `reload_prompt_unless_edited` (test: `tests/test_act_planner_knowledge_migration.py`; old seed in `tests/seed_prompts_before_0173/`).
- Docs: `docs/message-pipeline/README.md` 4e, new "Knowledge" bullet (and 4d's line on `STAGES_WITH_OWN_KNOWLEDGE` fixed); `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` 0173 entry. `docs/pattern-pipeline/README.md` not changed: it is marked "Replaced (4 Dec 2026) … kept only as history" (as issue 04 found). PRD's Act search line updated to match D7.

**Decisions taken (sensible defaults, say if you want them changed)**

- **Not the latest message.** The issue and PRD said the search uses "the Journey's quotes, the change goal and the latest message"; GRILL D7 says "not the latest message". I followed D7. The Step Check and Conversation-end judging refuse a practice that isn't in the list they rebuild; with the latest message in the search, that list changes every turn and they couldn't rebuild it, so a User picking a matched practice would see it thrown away. Quotes and goal stay the same for the whole step.
- **Direct ask reply unchanged.** "A Direct ask with no Formulation, keep today's behaviour": its candidates and its reply (the practices picked, as they are) stay. A point-only reply would break "practices now", where code fills in two practices when the planner picks none. So `ReplyBrief.knowledge`, `KnowledgeRetrieval.recall` and `reply_knowledge_intro` are still read by the Direct ask (and the Understand stage until issue 05): they can't be retired after 06 as issue 01's note hoped.
- **Matched extras at every Act step,** not only Pick a practice (before, later steps got the Casual message-matched practices; Pick got none).
- The unused `knowledge_candidates` argument stays on `ActStagePlanner.plan` (the reply path passes `[]`), so the three Stage Planners are called alike until issue 05 changes Understand.

**Prod (read-only, 10 Dec 2026):** `alembic_version` 0171. Stored `act_stage_planner_prompt` is exactly the seed (hash `35c98e7a…`, `updated_by` empty, no Admin edit), so 0173 reloads it on deploy. No Act Journey exists in prod (only 15 active Understand Journeys), so nothing changes for the friend until one starts.

**Running app** (worktree stack, real models, chat channel `load_test`, migration 0173 applied, 77 published items; User "Run06" seeded by SQL as an Admin on the Act Tier: a recognised Formulation on Rejection sensitivity, ended Understand and Reflect Journeys with quotes like "when the group chat goes quiet I assume they've moved on without me" and "I think I bottle things up instead of telling people when something bugs me, and then I pull away", and an Act Journey at Pick a practice whose Change Plan goal is "tell a friend when something bugs me"; made-up data):

- "hey! so I've been thinking about … telling friends when stuff bugs me. what could I actually try?" → the Director read it as a Direct ask (fair for that wording). The Act planner made the Direct ask offer with `"knowledge_point": null` as told; the reply offered the choice. Conversation closed by shifting its times back.
- "morning! pretty chill day so far" → Director: Act, Journey [1]. Planner input, "Practices you may use, each in full…": `[1] Reaching out (it's welcomed more than you think)`, `[2] Self-compassion` (both linked `targets` Rejection sensitivity), `[3] Body scan`, `[4] Opening up a little at a time` (matched), nothing else, each with "When it fits", steps, dose and "Not right when". It picked `[2]` with the point "Offer Self-compassion as the one thing to try: when the hurt shows up …, pause, notice where it sits in the body, and say a few plain kind words to themselves — about two to three minutes, once a day for around three weeks…".
- The reply call's instructions held that point and Self-compassion's "Never say" lines only: no definition text, no "Knowledge passages". Zeph sent: "…I'd try self-compassion, not as a big meditation thing — just a short pause when it hits: notice where it actually sits in your body, and say a couple of plain kind words to yourself, like you'd say to a mate. Two or three minutes, once a day, for a few weeks…"
- "hmm honestly the sting isn't really my problem. I'd rather try something with my friend directly, like opening up a little at a time with her. I'll go with that one" → planner picked `[4]` (a matched practice) with a point giving its shape and saying honestly it was tested with couples, not friends; flagged the step. The Step Check answered `reached`, `"practice": "Opening up a little at a time"`, and code kept it: `change_plans.practice_name` = "Opening up a little at a time", Pick a practice reached. Before this change that pick would have been refused.
- Caveat: Body scan is only loosely related to the goal; that is issue 07's noisy embedder. The cap of 2 keeps it small.

**Tests:** `tests/test_act_stage_knowledge.py` (Seam 1 with the real seed items: linked practices first, then 2 matched, no other type, in full; the goal finds a practice and the latest message doesn't; the Composer gets the point and never-say lines only; a naming point dropped while struggling; a matched practice picked is kept by the Step Check; a later step thinks with the chosen practice then matched ones). Seam 2 (order, cap, types, search text with the goal) is already covered by `tests/test_stage_knowledge.py`. The Direct ask keeping its practices is proved by the existing `tests/test_act_tier_direct_ask.py::test_practices_now_with_none_picked_gets_the_practices_found_for_the_topic` (still passing). `tests/test_act_steps.py`: the "field not shown" checks now look only at the step's own input, since the planner sees each practice in full.

**Review** (`/code-review`, two axes): no hard standards breaches; fixed the review's points (the Pick a practice list was searched twice per reply, the same block was in the Step Check and judging, a bare `()` argument and thin names). Spec review found the two decisions above sound.

**Checks (main unchanged since f2778316, no rebase needed):** `uv run ruff check .` all checks passed; `uv run ruff format --check .` 1480 files already formatted; `uv run mypy` no issues in 398 source files; `uv run pytest` 3458 passed in 10m01s.

## Completion

- Completed: 2026-12-10
- Commit: 483a5021 (merge into main; branch commits fcf220ce implementation, 688fdc0c test scope, 98ff7c6d review fixes, 75b4b3c1 close-out)
