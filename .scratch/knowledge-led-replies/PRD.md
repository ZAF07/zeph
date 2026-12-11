# PRD: Zeph guides with Knowledge instead of pinning the User to its theory

Status: ready-for-agent

Sources: `.scratch/knowledge-led-replies/grill-decisions.md` (Q1–Q10, 11 Dec 2026), ADR-0050. Changes ADR-0042, ADR-0045 and ADR-0047. Takes in understand-reflect-act issue 18. Related: moment-to-journey (issues 04 and 05 edit the same Casual Planner prompt).

## Problem Statement

On an Understand Journey, Zeph feels rigid and vague, as if it is trying to pin the User to a point.

On 11 Dec 2026 (13:05–13:17 SGT) the owner chatted with Zeph about friends in Singapore who don't reach out. Read-only checks on prod showed:

- All 9 of Zeph's plans weighed whether its own Formulation fit. Six ended "not enough to judge the Journey yet".
- Its questions came from the Formulation's "still missing" list. Four were either/or ("stopped wanting it, or stopped expecting it?", "relief, or something sadder?"). Seven of 9 replies ended in a question.
- The planner was shown 1 of 77 Knowledge Items and used none. In Understand it may see only constructs and mechanisms, which keeps out nearly all philosophy and mindfulness.
- The User said "I'm still inconclusive on whether I am right or wrong… if you can help then great". Zeph answered about its theory ("that part of the theory doesn't fit so well").
- Mirror, meant to name a pattern, was used to repeat the User's words back.
- A verdict the end-of-Conversation judge reached on Validate the day before was thrown away, so Zeph carried a stale theory into the next chats.

From the User's side, Zeph seems to know nothing about psychology, philosophy or mindfulness, and keeps asking questions to prove something.

## Solution

Zeph **guides**. Each Journey reply helps the User make sense of what they just said. Zeph sees the Knowledge that fits the moment, from any domain, and says what it means for their situation in plain words. Its Formulation is one lens it holds in the background.

The Understand stage, its steps, Exit criteria and Recognition points all stay. Zeph still leads Journeys and still covers what is missing for an accurate recognition, but with one open question at a time and something useful given in between. The Step Check records recognition when the User shows it, including at the end of the Conversation.

Target behaviour (owner):

> User: "I shouldn't be setting expectations on them."
> Zeph: "You can drop the expectation and keep the wish. Is it like that with your mentor too, or is he different?"
> Next reply: no question. Zeph takes what they said and offers something back.

> User: "I'm still inconclusive on whether I am right or wrong… if you can help then great"
> Zeph: "I don't think it's right or wrong. You've kept the want and dropped the demand, and those are different things. Whether they reach out isn't yours to decide. How much you put in is."

## User Stories

**Making sense of the moment**

1. As a User working something out, I want Zeph to respond to what I just said, so that I feel heard and not processed.
2. As a User, I want Zeph to tell me what a fitting idea means for my situation, so that I see it from another side.
3. As a User, I want that in everyday words in a line or two, so that it doesn't read as a lecture.
4. As a User who asks Zeph for help or its view, I want a plain answer first, so that my question isn't skipped.
5. As a User, I don't want Zeph talking about "its theory" unless I've agreed to hear it or I ask, so that the chat is about me.
6. As a User, I want only one idea per reply, so that I can take it in.
7. As a User who is mid-story, I want Zeph to wait until I've finished before offering an idea.
8. As a User who is Overwhelmed, I want no ideas offered, only company.
9. As a User who is Hurting, I still want Zeph to offer a perspective gently.
10. As a User, I want Zeph to stop echoing my words back to me, so that its replies add something.

**Knowledge**

