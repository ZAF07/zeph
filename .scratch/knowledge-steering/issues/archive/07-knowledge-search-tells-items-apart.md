# 07 — Knowledge search can't tell items apart

Status: completed
Blocked by: —

Found in issue 03's running-app check (see the archived issue 03, Comments). Read `docs/message-pipeline/README.md` (Recall) first.

## Problem

The real embedder (`BAAI/bge-small-en-v1.5`) puts almost every published item 60–70% close to any emotional text. The closeness bar (55 in prod, 60 planned) lets everything through. Changing what we search with (issue 03) hardly changes what comes back.

Measured on the worktree stack with the 50 items from the main DB:

- "the 'i' was just a typo 😁" on its own: "tyranny of the should" 61.7%, Personalisation 60.7%.
- The typo turn after a friends chat ("They mean" restates the friends doubt): Opening up a little at a time, Rejection sensitivity and Emotional suppression, all 66–67%. Old and new search give about the same items.
- D6's own example ("They hold their girlfriend to a standard they don't meet themselves.\nHmm say more") puts Avoidant attachment first (63%). "Should" statements isn't in the top 3.
- The Understanding's "They mean" changes from turn to turn. Sometimes it restates the chat topic (typo turn). Sometimes it only describes the act of speaking ("thinking rather than answering", on "Hmm say more").
- The comment on `knowledge_closeness_percent` in `platform_settings.yaml` says "unrelated ones about 50". That is no longer true with 50 items.

## Decisions (grill, 10 Dec 2026, the owner)

