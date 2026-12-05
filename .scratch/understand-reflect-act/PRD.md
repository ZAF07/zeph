# PRD: Understand, Reflect, Act: Zeph guides Users through a Journey of self-development

Status: ready-for-agent

Decisions in full, with examples and evidence: `GRILL.md` next to this file (D1–D27). ADR-0042. Terms: CONTEXT.md, "Journey" section.

## Problem Statement

Zeph is live and still feels passive. It chats, remembers and notices Patterns, but it has no direction: nothing says what matters next for a User, so each Conversation drifts.

From the User's side:

- Zeph asks lots of small follow-ups ("did you get the litter box?") that feel caring but lead nowhere. In production, 84 of Zeph's saved questions are look-backs and only 6 have a goal; none (other than 3 Share ones) is tied to a Formulation.
- When Zeph offers a possible reason why they do something, it can rest on the wrong kind of knowledge. 10 of 15 production Formulations link a practice or a philosophical concept, so the "reason" reads as a description of what they do ("they may reach for a short, structured pause"), not a why.
- Once they recognise something about themselves, nothing happens next. Zeph doesn't help them see what it means for their life, where it came from, or how to change it.
- They can't see any progress. The Dashboard's Home and Memories pages show lists of facts that don't add up to anything.

From the owner's side:

- The knowledge base stores a type for every item (construct, mechanism, practice, concept) that nothing reads, and it lacks what Zeph would need to guide reflection or a practice (origins, reflection questions, steps, dose, safety).
- The placeholder plans (Free, Plus, Pro) don't describe what Zeph will sell.

## Solution

Zeph helps each User in three stages, each a Tier:

1. **Understand** (free): Zeph and the User come to understand what the User is like and why. Conversations → Observations → Patterns → Formulations, explored together until the User recognises one and the evidence backs it (Supported and relevant). Formulations rest only on construct and mechanism knowledge.
2. **Reflect**: for a Supported Formulation, Zeph guides the User through what it means for their life, where it came from, what it gives and costs, and how it links to their other Patterns, until they say in their own words what they now see. That is kept as a **Reflection**.
3. **Act**: Zeph helps the User make the change they want: choose it, pick a practice, plan when and where, try it with **Journey Follow-ups** at times they agreed, and review whether it is working. That is kept as a **Change Plan**.

Each Formulation has a **Journey** through these stages, made of fixed **Journey Steps**. Zeph always knows the next step of each active Journey and steers toward it at natural openings, while casual conversation stays the base. It invites the User before each stage ("want to look at what it means for you? now or another day?"), follows up at the exact times agreed, and backs off when the User isn't keen.

Zeph also keeps a **Life Map**: for each part of life (work, family, partner, friends, health, money, home, interests, goals, values), what it knows and what a close friend would know that it doesn't yet. Every question Zeph saves now has a purpose: fill a Life Map gap, or move a Journey forward.

Knowledge stays shared by all; what is paid is the experience. A lower-Tier User gets a generic answer from the same knowledge; a higher Tier gets the depth (origins, reflection questions, practice steps, dose, follow-ups). Safety notes are never held back.

The Dashboard keeps its design but shows what matters: Home becomes "Your journey" and Memories becomes the Life Map.

## User Stories

### Tiers

1. As a User, I want to have one Tier (Understand, Reflect or Act), so that what Zeph does with me matches my plan.
2. As a User, I want each Tier to include everything in the Tiers below it, so that upgrading never takes anything away.
3. As a User, I want to see my Tier on the Dashboard's Plan card, so that I know what I have.
4. As an Admin, I want to set a default Tier for everyone, so that new Users start where I choose (Understand to start).
5. As an Admin, I want to set one User's Tier, so that friends testing the MVP can try Reflect and Act before billing exists.
6. As an Admin, I want setting a User back to match everyone's default to drop their own Tier, so that it works like Feature switches.
7. As a User who moves to a lower Tier, I want my history kept, so that I lose nothing I made.
8. As a User who moves to a lower Tier, I want half-done Reflect and Act steps to pause rather than vanish, so that I can pick up if I upgrade again.
9. As a User on a lower Tier, I want Zeph never to push me to upgrade in chat, so that I never feel sold to, especially when I'm struggling.
10. As a visitor, I want the Pricing page to describe Understand, Reflect and Act and what each includes, so that I know what I'd get.
11. As an Admin, I want the Pricing Copy reloaded only where I haven't edited it, so that my wording is kept.

