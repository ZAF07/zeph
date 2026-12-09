# PRD: Conversation Director: one clear Direction per reply, with a dedicated Planner for each

Status: ready-for-agent

Decisions in full, with examples: `GRILL.md` next to this file (Q1–Q12). ADR-0044 (Director and Planners replace the Reply Plan) and ADR-0045 (steps exit mid-Conversation against Admin-written criteria). Terms: `CONTEXT.md`, "Conversation Director" and "Journey" sections. Read `docs/message-pipeline/README.md` before starting.

## Problem Statement

From the User's side:

- Zeph says it will help them understand themselves, reflect, and change, but in practice it drifts. On Sunday 6 Dec 2026 from 5pm, a Conversation looked like a Journey, but the model call logs show Zeph was asking its own questions, not doing the stage's steps.
- A Journey can feel endless. Even after they've clearly recognised something about themselves, Zeph keeps asking around it, because a step is only judged when the Conversation ends.
- A "yes, that's me" is taken as recognition, even when they haven't really understood the Formulation or connected it to their own life.
- What they say in a casual chat that answers a Journey question is lost to the Journey until much later.
- A Journey they paused can sit forgotten.

From the owner's side:

- One Reply Plan call gets everything (Journeys, Formulations, Curiosities, Learning Aims, Check-ins, Knowledge, Move Outcomes) and decides everything. It's too much for one call, and the Journey work loses out.
- The Understand stage has no steps. It's run through loose Share and Explore Curiosities, so there's no "where are we" to follow.
- What counts as a step being done is left to the model's own idea.

## Solution

Every reply now has one clear **Direction**, picked by a **Conversation Director** right after the Understanding:

- **Casual:** get to know the User (fill their Life Map, surface Observations, follow up on their life) or simply keep them company. Planned by the **Casual Planner**, which is today's Reply Plan with the Journey detail taken out.
- **Understand, Reflect or Act** for one Journey: planned by that stage's **Stage Planner**. It knows the step, what's known, what's missing, and the step's goal, and it works toward it.

The Director stays with the current Direction unless the Understanding gives a reason to change. The Response Composer still writes every reply.

**Understand** becomes a real Journey stage: **Explore → Share → Validate → Recognise**. A Formulation is recognised only when the User shows, in their own words, that they **understand it**, **recognise it in their own experiences** and **can connect it to specific behaviours, thoughts or emotions**, and 3 or more Observations support it. Once recognised, it shows on their Dashboard and Zeph sums it up in chat.

Any step can be reached **mid-Conversation**. The Stage Planner asks for a **Step Check**, which judges the step against **Exit criteria** written by a person and edited by Admins. Code applies the result. The User moves on as soon as they've got there.

What the User says in casual chat that fills a Journey gap becomes a **Gap note**, kept with their words and the Conversation around them, so Zeph can pick that Journey back up ("hm, interesting, want to talk a bit more about that?"). Casual chat can also **nudge** them to start or carry on a Journey, so none sits forgotten. If they drift off a Journey, Zeph is firm and pulls them back a few times, then lets it go.

The release starts fresh: existing Formulations are kept but reset under the new bar. Journeys, Reflections, Change Plans and the old Share and Explore Curiosities are wiped.

## User Stories

### Direction

1. As a User, I want Zeph to have one clear aim in each reply, so that a conversation about understanding myself actually goes somewhere.
2. As a User, I want Zeph to stay on what we're doing until it's done or I move on, so that it doesn't wander between topics.
3. As a User, I want Zeph to just chat with me when that's what I want, so that it doesn't feel like therapy all the time.
4. As a User, I want Zeph to notice when what I'm saying is a good moment to start or carry on a Journey, so that it doesn't miss it like it did on Sunday.
5. As a User who is struggling, I want Zeph to just listen and not push any Journey, so that I feel heard.
6. As a User, I want Zeph never to start a stage that my Tier doesn't include, so that I'm not given half an experience.
7. As a User, I want Zeph never to bring up a Journey I said no to, so that my choice is respected.
8. As a User with no Journeys, I want replies as quick as today, so that the change doesn't slow down casual chat.
9. As an Admin, I want each reply's Direction and its reason recorded, so that I can see why Zeph did what it did.
10. As an Admin, I want the Director's prompt, model and limits to be editable, so that I can tune it without a release.
11. As an Admin, I want the Director, each Planner, the Step Check and Gap Match to show as their own steps in the Model Call Log, so that I can check each one.
12. As the owner, I want Zeph to keep its current Direction when the Director's call fails, so that a model error doesn't throw a Journey off.

