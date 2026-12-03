# 02 — New knowledge base, seeded, used in replies; Knowledge Documents removed

Status: completed
Track: B
Blocked by: none

## Parent

`.scratch/intelligence-engine/PRD.md` (sections "Schema", "Knowledge base loading", "Reply path changes"; user stories 8, 15, 16, 36–39).

## What to build

Make the new knowledge base exist and be used, so the owner's pipeline can write to it and replies draw on it.

- **Tables**, Detailed ERD shape: `frameworks`, `knowledge_items`, `knowledge_versions`, `knowledge_claims`, `sources`, `claim_evidence`. Use the enum values in `/Users/zaffere/projects/ai-chat-companion-assets/knowledge_pipeline_note.md`. `search_vector` is generated from `search_text`. Allow at most one `published` version per item (partial unique index). Embeddings are 384-wide.
- **Seed**: about 10 hand-written published entries (e.g. avoidance, perfectionism, people-pleasing, rumination, self-compassion, values clarification), each with indicators, at least one limitation, claims and a source, embedded with the real embedder. Load it into the dev, worktree and Eval databases, never into production.
- **Replies**: the Reply Plan picks knowledge from published versions by meaning and keyword (replacing Knowledge Documents) and the reply draws on the version's definition, mechanism and claims, in Zeph's own words. Web Search stays as the fallback.
- **Remove** Knowledge Documents: tables, upload/edit Admin pages, chunking and re-indexing, PDF reading if nothing else uses it, and their seed. Update the Knowledge Eval to use the new knowledge base.

## Acceptance criteria

- [x] The six tables match the Detailed ERD and the note's enums; a second `published` version of an item is refused by the database
- [x] The seed loads in dev, worktree and Eval databases and is skipped in production
- [x] Asking Zeph about a seeded idea (e.g. "why do I keep redoing finished work?") gives a reply that draws on that entry; the Model Call Log shows which version was used
- [x] A question the knowledge base doesn't cover still gets a Web Search answer
- [x] No Knowledge Document code, table, page or setting remains; the Knowledge Eval runs against the new knowledge base
- [x] All checks pass; `/run` shows the reply above in the running app

## Notes

- Once this lands, tell the owner the tables exist: their pipeline is blocked on it.
- Track A (issue 01) also changes the Reply Plan and adds migrations. Expect conflicts in the Reply Plan prompt and input; renumber migrations on every rebase.
- Docs: add an ADR "Knowledge is a versioned knowledge base; Formulations pin a version". Replace Knowledge and Knowledge Document in `CONTEXT.md`.

## Evidence (4 Dec 2026)

1. **Tables and enums.** Migration `0132_knowledge_base` creates the six tables. The spec review checked columns, nullability, unique keys and every enum value against the Detailed ERD and the pipeline note. In the running worktree database, inserting a second `published` version is refused with `duplicate key value violates unique constraint "knowledge_versions_one_published_per_item"`. Tests: `tests/test_knowledge_base.py` (second published refused, published never edited only retired, review needed to publish, enums enforced, `search_vector` made from `search_text`).
2. **Seed.**
   - Worktree: the backend log says "Dev knowledge seed loaded", with 10 items, 10 published versions, 30 claims, 30 evidence rows, 12 sources and 6 frameworks. The owner's checklist passed: 0 bad published versions (384-wide embedding, ≥3 indicators, ≥1 limitation, reviewed), 0 claims without `supports`, 0 items with 2 published.
   - Eval database: 10 seed entries plus the Eval's own versions.
   - Production: skipped by default (`LOAD_KNOWLEDGE_SEED` defaults to false; `.env.example` says false; `test_the_dev_knowledge_seed_is_skipped_unless_turned_on`).
   - Dev: the main folder's `.env` needs `LOAD_KNOWLEDGE_SEED=true`. The owner adds this line (the agent was blocked from editing that file); the code path is the same as the worktree's.
3. **Seeded idea in a reply** (`/run`, worktree, real model, Admin User, load-test chat channel; before and after the rebase). Message: "why do I keep redoing finished work? I spent all evening polishing a report that was already done".
   - The Reply Plan was shown "[1] Perfectionism: Judging your own worth…" and answered `"knowledge": [1]`.
   - The reply instructions in the Model Call Log contain "Perfectionism (knowledge version 1793375f-…, v1, Cognitive behavioural therapy)" (`806bbd4e-…` after the rebase), with its mechanism, claims and sources.
   - Zeph replied: "That's not really about the report, I think. The work was done, but done didn't feel like safe to hand over — so the polishing is doing something else. Buying a bit of calm before you let go of it." / "So what did you imagine would happen if you'd sent it as it was?"
