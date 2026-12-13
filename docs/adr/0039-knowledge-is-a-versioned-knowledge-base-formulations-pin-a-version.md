# Knowledge is a versioned knowledge base; Formulations pin a version

Status: accepted (the owner, 3 Dec 2026, intelligence-engine grill). Built in part: intelligence-engine issue 02 (the tables, the dev seed, replies, Knowledge Documents removed, 4 Dec 2026). Formulations pin a version since issue 04 (4 Dec 2026): `formulations.knowledge_version_id` is required and a linked version can't be deleted. PRD: `.scratch/intelligence-engine/PRD.md`.

Zeph's Knowledge was a library of Knowledge Documents: files an Admin uploaded, cut into chunks, embedded and searched by a phrase the Reply Plan wrote. It was fine for quoting a practice, but the Intelligence Engine needs more. A Formulation (a possible reason why a User does something) must rest on established knowledge, never on Zeph's own guess, and it must stay traceable to exactly what it used. A chunk of a file can be edited or re-indexed under a Formulation, and it has no definition, mechanism, signs to match a Pattern against, or claims with sources.

We replace Knowledge Documents with a **knowledge base** in Postgres, shaped like the Detailed ERD: `frameworks`, `knowledge_items`, `knowledge_versions`, `knowledge_claims`, `sources` and `claim_evidence`.

- **An item has versions.** A knowledge item (e.g. perfectionism) is a stable identity; its content lives in numbered versions. At most one version of an item is **published** (a partial unique index). A published version is **never edited**: a trigger refuses any change but retiring it. To change an item, a new version is published and the old one retired. Only published versions of active items reach Users; drafts never do.
- **Formulations pin a version.** A Formulation links one published `knowledge_version`, so it can always be traced to the exact definition, mechanism and claims it used, even after a newer version is published.
- **The owner's pipeline writes it.** The knowledge base is filled by the owner's own one-time pipeline straight into Postgres, using the enum values in the knowledge pipeline note and the same embedder as Zeph (fastembed `BAAI/bge-small-en-v1.5`, passages, 384 numbers). Zeph's migrations own the tables; Zeph only reads them. There are no Admin pages and no import tool.
- **Searched by meaning and by keyword.** Each version has an `embedding` and a `search_vector` Postgres makes from its `search_text` (name, aliases, definition, mechanism, signs). Replies search published versions with the User's message by meaning (with an Admin-set closeness bar) and by shared words (at least two), merge the two lists by reciprocal rank and show the Reply Plan the best few (`knowledge_entries_per_reply`). The Reply Plan picks entries by number; the reply gets each picked entry's definition, mechanism, limitations, claims and sources, named with its version ID so the Model Call Log shows which one was used. Web Search stays the fallback when nothing fits.
- *Changed 13 Dec 2026 (ADR-0051, journey-manager grill Q10): the Understand Stage Planner shows a Formulation's item at its current published version; the pin stays as the record of what the Formulation rested on. Not built (journey-manager issue 08).*
- **A dev seed, never production.** About ten hand-written entries with real sources load into the dev, worktree and Eval databases when `LOAD_KNOWLEDGE_SEED=true` (off by default, so production never gets them).

## Considered Options

- **Keep Knowledge Documents beside the knowledge base.** Rejected: two kinds of knowledge to search and maintain, and documents can't ground a Formulation.
- **Edit published versions in place.** Rejected: a Formulation would silently change meaning under the User.
- **An import tool or Admin pages for the knowledge base.** Deferred: the owner's pipeline writes Postgres directly; build tooling only if knowledge needs editing by others.
- **The Reply Plan writes a search phrase, code searches.** Rejected: the Reply Plan can't choose well without seeing what exists; showing it the closest few entries keeps the choice with the model and the size small however big the knowledge base grows.

## Consequences

- The Knowledge Document tables, upload and edit pages, chunking, re-indexing, PDF reading (pypdf) and the "when it helps" drafting step are gone. The one testing User on production loses nothing they could see; replies there draw on no knowledge until the owner's knowledge reaches production (a separate step).
- The Knowledge Eval now checks versions: replies use the published version after a new one is published, and never a draft.
- Getting the knowledge base to production is a separate, later decision.
