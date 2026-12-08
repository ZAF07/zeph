# 07 — Recognition mid-Conversation

Status: in-progress
Track: A
Blocked by: 05

PRD: "Understand Journey" (Recognition, On recognition). GRILL: Q1, Q1a, Q1b and its worked example. ADR-0045.

## What to build

The end of the Understand stage: a Formulation is recognised only when the User truly understands it.

- **Recognition points** (understands it; recognises it in their own experiences; connects it to specific behaviours, thoughts or emotions) are tracked per Formulation. Each is backed by a quote with its context (issue 04), and they can be met across Conversations.
- The Understand Stage Planner, at Validate and Recognise, asks toward the points still missing and flags the Step Check. The Step Check judges the points against Recognise's Exit criteria.
- **Code sets Supported and relevant** only when all 3 points are met **and** there are 3 or more supporting Observations. A bare "yes, that's me" meets none.
- **On recognition:**
  - it shows in Home's recognised section,
  - the next reply, in the same Conversation, sums it up in chat in the User's terms and says it's on their Dashboard,
  - for Reflect or Act Tier Users, the Reflect Journey and its invitation are made as today,
  - for the Understand Tier, it ends there with no upsell.
- Conversation-end judging also checks the points as a final sweep.

## Acceptance criteria

- [ ] Seam 2: all 3 points + 3 Observations recognises; 2 points, or 3 points with 2 Observations, doesn't (tests).
- [ ] Seam 1: the GRILL worked example (manager and weekend) recognises mid-Conversation, and the next reply in the same Conversation is the summary; Home lists it.
- [ ] A bare "yes, that's me" meets no point (test).
- [ ] The Reflect invitation is made for Reflect and Act Tiers, and nothing is made for the Understand Tier (tests).
- [ ] `/run`: a real Conversation reaches recognition mid-Conversation; the summary is sent, and the Formulation shows on Home in the browser.

## Blocked by

- 05

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.
- Recognition points are a new place to keep it: each point's quote with its `EvidenceContext`; test that Message Retention leaves it and Delete My Data and Account Deletion remove it, as issue 04 did.

## Notes from issue 05 (8 Dec 2026)

Built for you to extend (archive/05-understand-stage-planner-and-step-check.md):
- `core/understand_planner.py` already plans at Recognise (the step aim and the hypothesis reach the Reply Brief). `core/step_check.py` makes **no call** when Recognise is flagged: `needs_model_call` in `core/step_check_rules.py` lists only Share and Validate, with their allowed results in `RESULTS_BY_STEP`. Add Recognise there, with results for the Recognition points.
- A Validate "recognised" reaches Validate with the quote and context (`validate_recognised`), so Recognise is next; the Formulation stays Exploring. Setting Supported and relevant (3 points + 3 Observations), Home's recognised section and the Reflect invitation are yours.
- Evidence: use `evidence_for` (word-for-word check, keeps the exchange and note); store it the same way.
- The final sweep never reaches Validate (only the Step Check can); decide the same for Recognise in `left_to_the_step_check` (`core/journey_judging.py`). Only Share and Validate are kept as Journey asks today (`ASKED_STEPS` in `core/understand_planner.py`).

## Comments

### Plan (8 Dec 2026)

- **Recognition points** get their own table, `recognition_points`: Formulation, point (understands, recognises, connects), quote, a copy of its context (issue 04's shape), the Conversation (set to null when it goes) and when it was met. It goes with its Formulation and User. A point counts only when it was met since the Formulation was last shared, so a Formulation revised or reopened has to be recognised again.
- **Step Check** also judges the points: at Validate when it gives "recognised", and at Recognise (where `needs_model_call` now includes Recognise and the points alone decide). Code keeps each point only when its quote is word for word in the User's messages.
- **Recognised:** when all 3 points are met, code sets `recognised_at`, and the existing status rule then gives Supported and relevant once there are 3 or more supporting Observations. When it becomes Supported and relevant, code reaches Recognise (the Journey ends) and, for Reflect or Act Tier Users, the existing `JourneyInviter` makes the Reflect Journey and its invitation at once.
- **The bare "yes, that's me" reaction** judged at Conversation end no longer sets `recognised_at`, so it never counts toward Supported and relevant. Home's recognised section lists only Supported and relevant Formulations.
- **The summary reply:** a new `formulations.recognition_summed_up_at`. While a Supported and relevant Formulation has none, the Director makes no call and picks its Understand Journey (unless the User is struggling or the Safeguard was set off). The Understand Stage Planner then writes the summary Brief by code, with no model call. It sums the Formulation up in their words (the points' quotes), says it's on their Dashboard and, when a Reflect invitation is waiting, offers it. After sending, the summary is marked done and the invitation is marked raised in the Conversation, so Conversation-end judging applies their answer as today.
- **Planner input** at Validate and Recognise lists the points met so far and the ones still missing. The prompt asks toward the missing ones.
- **Final sweep:** at Conversation end, before the invitation step, the Step Check is run at Recognise for each Understand Journey planned in this Conversation whose next step is Recognise. Then any Understand Journey at Recognise whose Formulation is now Supported and relevant (for example after new Observations) has Recognise reached, and its summary is given at the next reply.
- **Migration 0155:** the new table and column, `recognised_at` cleared where it came from a bare yes, and the Step Check and Understand Stage Planner prompts reloaded with `reload_prompt_unless_edited`.
