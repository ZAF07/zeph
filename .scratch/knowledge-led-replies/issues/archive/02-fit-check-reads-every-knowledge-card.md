# 02 — The Fit Check reads every Knowledge card

Status: completed
Type: feature
Track: B
Blocked by: —
Grill: Q2, Q3, Q4
PRD stories: 11–13, 35

## Parent

`.scratch/knowledge-led-replies/PRD.md`

## What to build

Zeph sees the Knowledge that fits the moment, from any domain, in Casual chat and on an Understand Journey. Today the Understand planner sees its Formulation's own item and little else, and the Casual search can leave a fitting item out before the Fit Check ever reads it.

- **Cards.** A short card for every published Knowledge Version of an active item: name, what it is, when it fits (about 40 words). Built once per knowledge publish, not per reply (many Users at once).
- **The Fit Check.** It reads the cards and "what the User is going through", and answers up to 3 item numbers, best first, or none. A failed call keeps none.
- **"What the User is going through"** is the Understanding's "They mean", the current Message and the User's last few texts in this Conversation. (The owner's 13:11 text alone says nothing about friends or expectations; with "I shouldn't be setting expectations on them" before it, the fit is plain.)
- **One path for two planners.** The Casual Planner gets the picked items in full, as it gets its candidates today. The Understand Stage Planner gets the Formulation's own item, as today, then the picked items in full. The search on a Journey's quotes is no longer used for Understand.
- **Any type.** A construct, mechanism, concept or practice may be picked for a Casual or Understand reply. The type limit on Understand's extra items goes (ADR-0050: Tiers limit what Zeph does, not what it knows). Reflect and Act keep their own lists and their searches.
- **Search keeps one job.** When the published items pass a new Platform Setting (start at 300), search trims the cards to the best 100 before the check. Below it, every card is shown.
- **Prompts (Track B's).** The Knowledge Fit Check prompt and the Casual Planner's knowledge paragraphs. Do not edit the Understand Stage Planner prompt (issue 01 owns it); its input heading is code and changes here.
- **Logs.** The Model Call Log shows the items the Fit Check picked for each reply.

## Acceptance criteria

- [x] The Fit Check is shown a card for every published item, for a Casual reply and for an Understand reply (World tests)
- [x] Its answer of up to 3 items reaches the planner in full; "none" and a failed call leave the planner with no picked items (tests)
- [x] The Understand planner is shown the Formulation's own item first, then the picked items, of any type (World test with a concept and a practice picked)
- [x] The text the Fit Check reads holds "They mean", the current Message and the last few User texts (test)
- [x] Reflect and Act are shown the same knowledge as before (their existing tests pass unchanged)
- [x] Past the setting, cards are trimmed to the best 100 by search; below it, none are trimmed (rule test); the setting has a hint and a migration with its own test
- [x] Cards are not rebuilt on every reply (test)
- [x] Rule tests (seam 2): building a card; reading the answer (cap 3, unknown numbers, none)
- [x] Fit Check Eval cases: the owner's chat (11 Dec 2026, 13:07 and 13:11 SGT) should pick from Dichotomy of control, Musts to preferences, Should statements, Keeping score; "the 'i' was just a typo" and small talk pick none (not run; ask the owner)
- [x] Before shipping, measure free and offline with the real embedder and model as knowledge-steering issue 07 did (its measuring script): the on-topic and small-talk cases; numbers in Comments
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps if prod's copies are edited
- [x] CONTEXT.md **Knowledge Fit Check** and **Knowledge Item** notes updated; `docs/message-pipeline/README.md` steps 4c and 5 updated
- [x] `/run`: with the real knowledge loaded, send the owner's 13:07 text in Casual and on a Validate Journey; show the Fit Check's picks and the planner's input in the Model Call Log; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately

## Comments

**Built (11 Dec 2026).** `core/knowledge_cards.py` (card per published version: name, type, the definition's first sentence, the first "When it fits" line; `KnowledgeCards` builds a card only for a version it hasn't seen, reading just `published_version_ids()` per reply; trimming rules). `KnowledgeRetrieval.candidates` now gives the Fit Check "They mean", the last 4 User texts before Zeph's last reply and the current Message, plus every card (search trims to 100 only past `knowledge_cards_trim_past`, 300). The Understand Stage Planner gets the same picks after the Formulation's own item (`own_item_then_picked`); `UNDERSTAND_EXTRA_TYPES` and its stage search are gone. Reflect and Act untouched. Migration 0185 reloads `knowledge_fit_check_prompt` and `casual_planner_prompt` (`reload_prompt_unless_edited`) and deletes `knowledge_stand_out_points` (logged first). New Eval "Knowledge Fit Check" (4 seed cases; not run). Dashboard: the settings form swaps stand-out points for "Knowledge cards trimmed past"; the Evals list gains the new Eval.

**Decisions and differences from the issue:**
- Cards are about 71 words (median), not 40: the first sentence plus the first fit line. Cutting to 40 cut fit lines mid-sentence. 89 cards ≈ 6,350 words ≈ 8,800 tokens in per Fit Check call (seen in the Model Call Log: 8,792 and 8,808 tokens in, 13 out). On the cheap Fit Check model that is a fraction of a cent per reply.
- No migration test: the new test rules (11 Dec 2026) say a migration that reloads prompts or deletes a setting gets none. They replace "a migration with its own test".
- The Model Call Log shows the picks as the `knowledge_fit_check` call's numbered cards plus its answer, and the planner's input lists the picked items in full. No new log column.
- The Act Direct ask reuses `candidates`, so it now gets the Fit Check's picks from every card too (before: from the search's best 10).
- Not changed here (no issue owns it yet): the Casual Planner prompt still says "Knowledge is a silent lens by default" (grill Q5 changes ADR-0047's Casual rule). Issue 03 covers Understand only.

**Prod (read-only, 11 Dec 2026):** `alembic_version` 0183; stored `knowledge_fit_check_prompt` and `casual_planner_prompt` hashes equal main's seed (`0af72a2e…`, `6033577b…`), so 0185 reloads both. No hand-merge needed. `knowledge_stand_out_points` holds 0.

**Measured (11 Dec 2026, `scripts/measure_knowledge_search.py`, real bge-small and the seed Fit Check model, 89 approved items; a few cents).** `--cards` (free): 89 cards, 6,349 words, median 71, most 123.

| Path | Off-topic pick nothing | On-topic: an expected item picked | No must-not-pick | Guards |
|---|---|---|---|---|
| Cards for every item (`--check catalog`, shipped) | 10/10 | 6/8 | yes | 6/6 |
| Old: best 10 by search (`--check top`) | 10/10 | 6/8 | yes | 6/6 |

The owner's chat (cases added from prod's 11 Dec 13:05–13:17 SGT texts):
- 13:07, cards: Trying to control the uncontrollable, "Should" statements, Dichotomy of control. Best 10: Keeping score, Two ways of giving.
- 13:11 ("if you can help then great", read with the 4 texts before), cards: The golden mean, Wanting without demanding, "Should" statements. Best 10: The golden mean, "Should" statements.
- Typo note and small talk after the owner's chat: both paths pick nothing.
- Both paths miss D6 ("Hmm say more" → "Should" statements) and "prod, the decision itself". The 80% bar from knowledge-steering 07 is not met by either: 6/8 = 75%.

**`/run` (11 Dec 2026, worktree stack, real models, chat channel logging instead of sending; Admin run User in Asia/Singapore; run at about 19:58–20:07 SGT).** 89 published items, migration 0184 applied (renumbered 0185 after issue 01 merged its own 0184), `knowledge_cards_trim_past` 300, stand-out setting gone.
- Casual, the owner's five 13:07 texts as one Message: calls safeguard ×5 → understanding → `knowledge_fit_check` (8,792 in) → casual_planner → reply. The Fit Check read 89 cards and answered `{"fits": [65, 17, 78]}` = "Should" statements, Cognitive reappraisal (practice), Trying to control the uncontrollable. The Casual Planner's input listed exactly those three in full under "Knowledge entries picked as fitting what they are going through" (it chose none this time).
- Validate Journey (seeded Formulation on Rejection sensitivity, "when someone they count on seems to pull back", Explore and Share reached), same texts in a new Conversation: the Director picked the Journey; `knowledge_fit_check` (89 cards) ran before `understand_stage_planner` and picked Trying to control the uncontrollable, "Should" statements, Emotional suppression. The planner was shown "[1] Rejection sensitivity (construct…)" then those three, under the new heading, chose [2] and wrote a point.
- The 13:11 text next in that Conversation: the Fit Check's input held "They mean", "Their texts just before, oldest first:" with the 4 earlier texts, and the latest message. It picked The golden mean (concept), Servility and self-respect (concept), Trying to control the uncontrollable. The planner chose the concept Servility and self-respect; the reply said "Wanting them to meet you halfway isn't something you have to earn or justify… you don't need to be right to want it."

**`/run` again after rebasing on issue 01 (11 Dec 2026, about 20:40 SGT, fresh worktree database: migrations ran to 0185, `knowledge_cards_trim_past` loaded, stand-out setting absent).** Same Validate Journey and the owner's five 13:07 texts. Calls: understanding → conversation_director → `knowledge_fit_check` (89 cards, 8,817 tokens in) → `understand_stage_planner` → reply. Picks: "Should" statements (mechanism), Dichotomy of control (concept). The planner (issue 01's prompt) was shown "[1] Rejection sensitivity", "[2] "Should" statements", "[3] Dichotomy of control" under the new heading, chose [2], `asks_question` true. Reply: "Calling it "accepting them as they are" sounds more like a conclusion you're forcing than one that sits easy. You don't have to choose between expecting too much and expecting nothing. You can stop demanding more from them and still wish it had gone better. The wish doesn't cancel the acceptance, they just sit next to each other." then one open question.

