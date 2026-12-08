# 05 — Understand Stage Planner and Step Check (Explore, Share, Validate)

Status: ready-for-agent
Track: A
Blocked by: 02, 03, 04

PRD: "Planners and the Reply Brief", "Understand Journey", "Step Check". GRILL: Q1, Q1b, Q1d, Q5, Q7. ADR-0045.

## What to build

The first Stage Planner and the mid-Conversation step exit. This also sets the pattern that issues 08 and 09 copy.

- **Understand Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state (step, goal, Exit criteria, evidence with context, what's missing), the Formulation, construct and mechanism Knowledge only, the stage's Admin-set Moves, and its own earlier forms for that Journey across Conversations.
  - **Output:** step aim, Read (about the Formulation only), Knowledge, Moves, check-step-exit. Turned into a Reply Brief.
- **The Director can pick Understand.** Explore needs no invitation. Share opens by asking permission; "not now", a time, "no" and brush-offs follow today's invitation rules.
- **Step Check:** its own prompt and model. It runs after the reply is sent and before the next message is handled (per-User queue), only when flagged. It judges the step against its Exit criteria, using the Conversation and the evidence with context. Code applies it, with quotes checked word for word.
  - **Explore** exits on code's existing "ready to share" rule.
  - **Share** exits once the hypothesis was sent (status becomes Exploring).
  - **Validate** returns recognised, revised or rejected. Recognised moves to Recognise; issue 07 finishes it.
  - **Revised:** if the same knowledge fits, the Formulation call rewrites it at once and the Journey goes back to Explore. Otherwise a new Formulation and Understand Journey are made, and the old one is Set aside as "revised" (it can reopen). A revised one waives the 7-day share gap but must still be ready to share.
  - **Rejected:** Set aside, and the Journey ends.
- Conversation-end Journey judging stays as the final sweep.
- **Retire** the Share and Explore Formulation Curiosities and the Casual Planner's Formulation section.
- Add Eval cases for the planner and the Step Check (don't run them).

## Acceptance criteria

- [ ] Seam 1: the Director picks Understand, and the Understand Stage Planner's call gets the Journey state and only construct and mechanism Knowledge, with no Curiosities or Learning Aims.
- [ ] Seam 1: Share asks permission before the hypothesis is said; a yes then shares it, and the status becomes Exploring.
- [ ] Seam 1: a flagged Step Check on Validate moves the step mid-Conversation, and the next reply in the same Conversation is planned at the new step.
- [ ] Revised (same knowledge) rewrites and goes back to Explore; revised (other knowledge) makes a new Formulation and sets the old aside as revised; rejected sets aside and ends the Journey (tests).
- [ ] An unflagged reply makes no Step Check call; a quote not in the User's messages is refused (tests).
- [ ] No Share or Explore Formulation Curiosity is written any more (test).
- [ ] `/run`: a real Conversation goes casual → Explore → Share (permission) → Validate, with the step moving mid-Conversation; the Model Call Log shows the Director, Understand Stage Planner and Step Check steps.

## Blocked by

- 02
- 03
- 04
