# A Journey Manager, and Understand as a state machine that helps rather than tests

Status: accepted (the owner, 13 Dec 2026, `.scratch/journey-manager/GRILL.md`, Q1 to Q9). Built in part: the Understand states and the Journey check (journey-manager issue 01, 13 Dec 2026); one Formulation per theme and scope (issue 02, 13 Dec 2026); explaining replies need a knowledge item, by code (issue 04, 13 Dec 2026: the Move "explains" setting, one more ask, then a missing-knowledge Gap note and one web search, then a reply that explains nothing); the rest is in issues 03 and 05 to 07. Changes ADR-0039 (a Formulation's item is shown at its current version), ADR-0045 (Understand steps, Step Check, Recognition points), ADR-0047 and ADR-0050 (naming ideas, optional knowledge), ADR-0044 (who owns Journeys) and ADR-0046 (how Zeph comes back to a Journey). Reflect and Act get their own state machines in a later grill.

On 11–12 Dec 2026 the owner's Understand Journey looped for about 30 replies at Validate. 33 of 33 Understand plans asked a question and 2 of 33 used knowledge. The Step Check (run only on 2 flagged replies) and Conversation-end judging disagreed. The one clear "it fits" was lost. The owner had 21 open Formulations, about 9 on one theme. ADR-0050 had already said "guide, never pin", but it kept step goals that ask for proof (gather, test, collect three quoted points), and the goals won. Code knew only the step name. The model re-guessed what had been asked and what was settled on every turn.

The purpose of a Journey is to help the User see something about themselves they don't see yet: surface it, educate, reframe or challenge, and explore it with them until they're aware of it. It is never to pin their words as evidence so a step can close. We decided:

- **Understand states describe the User, not the test:** Get context → Share → Explore it together → Aware. From Explore it together a revise rewrites only the part that didn't fit and the talk carries on there (no second Get context and Share). It can also end Rejected, Inconclusive (explored, still unsure, the talk has stopped moving; Zeph says so and rests it until something new comes up) or Paused (as today). Recognition points retire; Aware ("they show they see it in their own life") replaces them and sets the Formulation Supported and relevant, with no Observation floor.
- **Journey memory, kept in code:** the Formulation and its **scope** ("this group of friends, not Kris"), the User's words that fit or don't, **Journey questions** (the Journey's own list: asked and answered, queued and not asked, with why it was held), and knowledge offered with how it landed. The planner sees it as one "Journey so far" block. Journey questions are not Curiosities: those surface at any Opening and are rewritten by the keeping call.
- **One Journey Manager check, before planning, every Journey turn:** it reads the latest message and the memory, updates the memory and proposes a state change. Code applies it against the Admin-written Exit criteria for each state. After the reply is sent, code records what was actually sent (a question asked, knowledge offered, the Formulation shared). The Step Check and the planner's exit flag go. Conversation-end judging stays only for Journey talk on Casual turns.
- **Moves per state** give an aim without a script: Get context (Ask, Observe, Explain, Reframe), Share (Synthesise, then ask permission), Explore it together (Explain, Reframe, Challenge, Observe, Synthesise, Ask), Aware (Conclude). Guide is for Reflect and Act. Understand names options that could fit; choosing and trying one is Act.
- **Knowledge is required for any Move that explains** (Explain, Reframe, Challenge, naming options). Code sends back an explaining reply with no item. When no item fits, a gap is logged for the knowledge pipeline. Zeph may then use web search quietly for that reply, keeping the source; without a usable result it asks or acknowledges. It never makes up an explanation. **Explain teaches the "why" openly**; the idea's label is still said only when asked.
- **One Formulation per theme and scope:** the Formulation call sees all of the User's open Formulations, not only its Pattern's, and adds to a matching one instead of making a new one. Today's duplicates are merged once.
- **Knowledge items guide how Zeph uses them** (grill Q10–Q14, 13 Dec 2026). Every Knowledge Version gains **worked examples** (3, each on a different Understand Move: a User line, a good reply, a bad reply and why) and **look-alike questions** (questions that tell it apart from what it's confused with, drawn from its limitations). They are item fields written by the knowledge pipeline and reviewed by the owner (a calibration batch, then batches of about 10), not Admin data, so they are versioned and ship with the app. The Understand Stage Planner sees them, plus `indicators`, `components` and the whole `explanation`, which it never saw before. The reply still gets only the planner's point. All 89 items get them, of every type; a practice's examples only explain. Because adding them publishes a new version of every item, the planner shows a Formulation's item at its **current** published version (the pin stays as the record of what the Formulation rested on), and a new version re-checks Patterns only when its fit fields (definition, indicators, applicability, mechanism) changed.
- **The Journey Manager owns Journeys:** the current Journey (one per Conversation), its state and memory, starting, inviting, Paused, Inconclusive and the weekly cap. The Director only picks Casual, Journey or safety for each message. The Casual Planner never asks Journey questions.

Target shape (owner):

> User: "I feel like I'm never good enough." Zeph: "What makes you feel that way?"
> User: "I always compare myself to others."
> Zeph: "I wonder if the problem isn't your performance, but the way you measure your worth. If someone else's success becomes your benchmark, even your own achievements might never feel sufficient."
> Zeph then asks before sharing the full Formulation.

## Considered Options

- **Add more code rules** ("unclear twice → stop asking", "two questions → must give"). Rejected by the owner: rules make Zeph robotic and passive and don't add value. State and memory give the aim.
- **Keep the steps and fix the prompts again.** Rejected: ADR-0050 did that; the step goals still asked for proof.
- **Reuse Curiosities for Journey questions.** Rejected: see above.
- **Judge only when the planner flags, or at Conversation end.** Rejected: it missed 28 of 30 replies and disagreed with itself.
- **Do Reflect and Act now.** Deferred: little used in prod; grill them after Understand has run.

## Consequences

- The Understand Stage Planner's prompt grows by about 800 words at 4 items (examples and look-alike questions). The owner reviews the new fields for all 89 items: about 1 hour for calibration, then about 10 minutes per batch.
- About one extra model call per Journey turn (the check), replacing the Step Check. The check and planner start on Sonnet, as the owner chose by replay.
- Live Understand Journeys move: Explore → Get context, Share → Share, Validate → Explore it together, Recognise → Aware; quotes are kept as matching words.
- Success is measured with free read-only prod counts and by reading real turns.
