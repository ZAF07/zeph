# 09 — Act Stage Planner and Direct ask

Status: ready-for-agent
Track: B
Blocked by: 08

PRD: "Planners and the Reply Brief" (Act, Direct ask). GRILL: Q5, Q10. ADR-0044.

## What to build

Act steps and the Direct ask are planned by the Act Stage Planner.

- **Act Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state, the Change Plan, the stage's Admin-set Moves, and **practice Knowledge only, from published Knowledge (research-backed or established practice), never made up by the model.**
  - **Output:** like the other Stage Planners.
- **The Director can pick Act.** Steps (Choose a change, Pick a practice, Plan, Try and follow up, Review) exit through the Step Check. The Change Plan is kept as today, and marked part of life at Review.
- **Direct ask:** the Director spots it (Act Tier, not struggling) and picks Act. The Act Stage Planner makes the offer from the Admin-edited lines. Code turns the User's choice into the next Direction:
  - "look at why now" → Formulation at once, then Understand,
  - "another time" → Understand Journey Follow-up,
  - "hear a theory" → Share,
  - "practices now" → Act at Pick a practice.

  Other Tiers get Casual's usual reply, never an upsell.
- **Remove Act steps, the "start Act" lines and the Direct ask lines from the Casual Planner.**
- Add Eval cases (don't run them). Check whether understand-reflect-act issue 14 (Direct ask reliability) is now covered, and say so in Comments.

## Acceptance criteria

- [ ] Seam 1: the Director picks Act, and the planner gets only published practice Knowledge, with no Curiosities or Learning Aims.
- [ ] Seam 1: each Direct ask choice gives the right next Direction (4 tests); a non-Act Tier User gets no offer.
- [ ] A practice not in the Knowledge shown is refused (test).
- [ ] The Casual Planner's call no longer shows Act steps or Direct ask lines (test).
- [ ] `/run`: an Act Tier User asks for help; "practices now" leads to Pick a practice and a Change Plan.

## Blocked by

- 08
