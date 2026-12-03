# 02 — New knowledge base, seeded, used in replies; Knowledge Documents removed

Status: ready-for-agent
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

- [ ] The six tables match the Detailed ERD and the note's enums; a second `published` version of an item is refused by the database
- [ ] The seed loads in dev, worktree and Eval databases and is skipped in production
- [ ] Asking Zeph about a seeded idea (e.g. "why do I keep redoing finished work?") gives a reply that draws on that entry; the Model Call Log shows which version was used
- [ ] A question the knowledge base doesn't cover still gets a Web Search answer
- [ ] No Knowledge Document code, table, page or setting remains; the Knowledge Eval runs against the new knowledge base
- [ ] All checks pass; `/run` shows the reply above in the running app

## Notes

- Once this lands, tell the owner the tables exist: their pipeline is blocked on it.
- Track A (issue 01) also changes the Reply Plan and adds migrations. Expect conflicts in the Reply Plan prompt and input; renumber migrations on every rebase.
- Docs: add an ADR "Knowledge is a versioned knowledge base; Formulations pin a version". Replace Knowledge and Knowledge Document in `CONTEXT.md`.

## Comments