### Understand: Formulations rest on the right knowledge

12. As a User, I want a possible reason why I do something to rest on an idea about what people are like or why they do things, so that it is a real explanation, not a description of an exercise.
13. As a User, I want Zeph to draw on psychology, philosophy and mindfulness alike, so that the best-fitting idea is used whatever its school.
14. As the owner, I want the Formulation knowledge search to return only construct and mechanism knowledge, so that no new Formulation links a practice or a concept.
15. As the owner, I want existing Formulations and Curiosities left as they are, so that the new rules apply from release without a cleanup.

### Act Tier: asking for help directly

16. As an Act Tier User with no Formulation on a topic, I want Zeph to say it can suggest practices now and ask whether I'd also like to understand why first, so that I choose how deep to go.
17. As an Act Tier User, I want to start understanding now, so that Zeph makes a Formulation from what I just told it and we begin at once.
18. As an Act Tier User, I want a Formulation made from my own words to be told to me straight away, so that I don't wait for a second Conversation.
19. As an Act Tier User, I want my "this is me" to count as describing the behaviour, not agreeing with Zeph's reason, so that Zeph still checks whether its reason fits.
20. As an Act Tier User, I want Zeph to say honestly when no idea fits what I described, and offer practices instead, so that it never makes up a reason.
21. As an Act Tier User, I want to say "another time" and give a time, so that Zeph follows up exactly then.
22. As an Act Tier User, I want to get practices now and also start understanding why, now or on a day I pick, so that I don't have to choose one.
23. As an Act Tier User with open Formulations that aren't Supported yet, I want Zeph to say it has noticed something and has its own theories, and ask whether I want to hear them or get practices now, so that I decide.
24. As an Admin, I want each of these moments to have a list of example lines I can add to, edit and remove, so that Zeph words them in its own voice in their spirit, not from one fixed script.

### Journeys

25. As a User, I want each Formulation I recognise to lead on to Reflect and then Act, within my Tier, so that understanding turns into meaning and change.
26. As a User, I want Zeph to ask me before each new stage starts, and whether now or another day, so that nothing deep starts without my say.
27. As a User, I want Zeph to know where we are with each of my Journeys, so that it picks up where we left off.
28. As a User, I want more than one Journey to be active at a time, so that different parts of my life can move along.
29. As an Admin, I want to set how many Journeys can be active and how many Formulations can be Exploring at once, so that I can tune it from using Zeph myself.
30. As a User, I want Zeph to move a Journey forward only at a natural opening (a pause, a topic winding down, a casual hello, or something I said that leads there), so that it never pulls me away from what I'm telling it.
31. As a User, I want Zeph to pick the Journey that fits what I'm talking about, so that the conversation stays natural.
32. As the owner, I want code to order each reply's Journey Next Steps (a follow-up time that has come, then closest in meaning to the latest message, then waiting longest) and the Reply Plan to choose one or none, so that code caps and the model chooses.
33. As a User, I want Zeph never to push a Journey while I'm struggling, so that it listens first; a crisis always comes first.
34. As a User, I want a limit on how often Zeph raises my Journeys on its own each week, so that it isn't pushy.
35. As an Admin, I want to set that weekly limit, so that I can tune it.
36. As a User, I want Follow-ups I agreed to and topics I raise myself not to count toward that limit, so that the limit never blocks what I want.
37. As a User, I want two brush-offs on a Journey step to pause it until I bring the topic up, so that Zeph reads my signals.
38. As a User, I want "not now" to be treated as "ask me when", so that Zeph schedules it rather than dropping it.
39. As a User, I want my first "I don't want to go on with this" to pause the Journey for a while, then be asked once more, gently, so that one bad day doesn't end it.
40. As a User, I want a second "no" to end the Journey and delete it and its steps, so that Zeph stops for good.
41. As a User, I want what I wrote in a Reflection or Change Plan kept when a Journey ends, so that it stays mine until I delete it.
42. As an Admin, I want to set how long a Journey pauses after a first "no", so that I can tune it.