### Casual Planner

13. As a User, I want Zeph in casual chat to follow up on my life ("how did the house warming go?", "how's the van build?"), so that it feels like a friend who remembers.
14. As a User, I want Zeph in casual chat to learn what it doesn't yet know about my life (my partner, my job, my plans, my goals), so that it understands me well enough to help later.
15. As a User, I want Zeph to know I'm on a Journey and ask lightly how it's going ("so how are the reflections going?"), so that I can talk about it casually.
16. As a User, I want casual chat not to drag in Journey details, so that it stays light.
17. As a User, I want Zeph to invite me now and then to start or carry on one of my Journeys, so that one I paused doesn't sit forgotten.
18. As a User, when Zeph asks if I want to explore my Journeys and I say yes, I want it to list them in plain words ("saying yes to everyone") and let me pick, so that I choose where to go.
19. As a User, I want a "not now" to a Journey nudge not to count against me, so that I can decline without it pausing things.
20. As a User, I want at most one Journey nudge per Conversation, never mid-topic and never while I'm struggling, so that it doesn't feel pushy.
21. As a User, I want Zeph never to nudge a Journey I paused with a "no" or declined, so that a no means no.
22. As a User, I want Woven-in Check-ins only in casual chat, so that a Journey talk isn't interrupted by "how's the gym going?".

### Understand stage

23. As a User, I want Zeph to quietly gather what it needs before it shares a theory about me, so that what it shares rests on real evidence.
24. As a User, I want Zeph to ask before sharing a theory ("I've noticed something, want to hear my theory?"), so that I'm ready for it.
25. As a User, I want a theory presented as a possibility, never a fact or a diagnosis, so that I can weigh it.
26. As a User, I want Zeph to work through the theory with me against my own experiences, so that we find out together whether it fits.
27. As a User, when a theory is close but not quite right, I want Zeph to revise it with what I said and come back to it, so that it gets it right.
28. As a User, when a theory is wrong, I want to say so and have it set aside for good, so that Zeph doesn't push it.
29. As a User, I want Zeph to help me put into my own words what the theory means, where I see it in my life and what it does to my thoughts, feelings or actions, so that I truly understand it rather than just agreeing.
30. As a User, I want a bare "yes, that's me" not to count as understanding, so that recognition means something.
31. As a User, I want the moment I've truly got it to be recognised in that same Conversation, so that we don't go round in circles.
32. As a User, when something is recognised, I want Zeph to sum it up in chat and tell me it's on my Dashboard, so that I don't have to go looking.
33. As a User, I want a recognised Formulation to show on my Dashboard Home, so that I can see what I've come to understand.
34. As a User on the Reflect or Act Tier, I want Zeph to offer to start Reflect once something is recognised, so that I can keep going.
35. As a User on the Understand Tier, I want recognition to be the end of the Journey with no upsell, so that it feels complete.
36. As a User, I want Zeph to work on only one shared theory with me at a time, so that I'm not overwhelmed.

### Reflect stage

37. As a User in Reflect, I want Zeph to guide me step by step (meaning, origins, costs and gains, links, what I see now), so that I go deeper than "I know why".
38. As a User, I want each Reflect step to end as soon as I've said what it needs, so that it keeps moving.
39. As a User, I want origins to stay optional and gentle, so that I'm not pushed into painful history.
40. As a User, I want my Reflection kept in my own words when I write it, so that it's mine.

### Act stage

