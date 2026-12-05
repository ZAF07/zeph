# 01 — Typed knowledge: per-type fields, links, pipeline, Formulation filter

Status: in-progress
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

- [ ] Migration adds the columns, the check constraint and `knowledge_links`; existing versions and Formulations are unchanged (migration test)
- [ ] The loader writes the new fields and links from an item JSON; an unknown link slug is refused; an unchanged item is not loaded twice
- [ ] A Conversation end's Formulation call is shown only construct and mechanism entries, even when a practice or concept is the closest match (webhook test with the fake embedder)
- [ ] Each knowledge entry shown to the Reply Plan and the reply names its type, and the reply's knowledge intro carries the four type rules (model input checked in a webhook test)
- [ ] Pipeline lint fails an item missing a required field for its type, carrying a field its type may not have, linking an unknown slug, or below a field's minimum depth (tests in `tests/knowledge_pipeline/`)
- [ ] `./kp lint` and `./kp load` work on a hand-made practice item and concept item with links in a worktree database (evidence: commands and output)
- [ ] `/run`: two Conversations about the same behaviour produce a Formulation linked to a construct or mechanism; the Model Call Log shows only those types offered
- [ ] All checks pass (paste output)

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
