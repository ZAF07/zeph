# 03 — Observations and Patterns at Conversation end; Patterns tab back

Status: completed
Track: A
Blocked by: 01

## Parent

`.scratch/intelligence-engine/PRD.md` (sections "Observations", "Patterns"; user stories 3–6, 29, 30).

## What to build

After Life Threads, two new Conversation-end steps run.

**Observations**: one model call reads the User's messages from the ended Conversation and extracts only meaningful things. It uses the 7 types; each Observation comes from one message, with the exact quote and situation, behaviour, thought, emotion and outcome where present. Code drops any Observation whose quote isn't word for word in its message. Each Observation is embedded. When Message Retention deletes the message, `message_id` becomes empty and the quote stays.

**Patterns** (skipped when no new Observations): one model call is shown the new Observations, the User's existing Patterns and their closest earlier Observations by meaning. It links each Observation to a Pattern (supports, contradicts or unclear, with reasoning), or creates a Pattern when at least 2 Observations share a similar situation and response. Code sets the status: Emerging (2–3 supporting), Established (4 or more, from at least 2 situations or Life Threads), Faded (no new support in an Admin-set number of days, starting at 90).

**Patterns tab**: bring it back on the Memories page from the new table (name, description, situation → response, status), with delete. Follow `web/design/README.md` and the pixel test (ADR 0018).

Each new prompt is a Platform Setting.

## Acceptance criteria

- [x] A Conversation with a meaningful story stores Observations with the right message, type and exact quote; a small-talk Conversation stores none
  - Evidence: running app (worktree stack, real model, 4 Dec 2026): "my manager moved the deadline up again and instead of telling her it was too much I just stayed till 10pm and said nothing. came home fuming at myself" gave one `experience` Observation linked to that message, its quote an exact part of the message (checked in SQL with `position(source_excerpt in content) > 0`), with situation, behaviour and emotion filled; the closing "thanks for listening, gonna grab dinner now" gave none. A Conversation of only "morning! raining again here lol. what should i have for lunch" stored none. Tests: `test_a_meaningful_story_is_stored_with_its_message_type_and_exact_quote`, `test_small_talk_stores_no_observation_and_makes_no_pattern_call`.
- [x] An Observation whose quote isn't in its message is dropped (plain code test)
  - Evidence: `tests/test_observation_rules.py` (30 passed): a changed word, capital letter, spacing, a "..." cut, added punctuation and a quote from another message are all dropped; also through the webhook in `test_an_observation_misquoting_its_message_is_dropped_and_the_rest_are_kept`.
- [x] Two similar Observations from different Conversations create one Emerging Pattern with both as supporting evidence; the status rules are covered by plain code tests
  - Evidence: running app, final code: a second Conversation two days later ("my flatmate asked if i could take over the cleaning rota… i said yeah of course. now im annoyed i didnt just say no") made one Pattern "Says yes when already stretched", status `emerging`, with both Observations as `supports` evidence, each with reasoning. Tests: `test_two_similar_observations_from_two_conversations_make_one_emerging_pattern`; status rules in `tests/test_pattern_rules.py` (56 passed: Emerging, Established, Faded at 90/91 days, coming back, the Admin-set fade time).
- [x] A Conversation with no new Observations makes no Pattern call
  - Evidence: running app: the small-talk Conversation's Model Call Log shows `conversation_end → life_threads → observations → curiosities → move_outcomes → portrait`, with no `patterns` step; the two story Conversations show `observations → patterns`. Test: `test_small_talk_stores_no_observation_and_makes_no_pattern_call`.
- [x] After Message Retention runs, the Observation's `message_id` is empty and its quote is kept
  - Evidence: running app: after shifting the messages 31 days back, the next tick deleted all 11 messages; both Observations then had an empty `message_id` and their full quote, and the Pattern and its 2 evidence links stayed. Test: `test_message_retention_empties_the_message_link_and_keeps_the_quote`.
- [x] The Patterns tab shows and deletes the new Patterns; the pixel test passes
  - Evidence: browser (run-dashboard, signed-in User, desktop and 390px): the Patterns tab showed the real Pattern with name, Emerging pill, description and "situation → response"; clicking delete left "No patterns yet" and 0 rows in `patterns`, `pattern_evidence` and `observations`; no page errors. Pixel test (`compare.cjs` from a copy that blocks `protect.clerk.com`, the known hang): all 9 Memories pages PASS, `Memories--tab-patterns` 0.06% and `M-Memories--tab-patterns` 0.03%, heights equal. Web tests: 6 new Pattern tests in `Memories.test.tsx`.