41. As a User in Act, I want Zeph to help me choose a change, pick a practice, plan it, try it and review it, so that I actually change.
42. As a User, I want every practice offered to come from real research or established practice, never something the AI made up, so that I can trust it.
43. As a User, I want my Change Plan marked part of life when it sticks, so that I can see the change happened.
44. As an Act Tier User asking for help myself ("what can I do about always saying yes?"), I want to choose between looking at why, hearing a theory, or getting practices now, so that I get help my way.
45. As an Act Tier User who picks "another time", I want a Follow-up at the time I gave, so that it actually happens.

### Moving between Directions

46. As a User, when I say something in casual chat that answers what a Journey was looking for, I want Zeph to notice and offer to pick it back up, so that it's not lost.
47. As a User, I want what I said in casual chat to count toward my Journey even if we don't switch, so that I don't have to say it twice.
48. As a User who drifts off topic during a Journey, I want Zeph to acknowledge what I said and firmly bring me back, so that we finish what we started.
49. As a User who keeps drifting, I want Zeph to let it go after a few tries, so that I don't feel forced.
50. As a User, I want Zeph to drop a Journey at once, with no pull-back, if I'm struggling, something urgent comes up, or I want to stop.
51. As a User, I want two drift-outs on a step to pause it, so that Zeph doesn't drag me back to the same step forever.
52. As a User, when I reply to a Journey Follow-up, I want Zeph to carry on that step, so that the Follow-up leads somewhere.
53. As a User, when a Follow-up comes due mid-Conversation, I want Zeph to raise it at the next opening, so that it doesn't interrupt me.

### Evidence and context

54. As a User, I want what I said to be understood in the Conversation it came from, so that my words aren't taken out of context.
55. As the owner, I want every piece of Journey evidence kept with the exchange around it and a short note on what it shows, so that later steps don't miss things or make things up.
56. As the owner, I want that context kept after old messages are deleted, so that the Journey can still use it.
57. As a User, I want all of this deleted when I use Delete My Data or delete my account, so that I stay in control.

### Exit criteria and prompts

58. As an Admin, I want each step's Exit criteria in plain words that I can edit, so that I decide what "done" means.
59. As an Admin, I want what counts as "understands", "recognises" and "can connect" written by a person, so that the model judges against our standard, not its own.
60. As an Admin, I want each Planner's prompt and model to be editable, so that I can tune each Direction on its own.
61. As an Admin, I want the drift limit, nudge wait, Gap Match closeness bar and context size to be Platform Settings, so that I can tune them.
62. As an Admin, I want my edits to these prompts kept when a later migration reloads them, so that my work isn't lost.
63. As an Admin, I want each stage's allowed Moves to be set per stage, so that Zeph sounds like Zeph in every stage.

### Release

64. As the friend testing Zeph, I want to keep everything Zeph knows about me (memories, Life Threads, Patterns, Observations, Formulations), so that the release doesn't make it forget me.
65. As the owner, I want shared or recognised Formulations to go back to Validate, so that they're recognised again under the new bar.
66. As the owner, I want old Journeys, Reflections, Change Plans and Share and Explore Curiosities removed, so that the release starts clean.
67. As the owner, I want the old Reply Plan removed in the same release, so that there's one reply path to maintain.

## Implementation Decisions

### Reply path

- **New order:** Understanding → Recall → **Director** → one **Planner** → **Reply Brief** → Response Composer → Safeguard → send. Then, in the background and before the User's next message is handled (per-User queue, ADR-0032): **Step Check** (when flagged) and **Gap Match** (when past the bar).
- **The Reply Plan step, its prompt and its form are removed.** The Casual Planner takes over its casual job.
- **All Planners and the Director see the same recent messages** as the Reply Plan does today (Admin-set hours and cap, Day Summaries for older ones), including turns handled by other Directions. Each sees only **its own** earlier forms: the Director sees the Conversation's Direction records, Casual sees its forms in this Conversation, and a Stage Planner sees its forms for that Journey across Conversations.
- **Shared base for every Planner:** User Portrait, Life Threads and Life Areas, and the list of Journeys (plain name, stage, step, status).

### Conversation Director

