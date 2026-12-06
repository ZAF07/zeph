# 01 — Typed knowledge: per-type fields, links, pipeline, Formulation filter

Status: completed
Track: A
Blocked by: —

## Parent

`../PRD.md`: "Knowledge base", "Knowledge pipeline", "Everyday reply knowledge" decisions; user stories 12–14, 82–84, 88–98, 100. `../GRILL.md`: D5, D6, D13, D14, D15, D19 (type rules only), D23.

## Why

`knowledge_items.type` is stored and never read, and knowledge has no fields for Reflect or Act. In production 10 of 15 Formulations link a practice or concept. This issue makes the type and the new fields real end to end: schema → pipeline → loader → what Zeph reads.

## What to build

**Schema (one migration)**
- New nullable columns on `knowledge_versions`: `origins` (construct, mechanism); `reflection_questions`, `misreadings` (concept); `steps`, `dose`, `signs_its_working`, `obstacles` (practice); `not_when` (concept, practice). **Decide the shape of each** (text, or a text array / JSON list) and write the choice and reason under `## Comments` before building; the pipeline template must match it exactly.
- A check constraint so each field is only set for its types.
- New table `knowledge_links`: from item, to item, kind (`pairs_with`: concept → construct/mechanism; `targets`: practice → construct/mechanism), unique on the three. Links are between **items**, not versions.
- `knowledge_versions.content` is **not** touched (it holds the loader's `pipeline_file_hash`).

**Backend reading**
- `KnowledgeEntry` gains the item's `type` and the new fields. The published-versions query loads them.
- The knowledge-base port gains: search by meaning and by words **filtered to a set of types**, and "items linked to this item, of this kind".
- The **Formulation knowledge search** (Conversation end) passes `{construct, mechanism}`. Nothing else in the Formulation step changes.
- **Everyday replies:** each entry the reply and Reply Plan see names its type, and the reply's knowledge intro gets one rule per type: construct never a label unless it is a Formulation they were told; mechanism a possible why, offered as a question; concept a way of seeing, never preached; practice offered as "want to try…?". Changing the intro means a prompt reload with `reload_prompt_unless_edited`. **No Tier gating here** (issue 05 adds it); for now replies get the base fields only, not the new ones.

**Loader**
- The approved-knowledge loader reads the new fields and a `links` block (`pairs_with`, `targets`, by slug) from the item JSON and writes them. A link to a slug that doesn't exist is refused with a clear error. Re-running the loader on unchanged items does nothing (today's fingerprint rule).

**Knowledge pipeline (`knowledge_pipeline/`)**
Write every instruction for a Claude Code agent: `item-craft` is the single source of truth for field rules and the other agents point to it; a good and a bad example for every field; the exact output shape; a checklist the critic ticks line by line; commands to run, not "make sure"; no vague words ("appropriate", "where relevant").
- `templates/item.example.json`: the new fields and the `links` block.
- `scripts/item_rules.py` + `lint.py`: required fields per type; fields refused for the wrong type; link slugs must exist in `items/` or the database; a **minimum depth per field** (D15), e.g. `steps`: every step followable without looking anything up (what to do, how long, what to notice); `origins`: 2–4 common routes, each with what it looked like and its source; `reflection_questions`: 4–6 open questions, each tied to a part of the concept; `obstacles`: each with what it feels like and one way through.
- `scripts/knowledge_writer.py`, `load.py`, `approve.py`: write the new columns and links.
- `.claude/agents/researcher.md`: research the per-type fields (development and origins; reflection questions and misreadings from primary texts; steps, dose, safety, obstacles, signs of progress from protocols and trials).
- `.claude/agents/fact-checker.md`: ledger entries for `origins`, `dose` and `not_when`, with sources.
- `.claude/agents/item-writer.md`: fill the fields and links from the ledger.
- `.claude/agents/item-critic.md`: one checklist line per field against item-craft's minimums; fail any field below its minimum.
- `.claude/skills/item-craft/SKILL.md`: rules, good/bad examples and depth minimums for each new field, and the `links` block.
- `.claude/skills/find-items/SKILL.md`: propose links with each item; flag gaps (every construct/mechanism should have at least one linked concept and one linked practice).
- `FLOW.md`: the owner's review covers the new fields and links.
- `item-craft` already has the type meanings and the split rule (5 Dec 2026); keep them.

