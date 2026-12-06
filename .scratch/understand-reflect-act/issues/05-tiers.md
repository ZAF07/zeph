# 05 — Tiers, knowledge gating by Tier, Plan pages, Pricing Copy

Status: in-progress
Track: A
Blocked by: 01

## Parent

`../PRD.md`: "Tier", "Everyday reply knowledge", "Copy and migrations"; user stories 1–11, 85–87. `../GRILL.md`: D1, D7, D19, D26.

## What to build

- **Tier** per User: `understand`, `reflect`, `act` (ordered; each includes the ones below). An everyone-default (Understand) and a per-User override, set by Admins, working like Feature switches (setting a User back to match everyone drops their own). Not a Feature.
- **One core question**, used everywhere later: does this User's Tier include a stage.
- **Knowledge gating, in one function**: builds the knowledge text for a prompt from an entry, the User's Tier and what the step needs. Base fields (definition, explanation, mechanism, limitations, claims, sources) for every Tier; `origins`, `reflection_questions`, `misreadings` from Reflect; `steps`, `dose`, `signs_its_working`, `obstacles` only for Act; **`not_when` always**. Everyday replies use it (all types, every Tier). It is the only place fields are gated.
- **Admin**: the Admin **Plans** page (today a "to build" placeholder) shows the three Tiers and sets the everyone-default; the Admin **Users** page sets one User's Tier. Admin API endpoints for both.
- **User**: the **Plan** page (today a placeholder) and the Home Plan card show the User's Tier and what it includes, from Copy.
- **Pricing Copy**: plans renamed and lines rewritten exactly as in GRILL D26 (Free/Plus/Pro → Understand/Reflect/Act); prices stay. Reloaded only where no Admin edited it. Check Landing and How it works still read well.
- **Downgrade**: nothing is deleted; a later issue's steps above the Tier pause (06 reads the Tier).
- No upsell in chat: nothing in this issue adds selling lines to any prompt.

## Acceptance criteria

- [ ] Admin sets the default and one User's Tier; setting the User back to the default drops their own (API tests + `run-dashboard`)
- [ ] For a practice entry, an Understand User's reply input has the base fields and `not_when` but no `steps` or `dose`; an Act User's has them all; a Reflect User gets `origins`/`reflection_questions`/`misreadings` but not Act fields (webhook tests on model input)
- [ ] Plan page and Home Plan card show the Tier (Vitest + `run-dashboard` 1280/390; pixel test passes)
- [ ] Pricing shows Understand / Reflect / Act with the agreed lines; an Admin-edited slot is kept (migration test + browser)
- [ ] `/run`: switch a User Understand → Act on the Admin page, ask about a practice in chat, and the Model Call Log shows the gated fields change
- [ ] All checks pass (paste output)

## Notes

- Code pointers: Feature switch code (`features` admin page and its backend) as the pattern; `core/knowledge_retrieval.py` (`format_knowledge_entry`); web `app/(dashboard)/admin/plans`, `admin/users`, `(user)/plan`; `seed/copy.yaml` (Pricing slots).
- Docs: CONTEXT.md (Tier: built), ADR-0042 status.

## Comments

### 6 Dec 2026 — decisions made while building

- **Storage, like Feature switches:** `everyone_tier` (one row at most, stored only once an Admin changes it; Understand until then) and `user_tiers` (one row per User with their own Tier). Migration 0141. A User's own Tier goes with their account (cascade); Delete My Data keeps it, like Feature switches.
- **One question:** `Tier.includes(stage)` in `core/models.py`. The User's Tier is read once into the `UserSnapshot`.
- **Gating in one function:** `format_knowledge_entry(entry, tier, step_reads)` in `core/knowledge_retrieval.py`. `step_reads` is the deepest stage the step reads: everyday replies pass Act (so the Tier alone decides), the Formulation call passes Understand (base fields and `not_when` only; constructs and mechanisms have no `not_when`, so its input is unchanged in practice).
- **Setting a User back:** choosing "Default" or choosing the same Tier as everyone's drops the User's own row, as the Feature switch does when flipped to match everyone's.
- **Pricing Copy:** slot keys stay `pricing.free/plus/pro` ("same slots", D26); their texts and Admin labels changed. Home's Plan card name and price became `{plan}` / `· {price} /month` so the card shows the User's Tier. Migration 0142 deletes each of these slots only where it still holds its old seed text, so an Admin's text stays.
- **Owner decisions (asked in this session):** (1) I edited the pricing words in `Landing.html`, `M-Landing.html`, `M-Landing--nav-open.html` and added the Tier row to `AdminUsers.html`; the owner rebuilds those baselines with `shoot.cjs`. Until then those pixel tests fail on purpose. (2) The per-User Tier is a row in the Users side panel, above "Features for this user".
- **Plan page and Home card:** show the real Tier in the app; in design-fixture mode they keep the drawn placeholders, so their pixel tests still compare against the references. Billing parts (renewal day, messages today, payment, billing history) stay placeholders and keep the "To build" tag, as does the sidebar's Plans tag (every admin reference draws it).
- **Home card shows the Tier name and price only, not what it includes:** the drawn card has no place for the lines (design contract: the reference wins). The Plan page shows what each Tier includes.
- **Users table Plan column** still shows `[PLAN]` with its "To build" tag: the list API returns the Tier, but the column is drawn as a placeholder.

### 6 Dec 2026 — code review (standards and spec, two reviewers)

Fixed: casts of the chosen option to a Tier replaced by type guards (`isTier`, `isUserTierChoice`); the snapshot loader and the Tier service share one Tier lookup (`tiers_for_users`); Tier names merged into `web/src/lib/tiers.ts`; choosing everyone's Tier for a User now drops their own (spec wording).

Left as they are: the repository's two upserts build the same values (matches the Feature switch repository); `tier` + who + when repeats across types (same shape as Feature switches); `Tier` also names a stage in `step_reads` (D1: Tiers are named after the stages); `status_for` checks the User exists for Me and Home (one small query).
