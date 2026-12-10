# 21 — Reactions to Zeph don't count toward "ready to share"

Status: needs-triage
Track: —
Type: task
Blocked by: —

From research [issue 20](archive/20-possible-reason-built-on-chats-with-zeph.md): the owner's possible reason (Formulation `3e97dec2`) was shared when all 12 of its Observations were the User reacting to Zeph's own replies ("Asshole", "You brushing me off?"). Nothing tells an Observation about Zeph from one about their life, and code's "ready to share" rule only counts supporting vs against.

## What to build

Each Observation says whether it is about Zeph. Only Observations about their life count toward a possible reason being ready to share, and a Pattern is never started from Observations that are all about Zeph.

- **Observation step** (`observation_prompt`, `core/observations.py`): each Observation gets `"about_zeph": true | false`. True only when it is their reaction to Zeph or Zeph's replies in this chat (feeling brushed off by Zeph, angry at its answer, wanting it to go deeper). False for their life, including Zeph as a topic in their life (building it, telling a friend about it) and questions to Zeph about their life. A missing or unreadable value reads as false.
- **Act ask:** probably no mark needed. Its Observation is by definition what the User asked help with (the quote rule in `CHOICES_NOTE`, `core/act_ask.py:146`), which is their life. Triage to confirm. If it is needed: `CHOICES_NOTE` and the `act_ask` field of `act_stage_planner_prompt`, plus `new_observation`; note `_make_at_once` reuses `journey.observation_id` when the Journey has one.
- **Store:** new column `observations.about_zeph boolean not null default false`. Existing rows stay false (no backfill; see open questions).
- **Ready to share:** carry `about_zeph` on `AssessedObservation` (`core/models.py`), through the `list_assessed` port (`core/ports.py`) and its Postgres query (`adapters/postgres/repositories.py`). Add a separate life-only supporting count (count and newest time) to `EvidenceCounts`, and have `ready_to_share` (`core/formulation_rules.py`) use it for `FEWEST_SUPPORTING_TO_SHARE` and the newest-supporting check. **Don't** filter inside `count_evidence` itself: its counts also drive the Supported status, admission strength and `formulations.py`, which stay as now. Both callers of `ready_to_share` (`understand_planner.py` `formulation_ready_to_share`, `due_journeys.py:213`) get the change through the shared counts.
- **Exit criteria text:** update `exit_criteria_explore` to say only life Observations count, and drop the stale "sharing limits" line (code has no such limit). Migration with `reload_prompt_unless_edited`.
- **Pattern step** (`pattern_prompt`): each Observation it is shown carries the mark; never start a Pattern when all its Observations are about Zeph.
- **Formulation prompt (optional, triage):** shown the mark, so its reasoning stops leaning on reactions to Zeph as life evidence.

## Trade-offs (from issue 20)

- Keeps the signal (how they treat Zeph) instead of dropping it, and code keeps the hard rule (ADR-0045). Costs a column, a migration and prompt edits; the model can mislabel.
- Simpler option: the Observation prompt stops making these. One prompt edit, but rests on the model alone and loses the signal.
- Softer option: need only 1 supporting from life. Same work; still lets a theory rest mostly on Zeph.

## Prod impact (10 Dec 2026, read-only)

Holds back 1 of 15 open Formulations (the owner's `3e97dec2`, already shared). 2 of 84 Patterns are about Zeph, both the owner's. With no backfill, nothing in prod changes until new Observations are made.

## Open questions for triage

1. Backfill: mark the owner's 12 Observations (and any others) as about Zeph with a one-off model run, or leave old rows false?
2. Should the two Patterns about Zeph be set aside, or left to fade?
3. Eval cases for the Observation step's new field (Evals cost money: ask the owner before running).

## Acceptance criteria

- [ ] The Observation step writes `about_zeph`; a reaction to Zeph's reply is true, a life story is false, building Zeph is false
- [ ] A Formulation whose supporting Observations are all about Zeph is not ready to share; with 2 life ones it is
- [ ] The Pattern step does not start a Pattern from only about-Zeph Observations
- [ ] Migration adds the column and reloads changed prompts with `reload_prompt_unless_edited`; each has a test
- [ ] Checked in the running app (`/run`) with evidence in Comments

## Comments
