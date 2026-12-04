# 06 — Zeph shares and explores Formulations, and records reactions

Status: in-progress
Track: A
Blocked by: 04

## Parent

`.scratch/intelligence-engine/PRD.md` (sections "Curiosities", "Reply path changes"; user stories 10–25).

## What to build

Close the loop.

- **Curiosity aims**: the Curiosity step gets the updated Formulations and writes **Share a Formulation** (when code says it's ready) and **Explore a Formulation** (one of its `exploration_questions` or `missing_evidence`), linked to the Formulation and its knowledge version. Sharing moves the Formulation to Exploring once it is actually sent.
- **Check-ins**: both aims go through the "something I've been wondering" Check-in Kind, inside the existing Check-in limits, so Zeph reaches out first.
- **Read**: built from Formulations. Exploring and Supported ones may be said as Zeph's view, as a possibility with a question. Hypothesised ones only shape the Read silently. Never diagnostic wording.
- **"Tell me more"**: when the User asks about a Formulation, the reply draws on its pinned knowledge version and claims (issue 02's path), with Web Search as fallback.
- **Reactions**: at Conversation end, the Curiosity outcome step judges each Formulation brought up (through a Curiosity, a Check-in or the Read) as recognised, rejected, unsure or brushed off. Code applies the PRD rules: rejected → Set aside for good; 2 brush-offs → not brought up until new support. What the User said also becomes Observations as usual.
- **Understanding Eval**: update its Reply Plan checks for Formulations in the Read and Curiosities.

## Acceptance criteria

- [ ] A ready Formulation produces a Share Curiosity that goes out as a Check-in and is then Exploring; a not-ready one doesn't
- [ ] A Share or Explore Curiosity can be asked in chat when the moment fits, within today's Curiosity rules
- [ ] The Reply Plan's input carries Exploring and Supported Formulations as sayable and Hypothesised ones as silent
- [ ] "Why do I do that?" after a share gets a reply drawing on the pinned knowledge version
- [ ] Each reaction leads to the right status, covered by plain code tests; a rejected one is never shared again
- [ ] The Understanding Eval cases are updated (don't run them without asking the owner: Evals cost money)
- [ ] All checks pass; `/run`: in the running app, a Formulation is shared by Check-in, the User replies "yes, that's me", and after Conversation end the reaction is recorded

## Notes

- Docs: update Curiosity, Read and Check-in Kind in `CONTEXT.md`; add an ADR "The ERD's moves are Curiosities" (updates ADR 0026 and 0036); update `docs/message-pipeline/README.md`.

## Comments

- 4 Dec 2026 (from issue 04): the plain rules are in `core/formulation_rules.py`. `ready_to_share` holds the share rules and has no caller yet. `formulations.shared_at`, `recognised_at` and `rejected_at` exist and nothing writes them yet; `formulation_status` reads them. Still to decide here: the "next is shared only after a reaction or after 14 days" rule, the 2 brush-offs rule, and how a recognised Formulation that was set aside by evidence comes back (today it reopens as Hypothesised with `shared_at` cleared).

- 4 Dec 2026 (plan, branch `intelligence-06-sharing`). Decisions taken as sensible defaults:
  - **Aims**: `share_formulation` and `explore_formulation`, written by code in the Curiosity step (never by the keeping model), linked to the Formulation and its knowledge version. At most one Formulation Curiosity waits (or is raised and not yet judged) per User, so only one thing is open to reflect on.
  - **Share**: the strongest Formulation that `ready_to_share` passes and brush-offs don't hold back. No "ask by" day. The Formulation becomes Exploring only when the Curiosity is actually sent (a Check-in sent, or a reply that asked it).
  - **Explore**: for an Exploring or Supported Formulation, the next of its `exploration_questions` (then `missing_evidence`) not yet asked; due after the User's "wait before asking again" days.
  - **Next share after a reaction or 14 days**: an extra share rule: the newest other shared Formulation must have had a reaction, or been shared at least `formulation_next_share_days` (14, new Platform Setting) ago. With the default of 1 Exploring at once it only matters when an Admin raises that limit.
  - **Brush-offs**: counted since the newest support; at 2 the Formulation is held back (no Curiosity, not sayable in the Read) until an Observation that supports it is said after the last brush-off.
  - **Reactions** are judged in the Curiosity keeping call: the Formulations brought up (through a Curiosity raised in the Conversation, a Check-in's Curiosity, or a said Read) are listed, and the answer format is in the text code builds, so no prompt reload. New columns `reacted_at`, `brush_offs`, `brushed_off_at`.
  - **Reopening**: a Formulation set aside by evidence that reopens comes back fresh: `shared_at`, `recognised_at`, `reacted_at` and brush-offs are cleared. A rejected one never reopens.
  - **Read**: the Reply Plan gets sayable Formulations (Exploring, Supported, not held back), numbered, each naming its pinned knowledge entry (added to the knowledge entries it may choose, so "tell me more" uses issue 02's path), and Hypothesised ones as silent. Its form gets `formulations_said`; code keeps only sayable ones, and only when the Read is said.
