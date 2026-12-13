# 05 — Moves for each Understand state

Status: ready-for-agent
Type: feature
Track: A
Blocked by: 03, 04
Grill: Q5 (Explain openly), Q6
PRD stories: 1–5, 22, 24

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **New Moves** (Admin-managed rows): Observe, Synthesise, Explain, Challenge, Conclude, with "when it fits" and "how to do it" text; Explain, Challenge set "explains" (04's flag). For Journeys, today's Get curious acts as Ask, Mirror as Observe, Offer a perspective as Explain, Push as Challenge (map them; Casual Moves don't change).
- **Moves per state** (one Admin setting per state, seeded): Get context (Ask, Observe, Explain, Reframe); Share (Synthesise, then the permission ask); Explore it together (Explain, Reframe, Challenge, Observe, Synthesise, Ask, plus naming options that could fit); Aware (Conclude). The planner is offered only its state's Moves.
- **Planner prompt rewrite** (Track A owns it): the purpose (help them see it; never collect proof), go with the flow, ask only what is genuinely missing (scope, other groups), use the Journey so far, answer a direct question first, Explain teaches the "why" openly and names the idea only when asked, name options without pushing one (choosing is Act), and the knowledge rule's lines from 04. Use the owner's target example and the friends-group example.
- **Remove for Understand** the "no two question-led replies in a row" rule (ADR-0050): the owner rejected rule lists (ADR-0051). Note under Comments that this makes knowledge-led-replies issue 07 moot for Understand.

## Acceptance criteria

- [ ] Each state offers only its Moves to the planner (World test)
- [ ] Challenge is not offered before Share; Conclude only at Aware (World test)
- [ ] Migration adds the Moves and state settings; an Admin's edits are kept
- [ ] Prompt reloaded with `reload_prompt_unless_edited`; hand-merge steps for prod in the prompt guide
- [ ] `/run`: replay the owner's "never good enough" example and the 11 Dec friends chat in the worktree; paste Zeph's replies under Comments for the owner