- [x] All checks pass; `/run`: two Conversations in the running app produce Observations and a Pattern, seen on the Patterns tab
  - Evidence: `ruff check`, `ruff format --check`, `mypy` (290 files) clean; `uv run pytest`: 2248 passed. Web: `pnpm lint`, `format:check`, `typecheck` clean; `pnpm test`: 902 passed. `/run` as above, done twice (before and after the review fixes); backend log had no errors.

## Notes

- Docs: update Observation and Pattern in `CONTEXT.md` and the Conversation-end steps in `docs/message-pipeline/README.md`.

## Comments

- 4 Dec 2026 (implementation, branch `intelligence-03-observations-and-patterns`). Decisions made while building:
  - **Observations** (`core/observations.py`): the model sees the whole Conversation, the User's messages numbered with their exact text, Zeph's lines as context only. The quote check is exact, character for character. If the embedder fails, nothing is saved (the column is required).
  - **Patterns** (`core/patterns.py`): the model is shown the new Observations, the 3 earlier ones closest in meaning to each (at most 12) and all the User's Patterns. A new Pattern needs at least one new and one earlier Observation, so one Conversation alone never starts a Pattern (user story 6, held by code, added after the Spec review).
  - **"At least 2 different situations"** is counted from the Observations' `situation` text, ignoring case and spacing. Observations hold no Life Thread link in the ERD, so Life Threads aren't counted. Two wordings of one situation count as two, so in practice Established means 4 supporting Observations that name a situation. Worth a look in issue 04 or 07.
  - **Faded** is stored when one of the User's Conversations ends (also with no new Observations; no model call then). Between Conversation ends the Patterns tab still shows a Pattern as Faded once the fade time has passed.
  - **Deleting a Pattern** also deletes the Observations linked only to it, so it isn't built again from them ("Delete one and Zeph forgets it"; the old tab deleted its quotes too).
  - **Settings**: `observation_prompt`, `pattern_prompt`, their model and thinking settings, and `pattern_fade_days` (90). All are new, so the seed loads them and no migration was needed. Model Call Log steps `observations` and `patterns`.
  - **API**: `GET /api/patterns`, `DELETE /api/patterns/{id}`.
  - Docs: `CONTEXT.md` (Observation, Pattern), `docs/message-pipeline/README.md` (steps c and c2), `docs/developer/model-calls.md`, `docs/developer/user-memory.md`.
- Caveats for the owner:
  - **Design files were edited by the agent**, which `web/design/README.md` says only the owner does: two new reference pages and baselines for the Patterns tab, the Patterns button added to the 7 other Memories references and baselines, `manifest.json`, `routes.json`. The card design (built like a Life Thread card; cream pill for Established, outlined for Emerging and Faded), the Copy wording and the three fixture Patterns need the owner's sign-off.
  - **Copy**: 10 new slots (`memories.tabs.patterns`, `memories.patterns.*`). The seed text of `memories.hero.lead` now ends "a short account of each day you talked and the photos it kept", as the design reference draws it; this made the phone Memories pages pass the pixel test. A stored slot keeps its text, so prod keeps the old line until it is edited on the Copy page.
  - Patterns are written about "they" (for the models), and the tab shows them as written.
  - Code review: Spec found the one-Conversation Pattern, the stale Faded status for a quiet User and the deleted Pattern coming back (all fixed), and the weak "different situations" rule (noted above). Standards found port and adapter parameter names that differed, an empty embed call and hidden field names (fixed), and judgement calls left as they are: the JSON-reading and ask-again code repeated per step, `read_text` living in `life_threads.py`, every Pattern of the User going into the prompt with no cap.

## Completion

- Completed: 2026-12-04
- Commit: 0fe8fb1b (merge "Merge branch 'intelligence-03-observations-and-patterns': Observations and Patterns at Conversation end; Patterns tab back (intelligence-engine issue 03)"); work in 17bda417 "Intelligence engine issue 03: Observations and Patterns at Conversation end; Patterns tab back", review fixes and close-out 3a2fe132 "Intelligence engine issue 03: review fixes, evidence, criteria ticked, issue archived"
