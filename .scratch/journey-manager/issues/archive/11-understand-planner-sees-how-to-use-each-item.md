# 11 — The Understand Stage Planner sees how to use each item

Status: completed
Type: feature
Track: A
Blocked by: 05, 08
Grill: Q10, Q11, Q12
PRD stories: 61, 62, 63, 64

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **The planner's knowledge entries** (`format_knowledge_for_planner`, or an Understand-only variant so Casual is unchanged) add `indicators` ("Everyday signs"), `components` ("Its parts"), the whole `explanation` ("More about it"), `examples` (by Move: User, good, bad, why) and `look_alike_questions` (with what each tells apart from). Fields an item doesn't have yet are left out.
- **Prompt lines** (Track A owns the planner prompt): the examples show the shape of a Move with this idea, not the words to copy; check the User's words against the everyday signs, and when two ideas could fit, ask a look-alike question in their own terms before running with one. Reload with `reload_prompt_unless_edited`; hand-merge steps for prod's Admin-edited prompt in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- The reply still gets only the planner's point and the "never say" lines (ADR-0047).

## Acceptance criteria

- [x] The planner is shown an item's indicators, components, explanation, examples and look-alike questions; an item without examples shows none and still works (World test)
- [x] The Casual Planner's input is unchanged (extend its existing test)
- [x] `/run`: with the calibration items (09) loaded, send a friends-chat message on a Journey; the Model Call Log shows the new fields, and paste Zeph's reply under Comments for the owner

## Comments

### 13 Dec 2026: run evidence, for the owner (worktree stack, real models, times UTC; SGT = UTC+8)