### Reflect

43. As a Reflect Tier User, I want Zeph to help me see where a recognised Pattern shows up in my life, so that I see its reach.
44. As a Reflect Tier User, I want Zeph to help me explore where it came from (my history, family, formative moments), so that I understand why I am who I am.
45. As a Reflect Tier User, I want the origins step skipped if I avoid it, and asked only when things are calm, so that painful history is never forced.
46. As a Reflect Tier User, I want Zeph to help me see what the Pattern gives me and what it costs me, so that I see why it persists.
47. As a Reflect Tier User, I want Zeph to show me how it links to my other Patterns, so that I see the bigger picture.
48. As a Reflect Tier User, I want Zeph to bring in a philosophical or contemplative idea as a lens where it fits, at any step, so that I see it differently, without being lectured.
49. As a Reflect Tier User, I want to sum up in my own words what I now see, and have it kept as a Reflection, so that I can come back to it.
50. As a Reflect Tier User, I want to reach a step early by going there on my own, so that the steps follow me, not a script.

### Act

51. As an Act Tier User, I want to say what I want to be different, in my own words, so that the change is mine.
52. As an Act Tier User, I want Zeph to suggest one or two practices that fit, and let me choose, so that I try something that suits me.
53. As an Act Tier User, I want the practice's exact steps, how long and how often, so that I can actually do it.
54. As an Act Tier User, I want to plan when and where I'll do it, so that it fits my life.
55. As an Act Tier User, I want Zeph to follow up at the exact times we agreed, so that it works like an accountability partner.
56. As an Act Tier User, I want Zeph to know the usual obstacles and help me through them, so that I don't give up at the hard part.
57. As an Act Tier User, I want a review about two weeks in, so that we see if it's working.
58. As an Act Tier User, I want Zeph to judge from what I say, not from exact words, whether it has become part of my life, needs adjusting or isn't working, so that I can talk normally.
59. As an Act Tier User, I want Zeph to ask when it isn't sure how it's going, so that it doesn't guess.
60. As an Act Tier User, I want "needs adjusting" to take us back to the plan, and "not working" to a different practice, so that we keep going.
61. As an Act Tier User, I want to change my Follow-up times, so that the plan fits my week.
62. As an Act Tier User, I want to set a goal of my own (e.g. run a marathon) with no Formulation behind it, so that Act helps with any change I want.
63. As an Act Tier User, I want my Change Plan kept and shown on the Dashboard, so that I see my progress.

### Journey Follow-ups

64. As a User, I want a Follow-up to arrive at the exact date and time I agreed, so that I can rely on it.
65. As a User, I want Follow-ups to come first and not be blocked by Check-in limits or Quiet Hours, so that the time I chose is kept.
66. As a User with Check-ins switched off, I want Follow-ups I agreed to still to come, so that my plan works.
67. As a User who paused Check-ins, I want Follow-ups held and Zeph to ask me for a new time next time we talk, so that my pause is respected.
68. As a User who is chatting when a Follow-up is due, I want it woven into the reply, so that I don't get a separate message mid-conversation.
69. As a User, I want regular Check-ins never to repeat what a Follow-up just asked, so that I'm not asked "how's that goal going?" twice.
70. As an Admin, I want a regular Check-in skipped within a set window after a Follow-up, so that Users aren't messaged twice.

### Life Map and purposeful Curiosities

