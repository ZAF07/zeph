# Zeph holds back only when a User is Overwhelmed, and Openings are always taken

Status: accepted (11 Dec 2026, `.scratch/moment-to-journey/grill-decisions.md`, Q4, Q9 to Q11). Changes ADR-0033 (directness also set how often Curiosities are asked), ADR-0037 (a Learning Aim is asked toward only at an opening and never chased) and ADR-0046 (code forced Casual whenever the User was struggling). Built in part. Openings at the Stage Planner: built 11 Dec 2026 (conversation-director issue 22), with the reasons asked_to_stop and urgent_new_topic. Hurting and Overwhelmed: built 11 Dec 2026 (moment-to-journey issue 02, migration 0178): the Understanding answers `distress` (none, hurting, overwhelmed), every old struggling rule reads Overwhelmed only, and `overwhelmed` joins the hold-back reasons, valid only while the Understanding says so. "A Promised Topic comes first": built 11 Dec 2026 (moment-to-journey issue 03): the Stage Planner reason `promised_topic_first`, valid only while one waits. Still to build: "a Lead comes first", the shared Opening definition in the Casual Planner, and removing the fixed gap between Curiosities (later moment-to-journey issues).

Zeph is for self-development, which is often painful. On 10–11 Dec 2026 prod showed it holding back turn after turn. The Stage Planner wrote "keep it light, ask nothing" on 13 of 13 Openings for one User ("light mood", "late night", "they're wrapping up"). One broad "struggling" flag (upset, scared, grieving, hurting or overwhelmed) forced Casual, held the Journey, allowed only listening questions and dropped named ideas. A fixed gap of replies between Curiosities hid a topic the User had asked to continue all morning. We decided:

- **Struggling splits into Hurting and Overwhelmed.** Hurting (talking about something painful but able to think about it): Zeph acknowledges it in a line and keeps going, with Journey work, a Lead, its view and its usual directness. Overwhelmed (flooded: says it's too much, panic, can't think, or a fresh shock such as a death that morning, even if they sound calm): today's struggling rules. When unclear, it's Hurting. The Safeguard is unchanged.
- **Holding back needs a reason from a fixed list:** Overwhelmed, they asked to stop or said not now, something urgent or new that matters to them, or a Promised Topic or Lead comes first. A light mood, a short or closing reply, a late hour and "keep it light" are not reasons. Code enforces it: a plan that neither moves the step or aim nor gives a listed reason is retried once, then goes to Casual and is logged.
- **Openings are always taken.** One Opening definition, with examples from prod ("For sure man", "One hundred percent", a complete answer), is shared by the Director and the Casual Planner. At an Opening Zeph asks toward its aim. For a Lead or Promised Topic, Zeph makes an opening within 2 replies with a gentle bridge ("Can I go back to something you said earlier?"). "Never chase" now means not again after a brush-off and never cutting in mid-story.
- **No fixed gap between Curiosities.** Openings, one question per reply and one Lead or Promised Topic push per chat already stop it becoming an interview. Backing off after brush-offs in a row stays. Directness sets how Zeph asks, not how often.

## Considered Options

- **Prompt-only "be less passive".** Rejected: the Director and planners already had "Zeph leads" prompts (ADR-0046) and still held back. Fixed reason lists and code checks make holding back visible and rare.
- **Count stage replies toward the Curiosity pace** (the bug that hid the topic). Rejected for removing the gap: it would still make Zeph wait for no reason the User gave.

## Consequences

- Zeph will raise painful topics more often. The Hurting/Overwhelmed read is the safety line, so its Eval needs cases like calm-sounding fresh grief and a User sliding from Hurting into Overwhelmed mid-chat.
- More planner retries on invalid hold-backs: one extra model call at most, per reply.
- Admins tune the valid-reason list and Opening examples in prompts; prod's Admin-edited Understand Stage Planner prompt needs a hand-merge (ADR-0029).