11. As a User on the free Tier, I want Zeph to draw on psychology, philosophy and mindfulness alike, so that it uses whichever fits.
12. As a User, I want Zeph to bring an idea only when it truly fits what I'm going through, so that a typo or small talk doesn't trigger one.
13. As a User in ordinary chat, I want the same quality of fit as on a Journey, so that Zeph is useful everywhere.
14. As a User who asks "where does that come from?", I want Zeph to name the idea and its source, so that I can trust it or read more.
15. As a User, I don't want jargon or the name of a school unless I ask.
16. As a User on the free Tier, I want an idea explained, not handed to me as homework, so that Understand stays about seeing, not doing.
17. As a paying User, I want Reflect and Act to give me guided work and change, so that the paid Tiers are worth it.
18. As a User, I want Zeph's own possible reason about me kept until I say I want to hear it.

**Guiding on a Journey**

19. As a User, I want Zeph to bring a Journey up itself at the first calm moment of a chat, about my life and not about a theory.
20. As a User, I want open questions I can answer any way, so that I'm not boxed into two prepared answers.
21. As a User, I never want two question-led replies in a row, so that it doesn't feel like an interview.
22. As a User, I want Zeph to stay with a topic while I'm on it, so that we get somewhere.
23. As a User who drifts off the topic, I want Zeph to pull me back warmly a couple of times, so that the Journey isn't lost.
24. As a User who keeps drifting, I want Zeph to ask whether to carry on now or later, and to come back at the time I give.
25. As a User, I want Zeph to still ask about what it doesn't know yet, so that what it concludes about me is accurate.
26. As a User, I want Zeph to ask whether its idea rings true and where it doesn't, once, after sharing it.
27. As a User, I want to be asked to put things in my own words, so that the understanding is mine.

**Recognition**

28. As a User, I want something I recognise about myself to be recorded when I say it, even if Zeph didn't ask.
29. As a User, I want it recorded even if I said it during ordinary chat later in the Conversation.
30. As a User, I want a recognition to rest on my own words and real moments, so that a bare "yes" isn't taken as one.
31. As a User, I want Zeph to drop or rewrite an idea I've shown doesn't fit, by the end of that Conversation, so that it doesn't carry a stale one into the next chat.
32. As a User on the free Tier, I want the Understand stage to still lead somewhere: a recognised Formulation on my Dashboard.

**Admins and the owner**

33. As an Admin, I want the new Move "Offer a perspective" in the Moves list, editable like any other.
34. As an Admin, I want my edited prompts and Moves kept on deploy, with hand-merge steps for prod.
35. As an Admin, I want the Model Call Log to show which Knowledge Items the Fit Check picked and which the planner used.
36. As an Admin, I want the log to show when a planner was asked again because it asked two questions in a row.
37. As the owner, I want my 13:05 chat replayed in the running app with each pair of planner and Response Composer models (Haiku and Sonnet), so that I choose models on evidence, with cost and wait per reply.
38. As the owner, I want prod counts per User per week (Journey replies that used Knowledge, question-led replies in a row, Offer a perspective and how it landed, step verdicts applied at Conversation end), so that I can see it working.
39. As the owner, I want Eval cases added but never run without being asked, because Evals cost money.

## Implementation Decisions

**Knowledge Fit Check (one path for Casual and Understand)**

- The Fit Check is shown a short card for every published Knowledge Item of an active item: name, what it is, when it fits. It answers up to 3 item numbers, best first, or none. A failed call keeps none.
- Its other input is "what the User is going through": the Understanding's "They mean", the current Message, and the User's last few texts in this Conversation.
- The Casual knowledge search no longer feeds the Fit Check. Search is kept for one job: when the published items pass an Admin-set number (start at 300), it trims the cards to the best 100 before the check. Design for many Users: the cards are built once per knowledge publish, not per reply.
- The Casual Planner and the Understand Stage Planner both get the picked items in full, as they get their candidates today. The Understand planner also always gets the Formulation's own item.
- Any item type may be picked for an Understand or Casual reply. The type limit on Understand's extra items is removed. Reflect and Act keep their own lists.

**Saying an idea**