## Acceptance criteria

- [x] Migration adds the columns, the check constraint and `knowledge_links`; existing versions and Formulations are unchanged (migration test)
  - Tests (`tests/test_typed_knowledge_migration.py`): `test_an_existing_install_gets_typed_knowledge_and_keeps_what_it_has` (a version and a Formulation are the same before and after, the 8 columns are added empty, `knowledge_links` exists), `test_a_field_is_refused_on_a_version_whose_type_may_not_have_it`, `test_an_item_is_retyped_away_from_its_fields_only_once_the_version_is_retired`, `test_a_list_field_must_hold_a_list_and_a_link_is_stored_once`, `test_an_admins_edited_knowledge_intro_is_kept`.
  - `/run` (worktree stack, migration 0138 ran on start): all 50 published versions kept, none got a new field, the 40 pipeline ones still hold `pipeline_file_hash` in `content` (output below under the `./kp` criterion).
- [x] The loader writes the new fields and links from an item JSON; an unknown link slug is refused; an unchanged item is not loaded twice
  - Tests (`tests/test_typed_knowledge.py`): `test_the_loader_writes_each_types_fields_and_the_links`, `test_a_link_to_a_slug_that_does_not_exist_is_refused_and_nothing_loads`, `test_a_link_between_types_it_cannot_join_is_refused`, `test_loading_unchanged_items_again_adds_no_version_and_rewrites_no_link`, `test_a_new_version_with_other_links_replaces_the_items_links`, `test_an_approved_file_with_another_type_retypes_the_item`.
  - `/run`: the backend's start loaded all 40 approved items with the new loader ("Approved knowledge affect-labelling: added v1" … 40 lines, no error); a second `./kp load` of the same files printed `unchanged` (below).
- [x] A Conversation end's Formulation call is shown only construct and mechanism entries, even when a practice or concept is the closest match (webhook test with the fake embedder)
  - Test: `tests/test_typed_knowledge.py::test_the_formulation_call_is_shown_only_constructs_and_mechanisms` (the two closest entries are a practice and a concept; neither is shown). Also `test_a_search_can_be_kept_to_some_types`.
  - `/run`: see the last-but-one criterion.
  - Kept as is (D21): a Formulation made before this that links a practice or concept still sees its own entry when it is updated.
- [x] Each knowledge entry shown to the Reply Plan and the reply names its type, and the reply's knowledge intro carries the four type rules (model input checked in a webhook test)
  - Test: `tests/test_typed_knowledge.py::test_the_reply_plan_and_the_reply_are_told_each_entrys_type_and_its_rule`.
  - `/run` (real model, Model Call Log of an Admin User): the Reply Plan was shown "[1] Rumination (mechanism): …", "[2] Amor fati (concept): …", "[3] Rejection sensitivity (construct): …", "[2] The evening review (practice): …". For "Why do I keep saying yes to everyone … is there a name for this, and is there something I could try?" the reply's instructions held "People-pleasing (construct, knowledge version df658e15-…, v1, Interpersonal and personality psychology)" and all four rules of the intro; none of the new fields.
- [x] Pipeline lint fails an item missing a required field for its type, carrying a field its type may not have, linking an unknown slug, or below a field's minimum depth (tests in `tests/knowledge_pipeline/`)
  - Tests (`tests/knowledge_pipeline/test_typed_item_lint.py`): `test_an_item_missing_a_field_its_type_requires_fails` (9 cases), `test_an_item_carrying_a_field_its_type_may_not_have_fails` (11), `test_a_field_below_its_minimum_depth_fails` (34), `test_a_link_to_an_unknown_slug_fails`, `test_a_link_of_the_wrong_kind_or_to_the_wrong_type_fails` (7), `test_the_template_of_each_type_passes` (3).
  - `/run`: a broken hand-made item failed `./kp lint` with all three kinds of problem (below).
