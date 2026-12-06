# 10 — An Act Tier User asks for help directly

Status: completed
Track: B
Blocked by: 08

## Parent

`../PRD.md`: "Act Tier direct ask"; user stories 16–24. `../GRILL.md`: D2, D3, D4, D24.

## What to build

When an **Act Tier** User asks for help with something ("what can I do about this?"), the Reply Plan is told which case applies and shown that moment's invitation lines (seeded in 06), worded in Zeph's voice:

- **No Formulation on the topic**: Zeph says it can suggest practices now and asks whether they'd also like to explore why first.
- **Open Formulations, none Supported yet**: Zeph says it has noticed something and has its own theories, and asks whether they want to hear them or get practices now.

The User's choice:

- **Start understanding now → a Formulation made at once** (D3, D4):
  - the User's message is kept as an Observation **right then** (exact-quote rule as today), not at Conversation end;
  - code searches **construct and mechanism** knowledge (issue 01's filter); the model writes a Formulation tied to that Observation with **no Pattern**, linking one shown entry, or none;
  - it is **Exploring at once** and said in the same reply (skips the share gate because the User asked);
  - the User's "this is me" does **not** set recognised;
  - none fits: Zeph says so honestly and offers practices.
  - It joins a Pattern later when one forms (leave a note in Comments on how; the Pattern step may simply link it).
- **Another time**: Zeph asks when; the time becomes a Journey Follow-up (08) that starts the journey.
- **Practices now**: starts an Act Journey at "pick a practice" (09's entry point; until 09 is merged, build against the Journey rules from 06 and connect it when 09 lands; note it in Comments). If they also want to understand why, start now or at a time they give, as above.
- With open Formulations and "hear your theories": the strongest open one is shared now (Exploring), as the Share Curiosity would.
- Only for Act Tier Users. Others get today's behaviour plus a generic answer (05's gating), never an upsell.

## Acceptance criteria

- [x] An Act User with no Formulation asking for help gets the "no Formulation" lines in the Reply Plan input; an Understand User asking the same doesn't (test)
  - Tests: `test_act_tier_direct_ask.py::test_an_act_user_asking_for_help_is_shown_the_no_formulation_lines`, `::test_an_understand_user_asking_the_same_is_not_shown_them`, `::test_an_understand_users_act_ask_is_ignored`, `::test_a_struggling_act_user_is_not_shown_them`, `::test_the_first_ask_offers_the_choice_in_the_spirit_of_the_lines`.
  - `/run` (worktree stack, real models, 6 Dec 2026): Act User's 2 Reply Plan inputs both held "you have no possible reason on this topic" and the line "There are a few things I could suggest you try right now"; the Understand User's 1 held neither (`model_calls` content). The Act reply offered the choice ("Want those now? Or would you rather look at why the yes comes so fast…"); the Understand User got a plain helpful answer, no upsell.
- [x] "Start now" stores an Observation at once and a Formulation tied to it with no Pattern, Exploring, linking only a construct or mechanism; recognised is not set (webhook test)
  - Tests: `::test_start_now_keeps_an_observation_and_an_exploring_formulation_at_once` (a close practice is never shown to the call), `::test_this_is_me_before_it_was_told_is_not_read_as_recognised`, `::test_a_link_to_knowledge_not_shown_is_refused`, `::test_words_kept_at_once_count_as_this_conversations_never_earlier`, `::test_at_conversation_end_the_kept_words_never_give_a_second_observation`; rules in `test_act_ask_rules.py`.
- [x] None fits: no Formulation; the reply input says to say so and offer practices (test)
  - Test: `::test_none_fits_makes_no_formulation_and_says_so`.
  - `/run`: with `formulation_knowledge_entries` set to 0 for one try (restored after), the "Formulation made at once" call was shown "Knowledge entries you may link (only these): None." and answered `{"formulation": null}`; no Formulation was stored, the Observation was, and the reply's instructions held "no idea you know fits what they described". The reply model asked questions instead of saying it plainly, so the line was made "part of the plan, not an extra to leave out".
- [x] "Another time, Saturday morning" stores a Follow-up that 08 sends (test)
  - Tests: `::test_another_time_saturday_morning_stores_a_follow_up_that_is_sent`, `::test_saying_yes_to_the_follow_up_makes_the_formulation_from_the_kept_words`, `::test_a_yes_to_the_follow_up_that_fails_keeps_the_understand_journey`, `::test_another_time_said_twice_makes_one_understand_journey`, `::test_another_time_with_a_quote_not_in_their_texts_keeps_nothing`, `::test_home_shows_an_understand_journey_with_what_they_asked_help_with`; `test_direct_ask_journey_rules.py`.
  - `/run`: "I'd like to look at why, but not today. saturday morning, 9am?" → an Understand Journey (step Start understanding in progress, its Observation linked, a Journey ask raised by the User); at Conversation end Journey judging answered `"time": "2026-12-12 09:00"` and the step stored Sat 12 Dec 09:00 Singapore; with that time moved to now, the job sent the Follow-up (`journey_follow_ups.covered` "Understand, step Start understanding"). "yeah let's do it now" then made an Exploring Formulation from the Journey's Observation (people-pleasing, a construct), the reply told it, the step was reached and the Journey ended; no second Observation, no Pattern.
- [x] "Practices now" starts an Act Journey at pick a practice (test; or Comments explaining the wait for 09)
  - Test: `::test_practices_now_starts_an_act_journey_at_pick_a_practice`; rules in `test_direct_ask_journey_rules.py`. Comments ("Notes for later issues") say how 09 connects it.
  - `/run`: "just the practical stuff please, practices now" → the reply gave three practices; an Act Journey with no Formulation: choose a change skipped, pick a practice in progress, the rest pending.
- [x] `/run`: as an Act User, ask "what can I do about always saying yes to everyone?", choose start now, and the database shows the Observation and an Exploring Formulation linked to a construct or mechanism; the reply shares it
  - Worktree stack with the logging chat channel and real models (deepseek-v4.1-flash), 6 Dec 2026. Reply Plan 2's `act_ask`: `understand: "now"`, quote "what can I do about always saying yes to everyone?". Database: an Observation (behaviour, that quote, `message_id` = that message); a Formulation `exploring`, no Pattern, `observation_id` = it, shared, `recognised_at` empty, linked to `people-pleasing` (construct), its Observation as supporting evidence. The "Formulation made at once" call (4.8 s) was shown only constructs and mechanisms (People-pleasing, "Should" statements, Rejection sensitivity, Safety behaviours, Emotional reasoning). The reply said: "A lot of the time saying yes isn't really about the other person — it's that a no feels like it leaves someone unhappy with you… How does that sit with you?"
  - Found and fixed in `/run`: words kept mid-Conversation counted as an earlier Observation, so one Conversation started a Pattern; the Reply Plan sometimes missed the answer to the choice (later Reply Plans now see the choice offered). After the rebase on 07, a fresh database (migration 0147) ran ask → another time → later replies with the Understand step offered, no errors.
- [x] All checks pass (paste output)
  - `uv run pytest`: 2840 passed, 1 failed (`test_reflections_migration`: issue 07's prompt fixture had moved with my migration renumber); fixed, then `test_reflections_migration.py` + `test_act_tier_direct_ask_migration.py`: 9 passed.
  - `uv run ruff check src tests`: All checks passed! · `uv run ruff format --check src tests`: 541 files already formatted · `uv run mypy src`: Success: no issues found in 319 source files.
  - `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`: exit 0, Test Files 134 passed, Tests 926 passed. No page changed (pixel test not needed; Home's new Copy keys aren't in a design reference).

## Notes

- Code pointers: `core/formulations.py` (search and writing), `core/reply_plan.py`, observation-saving code from the Intelligence Engine (Conversation-end Observations step).
- Docs: CONTEXT.md (Formulation: made at once, built), `docs/message-pipeline/README.md`.

## Comments

### Prompts: build on prod's text (owner, 6 Dec 2026)

Before changing any prompt, start from the prompt as it is on prod, plus the changes of the migrations prod hasn't run yet. Prod is at migration 0137 (checked 6 Dec 2026, read-only), so 0138 to 0145 (and anything merged after) haven't run there.

- **Prompts an Admin edited on prod:** `persona`, `persona_outlook`, `response_prompt`, `understanding_prompt`. Copies (read-only, 6 Dec 2026) are in `../prod-prompt-copies/`. The seed differs from them, so change prod's text, not the seed's. A reload migration (`reload_prompt_unless_edited`) keeps prod's edit, so also write hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, with paste spots that exist in prod's text, or bring the seed in line with prod's text first.
- **Prompts on prod still at an old seed:** `reply_plan_prompt` (0139 reloads it), `memory_processing_prompt` and `life_thread_keeping_prompt` (0139), `curiosity_keeping_prompt` (0141). On deploy the unrun migrations reload them, so the current seed (which already has those migrations' changes: Life Map, purpose, Journeys, Follow-ups) is what prod will have. Build on the current seed, and use its hash as the previous seed hash in your migration.
- **Prompts on prod that equal the seed:** all the others. Build on the seed.
- Re-check on the day: `ssh zeph-deploy` read-only, `alembic_version` and each prompt's hash (see the guide, "Before a deploy"). Copy a prompt again if it was edited since.

### "Another time": a new Understand stage (owner, 6 Dec 2026)

08's job only sends a Follow-up for a Journey Step, and there is no Formulation yet when an Act User says "another time". Owner's choice: add a Journey stage `understand` with one step `start understanding` (Act Tier only). Their message is kept as an Observation when they say "another time", linked to the step. 08 sends the Follow-up at their time; if they say yes, the Formulation is made at once from that Observation, told in the reply, and the Journey ends.

### Plan (6 Dec 2026)

- **Reply Plan input**: for an Act Tier User who isn't struggling, a "If they ask you for help" section with the "no Formulation" lines, and, when they have open Formulations not Supported yet (not held back), those theories numbered with the "open Formulations" lines. Shown on every such reply (no Understanding change, since `understanding_prompt` is Admin-edited on prod); the model judges whether the User asked and which case fits the topic.
- **Form field `act_ask`**: `case`, `understand` (`now` / `another_time` / null), `practices_now`, `theory` (number), `quote` (their exact words describing it), `about` (one plain sentence about them), `observation_type`. Code keeps it only for an Act User not struggling. Nothing chosen = offer the choice in this reply, with that case's lines.
- **Start now**: before the reply, code checks the quote is word for word in one of their own texts among the Recent Messages, searches construct and mechanism knowledge (`FORMULATION_KNOWLEDGE_TYPES`) with `about` and the quote, and one new call (`formulation_at_once_prompt`, `_model`, `_thinking`; Model Call Log step `formulation_at_once`) writes the Formulation or null. The reply is told to share it, or to say honestly none fits and offer practices. Only once the reply is sent: the Observation (type and description from `act_ask`, the quote, the message), the Formulation (no Pattern, `observation_id`, Exploring, `shared_at` now, its Observation as supporting evidence) are saved. A dropped reply saves nothing.
- **Another time**: after the reply is sent, the Observation is kept, and an Understand Journey (one step, in progress, goal names the topic, `journeys.observation_id`) is made with a Journey ask raised by the User, so the Journey judging step stores the time they give, and 08 sends the Follow-up then. When they say yes to it, start now uses the Journey's Observation; the step is reached and the Journey ends.
- **Practices now**: the reply suggests practices (everyday knowledge, Act gating); after it is sent an Act Journey with no Formulation is made with "choose a change" skipped and "pick a practice" in progress. Nothing steers it until 09 widens `OFFERED_STEPS`.
- **Hear your theories**: the theory named is shared in the reply; once sent it gets `shared_at` (Exploring), as the Share Curiosity does.
- **Reactions**: a Formulation shared during the Conversation counts as brought up at Conversation end; one made at once there is marked so their earlier "this is me" isn't read as recognised.
- **No duplicate Observation**: at Conversation end, a message that already gave an Observation isn't numbered for the Observation step.
- Journey judging skips ended Journeys.

### Notes for later issues (6 Dec 2026)

- **Waiting for 09 (Act):** "practices now" makes an Act Journey (no Formulation, or the one just made or heard) with "choose a change" skipped and "pick a practice" in progress (`practices_now_journey` in `core/journey_rules.py`). Nothing steers it yet: `OFFERED_STEPS` doesn't include the Act steps. 09 connects it by adding "pick a practice" to `OFFERED_STEPS` with its knowledge (practices that `target` the Formulation's item; with no Formulation, a meaning search over practices, as the PRD says). Until then the reply itself suggests practices from the everyday knowledge found for the message (Act gating), and the Journey counts toward the active limit.
- **Joining a Pattern later:** a Formulation made at once has `observation_id` and no Pattern, so the Formulation step (`list_work`) never updates it. Its Observation is saved with an embedding, so the Pattern step can link it to a Pattern like any earlier Observation. The simplest way to join: in `PatternKeeper`, when a Pattern gets this Observation as supporting evidence, set the Formulation's `pattern_id` to that Pattern (keeping `observation_id`), so it is updated from then on. Not built.
- **Linking none:** the issue says "linking one shown entry, or none"; GRILL D4 and the acceptance criteria say none fits means no Formulation. Built per D4: a Formulation always links one entry; with none, Zeph says so and offers practices.
- **Limits:** if the Reply Plan's quote isn't word for word in their texts, "another time" keeps no Observation and makes no Understand Journey (logged), and "now" tells the reply Zeph wants to think more. An Observation kept at once makes the Intelligence backfill skip that Conversation (`exist_for_conversation`), which only matters for a backfill run later. The made-at-once Formulation skips the Exploring-at-once limit and the open-per-User limit, since the User asked.
- **Struggling:** a struggling Act User isn't shown the direct-ask section (D27: listen first; the issue doesn't say). Their ask gets today's reply.

## Completion

- Completed: 2026-12-06
- Commit: merged to `main` by fast-forward on 6 Dec 2026 and pushed. Code: `c3b62849` (direct ask in the Reply Plan, Formulation made at once, Understand Journey for another time, Act Journey at pick a practice, hear a theory, migration, docs), `2dd94044` (code review fixes), `e8f36522` (fixes found in /run: words kept at once are the Conversation's own Observations, the choice offered is shown to later Reply Plans, none fits is part of the plan), `fceba966` (after rebase on issue 07: migration 0147, Understand steps beside Reflect ones, Home shows an Understand Journey), `275d8443` (07's prompt fixture kept in place). Close-out: `470d12ef` (evidence, criteria ticked, issue archived).
