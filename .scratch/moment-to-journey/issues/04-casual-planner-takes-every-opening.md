# 04 — Casual Planner takes every Opening

Status: ready-for-agent
Type: feature
Track: A
Blocked by: conversation-director 22
Grill: Q9, Q10 (shared Openings, never chase, Life Map), Q11
PRD stories: 44–47, 49–53

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

The Casual Planner stops waiting. At every Opening it asks toward its aim, unless it has a listed reason.

- **Shared Openings.** The same Opening definition and prod examples issue 22 put in the Director prompt ("For sure man", "One hundred percent", "Haha right?! Love that guy", "He does yeah", a complete answer to Zeph's question) go in the Casual Planner prompt. Mid-story, Overwhelmed (struggling until 02), busy and leaving are never Openings.
- **Learning Aim rule rewritten.** Replace "ask toward the aim only at an opening… never chase it. If no opening comes, it waits" with: at an Opening, ask toward the aim unless a listed reason applies (issue 22's list). "Never chase" now means: not again after a brush-off, never cutting in mid-story. Normal aims (Life Map, Natural chat) don't "make an opening"; that is only for Leads and Promised Topics (03, 05).
- **Life Map gets its turn.** A Life Map aim that has waited 3 chats gets the first free Opening (after any Promised Topic or Lead push for that chat).
- **No fixed Curiosity gap.** Remove `replies_between` and the directness-based spacing. Keep backing off: brush-offs in a row (the Admin number, 2) → no saved Curiosities for the rest of that chat. Directness still sets how Zeph asks, not how often.
- **Check-in input wording.** A Check-in Zeph chose not to send reads "Zeph didn't send one (<reason>)", e.g. "(daily limit reached)", "(a Journey Follow-up went out)". An unanswered one still reads "<kind>, no reply".
- **Logs.** The Casual plan log shows whether the reply took an Opening, and the reason when it didn't.
- Target behaviour (owner): "F: Pancakes ate all his food today! / Zeph: Love that 😄 How's his energy been? / F: Better, he's following me around again. / Zeph: That's a good sign. …" Two Openings, two questions, no gap.

## Acceptance criteria

- [ ] Casual Planner prompt has the shared Opening examples and the rewritten Learning Aim rule
- [ ] Two Openings in a row both ask toward an aim (World test, the Pancakes exchange)
- [ ] Mid-story messages get no aim question (test)
- [ ] After 2 brush-offs in a row, no saved Curiosity is offered for the rest of the chat; the next chat may (test)
- [ ] `replies_between` removed (setting migration with its own test); pace no longer counts replies
- [ ] A Life Map aim waiting 3 chats is offered at the first free Opening (test)
- [ ] Check-in input shows "Zeph didn't send one (<reason>)" for skipped and "<kind>, no reply" for unanswered (rule test)
- [ ] Casual plan log shows Opening taken / reason (test)
- [ ] Casual Planner Eval cases from the prod Openings (zaf 11 Dec, e.g. "One hundred percent" at 09:35 SGT) (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [ ] ADR-0033 and ADR-0037 noted as changed by ADR-0049 (status lines)
- [ ] `/run`: replay the Pancakes exchange; both replies ask; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/conversation-director/issues/22-stage-planner-not-now-hands-to-casual.md`