- A model call with its own Admin-editable prompt, model and Model Call Log step.
- **Input:**
  - the Understanding, including struggling and "gaps filled since last message",
  - the current Direction, turns held and drift count,
  - the Direct ask signal,
  - a Follow-up just sent or due,
  - a nudge just accepted (with the pick),
  - and the short Journey list. Only options code allows are listed.
- **Output:** a Direction (Casual, or stage + Journey) with a one-line reason, plus whether the latest message is a Drift.
- **Code guards:**
  - Struggling or Safeguard → Casual, with no call.
  - No Journey that could be picked or nudged, and Casual already → Casual, with no call.
  - A stage above the Tier, a paused-by-no or declined Journey, or one over the weekly cap is never listed.
  - On failure → keep the current Direction, or Casual.
- **Direction record** saved per reply: Direction, Journey, reason, turns held, drift count. A Journey Follow-up being sent writes one for its Journey and step.

### Planners and the Reply Brief

- **Casual Planner:** today's Reply Plan inputs and outputs (Read, Need, Moves, Threads, Curiosities, Learning Aim, Woven-in Check-in, Knowledge, photos, Move Outcomes), minus Formulation and step details, plus:
  - the Journey list at a high level,
  - the **Journey nudge** (offer, list, or none),
  - the Reflect and Act invitations (still Curiosities, delivered at openings).
- **Stage Planners (Understand, Reflect, Act)** each have their own prompt.
  - **Input:** the shared base, the Journey's state (step, step goal, Exit criteria, what's known as evidence with context, what's missing, Gap notes, Recognition points met), the Formulation, only their stage's Knowledge type (Understand: construct and mechanism; Reflect: concept; Act: practice, research-backed only), and the stage's Admin-set Moves.
  - **Output:** step aim, Read (about the Formulation only), Knowledge picked, Moves, the pull-back flag, the check-step-exit flag.
  - They have no Need, Curiosities, Learning Aims or Check-ins.
- **Act Stage Planner** also makes the Direct ask offer from the Admin-edited lines. The User's choice is turned by code into the next Direction:
  - "look at why now" → a Formulation is made at once, then Understand,
  - "another time" → a Follow-up on its Understand Journey,
  - "hear a theory" → Share,
  - "practices now" → Act at Pick a practice.
- **Reply Brief:** one shape for the Composer: Direction, aim, Read, Knowledge, Moves, tone, plus the Casual extras when Casual. The Composer's role is unchanged.

### Understand Journey

- **Steps:** Explore → Share → Validate → Recognise. "Start understanding" is retired.
- **The Understand stage belongs to the Understand Tier** (every User).
- **Made with the Formulation** when it is first written, at Explore.
  - Explore needs no invitation.
  - Share asks permission and works as the invitation. "Not now", a time, "no" and brush-offs follow today's invitation rules.
- **Statuses:** Explore = Hypothesised. Share and Validate = Exploring once sent. Recognise ends with Supported and relevant.
- **Exit rules:**
  - Explore's exit stays code's existing "ready to share" rule.
  - Validate: recognised, revised or rejected. Rejected → Set aside, and the Journey ends.
  - **Revised:** the Step Check returns what doesn't fit, in the User's own words. If the same knowledge fits, the Formulation call (run right after) rewrites the same Formulation, and its Journey goes back to Explore. If other knowledge fits, a new Formulation is made with a new Understand Journey, and the old one is Set aside as revised (so it can reopen). The 7-day share gap is waived for a revised one, but "ready to share" still applies.
- **Recognition:** the three **Recognition points** are tracked per Formulation, each with a quote and its context. They can be met across Conversations. Code sets Supported and relevant only when all 3 are met **and** there are 3 or more supporting Observations.
- **On recognition:** it shows in Home's recognised section. The next reply (Recognise) sums it up in chat and, for Reflect or Act Tier Users, makes the Reflect Journey with its invitation as today.
- **Limits unchanged:** 1 Formulation in Share or Validate at a time, 5 open per User. Explore can run for several at once.
- **Each Journey gets a short plain name** in the User's terms, written with the Formulation.

### Step Check