4. **Web Search fallback** (`/run`). Message: "who won the most recent Nobel Prize in Literature? please look it up". The reply's `tools_called` was `["web_search"]`, no knowledge version was in its instructions, and it answered with a source link. Test: `test_a_question_the_knowledge_base_does_not_cover_still_has_web_search`.
5. **Knowledge Documents gone; Knowledge Eval on the new knowledge base.**
   - Grep for `knowledge_documents`, `knowledge-documents`, `KnowledgeDocument`, `when_it_helps`, `pypdf`, `KnowledgeVectorStore` and the old adapter keys finds nothing outside old migrations.
   - Browser (`/run`, Admin): the Admin menu has no Knowledge item; `/admin/knowledge` is a 404; the Overview has no Knowledge card. Platform Settings shows "Knowledge entries per reply" and "Knowledge closeness bar", and saving 4 stored `knowledge_entries_per_reply = 4` (then reset to 3).
   - `make eval EVALS=knowledge`: run 9dcbcd2a, 2 of 2 cases passed, 6 of 6 steps right (first published → first; second published → second; draft added → still second), S$0.0636.
6. **Checks** (after the rebase onto issue 01):
   - `uv run ruff check .`, `ruff format --check`, `mypy`: clean; `uv run pytest`: 2143 passed.
   - Web: `pnpm lint`, `format:check`, `typecheck` clean; `pnpm test`: 896 passed.

Not run: the Understanding Eval (costs money). Its two knowledge cases were converted to knowledge entries and are reloaded by the migration.

## Comments

### 2026-12-04 — implementation (branch `intelligence-02-knowledge-base`)

Decisions made while building:

- Migration `0132_knowledge_base` (was 0131 before the rebase onto issue 01): the six tables with Postgres enums named after the note's columns; a partial unique index (one published per item); a trigger refusing any edit to a published version except retiring it; a CHECK that a published version has `reviewed_by`/`reviewed_at`; HNSW index on `embedding`, GIN on `search_vector`. Drops `knowledge_documents`, `knowledge_chunks` and the settings `knowledge_chunks_per_reply`, `knowledge_when_it_helps_*`. Reloads `reply_plan_prompt` and `reply_knowledge_intro` with `reload_prompt_unless_edited`, and the Eval cases `lantern-breath`, `pebble-practice`, `knowledge-for-a-reflective-question`, `no-knowledge-for-a-vent`.
- Seed `src/companion/seed/knowledge_base.yaml` (10 items, 6 frameworks, 12 real sources), loaded by `seed_knowledge_base` only when `LOAD_KNOWLEDGE_SEED=true` (default off). `make worktree-setup` turns it on for worktrees; the Eval database always loads it. `.env.example` keeps it `false` (production copies it; DEPLOYMENT_GUIDE says so). **The main folder's `.env` needs `LOAD_KNOWLEDGE_SEED=true` added by hand for dev** (not done by the agent: that `.env` holds the prod bot).
- Replies: `KnowledgeRetrieval.candidates` searches published versions with Recall's texts (the Understanding's "means" plus the last `life_threads_texts_to_search` texts of the Conversation, each after its Replied-to Text): by meaning (closeness bar) and by keyword (those texts without the "means", at least two shared stems, each stem matched with `plainto_tsquery` so symbols can't break it), merged by reciprocal rank, top `knowledge_entries_per_reply` (new, Admin-set, 3). The "means" is left out of the keyword search because its everyday words ("they're just saying...") matched indicators. The Reply Plan's `knowledge` field is now an array of listed numbers. The reply gets definition, explanation, mechanism, limitations, claims and sources, headed "<Name> (knowledge version <id>, v<n>, <framework>)" so the Model Call Log shows the version.
- Knowledge Eval: publish first → ask; publish second (first retired) → ask; add draft → ask; must use second.
- Removed: `core/knowledge.py`, Admin API `/api/admin/knowledge-documents*`, Dashboard Knowledge pages and menu item, `adapters/pypdf`, `adapters/pgvector`, the `DocumentTextExtractor` / `KnowledgeVectorStore` ports, `TEXT_EXTRACTOR_ADAPTER` / `VECTOR_STORE_ADAPTER`, the pypdf dependency, the old seed folder. Design references lost the Knowledge menu item and Overview card.


### 2026-12-04 — code review

Standards and Spec reviews ran on 8ec28db9. Fixed: `VECTOR_STORE_ADAPTER`/`TEXT_EXTRACTOR_ADAPTER` left in `docker-compose.yml` and `.env.example`; `.env.example` set `LOAD_KNOWLEDGE_SEED=true` (production copies it) — now `false` and the deploy guide says to leave it; leftover search-phrase example in `reply_plan_prompt`; stale docs (`docs/developer/*`, run-dashboard skill); keyword search could throw on words with tsquery symbols (now `plainto_tsquery`, test added — confirmed `to_tsquery('simple', '/a:b?c=d&e')` errors); duplicated version-row code and string statuses in the seed module (`version_row`, `VersionStatus`, `slug_for`); unclear names. Kept: `knowledge_base_seed.py` imports the fastembed model name (the embedder of record); one-line docstrings on test helpers (as in other test helpers); `number_knowledge_entries` (mirrors the old helper).

## Completion

- Completed: 2026-12-04
- Commit: 48f92f1b (merge "Merge branch 'intelligence-02-knowledge-base': knowledge base replaces Knowledge Documents (intelligence-engine issue 02)"); work in 407416d7 "Intelligence engine issue 02: knowledge base replaces Knowledge Documents" (implementation and review fixes, squashed for the rebase onto issue 01), close-out 994888b4 "Intelligence engine issue 02: evidence, criteria ticked, issue archived"
