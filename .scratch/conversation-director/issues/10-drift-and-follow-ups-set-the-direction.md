# 10 — Drift, and Follow-ups set the Direction

Status: in-progress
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

## Comments

### Plan (9 Dec 2026)

- **Director says Drift.** Its answer gets `"drift": true | false`. Code reads it into the choice.
- **Seam 2 rules** (`core/direction_rules.py`, no I/O):
  - A Drift counts only when the current Direction is a stage on a Journey that can still be picked. The count is per Journey per Conversation: the latest record on that Journey in the Conversation carries it.
  - At or under the limit: code holds the current Journey and marks the record drifted, so the Stage Planner gets the pull-back flag.
  - Over the limit: Casual, with the drift-out reason, and the Journey gets one brush-off (`apply_brush_off`, so two pause it). The step stays in progress; what's known and missing is already kept (stage plans, step evidence, Gap notes, the Formulation's missing evidence), and the planner reads it when the Journey is picked again.
  - Struggling skips the Director as today, so no Drift is ever counted.
- **Direction record:** new `drifted` column (migration 0157). `drift_count` now holds the Conversation's drift count for the record's Journey; the drift-out record keeps the count that went over the limit.
- **Pull-back:** the Understand and Reflect Stage Planners get a `pull_back` flag, shown in their input; their prompts say how (one line on what they said, then back to the step, firm but warm). The Act planner is issue 09's; if it lands first, it gets the same flag.
- **No double brush-off:** Conversation-end judging skips a "brushed off" on a step whose Journey drifted out in that Conversation, since the drift-out already counted it.
- **Drift limit:** Platform Setting `journey_drift_limit` (2), Journeys group, on the Dashboard.
- **Follow-ups:**
  - A Follow-up sent on its own has no Conversation until the User replies; the reply opens one and its text is saved there (`_start_with_follow_up`). That is where the Direction record for its Journey is written (0 turns held, reason "Zeph sent a Follow-up…"), so the Director's current Direction is that Journey and the fallback keeps it.
  - "Not now" → the Director picks Casual (prompt); Conversation-end judging applies today's Follow-up rules.
  - A Follow-up due mid-Conversation shows in the Director's Journey list as "Follow-up due", a reason to switch at the next opening.
- **Prompts reloaded** with `reload_prompt_unless_edited` in 0157: Director, Understand Stage Planner, Reflect Stage Planner.