- **G1 Measure first.** Build a free offline measuring set before picking a fix. It reads the approved items from `src/companion/seed/approved_knowledge/items/*.json` (ADR-0041) and scores them with the real embedder: no database, no prod copy, no model calls, no evals. It is a script run on demand, with its cases in a small file, not part of the normal `pytest` run (loading the real model is slow).
- **G2 Cases.** Issue 03's and 05's examples (below), a 3-text Message case, about 6 real prod turns (read-only selects, `ssh zeph-deploy`; **the owner gives each one its should-find and must-not-find items before it goes in**), plus 2–3 guard cases each for Journey stage extras and Formulation matching.
- **G3 Whole Message.** Casual search uses every text of the current Message (every User text since Zeph's last reply, each after its Replied-to Text), not only the last text. Today `KnowledgeRetrieval.candidates` calls `recent_texts_to_search(..., count=1)`, and each text is its own row, so "my friends never ask how i'm doing / like i always have to reach out first / anyway lol" searches by words on "anyway lol" only. After: by meaning, "They mean" + all 3 texts; by words, all 3 texts. A one-text Message searches as today.
- **G4 Scope.** Fix the Casual search (the Act Direct ask reuses it). Journeys and Formulations only must not get worse; improving them is the follow-up issue 08.
- **G5 Pass bar** (Casual cases):
  1. Off-topic turns (the typo, "ok", "haha thanks", "brb") find nothing.
  2. In at least 4 of 5 on-topic cases, at least one should-find item is in the top 3.
  3. No must-not-find item in the top 3, in any case.
  4. Guard cases find at least what they find today.
- **G6 Order of fixes**, measured after each, stop when the bar passes:
  - A. **Stand-out check**: an item counts only if it scores at least N points above the average score of all published items for the same search text (typo: average ~58, best 61.7 → nothing).
  - B. **Embed a different text per item**, e.g. "When it fits" (`applicability`) instead of name, aliases, definition, mechanism and indicators. Changes every search that uses item embeddings, hence the guard cases.
  - C. Only if the typo-after-friends case still fails: a short "about this latest Message" line from the Understanding to search with. **Ask the owner before changing `understanding_prompt`**: prod holds their own rewrite, so it needs a hand-merge (`docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`).
  - D (stronger embedder) or E (a cheap model checks the top matches; costs money per reply) only if A + B + C fail. Ask the owner first.
  - A closeness bar alone can't pass: the typo scores 61.7%, real fits 63–69%.
- **G7 Stand-out check is an Admin setting** in Platform settings beside `knowledge_closeness_percent`, with a hint; its start value comes from the measuring set. The closeness bar stays as a floor (an item must pass both). Casual search only.
- **Re-embedding (default):** if B ships, the backend re-embeds published items on start when the embedded text changes, so prod picks it up on the next deploy with no manual step.

## Acceptance criteria

- [x] Measuring set: case file + script, scores the approved items with the real embedder, prints pass/fail per case and the score gap. Cases as in G2.
- [x] Casual search uses every text of the current Message (G3), with a test.
- [x] Stand-out check: new Admin setting with a hint, closeness bar kept as a floor, Casual only (G7), with tests.
- [x] Pass bar G5 met on the measuring set; the numbers for each fix tried (A, B, then C/D/E if needed) are recorded under Comments.
- [ ] /run: the typo turn after a friends chat shows the Casual Planner no items; "Hmm say more" after the girlfriend-standard chat shows "Should" statements. — **half met**: the typo turn shows no items (✓); "Hmm say more" did not show "Should" statements (see Comments). The owner chose to merge with the miss noted; the case moves to issue 08.
- [x] The `knowledge_closeness_percent` comment in `platform_settings.yaml` is corrected ("unrelated ones about 50" is wrong with 50 items); `docs/message-pipeline/README.md` (5. Recall) and ADR-0047 are updated.
- [x] Follow-up issue 08 filed (done at triage).

## Comments

### 11 Dec 2026 — measured, built, checked in the running app (agent)

**Measuring set** (`scripts/measure_knowledge_search.py`, cases in `scripts/knowledge_search_cases.yaml`): 77 approved items, real bge-small, no database. 15 Casual cases (issue 03's examples, ok / haha thanks / brb, the 3-text Message, 7 real prod turns from 10 Dec labelled by the owner), 3 Journey stage guards (issue 05's Validate example, a Reflect case, D7's Act example) and 4 Formulation guards (real prod Patterns). Meaning search only: the word search needs Postgres. `--check top|catalog` adds the Fit Check (a real model call per Casual case; a few cents per run, agreed by the owner).

**Numbers per fix** (bar 60; 8 off-topic, 6 on-topic, 6 guards that expect something):

| Fix | Off-topic find nothing | On-topic: a should-find in top 3 | No must-not-find | Guards |
|---|---|---|---|---|
| Today | 1/8 | 4/6 | no | 6/6 |
| A, stand-out 10 | 7/8 | 3/6 | no | 6/6 |
| A, stand-out 12 | 8/8 | 2/6 | no | 6/6 |
| B, embed name + "When it fits" | 1/8 | 1/2 (before prod cases) | — | 3/6 |
| B variants (name+definition, +aliases, +indicators, a per-item baseline) | no better | D6's "Should" statements ranks 26th–51st in all | | |
| D, bge-base, bar 55 | 5/8 | 5/6 | yes | 5/6 |
| D, bge-large / mxbai-large, bar 50–55 | 0–3/8 | 4–5/6 | yes | 5/6 |
| E, Fit Check on the best 10, stand-out 0 (2 runs) | 8/8 | 5/6 | yes | 6/6 — **met** both runs |
| E, Fit Check on all 77 items | 8/8 | 4/6 | yes | 6/6 |
| E, best 10, stand-out 4 | 8/8 | 4–5/6 | once no | 6/6 |
| E, best 10, stand-out 8 | 8/8 | 4/6 | no | 6/6 |

- C was not tried: it can't help. Even searching on D6's "They mean" alone ("They hold their girlfriend to a standard they don't meet themselves.") puts "Should" statements 51st.
- D6 is the one miss in every setup: the embedder never links "a standard they don't meet themselves" to "should", and even shown all 77 items the model picks self-silencing.
- Owner decision (11 Dec 2026): prod labels approved as proposed; try E. E on the best 10 is shipped.
- Stand-out start value: **0 (off)**. With the Fit Check, a stand-out cut saved no calls (every off-topic case still had items past the bar) and only took fitting items from the pool.

**Built:**
- G3: `message_texts_to_search` (every text since Zeph's last reply, each after its Replied-to Text) in `core/knowledge_retrieval.py`; `KnowledgeRetrieval.candidates` uses it.
- G7: `knowledge_stand_out_points` (Admin setting with hint, Platform settings → Knowledge, Dashboard field). `casual_min_closeness` keeps the closeness bar as the floor; `average_closeness` on the knowledge base port and Postgres; Casual only (Journey and Formulation searches untouched).
- E: `core/knowledge_fit_check.py` (`KnowledgeFitCheck`, `describe_for_fit_check`, `read_fit_check`), Model Call Log step `knowledge_fit_check`, settings `knowledge_fit_check_prompt`/`_model` (deepseek flash)/`_thinking` (off), a Core service. Pool of 10 (`FIT_CHECK_POOL`); keeps at most 3, then `knowledge_entries_per_reply`. A failed call or unreadable answer keeps none. New keys load from the seed: no migration.
- The `knowledge_closeness_percent` comment and hint are corrected.

**Tests:** pure tests for `message_texts_to_search`, `casual_min_closeness`, `describe_for_fit_check`, `read_fit_check`; unit tests for `candidates` (stand-out floor, average not asked when off, pool of 10, cap); Postgres tests for `average_closeness`; webhook tests: a 3-text Message is searched whole (red on the old code, green now), the Fit Check sees the Message and only what it keeps is shown, a failed Fit Check shows none and the reply still goes out. Dashboard: the stand-out field shows and saves.

**/run** (worktree stack, real models, 77 approved items loaded on start, `CHAT_CHANNEL_ADAPTER=load_test`, Admin run Users, read from `model_calls`):
- Friends chat, then "the 'i' was just a typo 😁": the Fit Check was shown 10 items (Emotional suppression, Labelling, Loneliness, …) and answered `{"fits": []}`; the Casual Planner's knowledge section was "None." ✓
- "maybe my friends just don't care that much" + "friends are supposed to show up for each other" came as one Message; both texts reached the search and the Fit Check ✓. On-topic turns got Keeping score, Loneliness, Three kinds of friendship; Opening up a little at a time and Avoidant attachment, shown on every friends turn in prod, were dropped every time.
- Girlfriend-lateness chat, then "Hmm say more": **not met.** "Should" statements was in the pool (9th) but the Fit Check kept none. In this run Zeph's reply before it asked *why* they are late, so "They mean" was about that ("expand on … losing track of time"), not the double standard. Same miss as D6 on the measuring set.
- Cost: one small deepseek flash call on every Casual reply whose search finds anything (9 of 9 turns in the run).

**Owner decision (11 Dec 2026):** merge with the "Hmm say more" miss noted; that case goes into issue 08's scope.

**Code review (11 Dec 2026):** Standards: no hard violations. Fixed: the reply-ordering loop is now one helper (`texts_after_what_they_reply_to` in `core/life_threads.py`) used by both searches. Kept: the Fit Check is a concrete class (as other core steps), the stand-out "off" check sits in `candidates` too so no average query runs at 0. Spec: fixed the ADR's rank wording and the Core service text (it covers the Direct ask). Known: the word search isn't in the offline measuring set (needs Postgres); the shipped setup is measured only with paid `--check` runs; a Fit Check outage means no knowledge in Casual replies (logged).

**Checks after rebasing on main (6493a4f0):** `uv run pytest` gave 3496 passed, 1 failed (`test_every_core_service_has_a_thinking_setting`: the test's list of thinking settings lacked the new one; fixed, file 55 passed). `ruff check`, `ruff format --check`, `mypy` pass. Dashboard: `pnpm lint`, `format:check`, `typecheck` pass; `pnpm test` 943 passed.

**Deploy notes:** no migration. The new settings (`knowledge_stand_out_points`, `knowledge_fit_check_prompt`/`_model`/`_thinking`) load from the seed on the next start, since prod has none stored. No prompt hand-merge. Each Casual reply that finds any item now makes one small deepseek flash call. Nothing changes for the friend's data.

## Completion

- Completed: 2026-12-11
- Commit: 949d1ef3 (merge into main; branch commits 4a6befa9, 16a3cd30, d13ac3d1, 60a527fa, 705ed5a8)