- [x] `./kp lint` and `./kp load` work on a hand-made practice item and concept item with links in a worktree database (evidence: commands and output)
  - `/run`, worktree database on port 5442. The two items were made from the templates, linked to `rumination` (only in the database) and `mind-reading` (in `items/`), and removed from `items/` afterwards:

```
$ ./kp lint evidence-body-scan evidence-control-lens
evidence-body-scan: PASS
evidence-control-lens: PASS
exit code: 0
$ ./kp load evidence-body-scan evidence-control-lens
Database: postgresql+psycopg://companion:***@localhost:5442/companion
added     evidence-body-scan v1 (draft)
added     evidence-control-lens v1 (draft)
OK    0 published versions breaking a rule (384-wide embedding, 3+ indicators, 1+ limitation, reviewed_at set)
OK    0 drafts without a 384-wide embedding
OK    0 claims without a 'supports' evidence row
OK    0 items with 2+ published versions
OK    0 duplicate item slugs
OK    0 duplicate source DOIs
      frameworks: 12
      knowledge_items: 52
      knowledge_versions: 52
      knowledge_links: 3
      knowledge_claims: 397
      claim_evidence: 963
      sources: 470
      versions by status: draft 2, published 50
exit code: 0
$ ./kp load evidence-body-scan evidence-control-lens   (again)
Database: postgresql+psycopg://companion:***@localhost:5442/companion
unchanged evidence-body-scan v1 (draft)
unchanged evidence-control-lens v1 (draft)
$ psql: links and fields of the two drafts
(eval):4: command not found: docker exec -i ura-01-typed-knowledge-postgres-1 psql -U companion -d companion -P pager=off
(eval):5: command not found: docker exec -i ura-01-typed-knowledge-postgres-1 psql -U companion -d companion -P pager=off
$ ./kp lint --offline evidence-control-lens   (after adding an unknown link, removing misreadings, adding steps)
FAIL  evidence-control-lens: version.misreadings is required for a concept: a list of objects.
FAIL  evidence-control-lens: version.steps is not allowed for a concept.
FAIL  evidence-control-lens: links.pairs_with names 'no-such-item', which is not in items/ or the database.
evidence-control-lens: FAIL
exit code: 1
$ ./kp load evidence-control-lens
Database: postgresql+psycopg://companion:***@localhost:5442/companion
FAIL  evidence-control-lens does not pass lint; nothing loaded.
exit code: 
$ psql: links and fields of the two drafts
       from_item       |    kind    |   to_item    |  to_type  
-----------------------+------------+--------------+-----------
 evidence-body-scan    | targets    | mind-reading | mechanism
 evidence-body-scan    | targets    | rumination   | mechanism
 evidence-control-lens | pairs_with | rumination   | mechanism
(3 rows)

         slug          |   type   | status | steps | how_often  | signs | obstacles | questions | misreadings | not_when 
-----------------------+----------+--------+-------+------------+-------+-----------+-----------+-------------+----------
 evidence-body-scan    | practice | draft  |     3 | once a day |     3 |         2 |           |             |        1
 evidence-control-lens | concept  | draft  |       |            |       |           |         4 |           2 |        1
(2 rows)

$ psql: existing versions and their content are untouched
 published | with_no_new_fields | with_file_hash 
-----------+--------------------+----------------
        50 |                 50 |             40
(1 row)
```
- [x] `/run`: two Conversations about the same behaviour produce a Formulation linked to a construct or mechanism; the Model Call Log shows only those types offered
  - `/run` (worktree stack, real models, chat sends logged instead of sent to Telegram; an Admin User so the Model Call Log keeps the input). Two Conversations two days apart (staying late for the manager; a 5am airport lift for the sister), each ended by moving its times back.
  - Pattern: "Saying yes without speaking up" (emerging). Formulation: `hypothesised`, linked to `people-pleasing` (**construct**): "They may find that other people's approval, or simply not causing disappointment, feels like the safest way to feel okay, so saying no feels riskier than losing a dinner or a night's sleep…"
  - The Formulation call's input in the Model Call Log listed exactly: "[1] Safety behaviours (mechanism, …)", "[2] People-pleasing (construct, …)", "[3] Mind-reading (mechanism, …)", "[4] Rejection sensitivity (construct, …)", "[5] Anxious attachment (construct, …)". The database held 16 published practices and 13 concepts; none was offered.
