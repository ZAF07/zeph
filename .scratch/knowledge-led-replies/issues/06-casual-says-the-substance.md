# 06 — Casual replies say the substance of an idea

Status: ready-for-agent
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

- [ ] The Casual Planner prompt has the "say the substance" rules and both examples. "silent lens" and the "fit is strong" naming rule are gone.
- [ ] A free-Tier User's Casual Planner input says practices only explain; an Act-Tier User's says they may be offered to try (World test, both Tiers)
- [ ] While Overwhelmed, no knowledge point reaches the reply, named or not; claims they asked about still do; Hurting keeps the point (tests)
- [ ] A Casual reply carries the planner's plain-words point when the User is neither Overwhelmed nor mid-story (World test)
- [ ] Eval cases (not run; ask the owner). These pass: a Casual point that says the substance plainly, and a free-Tier practice used to explain. These fail: a point that names the school unasked, and a free-Tier practice offered as a thing to try.
- [ ] Prompt migration uses `reload_prompt_unless_edited`; check prod's stored `casual_planner_prompt` hash read-only and write hand-merge steps if it was edited
- [ ] ADR-0047 status notes the Casual change (ADR-0050). CONTEXT.md's **Knowledge Item** and **Knowledge Point** notes are updated. `docs/message-pipeline/README.md` step 6 is updated.
- [ ] `/run`: a free-Tier fake User sends "I shouldn't be setting expectations on them. Gotta let them be who they are." in Casual. The reply says what an idea means for them, names no school and gives nothing to try. The Casual Planner's input and plan are in the Model Call Log; evidence in Comments.
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

None - can start immediately. Rebase on issue 03 if it lands first (shared Overwhelmed rule).