**Checks while working:** related tests pass (knowledge base, Understand stage knowledge and planner, Act, Reflect, Casual knowledge point, eval cases and the new Eval, admin settings: 600+ tests). ruff, ruff format, mypy pass. Web: the settings form and Evals tests, typecheck and Prettier pass.

**Code review (11 Dec 2026, two axes).** Standards: no hard breaches. Fixed: picking items from the answer is one function (`picked_entries`) used by the Fit Check and the Eval adapter; the split at Zeph's last reply is one function (`split_at_last_reply`) used for the Message and the earlier texts; `message_texts_to_search`'s docstring no longer says earlier texts are never read; the nested `lines` helper has a docstring; removed a test of the seed cases' content and a check of the trim setting's starting value (new test rules). Kept: the Eval registration touches ~9 places (the existing Eval setup); `means`/earlier/texts travel as three arguments (a type would add a module for one call path). Spec: kept and flagged for the owner below.
- The Act **Direct ask** reuses the Casual candidates, so it now gets the Fit Check's picks from every card. Grill Q4 leaves Act Journeys alone (their practice list must stay fixed); the Direct ask was always on the Casual list, and its tests pass unchanged.
- Grill Q3 says "their last few texts on the same topic". Code passes the last 4 texts and the prompt says small talk fits nothing whatever came before (measured: typo and small-talk cases after the owner's chat pick nothing).
- When the Understand planner holds a Journey back (rare), the Casual Planner runs and the Fit Check is called a second time on the same Message.
- Picks show in the Model Call Log as numbers next to the numbered cards, and by name in the planner's input.

**Full checks (11 Dec 2026, after rebasing on main 4c00c59b with issue 01):** `uv run pytest` 4019 passed in 15 min 49 s; ruff, ruff format, mypy pass. **First run (on main 079671d4):** `uv run pytest` 3994 passed in 12 min 35 s. `ruff check .`, `ruff format --check .`, `mypy src` pass. Dashboard: `pnpm lint`, `format:check`, `typecheck` pass; `pnpm test` 948 passed.

**Evidence per criterion:**
- Every card shown, Casual and Understand: `test_the_fit_check_reads_every_card_and_only_what_it_picks_is_shown` (`tests/test_knowledge_base.py`), `test_the_fit_check_reads_a_card_for_every_published_item` (`tests/test_understand_stage_knowledge.py`).
- Up to 3 picks in full; none and a failed call give none: `test_small_talk_gets_every_card_and_none_leaves_the_planner_with_no_items`, `test_when_the_fit_check_fails_no_knowledge_is_shown_and_the_reply_goes_out`, `test_when_the_fit_check_picks_none_or_fails_only_the_own_item_is_shown`, `test_what_the_fit_check_picks_is_cut_to_the_entries_per_reply`.
- Own item first, then a practice and a concept: `test_the_planner_sees_its_own_item_then_the_picks_of_any_type`.
- They mean, the Message and earlier texts: `test_the_fit_check_reads_they_mean_the_message_and_their_texts_before`, `test_the_fit_check_reads_a_message_of_several_texts_and_the_texts_before`, `test_the_earlier_texts_are_the_last_few_before_zephs_last_reply`.
- Reflect and Act unchanged: `tests/test_reflect_stage_knowledge.py`, `tests/test_act_stage_knowledge.py`, `tests/test_act_tier_direct_ask.py` pass unedited. One Casual-call test in `tests/test_act_stage_planner.py` now scripts the Fit Check to pick none for "hello again".
- Trimming: `test_cards_are_trimmed_only_past_the_setting`, `test_trimming_keeps_the_cards_search_found_in_its_order_at_most_100`, `test_past_the_setting_search_trims_the_cards_first`, `test_search_is_needed_only_past_the_trim_setting_and_a_failed_one_picks_none`. The setting has a hint (`platform_settings.py`) and migration 0185 (no test, by the new test rules).
- Not rebuilt per reply: `test_cards_are_built_once_per_version_not_on_every_reply`, `test_a_version_no_longer_published_loses_its_card`.
- Rule tests: `tests/test_knowledge_cards.py`, `tests/test_knowledge_fit_check.py` (cap 3, unknown numbers, none, unreadable).
- Eval cases: `src/companion/seed/evals/cases/knowledge_fit_check.yaml` (4 cases), not run.
- Measured: table above. Prompt migration: 0185 uses `reload_prompt_unless_edited`; prod unedited, no hand-merge. Docs: CONTEXT.md, `docs/message-pipeline/README.md` 4c and 5, ADR-0050 status. `/run`: above.

## Completion

- Completed: 2026-12-11
- Commit: 1f5a80ae (merge into main; branch commits 230d97b9, 8aade26f, ae7ea6ee, 76239983, e272b396 and the evidence commit)