- The Knowledge Point may reach the reply at every Understand step, Explore included, when it draws on an item other than the Formulation's own.
- The guard on saying the possible reason narrows: it holds back only the Formulation itself and any point drawn from the Formulation's own item, until Share's permission is given.
- A point from a practice explains only. The planner prompt says so, with examples ("want and demand are different" yes; "try rewriting your musts this week" no).
- Naming an idea or its school stays tied to the User asking (the existing "point names idea" flag and claims).
- Dropped while Overwhelmed, as today.

**Understand Stage Planner**

- Its job in the prompt becomes: help them make sense of what they just said. The Read answers "what are they going through, and what explains it?", not "does the theory fit?".
- Four rules for the reply's aim: answer what they said or asked first; say what a fitting idea means for their situation; no talk of the theory outside Share unless asked; ask only a real, open question.
- The evidence gaps and the Recognition points not yet shown stay in its input, under the heading "what Zeph doesn't know yet". The prompt says they never set the reply's job and may shape one open question about the User's life. The "What Zeph could ask" list is removed from its input, since its ready-made questions invite pinning.
- No either/or with two prepared answers: prompt guidance with examples of pinning and guiding.
- The plan form gains one field: whether the reply asks a question.
- The lead-in at an Opening is about the User's life (something they said, and how it sits now), never the theory's gap.
- The step, its goal and Exit criteria stay in its input, and it still flags the Step Check.

**No two question-led replies in a row on a Journey (code)**

- Code looks at the previous Stage Plan for the same Journey in this Conversation. If it asked a question and the new plan asks one too, the planner is asked once more with a note. If it still asks, the Reply Brief tells the Response Composer to ask nothing.
- Not counted as questions for this rule: Share's "want to hear what I've noticed?", the drift ask "carry on now or later?", a Reflect or Act invitation, and a reply to a question the User asked Zeph that needs one back to answer it.
- The Casual rule for Moves that ask a question is unchanged.

**Moves**

- New Move "Offer a perspective". When it fits: they are working something out and a fitting idea would let them see it from another side. How to do it: say what the idea means for their situation in a line or two, in their words, as a way of looking at it, not a verdict; no jargon; leave it with them. It does not ask a question.
- Added to the Moves the Understand Stage Planner may make, and offered to the Casual Planner through the Needs that allow it.
- Mirror's wording gains: repeating their words back is not a Mirror.
- Shipped by migration that keeps an Admin's edits to Moves and to the Understand Moves setting. Move Outcomes track the new Move like any other.

**Director**

- No change to holding a Journey, Openings, the Due Journey or Drift. The owner's chat was correctly held for 9 turns; the fault was in the plans.

**Step Check and Conversation end**

- Conversation-end Journey judging applies its verdict on any open Understand step, from the whole Conversation, Casual turns included. The rule that leaves a reached Validate to the mid-Conversation Step Check is removed.
- It follows the Step Check's rules: Admin-written Exit criteria, quotes word for word in the User's own messages, and for Validate the three endings (recognised, revised, rejected). A revised verdict runs the Formulation rewrite as the Step Check's does.
- Recognition points shown during the Conversation, on any turn, are kept the same way.

**Prompts and settings**

- Changed seed prompts: Understand Stage Planner, Casual Planner (knowledge section and the new Move), Knowledge Fit Check, Journey judging. Each ships with a migration using `reload_prompt_unless_edited`.
- Prod's Understand Stage Planner prompt is Admin-edited: write hand-merge steps into the issue and the prompt edits guide.
- The Casual Planner prompt is also edited by moment-to-journey issues 04 and 05 (the Learning Aim paragraphs). This feature edits its knowledge paragraphs; merge keeping both.
- New Platform Setting: the item count past which search trims the Fit Check's cards.

**Logs and measures**

- The Model Call Log shows, per reply: the items the Fit Check picked, the items the planner chose, the Move, whether the plan asked a question, and whether the planner was asked again for asking twice in a row.
- Prod counts (Q10) come from read-only selects on Stage Plans, Casual Plans, Move Outcomes, Journey Steps and the Model Call Log, per User per week, in the User's own time zone.

