# 07 — Knowledge search can't tell items apart

Status: needs-triage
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

## Ideas to weigh (not decided)

- A stronger embedder, or a different text to embed per item (e.g. "When it fits" rather than the name, definition and indicators).
- Re-score the top matches with a cheap model, or let the Casual Planner see a short list of names and ask for the ones it wants.
- Ask the Understanding for a short "about" line (the topic of the latest message) to search with.
- Measure first: a small fixed set of real turns with the items each should and shouldn't find, scored offline. Free, no evals.

## Acceptance criteria

- [ ] To be written at triage.
