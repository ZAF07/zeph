# 07 — Recognition mid-Conversation

Status: ready-for-agent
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