## Testing Decisions

- **A good test checks what a User or Admin would see:** what Zeph sent, what each step was shown, and what was saved. Never how a function did it.
- **Seam 1, the main one: whole-app "World" tests.** A Telegram update goes into the webhook, the scripted chat model answers each call by its prompt, with real Postgres and a controlled clock. Prior art: the drift tests, the Understand Stage Planner tests, the recognition tests, the Casual Knowledge Point tests. Scenarios:
  - The owner's 13:07 and 13:11 messages on a Validate Journey: the Fit Check is shown a card for every published item; the planner is shown the picked items of any type plus the Formulation's own; the reply carries the planner's point.
  - Explore step: a point from another item reaches the reply; a point from the Formulation's own item does not.
  - Two plans in a row that ask → the planner is asked again → the second reply asks nothing. Share's permission ask and the drift ask are not blocked.
  - Offer a perspective is offered to both planners, saved on the plan, and gets a Move Outcome at Conversation end.
  - Validate in progress, the Director goes Casual, the User settles it, the Conversation ends → the step is recognised, revised or rejected (issue 18's test). A revised verdict rewrites the Formulation.
  - A Recognition point shown on a Casual turn is kept at Conversation end with its quote.
  - Casual reply: the Fit Check gets all cards and "none" leaves the planner with no items (small talk).
  - Overwhelmed: no Knowledge Point reaches the reply.
  - A lunch drift during a Journey still gets the pull-back (existing drift test still passes).
- **Seam 2: pure rule functions**, for rules with edge cases. Prior art: the stage knowledge tests, the Fit Check tests, the Step Check rules tests, the tests for Moves that ask a question. Cases:
  - Building cards; reading the Fit Check's answer (cap 3, unknown numbers, none, failed call).
  - Trimming cards only past the setting.
  - Which points the possible-reason guard holds back, by step and by item.
  - The question rule: previous asked or not, the exempt asks, a different Journey, a new Conversation.
  - Which Conversation-end verdicts are applied to which Understand step.
- **Each migration gets its own test** (prompts kept when edited, the new Move, the Understand Moves setting, the new setting).
- **Evals:** cases for the Fit Check's picks (the owner's chat; small talk picks none), guiding vs pinning aims, and the Conversation-end verdicts. Added, not run; ask the owner before any run.
- **/run in the running app:** replay the owner's 13:05 chat with a fake User, once per model pair (planner / Response Composer): Haiku / Sonnet, Sonnet / Sonnet, Sonnet / Haiku, Haiku / Haiku. The owner judges each against the target behaviour and gets the cost and wait per reply for each.
- Checks: `uv run pytest` (related tests while working), `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`.

## Out of Scope

- The Reflect and Act Stage Planners: their knowledge lists and prompts stay.
- Changing how the Director picks a Direction, Openings, the Due Journey or Drift.
- Moment-to-journey's work (Leads, Promised Topics, Occasions, the Casual Planner's Opening rules).
- A Formulation rewritten to cover a reaction and its opposite (grounded in the Rejection sensitivity item's own claim).
- Writing new Knowledge Items, and a better embedder.
- Pricing or packaging of the Tiers.
- Choosing the models: the replay informs it and the owner sets them in Admin settings.

## Further Notes

- Zeph is never passive: no rule here is a reason to hold back. The question rule limits asking twice in a row, not leading; the reply in between offers something.
- The testing User loses nothing. Open Journeys, Formulations and Recognition points keep working; the next Conversation end may close a Validate that has been stuck.
- One more cheap model call per Understand reply (the Fit Check, about 6,000 tokens in), and about 3,500 more tokens on each Casual Fit Check.
- Times are always in the User's own time zone, and logs and reports name the zone.
- Evals cost money: ask the owner before each run.
