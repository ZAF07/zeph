# 03 — Conversation Director

Status: ready-for-agent
Track: A
Blocked by: 01

PRD: "Conversation Director". GRILL: Q2, Q6, Q8 and the Q6 clarification table. ADR-0044.

## What to build

The step after the Understanding that picks the **Direction** for each reply.

- A model call with its own prompt, Admin-set model and Model Call Log step.
- **Input:**
  - the Understanding,
  - the current Direction, turns held and drift count (drift is filled in by issue 10),
  - and the short Journey list (plain name, stage, step, status, whether it's ready or invited). Only options code allows are listed.

  It never gets step details, Curiosities or Learning Aims.
- **Output:** a Direction (Casual, or stage + Journey) and a one-line reason.
- **Code guards:**
  - Struggling or Safeguard → Casual, with no call.
  - No Journey that could be picked, and Casual already → Casual, with no call.
  - A stage above the Tier, a paused-by-"no" or declined Journey, or one over the weekly cap is never listed.
  - A failed call keeps the current Direction (or Casual).
- A **Direction record** is saved per reply (Direction, Journey, reason, turns held), and the Director sees the Conversation's earlier ones.
- Until the Stage Planners exist, a stage Direction still goes to the Casual Planner (with its Journey section). The record shows what the Director picked.
- Add Eval cases for the Director (don't run them).

## Acceptance criteria

- [ ] Seam 2: each guard and each skip case (tests).
- [ ] Seam 1: a User with no Journeys makes no Director call; a User with an active Journey does, and the Direction record holds its pick and reason; a struggling User skips the call.
- [ ] The Director's call is never shown step details, Curiosities or Learning Aims (test on what the scripted call received).
- [ ] The Admin can set the Director's model; its prompt is on the prompts page; its step shows in the Model Call Log.
- [ ] `/run`: a Conversation with and without Journeys; the Model Call Log shows the Director step only when expected, with its reason.

## Blocked by

- 01
