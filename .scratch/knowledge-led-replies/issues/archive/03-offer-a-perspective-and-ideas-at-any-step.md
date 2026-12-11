# 03 — Offer a perspective, and ideas said at any step

Status: completed
Type: feature
Track: A
Blocked by: 01
Grill: Q5, Q7
PRD stories: 2, 3, 6–10, 14–18, 33

## Parent

`.scratch/knowledge-led-replies/PRD.md`

## What to build

Zeph may say what an idea means for the User's situation, plainly, at any Understand step. Only its own possible reason about them waits for permission. And it gets a Move that names this.

- **The guard narrows (code).** Today every Knowledge Point is kept out of the reply at Explore and on Share's "want to hear my theory?" reply. Now only the Formulation itself, and a point drawn from the Formulation's own item, are held back until Share's permission is given. A point from any other item may reach the reply at every step, Explore included. The plan's chosen items say which item a point draws on; a plan that chooses the Formulation's own item together with another is held back.
- **Say the substance (prompt, the Understand Stage Planner's).** One idea per reply, in a line or two, in their words, never mid-story. Zeph names the idea or its school only when the User asks where it comes from or asks to learn more (the existing "point names idea" flag and claims). A practice explains only: "wanting something and demanding it are different things" yes; "try rewriting your musts as preferences this week" no (that is Act).
- **Overwhelmed** still drops the point; **Hurting** keeps it.
- **New Move "Offer a perspective".** When it fits: they are working something out, and a fitting idea would let them see it from another side. How to do it: say what the idea means for their situation in a line or two, in their words, as a way of looking at it, not a verdict; no jargon; leave it with them. It does not ask a question.
- **Offered to** the Understand Stage Planner (the Admin setting of its Moves) and the Casual Planner (through the Needs that allow it; rule it out only where Reframe is ruled out).
- **Mirror tightened.** Its wording gains: repeating their words back is not a Mirror.
- **Migration** adds the Move, edits Mirror and adds the Move to the Understand Moves setting, keeping an Admin's edits to each (prod's Moves and settings may be edited; check read-only). Move Outcomes track it like any other Move.

Target (owner, Q5):

> User: "I shouldn't be setting expectations on them. Gotta let them be who they are."
> Zeph: "Letting them be who they are doesn't mean you have to stop wanting friends who show up. You can drop the expectation and keep the wish."

## Acceptance criteria

