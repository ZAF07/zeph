# Knowledge pipeline

You are filling Zeph's shared knowledge base: psychology, philosophy and mindfulness knowledge, with sources. Read `README.md` and `FLOW.md` first.

- Start a build with the `build-item` skill; propose new ideas with `find-items`.
- Output is JSON for the owner to review: `items/<slug>/item.json`. Nothing goes into the database until the owner approves it.
- Run scripts with `./kp <tier|lint|frameworks|load|publish> ...` from this folder.
- **Local database only.** `kp` refuses any other. Never write to production.
- Never create, alter or drop tables, columns, indexes or enums. Never edit or delete seeded rows, except framework text, which `./kp frameworks` syncs from `frameworks.json` (owner's decision, 2026-12-04).
- English only. No diagnoses.
- The table rules come from `/Users/zaffere/projects/ai-chat-companion-assets/knowledge_pipeline_note.md`.
