# 05 — Lead in the chat

Status: ready-for-agent
Type: feature
Track: B
Blocked by: conversation-director 22
Grill: Q1, Q3, Q5 (Lead in the order, 2 tries), Q8, Q10 (bridge, story feeds the Lead, one push per chat), Q13
PRD stories: 1–12, 48

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

When a User shares a strong moment, Zeph treats it as a **Lead** and goes after one more Occasion, in the same chat and in later chats.

- **Spotting it (Casual Planner).** A Lead is a real moment plus at least one sign it matters: strong feeling, a belief about themselves or people, a big decision or reaction ("I'm giving up on them"), they say it matters, or they ask to continue. The prompt carries yes, no and borderline examples so the model follows these rules and doesn't invent its own: ✅ Fauziah's daughter and twin; ✅ "my boss took credit again and I just smiled, I hate that I do that"; ❌ "traffic was bad, so annoyed"; ❌ "most people don't care" with no moment (ask for a moment first). No Lead when an existing Pattern covers the same situation → response, and none while Overwhelmed (struggling until 02; noted as waiting).
- **Holding it.** New Learning Aim purpose `lead`, with the moment as a situation → response guess and what has been learned so far. One Lead per chat.
- **Asking.** Zeph asks for another Occasion within 2 replies ("Is it mostly them two, or has it happened with other people as well?"). If no Opening comes, it makes one with a gentle bridge ("Can I go back to something you said earlier, about your daughter and twin?"). Never mid-story. If the story already gave another Occasion, Zeph reflects it instead of asking ("So it's not just your daughter and twin, your friends weren't there either."). **Code check:** a Lead not asked toward within 2 replies with no listed reason → the planner is asked once more → still not → logged as held back without a valid reason.
- **During a stage reply.** A strong new moment counts as a Drift, so the Director goes Casual and the Casual Planner sets the Lead.
- **Carried over.** A Lead not found by chat end is saved as a Curiosity with new purpose `lead` and a `moment` field (migration). In later chats it is raised at an Opening after any Promised Topic or agreed/Overdue Journey and **before the Due Journey**: the Director is shown it and goes Casual for it; issue 22's reason list gains `lead_first`. Tried in at most 2 chats (`times_raised`), then dropped. A brush-off closes it with no Curiosity.
- **One push per chat** (shared with 03): once a Lead or Promised Topic is asked, later Openings go to other aims.
- Turning a Lead into a Pattern is issue 06; Check-ins are issue 07.

## Acceptance criteria

- [ ] Fauziah's chat (World test, scripted): Lead aim set; the next reply or the one after asks for another Occasion
- [ ] No Opening for 2 replies → bridge question (test); mid-story → waits (test)
- [ ] Story already gave another Occasion → reflected, not asked (test)
- [ ] Invalid hold-back on a Lead → retry → logged (test)
- [ ] Brush-off closes the Lead; no Curiosity saved (test)
- [ ] Not found → saved as a `lead` Curiosity with its moment (migration with its own test)
- [ ] Next chat: the Lead is raised before the Due Journey; after 2 chats unanswered, dropped (World tests)
- [ ] A strong moment during a stage reply → Drift → Casual → Lead set (test)
- [ ] Only one Lead per chat; none when an existing Pattern covers it; none while Overwhelmed (tests)
- [ ] `lead_first` accepted as a hold-back reason (test)
- [ ] Casual Planner Eval cases for Lead signs with borderline yes/no (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [ ] CONTEXT.md Lead marked built (chat part)
- [ ] `/run`: replay Fauziah's 10 Dec opening line with a fake User; the bridge question comes within 2 replies; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/conversation-director/issues/22-stage-planner-not-now-hands-to-casual.md`

## Comments

- 11 Dec 2026 (knowledge-led-replies grill, ADR-0050): the "asked toward within 2 replies" check stays as written. The reply that asks for another Occasion may also offer something first (say what a fitting idea means for their situation), and the question is open, about their life, never an either/or with two prepared answers. See `.scratch/knowledge-led-replies/grill-decisions.md`, Q5 and Q8.