- [x] At Explore, a point from an item other than the Formulation's own reaches the reply's Brief (World test)
- [x] At Explore and on Share's ask, a point from the Formulation's own item, alone or with another, does not (tests)
- [x] Rule tests (seam 2): which points are held back, by step, by item and after a revise
- [x] Overwhelmed drops the point; Hurting keeps it (tests)
- [x] The Move exists after the migration, with the wording above; Mirror has the new line; an Admin's edited Mirror or Moves setting is kept (migration test)
- [x] Offer a perspective is offered to the Understand and Casual planners, saved on the plan and gets a Move Outcome at Conversation end (World test)
- [x] The planner prompt has the "say the substance" rules and the practice-explains-only examples
- [x] Eval cases: a point that explains passes; one that gives a thing to do in Understand fails; one that names the school unasked fails (not run; ask the owner)
- [x] Prompt migration uses `reload_prompt_unless_edited`; hand-merge steps for prod's edited Understand Stage Planner prompt, and for prod's Moves, in Comments and the prompt edits guide
- [x] CONTEXT.md **Move** and **Knowledge Point** updated; `docs/message-pipeline/README.md` step 4c updated; ADR-0047 status line notes ADR-0050
- [x] `/run`: on an Explore Journey with a fake User, send "I shouldn't be setting expectations on them. Gotta let them be who they are."; the reply says what an idea means for them, names no school and reveals no possible reason; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/knowledge-led-replies/issues/01-understand-stage-planner-guides.md`

## Comments

### Decisions taken while building (11 Dec 2026)

- **The rule is pure code:** `may_voice_the_point` in `core/understand_planner.py`. A plan choosing the Formulation's own item (`formulation.knowledge_version_id`), alone or with another, follows `says_the_reason` (held at Explore and on Share's ask, said from the sharing reply on). Any other item's point goes through at every step. No point right after a revise (that reply only names what didn't fit), and none while Overwhelmed. `may_say_the_reason` still guards the possible reason and the Read.
- **Overwhelmed:** the Director already goes Casual with no call when the Understanding says Overwhelmed, so the Understand planner never runs then. The rule's Overwhelmed check is a second guard (rule test); the World test shows no planner call and no point. Hurting keeps the point (World test).
- **Brief notes:** the Explore note no longer says "only ask about their life" and the Share-ask note no longer says "only ask", so a point can sit beside them. Both still forbid saying or hinting at the possible reason.
- **Move Outcomes read Stage Plans too.** Before, only Casual Plans' Moves were judged, so a Move made on a Journey (where Offer a perspective is mostly made) never got a Move Outcome. `planned_replies` in `core/move_outcomes.py` merges both, oldest first; the keeper reads a Stage Plan line as "Journey step Explore; lead Offer a perspective; mood …". Needed for the criterion "gets a Move Outcome at Conversation end" on the Understand path.
- **Casual Planner:** no prompt change. It sees every Move with "when it fits" and which Needs allow each; the new Move is ruled out wherever Reframe is (seed: Be heard, Get it done, Ask more, Just chatting; prod: Ask more, Be heard).
- **Understand Moves setting:** the migration appends the Move to the stored list unless it is already there (ignoring case), so an Admin's own list keeps its names. Mirror changes only where it still equals the old seed. An existing Move with that name (any case) is left alone.
- **Eval cases:** the Understand eval shows the planner no Knowledge, so the three new cases check the step aim (which the prompt says must say the same as the point) with the existing `aim_has_one_of` / `aim_lacks`. Not run.
- **Migration test** added (the Move, its rule-outs, Mirror, the setting, the prompt; and that an Admin's Mirror, list, Move and prompt are kept), as the criterion asks.

### /run evidence (11 Dec 2026, 20:55–21:05 SGT, Asia/Singapore; worktree stack on 8010)

Setup: backend with only the chat channel swapped for the logging one (`LOAD_TEST_RUN=true`, `CHAT_CHANNEL_ADAPTER=load_test`, no webhook). Fresh database with this migration (numbered 0185 then, 0186 after the rebase): Offer a perspective is last in Moves; `understand_stage_moves` = Get curious, Mirror, Reframe, Offer a perspective. Models set as prod (read-only check): Understanding, Director, Step Check on Claude Haiku 5.5; Understand Stage Planner, Casual Planner and reply on Claude Sonnet 5.5. A fake User "Sam" (Asia/Singapore) on an Explore Journey "when someone they count on seems to pull back" (Rejection sensitivity; hypothesis "…they may read it as not being wanted, and protect themselves by expecting less"). Texts posted to the webhook:

1. "I shouldn't be setting expectations on them. Gotta let them be who they are." (cold, no context) → Get curious, no item: "That sounds like you're making peace with something… What's been on your mind about them lately?"
2. "My friends in Singapore. I threw a housewarming, put in all the effort, and barely anyone reached out after…" → Mirror, no question: "…You can accept how they are and still feel let down. Both can be true."
3. "Yeah. But I shouldn't be setting expectations on them. Gotta let them be who they are." → Get curious, one question (it ended "Easy, or a bit flat?", an either/or: issue 01's prompt territory, noted for issue 05).
4. "It's fine when we meet. I still want closer friends, I've just stopped expecting them to reach out." → **lead Move Offer a perspective**, no question. Reply: "You can stop expecting the messages and still want people who feel closer. Those two don't cancel each other out. And I think that second part is the real thing. You haven't given up wanting closer friends. What you've given up is waiting by the phone for them to make the first move." **Says what an idea means for them, names no school, reveals nothing of the possible reason** ("not being wanted" never said).
5. "…they should reach out sometimes. Friends ought to make an effort, it's only fair." → planner was shown "Should" statements and chose not to use it ("don't turn the 'should' into a thinking error"); answered first, no theory.

What the planner was shown (Model Call Log content): the Formulation's own item plus 2 mechanisms (Safety behaviours, Emotional reasoning on turn 4; "Should" statements on turn 5). The Moves list showed "Offer a perspective: They are working something out…" and Mirror with "Repeating their words back is not a Mirror." No turn chose a non-own item, so a point from another item reaching the reply live wasn't seen; that path is covered by the World tests (`test_at_explore_a_point_from_another_item_reaches_the_reply`, the Share-ask test). The wider items that fit this chat (Musts to preferences, Dichotomy of control) come with issue 02's Fit Check.

Conversation end (times moved back an hour instead of waiting): the Move Outcome step ran and kept 3 outcomes from the **Stage Plans**: Get curious (helped), Mirror (mixed), **Offer a perspective (helped**: "The distinction between wanting closeness and waiting by the phone landed as 'true'…"). Before this issue no Move Outcome call would have run (no Casual Plans in that chat).

### Code review (11 Dec 2026)

Standards: no hard violations. Fixed: `may_voice_the_point`'s docstring says the Overwhelmed check is a second guard (the Director already goes Casual with no call then). Kept: the one-line docstrings on test helpers match the other migration tests; `run`/`store_list` are small local helpers (other migration test files are being folded into `tests.migration_helpers` by another agent, so no import from them); five parameters on the rule are its whole input.

Spec: fixed the two weak Eval cases (the Explore case no longer passes on "expectation", a word in the User's own text; the no-school case now also needs the aim to say what is theirs to do). Noted for the owner:
- **Move Outcomes now read every Stage Plan** (Understand, Reflect and Act), not only Understand ones, so Moves on any Journey are judged like Casual ones. Wider than the issue's words ("Move Outcomes track it like any other Move"), but a Move made on a Journey was never judged before. Easy to narrow to Understand if wanted.
- **A point from another item may now reach the reply at Explore, even one close to the possible reason's own engine** (e.g. a "safety behaviours" item next to "protect themselves by expecting less"). Grill Q5 allows it; the Explore note and the prompt still forbid saying or hinting at the possible reason. Worth watching in issue 05's replay.

### Hand-merge steps for prod's edited prompt and Moves

0186 changes `understand_stage_planner_prompt` again (knowledge-led-replies issue 03, ADR-0050). It reloads only if you never edited it. It also changes Moves and the Understand Moves setting, which need nothing from you.

Checked read-only on 11 Dec 2026 (20:45 SGT, Asia/Singapore): prod is at 0183, its prompt is your own rewrite (hash `0a5efc67…`), so 0186 keeps it, as 0184 does. Do 0184's steps first; these steps match the text as it is after them. Merge by hand after the deploy, in Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Under "1. Explore", after "Never reveal the Formulation during Explore.", add: "It may still say what a fitting idea means for what they just said."
2. Under MOVES AND KNOWLEDGE, replace the bullet "- At Explore, code keeps your point out of the reply, as it does the possible reason: there an idea only shapes what you say or ask about their life." (added by 0184's step 10) with:

   > - The possible reason, and any point drawn from its own item (listed first), wait for Share's yes: code keeps them out of the reply at Explore and on Share's ask, even when another item is chosen with it. A point from any other item may reach the reply at every step, Explore included. So before their yes, make your point with another item, and don't choose the possible reason's own item with it.

3. Replace the bullet "- Use an idea to help them see what is going on. A practice is only ever used to explain … never while they are Overwhelmed." (also from 0184's step 10) with these four bullets:

   > - Say the substance: what the idea means for their situation, plainly, in their words. Name the idea or where it comes from only when they ask where it comes from or ask to learn more.
   > - A practice only ever explains. Yes: "wanting something and demanding it are different things". No: "try rewriting your musts as preferences this week" (that is a thing to do, which belongs to Act).
   > - One idea per reply, in a line or two, never mid-story (let them finish first), never while they are Overwhelmed: code drops the point then. Hurting is no reason to leave it out.
   > - When the reply says what an idea means for them, lead with "Offer a perspective" if it is one of the Moves you may make.

4. Replace the "point_names_idea" bullet with: "- \"point_names_idea\": true when your point names the idea, its theory or its school to them, which is only when they asked; false otherwise."

Code does the rest whatever the prompt says: a point from any item but the possible reason's own reaches the reply at every step, and none while Overwhelmed or right after a revise.

**Moves (nothing to do by hand).** Checked read-only at the same time: prod's Moves still match the seed, `understand_stage_moves` is `["Get curious", "Mirror", "Reframe"]`, and the Needs that rule out Reframe are Ask more and Be heard. So 0186 adds Offer a perspective last (not a question-asking Move), rules it out for Ask more and Be heard, adds "Repeating their words back is not a Mirror." to Mirror's "when it fits", and appends Offer a perspective to `understand_stage_moves`. An edited Mirror would have been kept; an edited Moves list keeps its own names and only gains the new one. To undo either, edit them on the Dashboard (Moves, and Platform Settings → Understand Stage Moves).

### /run again after rebasing onto issue 02 (11 Dec 2026, 21:15–21:22 SGT, Asia/Singapore; fresh database at 0186)

Same setup and models as above, now with issue 02's Knowledge Fit Check. Texts posted to the webhook:

1. "My friends in Singapore barely reach out. I threw a housewarming, put in all the effort, and hardly anyone even messaged after. It's been like that for years." → Get curious, one open question.
2. **"I shouldn't be setting expectations on them. Gotta let them be who they are."** → the planner was shown [1] Rejection sensitivity (the Formulation's own), [2] Trying to control the uncontrollable, [3] Dichotomy of control, [4] "Should" statements. It led with **Offer a perspective**, chose **Dichotomy of control** (not the Formulation's own item), `asks_question` false, with the point "Say that letting friends be who they are doesn't make the hurt wrong or mean the wish for friends who show up has to go. How others show up isn't theirs to decide, but wanting it is fair, and how much they put in and where stays theirs." **At Explore the point reached the Reply Brief** (with the item's "never say" lines and the Explore note "Don't say the possible reason Zeph has in mind, or hint at it. An idea about what they just said, as the aim puts it, is fine."). The reply:

   > Yeah, I get why you'd land there after years of the same. It's a way of not staying stuck in the hurt.
   > But I don't think letting them be who they are means the wish for friends who reach out has to go, or that feeling let down was wrong. Wanting that is pretty fair, especially after the effort you put in. How they show up isn't yours to decide. How much you put in, and who you put it into, still is.

   Says what an idea means for them, in their words; **names no school** (no "Stoic", "dichotomy" or "Epictetus" in the reply; they appear only in the Brief's "never say" lines); **reveals no possible reason** ("not being wanted" never said); no question. This is the owner's target shape (Q5) and close to the PRD's target words.

## Completion

- Completed: 2026-12-11
- Evidence per criterion: Explore point from another item reaches the Brief: `test_at_explore_a_point_from_another_item_reaches_the_reply` (`tests/test_understand_stage_knowledge.py`) and the second /run (Dichotomy of control at Explore). Own item alone or with another held at Explore and on Share's ask: `test_at_explore_a_point_from_the_possible_reasons_own_item_does_not`, `test_on_the_share_ask_only_a_point_from_another_item_reaches_the_reply`. Rule tests by step, item and revise (and Overwhelmed): `tests/test_understand_point_rules.py` (46). Overwhelmed and Hurting: `test_while_overwhelmed_no_point_reaches_the_reply`, `test_while_hurting_the_point_still_reaches_the_reply`. Migration: `tests/test_offer_a_perspective_migration.py` (Move and wording, rule-outs like Reframe, Mirror line, Understand Moves setting, prompt reload; Admin's Mirror, list, Move and prompt kept). Both planners, saved on the plan, Move Outcome: `tests/test_offer_a_perspective.py` and the first /run's Conversation end (Offer a perspective: helped). Prompt rules and practice examples: `understand_stage_planner_prompt` in `src/companion/seed/platform_settings.yaml`. Eval cases: 3 in `src/companion/seed/evals/cases/understand_stage_planner.yaml`, not run (ask the owner). `reload_prompt_unless_edited` in migration 0186; hand-merge steps in Comments and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` ("0186"). Docs: CONTEXT.md **Move** and **Knowledge Point**, message-pipeline README 4c and step e, ADR-0047 and ADR-0050 status lines. /run: Comments, both runs. Checks: ruff, ruff format, mypy pass; full suite after the rebase 4075 passed, 1 failed (`test_the_understand_stage_planner_cases_cover_each_step_and_flag`, which lists every Eval case and needed the 3 new ones; fixed, its file passes 44/44).
- Commit: 5768b980 (merge of branch worktree-offer-a-perspective into main; last branch commit 1f5c438f)
