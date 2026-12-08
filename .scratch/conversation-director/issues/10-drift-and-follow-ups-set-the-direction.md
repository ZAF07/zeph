# 10 — Drift, and Follow-ups set the Direction

Status: ready-for-agent
Track: A
Blocked by: 05

PRD: "Drift", "Check-ins and Follow-ups". GRILL: Q3, Q9.

## What to build

Keeping a Journey on track, and picking it up when a Follow-up lands.

- **Drift:** the Director also says whether the latest message is a Drift. Code counts it per Journey stage per Conversation, on the Direction record.
- **Pull-back:** under the Admin-set limit (2 to start), the Stage Planner gets the pull-back flag and brings the User back, firm but warm (acknowledge in a line, then back to the step).
- **Drift-out:** past the limit, the next Drift → Casual. The step stays in progress with what's known and missing saved, and the drift-out counts as one brush-off on that step, so two pause it.
- **Never a Drift:** struggling, something urgent, or wanting to stop → Casual at once, with no pull-back. A clear "no" follows the existing "no" rules.
- **Follow-ups:**
  - Sending a Journey Follow-up writes a Direction record for its Journey and step, so the User's reply starts there.
  - "Not now" → Casual, using today's Follow-up rules.
  - A Follow-up due mid-Conversation is shown to the Director as a reason to switch at the next opening.

## Acceptance criteria

- [ ] Seam 2: drift count, limit and drift-out as a brush-off (tests).
- [ ] Seam 1: two drifts get pull-backs; the third goes to Casual and counts a brush-off; two drift-outs on a step pause it.
- [ ] Struggling mid-Journey goes to Casual with no pull-back and no drift counted (test).
- [ ] A reply to a sent Follow-up starts in that Journey's stage (test).
- [ ] The drift limit is a Platform Setting.
- [ ] `/run`: drift three times during an Understand Journey; the replies pull back twice, then go casual; the Direction records show the count.

## Blocked by

- 05
