# 08 — Item versions hold examples and look-alike questions

Status: completed
Type: feature
Track: B
Blocked by: —
Grill: Q10, Q12, Q14
PRD stories: 66 (and the storage for 61–64)

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Code only, no prompt changes (11 shows the fields to the planner).

- **Two JSON columns on `knowledge_versions`**, like `origins`: `examples` (list of `move`, `user`, `good`, `bad`, `why`) and `look_alike_questions` (list of `question`, `tells_apart_from`). Allowed on every type. Loaded from approved knowledge (`approved_knowledge.py`) and carried on `KnowledgeEntry`. Versions without them load as empty lists.
- **Current version, not only the pin:** the Understand Stage Planner's own item is the Formulation's item at its **current** published version (today `published([formulation.knowledge_version_id])` returns nothing once the pin is retired). `formulations.knowledge_version_id` is unchanged and stays the record.
- **Re-check only on fit changes:** `shows_newer_knowledge` counts a version as new only when its definition, indicators, applicability or mechanism differ from the item's version before it. A version that only added examples or look-alike questions re-checks nothing.

## Acceptance criteria

- [x] An approved item with `examples` and `look_alike_questions` loads them onto its version and its `KnowledgeEntry`
- [x] A Formulation whose pinned version was retired still shows its item, at the current version, to the Understand Stage Planner (World test)
- [x] A new version that only adds the new fields doesn't re-check Patterns; one that changes `indicators` does (Conversation-end test)
- [x] `/run`: load an item twice (second time with examples added) in the worktree; an open Journey on that item still shows it in the Model Call Log, and the next Conversation end makes no re-check call

## Comments

### Decisions

- **Fit change time, not "differs from the one before".** Each knowledge entry carries `fit_changed_at`: when the earliest version in the unbroken run with the same fit (`KNOWLEDGE_FIT_FIELDS`: definition, indicators, applicability, mechanism) went live. Comparing only with the version just before would miss a fit change at v2 when v3 only adds examples. Worked out over every version that went live (published or retired), by version number; a version retired before go-live times were kept (before 0176) gives None, so it counts as old.
- **New port method** `KnowledgeBaseRepository.current_versions_of(version_ids)`; only the Understand Stage Planner uses it. Reflect and Act still read the pinned version (`published`), as the issue scoped.
- The dev seed (`version_row`) also passes the two fields through, so tests and Evals can write them.

### For issues 09 and 11

- The loader stores the fields as the approved file gives them; the database only checks each is a list. Reading expects every key (`move`, `user`, `good`, `bad`, `why`; `question`, `tells_apart_from`), like the other typed fields: a missing key fails every read of that item. Issue 09's lint should refuse an item missing one.
- A fit change is compared exactly: reordering indicators or a whitespace edit to the definition counts as a change and re-checks Patterns (errs on the side of checking).
- An examples-only version still moves `last_published_at`, so a waiting Pattern's knowledge search still runs at the Conversation end; only the model call is saved.

### 13 Dec 2026: run evidence (worktree stack, real model, times UTC; SGT = UTC+8)

Setup: fresh worktree database (every migration ran on start, this issue's then numbered 0192, renumbered 0194 after the rebase onto issues 03 and 06; approved knowledge loaded, rejection-sensitivity v1 published 06:27:15), chat channel logging instead of sending (`LOAD_TEST_RUN`, `CHAT_CHANNEL_ADAPTER=load_test`). `journey_check_model` set to DeepSeek Flash in the worktree only (every other model setting already DeepSeek Flash). With SQL and the real repositories: an Admin User with a Telegram link, a shared Formulation pinned to rejection-sensitivity v1 and its Understand Journey (Get context and Share reached). Messages posted to `/telegram/webhook`.

- **Second load:** wrote 1 example and 1 look-alike question into `rejection-sensitivity.json` in the backend container and restarted it; the start-up loader added v2 (published 06:28:56, `examples` 1, `look_alike_questions` 1) and retired v1. `formulations.knowledge_version_id` stayed v1 (3ff54281…).
- **Open Journey shows it (06:29):** "I keep thinking about my friends not asking how I am…": Director → Journey check → Fit Check → Understand Stage Planner → reply. The planner's input in the Model Call Log lists "[1] Rejection sensitivity (construct, knowledge version 68ba538c…" (v2), then "Should" statements and Rumination; v1's ID is nowhere in it.
- **No re-check call (06:40):** a Pattern with no Formulation, evidence linked at 06:28:10 and last checked 06:28:30 (after v1, before v2), then an off-topic Conversation (sourdough) ended by moving its times back 3 hours. Conversation end: observations, patterns, then no `formulations` call; the Pattern was marked checked (06:28:30 → 06:40:47).
- **Contrast (06:52):** loaded v3 with one more indicator (published 06:42:03); the next Conversation end with an unrelated Observation (running on Saturdays) and no new Pattern evidence made two `formulations` calls, one for each waiting Pattern, each shown v3 (05f428b9…).
- Two earlier tries didn't count and are left out: one Pattern was last checked before the whole knowledge base went live, and one Conversation added evidence to the Pattern.

## Completion

- Completed: 2026-12-13
- Evidence per criterion:
  - Fields load onto the version and its entry, empty when absent: `test_examples_and_look_alike_questions_load_onto_the_version_and_its_entry` (`tests/test_approved_knowledge.py`); live v2 row.
  - Retired pin, item shown at its current version: `test_the_own_item_is_shown_at_its_current_version_once_the_pinned_one_retires` (World test; red before the change); live 06:29 planner call.
  - Examples-only re-checks nothing, indicators do: `test_a_new_version_rechecks_patterns_only_when_its_fit_changed` (both cases; the examples case red before the change); live 06:40 and 06:52 Conversation ends.
  - `/run`: Comments above.
- Docs: `CONTEXT.md` (Knowledge Version), ADR-0051 status line, `docs/message-pipeline/README.md` (Understand knowledge, knowledge re-check), `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (0194).
- Checks: ruff, ruff format and mypy pass; full backend suite 3786 passed (13m35s) after the rebase onto issues 03 and 06. No Dashboard changes.
- Commit: bcca2765 (merge into main; branch commits 5941e161, 92f19bdf, 9518b3f0, 5590215f)
