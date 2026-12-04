# Approved knowledge ships with the app and loads on start

Status: accepted (the owner, 4 Dec 2026). Built: knowledge-pipeline issue 02. Builds on ADR-0039.

The owner's knowledge pipeline (`knowledge_pipeline/`) writes fact-checked items as JSON for review. The owner wants approval to be their last step: approved knowledge should be in the local database at once, and in production without anyone remembering a command. Agents never write to the production database (prod ssh is read-only).

- **Approved items are seed data.** `./kp approve` records who approved an item and when, and copies it to `src/companion/seed/approved_knowledge/items/<slug>.json`. Frameworks live beside them in `frameworks.json`. All of it is in git and in the backend image.
- **The backend loads it on every start, in every environment.** `prestart` runs `load_approved_knowledge` whatever `LOAD_KNOWLEDGE_SEED` says:
  - it syncs the frameworks
  - it publishes each approved item whose content isn't published yet, retiring the old version first, with `reviewed_by` and `reviewed_at` from the approval
  - one transaction per item, under an advisory lock, so several backends can start at once
- **Same code locally.** `./kp approve` runs the same loader on the local database, so the local app uses the item at once.
- **Content fingerprint.** Each version keeps a fingerprint of the item's content (approval left out) in `content`, so the same content is never loaded twice, and a draft of it is published rather than duplicated.
- **Frameworks are kept in line with the file**, the seeded ones included (the owner's exception to "never edit seeded rows").

## Considered Options

- **The owner runs load and publish against each database.** Rejected: easy to forget, and there is no safe way to write to production.
- **A migration per batch.** Rejected: knowledge is data the owner revises often. Migrations are for schema, and a reloaded migration can't tell which items changed.
- **Load from `knowledge_pipeline/` directly.** Rejected: that folder holds working files (research, drafts), which aren't in the image. The seed folder holds only what was approved.

## Consequences

- Production gets new knowledge on its next deploy, not the moment it is approved.
- Removing an item from the seed folder does not unpublish it; that needs its own step if it is ever wanted.
