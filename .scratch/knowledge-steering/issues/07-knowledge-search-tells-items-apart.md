# 07 — Knowledge search can't tell items apart

Status: ready-for-agent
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

- [ ] Measuring set: case file + script, scores the approved items with the real embedder, prints pass/fail per case and the score gap. Cases as in G2.
- [ ] Casual search uses every text of the current Message (G3), with a test.
- [ ] Stand-out check: new Admin setting with a hint, closeness bar kept as a floor, Casual only (G7), with tests.
- [ ] Pass bar G5 met on the measuring set; the numbers for each fix tried (A, B, then C/D/E if needed) are recorded under Comments.
- [ ] /run: the typo turn after a friends chat shows the Casual Planner no items; "Hmm say more" after the girlfriend-standard chat shows "Should" statements.
- [ ] The `knowledge_closeness_percent` comment in `platform_settings.yaml` is corrected ("unrelated ones about 50" is wrong with 50 items); `docs/message-pipeline/README.md` (5. Recall) and ADR-0047 are updated.
- [ ] Follow-up issue 08 filed (done at triage).

## Comments
