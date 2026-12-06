# 05 — Tiers, knowledge gating by Tier, Plan pages, Pricing Copy

Status: completed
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

- [x] Admin sets the default and one User's Tier; setting the User back to the default drops their own (API tests + `run-dashboard`)
  - Tests (`tests/test_tiers.py`): `test_everyone_starts_on_understand_with_no_change_yet`, `test_setting_the_tier_for_everyone_records_who_and_when`, `test_a_user_follows_everyones_tier_until_an_admin_sets_their_own`, `test_setting_a_user_back_to_default_drops_their_own_tier`, `test_choosing_everyones_tier_for_a_user_drops_their_own`, `test_only_admins_can_see_or_change_tiers`, `test_an_unknown_tier_or_user_is_refused`, `test_delete_my_data_keeps_a_users_tier_and_account_deletion_removes_it`; Vitest `admin/plans/page.test.tsx`, `UserTierChoice.test.tsx`.
  - `run-dashboard` (6 Dec 2026, worktree stack): on Plans (390) the Tier for everyone went Understand → Reflect, saved with "Changed 6 Dec, 09:37 by run-check-…". On Users the run-check User went Default → Act (row: "Act · This user's own Tier · Changed … by …"), `user_tiers` held `act`; then Default (390) → `user_tiers` 0 rows, `everyone_tier` still `reflect`. Re-checked after the rebase on a fresh database (migrations to 0143): everyone Act, User's own Reflect, Plan page shows Reflect.
- [x] For a practice entry, an Understand User's reply input has the base fields and `not_when` but no `steps` or `dose`; an Act User's has them all; a Reflect User gets `origins`/`reflection_questions`/`misreadings` but not Act fields (webhook tests on model input)
  - `tests/test_tiers.py::test_each_tier_gets_only_its_knowledge_fields_in_the_reply` (webhook, one mechanism, concept and practice from approved knowledge): Understand → Body scan has base + `Not right when:` only; Reflect → mechanism `Origins:`, concept `Reflection questions:`/`Misreadings:`, practice no Act fields; Act → practice `Steps:`, `Dose:`, `Signs it's working:`, `Obstacles:` + `Not right when:`. Rule tests: `test_fields_are_gated_by_the_tier_and_the_step_and_not_when_always_passes` (7 cases), `test_the_act_fields_are_written_in_full`, `test_each_tier_includes_its_own_stage_and_the_ones_below` (9 cases).
