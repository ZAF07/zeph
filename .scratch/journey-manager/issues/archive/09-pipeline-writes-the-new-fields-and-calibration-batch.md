# 09 — The pipeline writes examples and look-alike questions; calibration batch

Status: completed
Type: feature
Track: C
Blocked by: 08
Grill: Q10, Q11, Q12, Q13
PRD stories: 61, 62, 64, 65

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Work only in `knowledge_pipeline/` (open Claude Code there; read its `CLAUDE.md`, `README.md`, `FLOW.md`).

- **`item-craft` rules** for both fields:
  - Examples: 3 per item, each on a different Understand Move (Explain, Reframe, Challenge, Observe, Synthesise, Ask) and a different situation; a short User line in everyday words; a good reply that teaches the "why" plainly, never names the idea unasked, never breaks a limitation, and asks about their life only if it helps; a bad reply showing a real failure (labelling, lecturing, pinning, asking what they already said); one line of why. A practice's examples only explain, never "try this". No new facts.
  - Look-alike questions: 2–4, each from the item's limitations ("often confused with…", "not the same as…"), an open question about the User's life that tells the two apart, naming what it tells apart from.
- **`item-writer`** writes them; **`item-critic`** checks them against the rules and the item's limitations. The fact-checker is unchanged; the critic flags any example that states a fact.
- **`lint` / `item_rules`** require both fields on every type; templates (`item.example.json`, `type-fields.example.json`) show them.
- **`build-item` "add to an existing item" mode:** adds the two fields to an approved item without new research, sources or fact-checks, shows the owner only the new fields, side by side, and on approval writes the item so the loader publishes a new version.
- **Calibration batch:** Avoidant attachment, Rejection sensitivity, "Should" statements, Mind-reading (the owner's 11–12 Dec friends chat), Dichotomy of control (concept), Self-compassion (practice). The owner reads every example; each note becomes an `item-craft` rule and those items are rewritten until approved.

## Acceptance criteria

- [x] `./kp lint` refuses an item missing either field, and passes the calibration items (`tests/knowledge_pipeline/`)
- [x] The "add to an existing item" mode makes no Crossref call and leaves sources and claims unchanged
- [x] Owner's calibration notes and the `item-craft` rules they became listed under Comments
- [x] The 6 calibration items approved by the owner
- [x] `/run`: the approved items load in the worktree as new published versions with both fields (08's loader)

## Comments

### From issue 08 (13 Dec 2026, merged as bcca2765)

What 08 built, and what this issue must match:

- **The JSON shape the app reads.** Both fields go in the item's `version` block, as lists, on any type:
  - `examples`: each `{"move", "user", "good", "bad", "why"}`, all strings.
  - `look_alike_questions`: each `{"question", "tells_apart_from"}`, both strings.
  - Leave a field out, or give `[]`, and the app reads it as empty. The database only checks that each is a list (migration 0194).
- **Lint must check every key.** The loader stores whatever the approved file holds. Reading (`typed_fields` in `src/companion/adapters/postgres/knowledge_base.py`) expects every key above. One example missing `why`, or one look-alike question missing `tells_apart_from`, makes every read of that item fail, which breaks replies wherever it is shown. So `./kp lint` should refuse a missing or empty key and a value that isn't a string, not just a missing field.
- **Don't touch the fit fields in "add to an existing item" mode.** A new version re-checks the User's Patterns (one Formulation call each, at the next Conversation end) when its `definition`, `indicators`, `applicability` or `mechanism` differs from the version before, compared exactly (`KNOWLEDGE_FIT_FIELDS`). A reordered indicator or a whitespace change counts as a change. The mode should copy those four fields byte for byte, so adding examples to all 89 items doesn't set off Formulation calls for every User.
- **Draft loads carry the fields too.** `knowledge_writer.load_item` uses the same `add_version` (`TYPED_FIELDS` in `approved_knowledge.py` now includes both), so a draft loaded for review holds them. Nothing to change there.
- **`/run` recipe that worked in 08:** edit the item's JSON in the backend container (`/app/src/companion/seed/approved_knowledge/items/<slug>.json`) and `docker restart` the backend. The start-up loader adds the next published version and retires the old one. Check it with `SELECT version, status, jsonb_array_length(examples), jsonb_array_length(look_alike_questions) FROM knowledge_versions ...`. In this issue, use the real approved files instead.
- **Field names are fixed.** The app reads `move`, `user`, `good`, `bad`, `why`, `question` and `tells_apart_from`. Renaming any of them needs a matching change in the app (models `KnowledgeExample` and `LookAlikeQuestion`), which is outside `knowledge_pipeline/`, so raise it rather than change it.

### Done (13 Dec 2026)

**What was built** (all in `knowledge_pipeline/`, plus tests):
- `item-craft`: "Examples and look-alike questions (every type)": the rules, a good and a bad example of each.
- `item-writer`: step 7 writes both fields; an **Add mode** section for approved items. `item-critic`: checks 22 (examples) and 23 (look-alike questions), add-mode note.
- `item_rules.py`: both fields required on every type, as `TypedField`s. Lint refuses a missing or empty key, a value that isn't text, an extra key, a Move outside `UNDERSTAND_MOVES`, two examples on one Move, other than 3 examples or 2–4 look-alikes, a closed look-alike question. Questions may open with a contraction ("What's…") — added because a writer had to dodge it; it also applies to `reflection_questions`.
- `./kp added <slug> ...` (`scripts/added.py`): the "add to an existing item" check. Lints with no Crossref, fails if anything but the two fields differs from the approved file (compared as parsed JSON, so a reordered list or whitespace inside a string counts), prints the two fields side by side for the owner.
- `build-item`: "Add to an existing item" stages A1–A5. README, FLOW, `kp`, both templates updated.

**Evidence per criterion**
1. Lint: `test_an_item_missing_a_field_its_type_requires_fails[concept-examples / mechanism-look_alike_questions]`, `test_an_example_or_look_alike_question_the_app_cannot_use_fails` (10 cases), `test_the_calibration_items_pass_lint` (6 slugs). `./kp lint --offline` on the six: all PASS. `uv run pytest tests/knowledge_pipeline`: 201 passed after the rebase and rename.
2. Add mode: `test_adding_the_two_fields_passes_without_calling_crossref` (urlopen blocked), `test_adding_the_fields_refuses_any_other_change` (claim, source, reordered indicator, trailing space in definition). Against `ff19826f`, each of the six seed files differs only in the two fields and the approval (`changes_beyond_added_fields` → `[]`).
3. Owner's notes: **none.** The owner read all six and said "Approved" with no changes. So no owner rule was added. The critic sent all six back in round 1 for the same mistakes; those became item-craft rules under "From the calibration batch (13 Dec 2026)": teach a why even on Ask/Challenge; offer a reading then check it; add nothing they didn't say; no guessed gender; look-alike questions offer both sides evenly; "What's" passes lint.
4. Approved: each seed file holds `approval: {approved_by: owner, approved_at: 2026-12-13T07:51:32Z}` (15:51 UTC+8, machine time).
5. `/run` (worktree DB, port 5452): `./kp approve` ran 08's `load_approved_knowledge`: "added … v2/v3 (published)"; final checks all OK, published 89, retired 16. SELECT: avoidant-attachment v2, rejection-sensitivity v2, should-statements v2, mind-reading v2 (3 examples, 3/4/3/3 look-alikes), dichotomy-of-control v3 (3, 4), self-compassion v3 (3, 3), each old version retired. Read through the app's `PostgresKnowledgeBaseRepository.current_versions_of` from each retired v1 id: 6 of 6 read, each with 3 examples and its look-alikes (the read that breaks on a missing key). `fit_changed_at` of each new version is earlier than its own `published_at`, so no Pattern re-check. Backend rebuilt and restarted: healthy, start-up loader read the new files ("unchanged"), no errors.

**Calibration process:** 3 writer agents (2 items each, add mode) → 3 critics: all REVISE (round 1) → writers fixed → one critic over all six: 5 PASS, mind-reading REVISE (Ask example taught no why) → fixed → `./kp added`: 6 PASS → owner approved.

**Notes for later issues**
- **"Ask" became "Get curious" (after the rebase).** Issue 05 merged while this was in review: on a Journey, Get curious is how Zeph asks, and there is no Ask Move (`moves.yaml`, CONTEXT.md). So `UNDERSTAND_MOVES`, item-craft, the templates and the three examples on "Ask" (avoidant-attachment, mind-reading, dichotomy-of-control) now say "Get curious": a label change only, the approved wording is unchanged. Those three were re-approved (`./kp approve`), giving local versions v3, v4, v3; the fit time is still kept and the app reads all six. Lint's six Moves now match the app's Journey Moves exactly; issue 11 shows them to the planner as they are.
- The Mind-reading group-chat example (a late "k") is written from the item, not copied from the owner's 11–12 Dec chat (real Users' words never go in committed files).
- Each calibration item's `critique.md` now holds the add-mode critique; the original full critique is in git history.
- Issue 10: run `build-item` add mode in batches; the owner sees only `./kp added` output.

## Completion

- Completed: 2026-12-13
- Commit: 98235938 (merge into main: "Merge journey-manager issue 09: the knowledge pipeline writes examples and look-alike questions; calibration batch")
- Branch commits (`worktree-journey-manager-09-pipeline-fields`):
  - 811d9007 Issue 09: pipeline rules, lint and add mode for examples and look-alike questions
  - 5550625c Issue 09: calibration drafts of examples and look-alike questions (6 items, critic round 2); lint accepts contractions of open words
  - 6d0c6fbb Issue 09: owner approved the calibration batch (6 items gain examples and look-alike questions); item-craft lessons from the critic's round 1
  - 2d28ca3f Issue 09: review fixes (one missing-field case per new field, one changed-keys helper, readable field list)
  - 498f9ea6 Issue 09: completed and archived, with evidence per criterion
  - 24e95b67 Issue 09: the Ask Move is Get curious (issue 05's Journey Moves); three calibration items re-approved with the label only changed
  - 89417f71 Issue 09: CONTEXT.md and ADR-0051 record the pipeline writing examples and look-alike questions
  - a12cb05f Issue 09: issue 08's load test starts from a template without the two fields, now that the template has them
- Full suite after the rebase (one run): 3787 passed, 1 failed (`test_examples_and_look_alike_questions_load_onto_the_version_and_its_entry`: issue 08's test assumed the template had no examples); fixed in a12cb05f, that file and every test using the template then passed (258).
- Production gets the six items on its next deploy (the backend loads approved knowledge on start); each becomes one new published version, its fit unchanged.
