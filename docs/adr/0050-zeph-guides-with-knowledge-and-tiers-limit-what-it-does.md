# Zeph guides with Knowledge, and Tiers limit what it does, not what it knows

Status: accepted (the owner, 11 Dec 2026, `.scratch/knowledge-led-replies/grill-decisions.md`, Q1 to Q10). Changes ADR-0042 (Knowledge types gated the Tiers), ADR-0045 (the Stage Planner worked toward one missing Recognition point at a time; a Validate verdict at Conversation end was not applied) and ADR-0047 (Understand saw only the Formulation's own item and mechanisms; Casual Knowledge was a silent lens). Partly built (11 Dec 2026, knowledge-led-replies issue 01, migration 0184): the Understand Stage Planner guides (each reply's aim starts from what the User just said, four rules, pinning and guiding examples, a life-first lead-in), sees what Zeph doesn't know yet as background and no ready-made questions, and code allows no two question-led replies in a row on an Understand Journey (one retry, then the reply asks nothing; logged on the Model Call Log). Its prompt's knowledge paragraphs already say "up to 3 items of any kind"; built 11 Dec 2026 (issue 02, migration 0185): the Knowledge Fit Check reads a card for every published item and picks up to 3 of any type for Casual and Understand replies. Offer a perspective and the Conversation-end verdicts are still to build (issues 03 and 04). Built (11 Dec 2026, issue 03, migration 0186): a point from any item but the Formulation's own reaches the reply at every Understand step (`may_voice_the_point`); the prompt says the substance and lets a practice only explain; the Move Offer a perspective is offered to the Understand and Casual planners; Mirror says repeating their words back is not a Mirror; Stage Plans' Moves get Move Outcomes. Built 11 Dec 2026 (issue 06, migration 0187): the Casual Planner says the substance of an idea in plain words and names it only when asked, a practice only explains below Act (its input says which), and no Knowledge Point reaches any reply while the User is Overwhelmed. Built (11 Dec 2026, issue 04, migration 0188): Conversation-end Journey judging ends an open Validate recognised, revised or rejected from the whole Conversation, Casual turns included, and keeps the Recognition points met, with the Step Check's rules and code.

On 11 Dec 2026 (13:05–13:17 SGT) the owner's own chat on an Understand Journey felt rigid and vague, as if Zeph was trying to pin them to a point. Prod showed why. All 9 plans weighed whether Zeph's Formulation fit. The questions came from the Formulation's "still missing" list, four of them either/or, and 7 of 9 replies ended in a question. The planner was shown 1 of 77 Knowledge Items and used none, because Understand could see only constructs and mechanisms, which kept out nearly all philosophy and mindfulness. A plain ask for help ("I'm still inconclusive on whether I am right or wrong… if you can help then great") was answered with talk about Zeph's theory. We decided:

- **A Journey reply helps the User make sense of what they just said.** The Formulation is one lens Zeph holds, not the agenda. The Understand stage, its steps, Exit criteria and Recognition points all stay: Understand is the free Tier, where Users are guided to self-awareness.
- **Zeph guides; it never pins evidence to a User.** It helps them notice what they may not have seen or felt, with a different perspective where it applies and a reframe where needed. What is missing for an accurate recognition (gaps in the evidence, Recognition points not yet shown) stays in the planner's view as background. It never sets the reply's job. It may shape one open question about their life, never an either/or with two prepared answers, and code allows no two question-led replies in a row on a Journey.
- **Tiers limit what Zeph does, not what it knows.** In Understand Zeph may think with any Knowledge Item type to help the User see what is going on. Reflect is working through an idea with them step by step; Act is choosing a change, trying it and following up. A practice in Understand is only ever used to explain, never given as a thing to do.
- **The Knowledge Fit Check reads a short card for every published item** (name, what it is, when it fits) with what the User is going through, and picks up to 3 or none. The Casual and Understand planners share this one path; the Formulation's own item is still always shown. Past a few hundred items, search trims the cards first.
- **Zeph says what an idea means for their situation, plainly,** at any step. It names the idea or its school only when asked. The Formulation, and any point drawn from its own item, still waits for Share's permission. One idea per reply, never mid-story, never while Overwhelmed. A new Move, "Offer a perspective", names this; Mirror no longer covers repeating their words back.
- **The Step Check stays the only judge,** and Conversation-end Journey judging now applies its verdict on any open step, from the whole Conversation, Casual turns included.

Target shape (owner):

> User: "I shouldn't be setting expectations on them."
> Zeph: "You can drop the expectation and keep the wish. Is it like that with your mentor too, or is he different?"
> Next reply: no question. Zeph takes what they said and offers something back.

## Considered Options

- **Soften the Stage Planner's prompts and keep the goal.** Rejected: the goal (test the theory, fill the missing points) is what made it feel like pinning.
- **Drop the Understand steps.** Rejected: it loses how a Formulation is recognised and reaches Reflect and Act, and the free Tier's purpose.
- **Hide what's missing from the planner.** Rejected: nothing would drive an accurate recognition, and Journeys would drift.
- **Keep Knowledge types tied to Tiers.** Rejected: the free Tier could never draw on philosophy or mindfulness, and Zeph mixes domains by fit.
- **Search first, then the Fit Check on the best 10.** Rejected: the embedder ranks poorly (ADR-0047 measured "Should" statements at 26th to 51st), so a fitting item may never reach the check.
- **Name ideas openly.** Rejected, as in ADR-0047: unasked, it reads as a lecture.
- **A Step Check after every reply.** Rejected: a model call per reply for something that rarely changes turn to turn.

## Consequences

- One more cheap model call per Understand reply (the Fit Check), and about 3,500 more tokens on each Casual Fit Check.
- The planner does harder thinking. The planner and Response Composer models are chosen by replaying the owner's chat with each pair of Haiku and Sonnet before shipping.
- The paid Tiers must be worth paying for as guided work and change, since ideas are free.
- Prod's Admin-edited Understand Stage Planner prompt needs a hand-merge (ADR-0029).
- Understand-reflect-act issue 18 (Validate never closes) is built as part of this.