71. As a User, I want Zeph to know my life the way a close friend would (work, family, partner, friends, health, money, home, interests, goals, values), so that it understands me as a whole person.
72. As a User, I want Zeph to notice what it doesn't know yet about a part of my life and ask about it at natural moments, so that it gets to know me without interrogating me.
73. As a User, I want what I tell Zeph tagged with the parts of life it's about, so that Zeph's picture of me is organised.
74. As the owner, I want each life area to have a checklist of what a close friend would know, so that "missing" is concrete.
75. As an Admin, I want to edit each life area's name and description, so that the wording fits.
76. As the owner, I want a Conversation-end step that updates, for each life area the Conversation touched, what Zeph knows and what is missing, so that the Life Map stays current.
77. As the owner, I want Life Map gaps to replace Fill a gap, so that there is one way Zeph finds what it doesn't know.
78. As the owner, I want every saved Curiosity to have a purpose (Life Map or Journey), a Goal and a target (a life area or a Journey Step), so that Zeph never asks aimlessly.
79. As the owner, I want a Curiosity missing any of those not saved, checked by code, so that the rule can't be skipped by a prompt.
80. As the owner, I want every Learning Aim to state its purpose (Life Map, Journey or Natural chat), so that even casual chat has a reason.
81. As a User, I want casual chat to stay natural, so that I keep opening up.

### Everyday replies and knowledge depth

82. As a User on any Tier, I want Zeph to share what it knows when I ask, so that I always get a helpful answer.
83. As a User, I want Zeph never to label me with a trait unless it's a Formulation it has told me, so that I'm never diagnosed.
84. As a User, I want a possible why offered as a question, an idea shared as a way of seeing (never preached), and a practice offered as "want to try…?", so that each kind of idea is used in the right way.
85. As an Understand or Reflect Tier User, I want a generic answer about a practice, so that I'm helped even without Act.
86. As the owner, I want code, not the model, to decide which knowledge fields reach each prompt by Tier, so that a lower-Tier reply can't use higher-Tier depth even by accident.
87. As a User on any Tier, I want Zeph always to know when a practice or idea isn't right for someone, so that safety is never paid for.

### Knowledge base and pipeline

88. As the owner, I want each knowledge type to have the fields its stage needs, so that every field has a reader and none is collected for nothing.
89. As the owner, I want constructs and mechanisms to carry how they tend to develop, so that Reflect can explore origins.
90. As the owner, I want concepts to carry reflection questions, common misreadings and when not to use them, so that Zeph guides reflection without misleading.
91. As the owner, I want practices to carry steps, dose, when not to use them, signs they're working and common obstacles, so that Act can guide, follow up and review.
92. As the owner, I want knowledge items linked (a concept pairs with, and a practice targets, a construct or mechanism), so that a Journey finds the right concept and practice for a Formulation.
93. As the owner, I want a meaning search filtered by type as a backup when links are missing, so that a Journey still finds something that fits.
94. As the owner, I want the pipeline to require each type's fields, refuse fields that don't belong to the type, and refuse links to items that don't exist, so that bad items never reach review.
95. As the owner, I want every field elaborated to a set minimum, so that Zeph can act on it, never a vague one-liner.
96. As the owner, I want the pipeline's agent instructions written for Claude Code agents (one source of truth for field rules, a good and bad example per field, exact output shapes, a line-by-line critic checklist, commands to run), so that runs are reliable.
97. As the owner, I want new batches to propose links and fill gaps (every construct and mechanism with at least one concept and one practice), so that every Journey has somewhere to go.
98. As the owner, I want an idea with both a why and a lens split into a mechanism and a concept item, so that Formulations can use the why.
99. As the owner, I want every existing item re-run and re-approved with its new fields before release, so that dev and production have filled columns, not empty ones.
100. As the owner, I want the loader to write the new columns and links on deploy, so that production gets them with the code that reads them.

### Dashboard

101. As a User, I want Home to show "Your journey": my active Journeys with their stage and next step, my recognised Formulations, my Reflections and my Change Plans, so that I see my progress.
102. As a User, I want Memories to show my Life Map (what Zeph knows in each part of my life) and my Patterns, so that I see how Zeph sees me.
103. As a User, I want to delete any Reflection or Change Plan, so that I control my own data.
104. As a User, I want "What helps you" gone, so that the page shows only what matters to me.
105. As a User, I want the Dashboard to look the same as today, so that nothing feels unfamiliar.