- [x] All checks pass (paste output)

```
$ uv run pytest -q
........................................................................ [ 95%]
........................................................................ [ 98%]
......................................                                   [100%]
2558 passed in 297.25s (0:04:57)
$ uv run ruff check
All checks passed!
$ uv run ruff format --check
1105 files already formatted
$ uv run mypy src
Success: no issues found in 298 source files
```

## Notes

- Existing items stay as they are; issue 02 re-runs them. Don't edit `items/*/item.json` here except test fixtures.
- Code pointers: `adapters/postgres/knowledge_base.py`, `adapters/postgres/approved_knowledge.py`, `core/knowledge_retrieval.py`, `core/formulations.py` (knowledge search), `core/models.py` (`KnowledgeEntry`).
- Docs: CONTEXT.md Knowledge Item and Knowledge Version notes (built parts), `knowledge_pipeline/README.md`.

## Comments

### 5 Dec 2026: field shapes and build decisions (before building)

Branch `ura-01-typed-knowledge`, own worktree.

**Shape of each new `knowledge_versions` column.** All nullable. The item JSON's `version` block uses the same names and shapes; the loader stores them as written.

| Column | Type | Shape | Minimum (lint) |
|---|---|---|---|
| `origins` | jsonb | list of `{route, looked_like, fact_check_id}` | 2–4 routes |
| `reflection_questions` | jsonb | list of `{question, about}` | 4–6, each open and ending in "?" |
| `misreadings` | jsonb | list of `{misreading, correction}` | 2 or more |
| `steps` | jsonb | list of `{do, how_long, notice}` | 2 or more |
| `dose` | jsonb | one `{how_long, how_often, try_for, fact_check_id}` | every part filled |
| `signs_its_working` | text[] | list of sentences | 3 or more |
| `obstacles` | jsonb | list of `{obstacle, feels_like, way_through}` | 2 or more |
| `not_when` | jsonb | list of `{situation, why, fact_check_id}` | 1 or more |

