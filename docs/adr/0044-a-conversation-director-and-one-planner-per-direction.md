# A Conversation Director and one Planner per Direction replace the Reply Plan

Status: accepted (8 Dec 2026, `.scratch/conversation-director/GRILL.md`). Changes ADR-0021 (the Reply Plan step) and ADR-0043 ("steered by the Reply Plan"). Built 9 Dec 2026 (conversation-director issues 01 to 12, `.scratch/conversation-director/`). Changed by ADR-0046 (10 Dec 2026): Zeph leads Journeys, so a Due Journey at an Opening is a reason to change, and the Journey nudge is retired.

One Reply Plan call was given everything (Journeys, Formulations, Curiosities, Learning Aims, Check-ins, Knowledge) and decided everything. In a real Conversation on 6 Dec 2026 it looked like Zeph was on a Journey, but the model call logs show it was asking its own questions, not doing the stage's steps. Understand had no steps to follow at all. We split the decision: after the Understanding, a **Conversation Director** picks one **Direction** (Casual, or Understand, Reflect or Act for one Journey), and that Direction's own **Planner** plans the reply with its own instructions and state. The Response Composer still writes every reply, from one **Reply Brief**.

- **Each Planner sees only what its job needs.** All of them see the same recent messages, the User Portrait, Life Threads and Life Areas, and which Journeys are active at which step. The Casual Planner also gets Curiosities, Learning Aims, Check-ins and Move Outcomes, but Journeys only at a high level. A Stage Planner gets its Journey's full state (step, what's known with its context, what's missing, its own earlier plans for that Journey across Conversations) and only its stage's Knowledge type, but no Curiosities, Learning Aims or Check-ins.
- **The Director holds the Direction** unless the Understanding gives a reason to change: a filled Journey gap, a Direct ask, a Follow-up reply, a nudge accepted, the User struggling, or Drift past the Admin-set limit. Code guards it: struggling or the Safeguard means Casual, a stage above the Tier or a paused or declined Journey is never offered, and a failed call keeps the current Direction. Code skips the call when there's nothing to decide.
- **Casual chat feeds the Journeys.** A Gap Match after each reply turns what the User said into a Gap note, with their exact words and the Conversation around them, so the next turn can switch to the stage it helps.
- **No switch-over.** The Reply Plan is removed in the same release. Existing Formulations are kept but reset (shared ones go back to Validate). Journeys, Reflections, Change Plans and Share and Explore Curiosities are wiped.

## Considered Options

- **Keep one Reply Plan with a better Journey section.** Rejected: it's the overload that caused the miss, and one prompt can't hold every stage's rules well.
- **Let code pick the Direction.** Rejected: "is this the moment to carry on a Journey?" is a judgement, not a rule.
- **Give every Planner everything, just with different instructions.** Rejected: unrelated state pulls each Planner off its goal, as it pulled the Reply Plan.

## Consequences

- One more model call per reply (the Director) when there's something to decide. The Planner replaces the Reply Plan, so nothing else is added on the User's wait.
- Five prompts to keep up instead of one, each with its own Eval set.
- Learning Aims become Casual only. The only Journey Curiosities left are the Reflect and Act invitations.