## Implementation Decisions

### Tier
- A Tier per User: Understand, Reflect or Act (ordered; each includes the ones below). An everyone-default (Understand) plus a per-User override, set by Admins, the same way Feature switches work. Not a Feature.
- Core asks one question: does this User's Tier include a stage. Every Reflect and Act behaviour, and the tier gating of knowledge fields, goes through it.
- Downgrade: stored Journeys, steps, Reflections and Change Plans are kept; Zeph starts no new step above the Tier; steps above it pause.
- Admin API and page to set the default and a User's Tier; the User's Dashboard reads it for the Plan card.

### Knowledge base
- New nullable columns on `knowledge_versions`: `origins` (construct, mechanism); `reflection_questions`, `misreadings` (concept); `steps`, `dose`, `signs_its_working`, `obstacles` (practice); `not_when` (concept, practice). The exact shapes (text or list) are settled in the first issue and mirrored in the pipeline template. A check constraint keeps each field to its types.
- A new link table between knowledge items: (from item, to item, kind) where kind is `pairs_with` (concept → construct/mechanism) or `targets` (practice → construct/mechanism). Linked by item, so links survive new versions.
- `knowledge_versions.content` stays bookkeeping (the loader's file hash); nothing new goes there.
- `KnowledgeEntry` gains the item's type and the new fields. The knowledge-base port gains: search filtered by a set of types, and "linked items of a kind for an item".
- One function builds the knowledge text for a prompt from an entry, a Tier and the step's needs, and is the only place fields are gated. `not_when` always passes.
- The Formulation knowledge search (Conversation end and made-at-once) is filtered to construct and mechanism.
- Everyday reply knowledge: all types, every Tier; the reply is told each entry's type with one rule per type (construct never a label unless a told Formulation; mechanism a question; concept a way of seeing, never preached; practice "want to try…?").
- The approved-knowledge loader reads the new fields and links from the item JSON and writes them; links to unknown slugs are refused.

### Knowledge pipeline (lands with the migration, not before)
- Template gains the new fields and a `links` block (`pairs_with`, `targets` by slug).
- Lint: required fields per type, fields refused for the wrong type, link slugs must exist (in items or the database), per-field minimum depth.
- Writer, load and approve scripts write the new columns and links.
- Agents: researcher researches the per-type fields; fact-checker puts origins, dose and `not_when` in the ledger with sources; item-writer fills fields and links from the ledger; item-critic checks each field against item-craft's minimums, with a "right type?" check; item-craft is the single source of truth for field rules, with good/bad examples and depth minimums; find-items proposes links and fills link gaps; FLOW review covers fields and links.
- Every existing item is reviewed for a split (a concept with a why half), then re-run to a new version with fields and links, and approved, before release.

### Journey
- New tables: `journeys` (user, formulation (nullable for an Act goal with no Formulation), stage, status: active, paused, ended; pause-until; "no" count; brush-off count since last User mention) and `journey_steps` (journey, stage, step, status: pending, in progress, reached, skipped; goal; scheduled time; reached time; outcome).
- Steps are fixed in code per stage. Reflect: meaning, origins (optional, high sensitivity), costs and gains, links (skipped with no other Formulation), what I see now. Act: choose a change, pick a practice, plan, try and follow up, review.
- A pure Journey rules module: next step, moving on, skipping, pausing, brush-offs, the two-"no" stop, ordering active Journeys' next steps for a reply, the weekly cap (Zeph-raised only), never while struggling, the active and Exploring limits. All limits and times are Admin settings (active Journeys, Exploring at once, weekly cap, pause after first "no", Follow-up/Check-in window, Review after days).
- Stage start: when a Formulation becomes Supported and relevant and the Tier includes Reflect, an invitation step is due; the same after a Reflection for Act. The invitation is a Journey Curiosity; the User's answer (now, a time, not now, no) is judged at Conversation end.
- The current step's goal becomes the Learning Aim (purpose Journey) when the Reply Plan picks it, or a Curiosity with purpose Journey, linked to the step. Delivery, pacing and outcomes reuse Curiosities (ADR-0041); no `moves` table.
- The Reply Plan is shown the ordered next steps of active Journeys, each with its goal and the gated knowledge for that step, and names the one it takes (or none). Code keeps only steps it was shown.
- Conversation end: one Journey judging step for the Journeys raised in the Conversation: which steps were reached, the User's answer to an invitation, brush-offs, "no", Act Review results by meaning (made part of life, needs adjusting, not working, unsure). Code applies the result.
- Reflection: stored in the User's words when "what I see now" is reached; one per Journey. Change Plan: goal, chosen practice (knowledge version), plan (when, where, how often), Follow-up times, tries with how each went, Review result. Both User Memory: deletable by the User, removed by Delete My Data and Account Deletion; Admins see only counts.
- Deleting a Journey (second "no", or deleting its Formulation or Pattern) deletes its steps; its Reflection and Change Plan are kept (they are the User's own words) until the User deletes them, Delete My Data or Account Deletion.

### Act Tier direct ask
- The Reply Plan recognises an Act Tier User asking for help on a topic and is shown which case applies (no Formulation on the topic; open but not Supported Formulations) with that moment's example lines.
- "Start now": a made-at-once path: the User's message is kept as an Observation at once (exact quote rule as today), the knowledge search runs over construct and mechanism, the model writes a Formulation tied to that Observation with no Pattern, linking one shown entry or none. It starts Exploring and is said in the same reply. None fits: Zeph says so and offers practices. The User's statement doesn't set recognised.
- "Another time": Zeph asks when; the agreed time is stored as a Journey Follow-up.
- "Practices now": an Act Journey starts at "pick a practice" (no Formulation: practices found by meaning over practices).

### Journey Follow-ups
- Stored on the Journey Step with the exact time agreed (in the User's time zone).
- A separate scheduled job, apart from the Check-in decision: sends at the time, first in priority, outside Check-in limits, Quiet Hours and the Check-ins Feature; held during a Check-in Pause (Zeph asks for a new time in the next Conversation); woven into the reply when the User is mid-Conversation. Needs a Telegram Connection.
- The Check-in decision is shown Follow-ups sent recently and what each covered, never repeats them, and is skipped within the Admin-set window after one.

### Life Map
- Life areas fixed in code with Admin-editable names and descriptions; each with a fixed checklist of what a close friend would know.
- New table per User and area: Known (short summary), Missing (checklist points not yet known), updated time.
- Memory Items and Life Threads gain area tags (one or more), set when saved.
- A new Conversation-end step (one model call, only areas the Conversation touched) after Memory Items and Life Threads, writing Known and Missing.
- Life Map Curiosities from Missing (the area with the biggest gaps first), asked only at openings, never in a Check-in. Fill a gap is removed.
- The User Portrait keeps being written; it may read the Life Map.

### Curiosity purpose
- New Curiosity fields: purpose (life_map, journey) and target (life area, or Journey Step). A Goal is required. Code refuses to save one missing any of them.
- Mapping: look-back, commitment, guess (also names the missing point) → Life Map; next move → Life Map or Journey, or not saved; share and explore a Formulation → Journey; Journey steps → Journey; Fill a gap → removed.
- Learning Aims gain a purpose: life_map, journey or natural_chat.
- Existing Curiosities are left as they are.

### Invitation lines
- Platform Settings, one list each: Act ask with no Formulation, Act ask with open Formulations, start Reflect, start Act, pick a Follow-up time. Admin-editable lists; 3–5 starting lines from the owner's examples. Shown to the Reply Plan as examples to word in Zeph's voice.

### Dashboard (same design, existing components)
- Home → "Your journey": active Journeys (stage, next step), recognised Formulations, Reflections, Change Plans; Plan card shows the Tier.
- Memories → the Life Map (Known per area) and Patterns. "What helps you" removed. User Portrait and Memory Categories views rethought with existing components.
- Delete for Reflections and Change Plans.
- Dashboard API endpoints for these; all through the one API client.
- The design references get the new content so the pixel test still checks the pages.

### Copy and migrations
- Pricing Copy: plans renamed to Understand, Reflect, Act with the agreed lines; reloaded only where no Admin edited it.
- Prompts changed by this feature reload with `reload_prompt_unless_edited`.
- Migrations: Tier; knowledge columns and link table; Journeys and steps; Reflections and Change Plans; Life Map and area tags; Curiosity purpose and target; Learning Aim purpose; new settings; Copy. Existing Formulations and Curiosities are not changed.

## Testing Decisions

- **Good tests check behaviour from the outside**: what is stored, what a model call was shown, and what reaches the chat. Not internal calls.
- **Main seam: the whole app through the Telegram webhook.** Send texts, move the fake clock past the quiet gap so the Conversation ends, then check stored Journeys, steps, Reflections, Change Plans, Life Map, Curiosities with purposes; the model inputs (Tier-gated fields, type rules, ordered next steps, example lines); and what was sent (Follow-ups, Check-ins, woven-in Follow-ups). Existing fakes: scripted chat model, fake clock, fake chat channel, fake embedder. Prior art: `test_post_conversation.py`, `test_curiosity_check_in.py`, `test_formulation_curiosities.py`.
- **Plain code rules, tested exhaustively:** Journey step order, moving on and skipping; pausing, brush-offs and the two-"no" stop; ordering next steps; the weekly cap counting only Zeph-raised asks; never while struggling; active and Exploring limits; Tier inclusion and field gating (`not_when` always passes); the Curiosity purpose check; Follow-up vs Check-in rules (priority, window, pause, Quiet Hours, Check-ins off). Prior art: `test_pattern_states.py`.
- **Knowledge loading and pipeline lint:** required and refused fields per type, link slugs must exist, the loader writes the new columns and links, Formulation search returns only construct and mechanism. Prior art: `test_approved_knowledge.py`, `tests/knowledge_pipeline/`.
- **Dashboard:** API tests for Tier, Journeys, Reflections, Change Plans and Life Map, including delete; Vitest + React Testing Library for Home and Memories; the pixel test against the updated references.
- **Migrations:** tested as today (data kept, Admin-edited prompts and Copy kept). Prior art: the existing `*_migration.py` tests.
- **Evals (on demand only; they cost money, remind the owner first):** Journey judging (step reached or not, invitation answers, Review by meaning, unsure when unclear), a Formulation Eval case showing a concept or practice is never linked, and Understanding Eval cases for Journey steps taken at openings and not while struggling.
- **Every issue is checked in the running app (`/run`) before it's ticked**, including Dashboard criteria.

## Out of Scope

- Billing and payments: Admins set Tiers by hand.
- A new Dashboard design: existing components only.
- Cleaning up existing Formulations or Curiosities that break the new rules.
- Changing today's reply Moves and Move Outcomes (beyond removing "What helps you" from the Dashboard). Whether Move Outcomes earn their model call is a separate check.
- Admin pages for editing knowledge, or Life Area checklists (fixed in code).
- Changes to the Safeguard and Crisis Reply.

## Further Notes

- Release isn't ready until every published knowledge item has the fields its type requires, in dev and production. Pipeline changes and the migration land first, then the re-run and approval of every existing item, then the code that reads them ships with the approved knowledge.
- Existing data stays: 10 production Formulations link a practice or concept and 3 waiting Share Curiosities point at them; they are left as they are (owner's decision).
- Production is live with friends testing; nothing they've seen is removed. "What helps you" leaves their Dashboard.
- More Conversation-end work: the Life Map step and the Journey judging step add model calls per Conversation end.
- Sources: this PRD came from the 5 Dec 2026 grilling session (`GRILL.md`), ADR-0042, and `Zeph_database_schema.drawio` (Personal Development: goals, needs, intentions) in the assets folder.
