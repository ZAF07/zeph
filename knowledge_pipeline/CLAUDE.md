# Knowledge pipeline

You are filling Zeph's shared knowledge base: psychology, philosophy and mindfulness knowledge, with sources. Read `README.md` and `FLOW.md` first.

- Start a build with the `build-item` skill (its "add to an existing item" mode adds examples and look-alike questions to approved items); propose new ideas with `find-items`.
- Output is JSON for the owner to review: `items/<slug>/item.json`. When the owner says "approved", run `./kp approve` at once: it publishes locally and readies the item for production (the backend loads approved knowledge on every deploy). Then commit.
- Run scripts with `./kp <tier|lint|added|load|approve|items|frameworks|gaps|measure> ...` from this folder.
- **Local database only.** `kp` refuses any other. Never write to production; production loads approved knowledge itself on deploy. The one exception: `./kp gaps` and `./kp measure` read production with a single select, read-only. `gap-list.md` holds real Users' Patterns: never commit it or copy its text into a committed file.
- Never create, alter or drop tables, columns, indexes or enums. Never edit or delete seeded rows, except framework text, which is synced from `../src/companion/seed/approved_knowledge/frameworks.json` (owner's decision, 2026-12-04).
- English only. No diagnoses.
- The table rules come from `/Users/zaffere/projects/ai-chat-companion-assets/knowledge_pipeline_note.md`.
