# 06 — Lead → Pattern → Journey

Status: ready-for-agent
Type: feature
Track: A
Blocked by: 01, 05
Grill: Q7 (rules 1, 2, 4 and Lead-born first), Q10 A (whole chat), Q13
PRD stories: 19, 20, 24, 26, 27

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

Once a Lead has 2 separate Occasions, code carries it all the way to a Journey.

- **Linking (Pattern step).** At Conversation end the Pattern step is shown the open Leads (the chat's `lead` Learning Aim and saved `lead` Curiosities) and says which new Observations are Occasions of each. It reads the whole chat, not only replies to Zeph's question. Store found Observations on the Lead (`occasion_ids`, migration).
- **Pattern from the Lead (code).** With Observations from 2+ separate Occasions (01's counting), code makes the Pattern from the Lead's situation → response, Emerging, with those Observations as supporting evidence. An `unclear` link to another Pattern never blocks it (Fauziah's let-down moments were filed `unclear` under "Preferring their own company"). The Lead Curiosity closes as learned. With fewer, the Lead is saved or updated with what it found.
- **Formulation first.** A Pattern made from a Lead is first in that Conversation end's Formulation checks (the per-end limit stays). Note: this pushes knowledge re-checks further back (intelligence-engine issue 13 part 1, out of scope); mention it in Comments. *(11 Dec 2026: intelligence-engine issue 13 is built. `pick_work` in `core/formulation_rules.py` returns the longest-waiting knowledge re-check first, then the rest; put Lead Patterns in front of that list, so the re-check keeps the next slot.)*
- **No fitting knowledge.** No Formulation (ADR-0039). The gap list marks the Pattern "from a Lead" so the knowledge pipeline picks it first. Zeph can still talk about it in Casual.
- **Window.** When a Journey slot frees, the next to start is: Promised Topic (03), then born from a Lead, then most supporting evidence (01 already skips Faded).

## Acceptance criteria

- [ ] Fauziah's story end to end (World test): 2 Occasions in one chat → Pattern from the Lead → Formulation checked first → Understand Journey made, waiting for a slot
- [ ] One Occasion in chat 1, another in chat 2 (told inside a long story, never asked) → Pattern at chat 2's end (test)
- [ ] An `unclear` link to an existing Pattern doesn't stop the new Pattern (test)
- [ ] With 3 other Patterns having new evidence, the Lead's Pattern is still checked (cap 3) (test)
- [ ] No fitting knowledge → no Formulation; gap list shows "from a Lead" (test)
- [ ] Window order: Promised → Lead-born → most evidence (rule test)
- [ ] Migration for `occasion_ids` with its own test
- [ ] Pattern step Eval cases for linking Occasions to Leads (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [ ] CONTEXT.md Lead fully marked built; ADR-0048 status updated
- [ ] `/run`: run Fauziah's chat with a fake User through Conversation end; show the new Pattern, Formulation and Journey rows; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/moment-to-journey/issues/01-occasions-and-the-sliding-window.md`
- `.scratch/moment-to-journey/issues/05-lead-in-the-chat.md`
