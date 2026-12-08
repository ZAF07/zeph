# 06 — Gap Match: casual chat fills Journey gaps

Status: ready-for-agent
Track: B
Blocked by: 03, 04

PRD: "Gap Match and Gap notes". GRILL: Starting point, Q4, Q4a. ADR-0044.

## What to build

What the User says outside a Journey that fills one of its gaps is caught and kept.

- **Gaps:** for Understand, a Formulation's missing evidence and exploration questions. For Reflect and Act, the current step's goal and what's still missing.
- **After each reply,** for gaps not on the current Direction's Journey: code compares the User's latest messages with each gap by meaning (Admin-set bar). Only when one passes, a **Gap Match** call (its own prompt, model and log step) decides whether it's filled.
- **A filled gap writes a Gap note:** the gap, the quote, and its context (issue 04). It never moves a step or a status.
- **The next Understanding** is told "gaps filled since last message", and the Director is shown it as a reason to switch to that stage.
- At Conversation end, Gap notes are shown as evidence to the Observation, Formulation and Journey judging steps.
- Gap notes are removed with Delete My Data and Account Deletion.

## Acceptance criteria

- [ ] Seam 2: the closeness bar decides whether the call is made (test).
- [ ] Seam 1: a casual message that answers a Formulation's missing evidence writes a Gap note with its context; the next Understanding and Director calls are shown it.
- [ ] A casual message near no gap makes no Gap Match call (test).
- [ ] Gap notes reach the Conversation-end steps as evidence (test on what the scripted calls received).
- [ ] The bar and the Gap Match model are Admin-set; its step shows in the Model Call Log.
- [ ] `/run`: in casual chat, say something that fills a Journey gap; the next reply's Director picks that stage, and the log shows Gap Match.

## Blocked by

- 03
- 04

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.
- Gap notes are a new place to keep it: store the quote with its `EvidenceContext`, and test that Message Retention leaves it and Delete My Data and Account Deletion remove it, as issue 04 did.