- [x] Plan page and Home Plan card show the Tier (Vitest + `run-dashboard` 1280/390; pixel test passes)
  - Vitest: `plan/page.test.tsx` (Tier, price and "Your plan" among the three; billing placeholders; fixture sample; Copy error), `DashboardHome.test.tsx` ("shows the User's Tier and its price on the Plan card", fixture placeholders), `lib/tiers.test.ts`.
  - `run-dashboard`: Plan page 1280 and 390 show "Act · S$19 /month", the three Tiers with their lines, "Your plan" on Act; Home Plan card 1280/390 reads "Act · S$19 /month" with "Renews on [RENEWAL DATE]." and Manage plan.
  - Pixel test (fixture server, `compare.cjs` copy that aborts Clerk's `protect.clerk.com` probes, see memory): `PASS Plan 0.00%`, `PASS M-Plan 0.01%`, `PASS Dashboard 0.00%`, `PASS Dashboard--menu-folded 0.00%`, `PASS M-Dashboard 0.00%`, `PASS Landing 0.19%`, `PASS M-Landing 0.43%`. `FAIL AdminUsers 2.97%, height 800 vs 888`: drift from before this branch (fixture mode doesn't open Alex's side panel, sidebar and "Sample data" differ); the new Tier row is inside that unopened panel. Baselines for the four edited references still need `shoot.cjs` on the owner's machine.
- [x] Pricing shows Understand / Reflect / Act with the agreed lines; an Admin-edited slot is kept (migration test + browser)
  - `tests/test_tier_pricing_copy_migration.py`: `test_a_fresh_install_gets_the_agreed_pricing` (all 21 slots, prices and badge as D26), `test_an_earlier_seed_pricing_text_reloads` (3 cases), `test_an_admin_edited_pricing_slot_is_kept_while_the_others_reload`; `test_copy.py` keeps `seed-copy.json` equal to the seed.
  - Browser (signed out, 1280): Landing pricing shows Understand / Reflect (Most Popular) / Act with the D26 lines and S$0 / S$12 / S$19; Get Started / Start Reflect / Start Act. Downgraded the worktree DB to the revision before the Copy migration, stored "Free" in `pricing.free.name` and "Our own Plus" in `pricing.plus.name`, migrated and seeded: Landing showed "Understand" and "Our own Plus". Landing and How it works still read well ("Get Started Free" / "Start free" fit Understand at S$0).
- [x] `/run`: switch a User Understand → Act on the Admin page, ask about a practice in chat, and the Model Call Log shows the gated fields change
  - Worktree stack with only the chat channel swapped to the load-test one (real model and reply path); Body scan's new fields filled in the worktree's own database (existing knowledge has none until issue 02). Asked "Would a body scan help? How do I actually do one?" as Understand: Model Call Log reply call (trace `0e408678…`) has the Body scan entry with `Not right when:` and no Steps/Dose/Signs/Obstacles. Switched the User to Act on Users in the browser, asked again: reply call (trace `ec13ae60…`) has `Steps: 1. Lie down… 2. Move attention…`, `Dose: 10 minutes, once a day; try it for 2 weeks`, `Signs it's working:`, `Obstacles:` and `Not right when:`. Query on `model_calls`: has_steps f/t, has_dose f/t, has_not_when t/t.
- [x] All checks pass (paste output)
  - `uv run pytest`: `2642 passed in 370.64s` (after rebasing onto issue 04). `uv run ruff check`: clean; `uv run ruff format --check`: clean; `uv run mypy src`: `Success: no issues found in 306 source files`.
  - `pnpm lint`: clean; `pnpm format:check`: `All matched files use Prettier code style!`; `pnpm typecheck`: clean; `pnpm test`: `Test Files 134 passed (134)`, `Tests 918 passed (918)`.

## Notes

- Code pointers: Feature switch code (`features` admin page and its backend) as the pattern; `core/knowledge_retrieval.py` (`format_knowledge_entry`); web `app/(dashboard)/admin/plans`, `admin/users`, `(user)/plan`; `seed/copy.yaml` (Pricing slots).
- Docs: CONTEXT.md (Tier: built), ADR-0042 status.

## Comments

### 6 Dec 2026 — decisions made while building

- **Storage, like Feature switches:** `everyone_tier` (one row at most, stored only once an Admin changes it; Understand until then) and `user_tiers` (one row per User with their own Tier). Migration 0142. A User's own Tier goes with their account (cascade); Delete My Data keeps it, like Feature switches.
- **One question:** `Tier.includes(stage)` in `core/models.py`. The User's Tier is read once into the `UserSnapshot`.
- **Gating in one function:** `format_knowledge_entry(entry, tier, step_reads)` in `core/knowledge_retrieval.py`. `step_reads` is the deepest stage the step reads: everyday replies pass Act (so the Tier alone decides), the Formulation call passes Understand (base fields and `not_when` only; constructs and mechanisms have no `not_when`, so its input is unchanged in practice).
- **Setting a User back:** choosing "Default" or choosing the same Tier as everyone's drops the User's own row, as the Feature switch does when flipped to match everyone's.
- **Pricing Copy:** slot keys stay `pricing.free/plus/pro` ("same slots", D26); their texts and Admin labels changed. Home's Plan card name and price became `{plan}` / `· {price} /month` so the card shows the User's Tier. Migration 0143 deletes each of these slots only where it still holds its old seed text, so an Admin's text stays.
- **Owner decisions (asked in this session):** (1) I edited the pricing words in `Landing.html`, `M-Landing.html`, `M-Landing--nav-open.html` and added the Tier row to `AdminUsers.html`; the owner rebuilds those baselines with `shoot.cjs`. Until then those pixel tests fail on purpose. (2) The per-User Tier is a row in the Users side panel, above "Features for this user".
- **Plan page and Home card:** show the real Tier in the app; in design-fixture mode they keep the drawn placeholders, so their pixel tests still compare against the references. Billing parts (renewal day, messages today, payment, billing history) stay placeholders and keep the "To build" tag, as does the sidebar's Plans tag (every admin reference draws it).
- **Home card shows the Tier name and price only, not what it includes:** the drawn card has no place for the lines (design contract: the reference wins). The Plan page shows what each Tier includes.
- **Users table Plan column** still shows `[PLAN]` with its "To build" tag: the list API returns the Tier, but the column is drawn as a placeholder.

### 6 Dec 2026 — code review (standards and spec, two reviewers)

Fixed: casts of the chosen option to a Tier replaced by type guards (`isTier`, `isUserTierChoice`); the snapshot loader and the Tier service share one Tier lookup (`tiers_for_users`); Tier names merged into `web/src/lib/tiers.ts`; choosing everyone's Tier for a User now drops their own (spec wording).

Left as they are: the repository's two upserts build the same values (matches the Feature switch repository); `tier` + who + when repeats across types (same shape as Feature switches); `Tier` also names a stage in `step_reads` (D1: Tiers are named after the stages); `status_for` checks the User exists for Me and Home (one small query).

## Completion

- Completed: 2026-12-06
- Commit: merged to `main` by fast-forward on 6 Dec 2026 and pushed. Code: `fc9f9d32` (backend: Tier, admin API, gating, Pricing Copy), `043f6bcf` (Dashboard pages and reference edits), `6790c64b` (docs), `31453c1d` (code review fixes), `82fbdd3a` (decisions and review notes), `e381d2ce` (migrations renumbered to 0142 and 0143). Close-out: `802293bc` (evidence, criteria ticked, issue archived).
