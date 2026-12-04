# 08 — Check-ins rarely share a Formulation, so Zeph doesn't reach out first

Status: needs-triage
Track: A
Blocked by: none

## Parent

`.scratch/intelligence-engine/PRD.md` (user story 11: "I want Zeph to reach out first when it has something worth reflecting on"). Found in issue 06's `/run` (`archive/06-sharing-and-exploring-formulations.md`, Comments, "Caveats for the owner").

## What we saw

A Share a Formulation Curiosity is written at Conversation end and goes out through the "Something I've been wondering" Check-in Kind. In the 4 Dec 2026 `/run`, the real Check-in model was offered it **first in the list, five times**. Each time it chose something else:

- a casual hello (twice)
- a follow-up on what the User had just said (twice)
- a different, learning-aim Curiosity ("what does your work look like day to day?")

Some of those times the weekly Curiosity Check-in limit (1) also kept the Kind off the list. Sharing by Check-in works when the model chooses it: tested by fixing only the model's answer. But "Zeph reaches out first" depends on the Check-in model's judgement, the Admin-editable Kind description ("A question about something you mentioned, asked when the time is right") and the Check-in prompt.

## Questions for the grilling

- Should a due Share Curiosity be favoured, or even required, in the next Check-in? Or should the model keep choosing freely?
- Does the "Something I've been wondering" description fit sharing a possible reason, or does sharing need its own Kind?
- Should the weekly Curiosity Check-in limit (1) count shares?
- How would we know it's working: a count of shares sent by Check-in in production, or an Eval case?
- Is "the model prefers a follow-up on today" actually the right call sometimes, and what's the cost of waiting?

## Notes

- Code: `core/check_ins.py` (`_check_in_with_model`, `describe_due_curiosities_for_check_in`), `core/check_in_decision.py` (when a Curiosity Kind is offered), `core/curiosities.py` (`due_curiosity_sort_key` puts Formulation Curiosities with guesses).
- ADR 0041. Changing Check-in scheduling was out of scope for issue 06 (PRD "Out of Scope").

## Comments
