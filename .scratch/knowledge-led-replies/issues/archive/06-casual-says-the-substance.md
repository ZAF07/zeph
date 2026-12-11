# 06 — Casual replies say the substance of an idea

Status: completed
Type: feature
Track: B
Blocked by: —
Grill: Q2, Q5
PRD stories: 2, 3, 6–8, 13–16

## Parent

`.scratch/knowledge-led-replies/PRD.md`

## What to build

In Casual chat, Zeph says what a fitting idea means for the User's situation, in plain words. Today the Casual Planner keeps Knowledge as a "silent lens" (it only shapes the Read and the next question) and may name an idea when "the fit is strong". Grill Q5 changed both: say the substance plainly, and name the idea only when asked. Issue 03 makes this change for Understand only. This issue makes the same change for Casual, which is most replies.

- **Say the substance (prompt).** The Casual Planner's `knowledge` section replaces "Knowledge is a silent lens by default…" with this: say what the idea means for their situation, in everyday words, in a line or two, as one way of looking at it, not a verdict. Name the idea or its school only when they ask where it comes from or ask to learn more. The "or when the fit is strong" naming rule goes. Keep one idea per reply and never mid-story; "Your Read comes first" stays.
  - Examples in the prompt. Yes: "You can drop the expectation and keep the wish." No (unless they asked): "That's what the Stoics call the dichotomy of control."
- **A practice only explains on the free Tier (prompt and code).** For a User on the Understand (free) Tier, a practice is used only to explain ("wanting something and demanding it are different things"), never offered as a thing to try ("want to try rewriting your musts as preferences this week?"). Offering a practice to try stays for Users whose Tier includes Act (ADR-0050: Tiers limit what Zeph does, not what it knows).
  - The Casual Planner doesn't know the Tier today. Code adds one line to its input saying whether practices may be offered to try. Tiers that don't include Act get the explain-only line.
  - The type rule for practices in the prompt reads that line.
  - The Act fields (steps, dose…) are already hidden below Act (`allowed_fields`); that stays.
- **Overwhelmed gets no idea (code).** Today, while Overwhelmed, only a point that *names* an idea is dropped (`format_knowledge_for_reply` in `core/knowledge_retrieval.py`). Once points say the substance without naming it, they would get through. Now every knowledge point is dropped while Overwhelmed; claims the User asked about still go (PRD story 8: "no ideas offered, only company"). Hurting keeps the point. This rule is shared with the Understand reply. Check with issue 03 (Track A), which tests the Understand side; keep both.
- **Track rules.** Track B owns the Casual Planner's knowledge paragraphs. Leave the Learning Aim paragraphs (moment-to-journey) and anything Track A wrote alone; rebase and keep both. Do not edit the Understand Stage Planner prompt.

Target (owner, Q5, works the same in Casual):

> User: "I shouldn't be setting expectations on them. Gotta let them be who they are."
> Zeph: "Letting them be who they are doesn't mean you have to stop wanting friends who show up. You can drop the expectation and keep the wish."

## Acceptance criteria

- [x] The Casual Planner prompt has the "say the substance" rules and both examples. "silent lens" and the "fit is strong" naming rule are gone.
- [x] A free-Tier User's Casual Planner input says practices only explain; an Act-Tier User's says they may be offered to try (World test, both Tiers)
- [x] While Overwhelmed, no knowledge point reaches the reply, named or not; claims they asked about still do; Hurting keeps the point (tests)
- [x] A Casual reply carries the planner's plain-words point when the User is neither Overwhelmed nor mid-story (World test)
- [x] Eval cases (not run; ask the owner). These pass: a Casual point that says the substance plainly, and a free-Tier practice used to explain. These fail: a point that names the school unasked, and a free-Tier practice offered as a thing to try.
- [x] Prompt migration uses `reload_prompt_unless_edited`; check prod's stored `casual_planner_prompt` hash read-only and write hand-merge steps if it was edited
- [x] ADR-0047 status notes the Casual change (ADR-0050). CONTEXT.md's **Knowledge Item** and **Knowledge Point** notes are updated. `docs/message-pipeline/README.md` step 6 is updated.
- [x] `/run`: a free-Tier fake User sends "I shouldn't be setting expectations on them. Gotta let them be who they are." in Casual. The reply says what an idea means for them, names no school and gives nothing to try. The Casual Planner's input and plan are in the Model Call Log; evidence in Comments.
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately. Rebase on issue 03 if it lands first (shared Overwhelmed rule).

## Comments

### 11 Dec 2026 — built, branch `worktree-casual-says-substance`

