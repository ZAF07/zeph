# 02 — The Fit Check reads every Knowledge card

Status: ready-for-agent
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

- [ ] The Fit Check is shown a card for every published item, for a Casual reply and for an Understand reply (World tests)
- [ ] Its answer of up to 3 items reaches the planner in full; "none" and a failed call leave the planner with no picked items (tests)
- [ ] The Understand planner is shown the Formulation's own item first, then the picked items, of any type (World test with a concept and a practice picked)
- [ ] The text the Fit Check reads holds "They mean", the current Message and the last few User texts (test)
- [ ] Reflect and Act are shown the same knowledge as before (their existing tests pass unchanged)
- [ ] Past the setting, cards are trimmed to the best 100 by search; below it, none are trimmed (rule test); the setting has a hint and a migration with its own test
- [ ] Cards are not rebuilt on every reply (test)
- [ ] Rule tests (seam 2): building a card; reading the answer (cap 3, unknown numbers, none)
- [ ] Fit Check Eval cases: the owner's chat (11 Dec 2026, 13:07 and 13:11 SGT) should pick from Dichotomy of control, Musts to preferences, Should statements, Keeping score; "the 'i' was just a typo" and small talk pick none (not run; ask the owner)
- [ ] Before shipping, measure free and offline with the real embedder and model as knowledge-steering issue 07 did (its measuring script): the on-topic and small-talk cases; numbers in Comments
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps if prod's copies are edited
- [ ] CONTEXT.md **Knowledge Fit Check** and **Knowledge Item** notes updated; `docs/message-pipeline/README.md` steps 4c and 5 updated
- [ ] `/run`: with the real knowledge loaded, send the owner's 13:07 text in Casual and on a Validate Journey; show the Fit Check's picks and the planner's input in the Model Call Log; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately
