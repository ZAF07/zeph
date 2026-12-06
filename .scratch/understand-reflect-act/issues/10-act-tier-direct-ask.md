# 10 — An Act Tier User asks for help directly

Status: in-progress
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

- [ ] An Act User with no Formulation asking for help gets the "no Formulation" lines in the Reply Plan input; an Understand User asking the same doesn't (test)
- [ ] "Start now" stores an Observation at once and a Formulation tied to it with no Pattern, Exploring, linking only a construct or mechanism; recognised is not set (webhook test)
- [ ] None fits: no Formulation; the reply input says to say so and offer practices (test)
- [ ] "Another time, Saturday morning" stores a Follow-up that 08 sends (test)
- [ ] "Practices now" starts an Act Journey at pick a practice (test; or Comments explaining the wait for 09)
- [ ] `/run`: as an Act User, ask "what can I do about always saying yes to everyone?", choose start now, and the database shows the Observation and an Exploring Formulation linked to a construct or mechanism; the reply shares it
- [ ] All checks pass (paste output)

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