**What changed**
- `casual_planner_prompt` (seed): "silent lens" and the "fit is strong" naming rule are gone. New "Say the substance" paragraph with both examples (Yes: "You can drop the expectation and keep the wish." / No, unless asked: "That's what the Stoics call the dichotomy of control."). One idea per reply, never mid-story, Read first all kept. The practice type rule reads the new input line. `knowledge_point` example and `point_names_idea` text updated. "What you are given" lists the practice line.
- `core/casual_planner.py`: `describe_practice_use(tier)` adds one line after the knowledge entries: `PRACTICES_MAY_BE_TRIED` on a Tier with Act, `PRACTICES_EXPLAIN_ONLY` otherwise.
- `core/knowledge_retrieval.py`: `format_knowledge_for_reply` drops every point while Overwhelmed; claims asked about still go. `point_names_an_idea` and `plain_words` removed (no other callers). Shared with the stage replies; issue 03's `may_voice_the_point` already blocks the Understand point while Overwhelmed, so both rules agree.
- Migration 0187 reloads `casual_planner_prompt` with `reload_prompt_unless_edited` (previous seed hash `8b098c56…`). Renumbered from 0186 after issue 03 (0186) landed first.
- Persona Eval: rules `says_the_substance` and `free_tier_practice_explains_only`, conversations `letting-friends-be` and `musts-on-the-free-tier` (the Eval User is on the starting, free Tier). **Not run** (Evals cost money; ask the owner).
- Docs: ADR-0047 status, ADR-0050 status, CONTEXT.md (Knowledge Point, Knowledge Item, Knowledge Base type rule), `docs/message-pipeline/README.md` step 6.
- Not changed: the Reflect and Act Stage Planner prompts still say "a point that names an idea is dropped" while Overwhelmed. Still true (now every point is), just less complete; left alone to stay in Track B's lane.

**Prod prompt check (read-only, `ssh zeph-deploy`)**: prod at migration 0183; stored `casual_planner_prompt` sha256 = `6033577b…c19`, which is the seed migration 0185 replaces. Not edited by an Admin, so 0185 then 0187 reload it; no hand-merge steps needed.

**Tests**: `tests/test_casual_knowledge_point.py` (new: practices line on free vs Act Tier; no point named or not while Overwhelmed; plain-words point in the reply's guidance; Hurting keeps the point), `tests/test_knowledge_for_planners.py` (claims still go while Overwhelmed; old "only a naming point is dropped" tests removed), `tests/test_typed_knowledge.py` (practice rule wording). Related run: 74 passed. `ruff check`, `ruff format --check`, `mypy src`: all pass.

**/run evidence (worktree stack, real models, `CHAT_CHANNEL_ADAPTER=load_test`, Admin run User on the starting free Tier, no `user_tiers` row)**
- Sent "my friends never check in on me unless they need something", then "I shouldn't be setting expectations on them. Gotta let them be who they are."
- Model Call Log, second `casual_planner` call input: entries "The loneliness loop", "\"Should\" statements", "Solitude is not loneliness", then `Practices: explain only. Use a practice only to explain what is going on; never offer it as something to try.`
- Plan: `knowledge` [2] ("Should" statements), `knowledge_point` "Say that wanting friends to check in is a wish, not a demand — what stings is the rule that they must — and they can drop the rule without having to drop the wish; letting people be who they are doesn't mean expecting nothing.", `point_names_idea` false, `opening` taken.
- Reply: "I hear it, and I get why you'd go there. But wanting a friend to check in isn't the same as putting a demand on them. That's just... a wish. You can let people be who they are and still want more from them — letting go of the demand doesn't mean dropping the wish." / "Honestly it sounds like the hurt has quietly turned into a rule you're holding yourself to. Like the wanting itself is the thing you're not allowed." / "If it were allowed — if you didn't have to talk yourself out of it — what would you have wanted a friend to do?"
- Says what the idea means for them, names no school, gives nothing to try. ✔

**Code review (11 Dec 2026)**: Standards, no hard violations; Spec, no blocking gaps. Fixed: the Act-Tier practice line had an extra condition ("when they want help changing something") the spec didn't ask for; now just "Practices: you may offer one as something to try." Left as follow-ups, outside this issue's lane:
- `point_names_idea` / `names_idea` is still asked for in four planner prompts and stored on plans, but no code reads it any more (the only reader was the Overwhelmed rule). Drop it, or keep it as a log of when a point names an idea.
- The Understand, Reflect and Act Stage Planner prompts still say "while Overwhelmed, a point that names an idea is dropped". Still true (every point is now), just incomplete. Understand is Track A's.
- "Never mid-story" is held by the prompt only, as before; no code drops a point mid-story.

**After rebase on issue 03 (11 Dec 2026)**: migration renumbered 0187 (issue 03 took 0186; it doesn't touch `casual_planner_prompt`, whose seed hash on main is still `8b098c56…`). Doc conflicts in CONTEXT.md, ADR-0047 and ADR-0050 kept both issues' notes. Full suite after rebase: **3822 passed** (590 s). Re-ran `/run` on a fresh worktree database (at 0187, issue 03's Move "Offer a perspective" present), free-Tier Admin run User: entries offered "\"Should\" statements", "Trying to control the uncontrollable", "Dichotomy of control"; input line `Practices: explain only…`; plan `knowledge` [1], `point_names_idea` false, point "…the 'shouldn't' is the demand, and they can drop it and keep the wish…". Reply: "Hm, wait. A minute ago you were hurt about it, and now you've flipped to telling yourself off for wanting them to ask." / "Wanting a friend to check in on you isn't the same as putting expectations on them. The \"shouldn't\" is the demand. The wish can stay." / "If the shouldn't weren't there — what would you actually want from them?" No school named (Dichotomy of control was offered and not named), nothing to try. ✔

## Completion

- Completed: 2026-12-11
- Commit: 0947db6e (merge "Merge knowledge-led-replies issue 06: Casual replies say the substance of an idea in plain words and name it only when asked …; migration 0187"), branch commits 5fa26f28, a8be2e85, eb86d579