Why:
- **Lists of small objects, not free text**, where D15 names parts ("each with what it looked like and its source", "what to do, how long, what to notice", "what it feels like and one way through"). Lint can then check each part is there and long enough, and a Journey step can read one route, one step or one obstacle at a time.
- **`fact_check_id`** on `origins`, `dose` and `not_when` is "its source": it names one of the item's own claims, which lint already ties to a green-lit ledger entry with sources. No new ledger Kind and no new claim type: an origin or a dose is a `finding` claim, a `not_when` is a `limitation` claim.
- **`signs_its_working` is `text[]`** like `limitations` and `applicability`: plain sentences with no parts.
- **`dose` is one object**, since a practice has one dose. `try_for` is how long to keep it up before judging it (Act's Review reads it).
- Descriptive parts (`looked_like`, `about`, `correction`, `do`, `notice`, `feels_like`, `way_through`, `why`, each sign) need at least 6 words, so no part is a vague one-liner.

**The type check is a trigger, not a plain CHECK.** The type is on `knowledge_items`, and a CHECK constraint cannot read another table. So one function (`knowledge_fields_fit_type`) holds the rule and two triggers call it: one when a version is added or changed, one when an item's type is changed (D5 expects items to be retyped). Both raise a check violation. Plain CHECK constraints keep each jsonb column to a list (or an object for `dose`).

**Links.** `knowledge_links (from_item_id, to_item_id, kind)`, unique on the three, kind `pairs_with` or `targets`. The loader checks the from and to types (concept → construct/mechanism, practice → construct/mechanism). An item's links are replaced with the file's each time it is loaded. The approved loader checks every link slug before it writes anything (slugs in the approved folder or the database), then loads all versions, then the links, so two new items can link in one deploy whatever their file order.

**Formulation search.** New Formulations are shown only construct and mechanism entries. A Formulation made before this that links a practice or concept still sees its own entry when it is updated (D21: existing data stays).

**Type in prompts.** The shared entry text now starts "Name (type, knowledge version …)", so the Formulation call also sees each entry's type. Replies get base fields only.

**Template.** `item.example.json` (a mechanism) gains `origins` and `links`. A new `type-fields.example.json` holds the concept and practice blocks, since one item cannot carry every type's fields. Tests lint both.

### 6 Dec 2026: done. What changed after the code review, and what to know

- **Links are checked before anything loads**, for unknown slugs and for wrong types alike, so a bad approved file never leaves half a load behind. `./kp approve` also refuses a link to an item that isn't approved yet (production holds approved items only, and a missing one would stop its backend from loading knowledge).
- **An approved file can retype an item** (D5 expects `bad-faith` to be retyped in issue 02): the loader retires the old version, then gives the item the file's type. The type trigger leaves retired versions out, or no item with fields could ever be retyped. A draft (`./kp load`) cannot retype; it says to approve instead.
- **Lint and item-craft agree**: a reflection question must start with what, how, where, when, which or who; `origins` and `dose` must name a `finding` claim and `not_when` a `limitation` claim. The agents point to item-craft for every minimum and repeat none.
- **New command `./kp items`** lists every slug a link may name (from `items/` and the local database); `./kp items --gaps` lists each construct and mechanism with no concept or practice linked. The agents run it rather than being told to "check".
- **Test and Eval knowledge is a mechanism unless it says otherwise** (`add_knowledge_version`, Eval cases may set `type`). It was a practice, which the Formulation step no longer sees. The Understanding Eval's check for knowledge names reads the new "Name (type, knowledge version …)" header.
- **Not done here, by the issue's scope:** the reply gets base fields only (issue 05 gates the new ones by Tier); the 40 existing items in `items/` now fail `./kp lint` until issue 02 re-runs them (the published ones keep loading: the loader does not lint); the PRD's Formulation Eval case for "a concept or practice is never linked" is not written (not in this issue's criteria, and Evals cost money to run).
- **For the owner to confirm:** the type check is two triggers, not a plain CHECK constraint (a CHECK can't read `knowledge_items.type`); and a Formulation that already links a practice or concept is still shown that one entry when it updates (D21).

## Completion

- Completed: 2026-12-06
- Commit: d100893f (branch `ura-01-typed-knowledge`, merged to main; work commits 93eb14e5..d100893f)
- Commit messages:
  - `93eb14e5` Understand, Reflect, Act issue 01: typed knowledge (per-type fields, links, type-filtered search, Formulation filter, type rules in replies, pipeline lint and loader)
  - `6d93e679` Understand, Reflect, Act issue 01: pipeline agent instructions and docs for the per-type fields and links
  - `9a81e16d` Understand, Reflect, Act issue 01: review fixes (links checked before loading, approved files retype items, lint matches item-craft, Eval reads the new entry header)
  - `92301537` Understand, Reflect, Act issue 01: kp items (slugs and link gaps); agents point to item-craft for minimums
  - `d100893f` Understand, Reflect, Act issue 01: evidence, criteria ticked, issue archived