Setup: fresh worktree database (every migration ran on start, this issue's 0196 included; `understand_stage_planner_prompt` reloaded, it has the new lines). Chat channel logging instead of sending (`LOAD_TEST_RUN`, `CHAT_CHANNEL_ADAPTER=load_test`). Every model DeepSeek Flash; `journey_check_model` swapped from Sonnet to DeepSeek Flash in the worktree database only. Issue 09 is not merged, so its six calibration items (Avoidant attachment, Dichotomy of control, Mind-reading, Rejection sensitivity, Self-compassion, "Should" statements) were copied from 09's worktree into the backend container only (not this branch); the start-up loader published them as new versions with 3 examples and 3–4 look-alike questions each. With SQL and the real repositories: an Admin User with a Telegram link, a shared Formulation on Rejection sensitivity (v2) about friends not asking, and its Understand Journey at Explore it together.

Message posted to `/telegram/webhook` at 08:11: "my friends group chat went quiet again. I posted about my new job and nobody even reacted". Calls: safeguard → understanding → Director → Journey check → Fit Check → Understand Stage Planner → reply, no errors.

- **Planner input (Model Call Log):** [1] Rejection sensitivity v2, [2] The loneliness loop, [3] Mind-reading v2, [4] Loneliness. Every item shows "More about it", "Everyday signs" and "Its parts"; [1] and [3] also show "Examples (the shape of a Move with this idea, not words to copy)" and "Look-alike questions". [2] and [4] have no examples yet and show none; the plan still came back fine.
- **Reply input:** only the planner's point and the "Never say" lines; no example, look-alike question, sign or explanation in it.
- **Plan:** Explain + Get curious, built on [1]. Its point: "Say that when part of you is already braced for a no, a silence like that can land as proof they're not interested, so the hurt comes fast — it might mean that, or it might not — and what he expected before he posted is worth looking at."

Zeph's reply:

> Aw man. That stings — you put actual good news out there and got nothing back.
>
> I think part of why it lands so hard is that you were probably a little braced for it. Like some corner of you was half expecting a flat response, so the silence didn't read as "chat's dead" — it read as an answer. And maybe it is one, or maybe everyone's just buried in their own Sunday. Hard to tell from the outside, both are possible.
>
> What were you hoping they'd do when you hit send? And honestly — what were you expecting?

**Worth your eye:** the plan's point is close to the wording of Rejection sensitivity's first example ("When part of you is already braced for a no, a silence like that can land as proof, so the hurt comes fast. It might mean that, or it might mean something else. What did you expect her to say before you sent it?"). The reply rephrased it in Zeph's own voice, but the planner leaned on the example's words, which is the copying risk Q11 named. Issue 07's replay is the place to see how often it happens; if it does, the examples could be made more varied (09/10) or the prompt line made firmer. The planner also called the User "he" with no reason to; that's the model, not this change.

**Re-check after the rebase onto issue 09 (08:28–08:36 UTC, 16:28–16:36 SGT).** Rebuilt the worktree backend on the rebased branch. The six calibration items on main are exactly the ones the run above used (each item's example Moves match the published v2 rows), so the run above already used the merged data. After the review fix (the look-alike line holds only when Get curious is one of the state's Moves), the final prompt text was loaded into the worktree database and two more messages sent:

- Run Tester, same Journey: "honestly I was hoping someone would say congrats. I guess I always expect them to not care. it is the same with my family tbh". The Journey check moved it to Aware, so code wrote the summary and no planner was called (as designed).
- Run Tester B, a new Journey on the same item, not yet shared: "my friends group chat went quiet again. I posted about my new job and nobody even reacted. they obviously think I am boring". The Journey check moved it to Share; the planner was offered only Synthesise and planned the permission ask, with no look-alike question (it may not ask one at Share). Its input showed [1] Rejection sensitivity and [2] Mind-reading with examples and look-alike questions, and [3] The loneliness loop and [4] Emotional reasoning without them. The reply input had none of the new fields. Zeph:

> That stings. You finally have something good to tell them and it just... lands in silence. Ugh.
>
> And "they obviously think I'm boring" — that's a pretty big jump from no reactions on one message, no? I've noticed a thing or two about how this plays out with that group chat for you. Want to hear what I think?

### Decisions

- **A separate Understand formatter, not a flag.** `format_knowledge_for_understand_planner` is the shared `format_knowledge_for_planner` entry plus `describe_how_to_use`; only `core/understand_planner.py` calls it, so Casual, Reflect and Act can't pick the fields up by accident. The new fields aren't added to the Tier field gate (`KnowledgeField`): they are about how the planner uses an item, not what a Tier may get, and every Tier may know anything (ADR-0050).
- **The look-alike line holds only when Get curious is offered** (review): Share offers only Synthesise and Aware only Conclude, so at those states the planner builds on neither idea until it is clear.
- `KnowledgeEntry` gains `indicators` and `components` (`KnowledgeComponent`), read in the one shared query, so every reader has them; only the Understand Stage Planner shows them.

## Completion

- Completed: 2026-12-13
- Evidence per criterion:
  - Planner shows the fields, an item without examples shows none and still works: `test_the_planner_sees_how_to_use_each_item_and_the_reply_does_not` (`tests/test_understand_stage_knowledge.py`; red before the change, green after; also checks the reply input has none of them); live 08:11 and 08:35 planner calls, where items with no examples showed none and the plan came back fine.
  - Casual input unchanged: `test_a_seeded_idea_is_offered_and_the_chosen_entry_reaches_the_reply` (`tests/test_knowledge_base.py`) extended; it goes red when the Casual Planner is switched to the Understand formatter (checked, then reverted).
  - `/run`: Comments above, with Zeph's replies for the owner, on the calibration items now on main.
- Docs: `docs/message-pipeline/README.md` (How to use each item), `CONTEXT.md` (Knowledge Version), ADR-0051 status line, `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (0196 hand-merge steps).
- Checks: ruff, ruff format and mypy pass; full backend suite 3789 passed (14m56s) after the rebase onto issue 09. No Dashboard changes.
- For the owner: the planner leaned on one example's wording in the first run (see Comments); issue 07's replay should watch for this.
- Commit: 9dcc631b (merge into main; branch commits 3e8b4ac3, b73a7a2c, c086fd7f, 2e7fa195)
