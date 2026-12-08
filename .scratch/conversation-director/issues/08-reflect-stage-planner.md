# 08 — Reflect Stage Planner

Status: ready-for-agent
Track: B
Blocked by: 05

PRD: "Planners and the Reply Brief", "Step Check". GRILL: Q5, Q6, Q1b. ADR-0044, ADR-0045.

## What to build

Reflect steps are planned by their own Planner, following the pattern issue 05 set.

- **Reflect Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state (step, goal, Exit criteria, evidence with context, what's missing, Gap notes, earlier steps' outcomes), the Formulation, concept Knowledge only, the stage's Admin-set Moves, and its own earlier forms for that Journey.
  - **Output:** like the Understand Stage Planner.
- **The Director can pick Reflect.** Steps (Meaning, Origins (optional, gentle), Costs and gains, Links, What I see now) exit through the Step Check against their Exit criteria.
- The **Reflection** is kept in the User's own words when What I see now is reached, mid-Conversation or at Conversation end.
- **Remove Reflect steps and the "start Reflect" lines from the Casual Planner.** The invitation stays a Curiosity that Casual delivers.
- Add Eval cases (don't run them).

## Acceptance criteria

- [ ] Seam 1: the Director picks Reflect, and the Reflect Stage Planner gets the Journey state and only concept Knowledge, with no Curiosities or Learning Aims.
- [ ] Seam 1: a flagged Step Check moves a Reflect step mid-Conversation; What I see now keeps the Reflection word for word.
- [ ] The Casual Planner's call no longer shows Reflect steps (test).
- [ ] Origins is skipped when the User doesn't want to go there (test).
- [ ] `/run`: a Reflect Journey goes through Meaning to What I see now; the Reflection shows on Home.

## Blocked by

- 05

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.
- The earlier steps' outcomes already carry context: show them with `describe_evidence` (as `reflect_steps.describe_outcomes` does today), never as bare quotes.

## Notes from issue 06 (8 Dec 2026)

Gap Match is built (archive/06-gap-match.md, `core/gap_match.py`, `core/gap_rules.py`):
- A Reflect or Act Journey's gap is only its current step's goal today (`journey_gaps` in `core/gap_rules.py`). The spec also wants "what's still missing" for the step. When this Stage Planner keeps what's missing, add it there as a gap kind, so casual chat can fill it too.
- Gap notes on this Journey are kept with their quote and `EvidenceContext` in `gap_notes`. The Stage Planner could be shown the notes on its Journey (`GapNoteRepository.list_for_journeys`, written with `core/gap_notes.py`).

## Comments

### Plan (8 Dec 2026)

- **Reflect Stage Planner** (`core/reflect_planner.py`): own prompt, model, thinking and log step `reflect_stage_planner`, copying `core/understand_planner.py`. Runs when the Director's record is Reflect with a Journey. Its form is saved in `stage_plans` (issue 05's table) and it sees its own earlier forms for that Journey.
  - **Input:** the shared base, the step with its goal and Exit criteria, earlier steps' outcomes with context, the Journey's Gap notes, whether the Journey has started yet, the Formulation, what the step reads today (`ReflectStepReader`: the Formulation item's fields for the step, the lens and the User's memory), concept Knowledge only to pick from, and the Reflect stage's Moves (new Admin setting `reflect_stage_moves`).
  - **"What's missing"** for Reflect is the step's goal and Exit criteria (as Gap Match uses).
- **Step Check** judges Reflect steps too: Meaning, Costs and gains and What I see now are reached or not; Origins and Links may also be **skipped** (their Exit criteria say so). Every result needs the User's words, checked word for word. What I see now keeps the quote as the **Reflection**, and the Journey ends (as Conversation-end judging does). The Step Check prompt is reloaded with `reload_prompt_unless_edited`.
- **Asks:** a Reflect step worked on is kept as a Journey ask raised by Zeph once per Conversation, so the weekly cap counts it as before and Conversation-end judging is still the final sweep (a time, "no", brush-offs, Origins avoided).
- **Casual Planner:** Reflect steps are no longer offered (`offered_step_of`), and the "start Reflect" example lines are no longer shown. The invitation Curiosity stays. Scheduled Reflect Follow-ups still send on their own as today.
- **Evals:** a "Reflect Stage Planner" Eval set and Reflect cases for the Step Check (not run).