- A model call with its own Admin-editable prompt, model and log step, run only when a Stage Planner flags check-step-exit.
- It's given the step, its **Exit criteria**, the Conversation so far, and the Journey's evidence with context.
- It returns reached or not, with quotes and context. For Validate it returns recognised, revised or rejected, and for Recognise, the Recognition points met.
- Code applies it with the hard rules: each quote must appear word for word in the User's messages, and the Observation floor applies.
- Conversation-end Journey judging stays as the final sweep, for steps not checked mid-Conversation and for invitations.

### Exit criteria

- Every step in every stage has Admin-editable Exit criteria. Claude drafts a solid first version, and the owner edits it on the Dashboard.
- They're seeded by a migration that uses `reload_prompt_unless_edited`.
- They're shown on the Admin page with each step.

### Gap Match and Gap notes

- After each reply, for each open gap not on the current Direction's Journey: for Understand, a Formulation's missing evidence and exploration questions; for Reflect and Act, the current step's goal and what's missing.
- Code first checks closeness of meaning between the User's latest messages and each gap (Admin-set bar). The model is called only when one passes.
- It writes a **Gap note**: the gap, the quote, and its context. It never moves a step.
- The next Understanding is shown "gaps filled since last message", for the Director. At Conversation end, Gap notes feed the Observation, Formulation and Journey judging steps as evidence.

### Evidence context

- All Journey evidence (Gap notes, Step Check evidence, step outcomes, Recognition points) stores:
  - the quote,
  - the exchange around it (Admin-set, 6 messages to start, both sides, word for word),
  - a one-line note on what it shows.
- It's stored as a copy, not as links, so it outlives Message Retention (as ADR-0027 does). It's removed by Delete My Data and Account Deletion.
- Every later step is shown quote + exchange + note.

### Drift

- The Director marks Drift. Code counts it per Journey stage per Conversation.
- The Stage Planner gets the pull-back flag and pulls the User back, firm but warm.
- After the Admin-set limit (2 to start), the next Drift → Casual. The step stays in progress with what's known and missing saved. A drift-out counts as one brush-off on that step, so two pause it.
- Struggling, something urgent, or wanting to stop is never a Drift, and goes straight to Casual. A clear "no" uses the existing "no" rules.

### Journey nudge

- Made by the Casual Planner at an opening, never while the User is struggling, at most once per Conversation. It counts toward the weekly cap on Journey asks Zeph starts itself.
- **Can nudge:** started Journeys that are active or paused by brush-offs (after an Admin-set wait, 3 days to start), and waiting invitations.
- **Never nudges:** a Journey paused by a first "no" (it keeps its own ask-once-more rule) or a declined one.
- A pick → the next Director turn uses that Journey, and a paused one un-pauses. "Not now" → nothing is counted.

### Check-ins and Follow-ups

- Woven-in Check-ins come from Casual only.
- Check-ins sent on their own keep their own decision, and a reply to one starts in Casual.
- A Journey Follow-up being sent sets the Direction to its Journey and step. A Follow-up due mid-Conversation is shown to the Director as a reason to switch at the next opening.

### Learning Aims and Curiosities

- Learning Aims are Casual only: purpose Life Map or Natural chat. Purpose Journey is removed.
- The only Journey Curiosities left are the Reflect and Act invitations. Share and Explore a Formulation Curiosities are retired.
- Curiosity keeping no longer writes Journey Curiosities from a missed next Move.

### Schema (shape only)

- **New:**
  - Direction records,
  - stage planner forms (per Journey),
  - Gap notes,
  - evidence context (on Journey evidence),
  - Recognition points per Formulation,
  - a plain name on Formulation / Journey,
  - Exit criteria per step (Admin-editable),
  - Platform Settings: drift limit, nudge wait, Gap Match bar, evidence context size, and the Director's, Planners', Step Check's and Gap Match's models,
  - per-stage allowed Moves.
- **Changed:** the Understand stage steps, the Understand stage's Tier, and the Set aside reason "revised".
- **Removed:** the Reply Plan's table and prompt, the "Start understanding" step, and the Share and Explore Curiosity aims.

### Release migration (no switch, fresh for everyone)

- **Formulations are kept:** hypothesis, reasoning, Knowledge Version, missing evidence, exploration questions, Observation links.
  - Hypothesised → Understand Journey at Explore.
  - Exploring or Supported and relevant → Exploring, with an Understand Journey at Validate.
  - Set aside stays as it is.
- **Wiped:** Journeys, steps, asks, Follow-ups, Reflections, Change Plans, Share and Explore Curiosities, Reply Plans.
- **Kept:** messages, Observations, Patterns, Life Threads, Memory Items, Life Map, Portrait, Move Outcomes, other Curiosities.
- Existing evidence has no context and is marked "no context". Planners are told so.

### Docs

- Update `docs/message-pipeline/README.md` for the new path.
- `CONTEXT.md` is already updated (Conversation Director section and dated notes). Remove the "Agreed, not built" notes as parts are built.

## Testing Decisions

- **A good test** checks behaviour from outside: what reply was sent, which model call ran and what it was shown, and what was saved and shown on the Dashboard or Admin API. It never checks internal functions or call order inside a module.
- **Seam 1, the running app (main seam):** the existing end-to-end pattern. Post a Telegram update to the webhook, use a real Postgres, and `ScriptedChatModel` scripts each model call, told apart by its prompt (new prompts for the Director, each Planner, Step Check and Gap Match). Prior art: the Journey, Formulation sharing, Curiosity and Follow-up tests. Every user story above is covered here, for example:
  - Casual's call shows no step details.
  - A flagged Step Check moves Validate → Recognise mid-Conversation, and Home lists it.
  - A Gap note saved in casual chat appears in the next Understanding, and the Director switches.
  - The third Drift goes to Casual and counts a brush-off.
  - Struggling skips the Director call.
  - The Act Direct ask choices give the right next Direction.
- **Seam 2, pure core rules:** unit tests with no I/O, as the existing Journey rules tests do:
  - the Director's guards and when its call is skipped,
  - the options listed,
  - the drift count and limit,
  - the Understand step order and revised loop,
  - the recognition rule (3 points + 3 Observations),
  - nudge eligibility,
  - which quotes are accepted.
- **Migrations:** each gets its own test against seeded data, as current migration tests do (the release reset, Exit criteria seeding with `reload_prompt_unless_edited`).
- **Dashboard:** Vitest for any changed Admin pages (Exit criteria, settings, per-stage Moves). Home's recognised section is checked in the running app.
- **Evals:** the Director and each Planner get their own Eval sets. They cost money, so they run only with the owner's go-ahead.
- **Running-app check** (`/run`) for every criterion before ticking: a real Conversation through casual → Understand Explore → Share → Validate → recognised mid-Conversation, with the Model Call Log showing each step.

## Out of Scope

- New Journey stages or changes to the Reflect and Act step lists (only how they're planned and exited changes).
- Changes to how Observations, Patterns or Formulations are first written at Conversation end, beyond taking Gap notes as evidence and the mid-Conversation revise.
- Billing for Tiers.
- Changes to the Safeguard, the Understanding's job (apart from "gaps filled"), Recall, or the Response Composer's role.
- Check-ins sent on their own (their decision is unchanged).
- New Dashboard pages for Users. Only the existing recognised section is used.

## Further Notes

- **Owner to-do after the build:** edit the first-version Exit criteria and Planner prompts that Claude drafts.
- **What the friend loses at release:** their Reflections and Change Plans, and the recognised items on Home until each is recognised again under the new bar. Memories, Patterns, Observations and Formulations are kept.
- **Suggested build order (tracer bullets):**
  1. Director + Casual Planner + Reply Brief, with the Reply Plan removed (should feel like today).
  2. Understand Journey steps + Understand Stage Planner + Step Check + Exit criteria + release migration.
  3. Evidence context + Recognition points.
  4. Gap Match.
  5. Drift.
  6. Reflect Stage Planner.
  7. Act Stage Planner + Direct ask.
  8. Journey nudge.
  9. Docs.
- Cost: one more model call per reply when the Director isn't skipped. The Step Check and Gap Match run after the reply is sent, so they don't slow it down.
