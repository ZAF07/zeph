# Grill: Understand, Reflect, Act

Questions and answers from the grilling session that shapes this feature. The PRD will sit next to this file. Newest decisions at the bottom.

Started 5 Dec 2026.

## Starting point (code today)

- `knowledge_items.type` is one of `construct`, `mechanism`, `practice`, `concept`. It is stored and never read: not loaded by `published_versions()`, not on `KnowledgeEntry`, not in any prompt.
- Formulations and replies both search all published knowledge by meaning and shared words, with no type filter. A Formulation can link a practice or a concept today.
- Replies also pull knowledge on every message, of any type, with no Formulation behind it.
- There is no billing. Pricing Copy uses placeholder plans Free, Plus and Pro (`src/companion/seed/copy.yaml`). Admins can switch Features on or off for everyone or one User.

## Meaning of each knowledge item type

| Type | What it is | Question it answers | Stage |
|---|---|---|---|
| construct | A lasting trait or tendency | What is this person like? | Understand |
| mechanism | A process or loop that keeps it going | Why are they like that? | Understand |
| concept | An idea or way of seeing life | What does it mean to me? | Reflect |
| practice | Something to do: meditation, mindfulness, CBT exercise, implementation plan, accountability | What can I do about it? | Act |

## The three stages (owner's aim)

1. **Understand.** Help the User and Zeph understand the User, through Conversations, User Memory, Observations, Patterns and Formulations. Uses any framework and only construct and mechanism knowledge. Zeph explores a Hypothesised Formulation *with* the User, using its definition, explanation, mechanism and limitations. Built today, without the type filter.
2. **Reflect.** From Supported and relevant Formulations, Zeph uses concept knowledge to guide the User to reflect on what it means to them. Not built.
3. **Act.** Help the User act on their own change, using practice knowledge. Not built.

## Decisions

### D1. Tiers are named after the stages

Reflect and Act are paid. The paid plans, when they come, are **Understand**, **Reflect** and **Act**:

- **Understand** stops at Supported and relevant Formulations.
- **Reflect** stops once Zeph has helped the User work out what it means to them.
- **Act** goes all the way.

The placeholder plans in Copy (Free, Plus, Pro) are renamed to these. There are no paid plans yet: the MVP is live but only friends test it.

### D2 (Q1). A journey for each Formulation

Understand → Supported and relevant → Reflect → Act, for each Formulation. Each stage opens only after the one before it.

Exception, only for Act tier Users (or Users an Admin has given Act): they can ask for help directly ("what can I do about this?") and skip ahead.

- **No Formulation on the topic:** Zeph says there are practices it can suggest now, and asks whether they'd also like to explore why first. The wording comes from an Admin-editable *list* of lines, not one fixed line. Then:
  - **Start now:** Zeph creates the Formulation now and starts the journey.
  - **Another time:** Zeph asks when, and schedules a follow-up Check-in for that time.
  - **Act now:** Zeph gives practices now. If they also want the journey, it starts now or at a time they give, as above.
- **Open Formulations, none Supported and relevant yet:** Zeph says it has noticed something and has its own theories, and asks whether they want to hear them or get practices now. It does what they pick right away. If they want to act now and start the journey another day, Zeph asks when and schedules the follow-up.

### D3 (Q2). A Formulation the User asks for can be made at once

The usual rules (a Pattern from at least 2 Observations across 2 Conversations) are relaxed for this case, because the User says it is true of them. The Formulation is created now, as **Hypothesised**, never Supported. It becomes Supported and relevant only through the usual rules. Zeph explores it as usual.

### D4 (Q3). What the made-at-once Formulation rests on

- Zeph keeps the User's message as an Observation **right then** (not at Conversation end) and ties the Formulation to it, with no Pattern (`formulations.observation_id`, already in the schema). It joins a Pattern later, once one forms.
- Code searches **construct and mechanism** knowledge only; the model links one. If none fits, Zeph says so honestly and offers practices (Act).
- It is told **at once**, skipping the share gate because the User asked: it goes straight to **Exploring**.
- The User's "this is me" is about the behaviour, not the reason, so it does **not** count as recognised. Recognition comes only from their reaction to the hypothesis.

### D5. Formulations never use concept knowledge

Understand (every Formulation, however made) uses only construct and mechanism knowledge, and any framework. Concepts are excluded because:

- a concept is a way of seeing, not a reason; linking one turns a hypothesis into a judgement or a lecture;
- concepts come mostly from philosophy and are hard to support or contradict with Observations;
- concept knowledge is what Reflect adds, so keeping it out keeps the tiers distinct;
- the framework's description and purpose already give the Formulation step its lens.

**Refined: the type follows what Zeph uses the item for, not its school.** Many concepts hold two parts: a causal claim (the why) and a lens or value (what to do with it). They become two items, same framework:

| Idea | `mechanism` item (Understand) | `concept` item (Reflect) |
|---|---|---|
| Dichotomy of control | "Trying to control the uncontrollable": distress comes from trying to control what isn't ours | "Dichotomy of control": judge yourself only on what is yours to control |

Example journey: Zeph notices Sam re-checks work after their boss says it's fine, and feels anxious. Formulation (links the mechanism): "maybe the anxiety comes from trying to control how your boss sees you". Sam recognises it → Supported and relevant → Reflect brings the concept: "the Stoics split life into what's yours to control and what isn't; what would change if you only judged yourself on the first part?"

An idea that is only a why (e.g. Bad faith) is just a `mechanism`.

Done in `knowledge_pipeline/` (5 Dec 2026): `item-craft` (stages table, type rules, split rule), `find-items` (mix of types, split ideas as two rows), `item-critic` (fit checked by type; new "right type" check), `README.md` (how Zeph uses each type).

Still to do in the pipeline: review the existing `concept` items for a causal half to split out or retype: `bad-faith` (retype), `second-arrow`, `kinds-of-desire`, `non-attachment`, `dichotomy-of-control` (seeded). An item's type sits on `knowledge_items`, not on a version, so retyping one is a data change the owner decides how to make.

### D6. Zeph mixes domains

Zeph may mix psychology, philosophy and mindfulness. Knowledge is picked by fit, never by domain or framework. A Formulation linking a CBT mechanism can lead to a Stoic concept in Reflect and a mindfulness practice in Act. The split rule in D5 (a mechanism and a concept item share a framework) is only about where an idea comes from; it does not limit what Reflect or Act may pick. The only filter is the type. Changes nothing decided so far.

### D7 (Q4). Each User has one Tier

- One **Tier** per User: Understand, Reflect or Act. Each includes the ones below it.
- Admins set a default for everyone (**Understand**) and can override it for one User, the same way as Features. Billing sets it later; nothing else changes.
- The Home "Plan" card shows it.
- Not a Feature: Features are separate on/off extras, and two Features would allow "Act on, Reflect off".
- Downgrade: history is kept, Zeph stops starting new Reflect and Act steps, half-done ones pause.

### D8. Several Journeys at once, Admin-set

The number of active Journeys and the number of Formulations Exploring at once are Admin settings (today's 1 Exploring is already one). No single "focus" Journey. On each reply code orders the active Journeys' Next Steps (a follow-up time that has come, then closest in meaning to what the User just said, then waiting longest) and the Reply Plan picks the one that fits the opening, or none. Code orders and caps; the model chooses.

**Opening** (existing rule, Reply Plan prompt): a pause, a topic winding down, a casual hello, or something the User just said that leads there. Never mid-story, upset, busy or leaving.

### D9. A Life Map is part of this feature

Each memory is tagged with its life area(s): work and career, family, partner, friends, health, money, home, interests, goals and ambitions, values. For each area Zeph can see what it knows and what is missing (e.g. "Work: knows the job and the boss. Missing: what they want from their career."). Memory Categories stay as the kind of fact; life area is a second tag.

### D10. Every Curiosity and Learning Aim has a purpose

Found locally (5 Dec 2026): 27 Curiosities, 25 look-backs and 2 guesses, none linked to a Formulation, none with a Goal. Friend-care, but no direction.

Each one states its purpose:

1. **Life Map**: fill or refresh a gap in a life area.
2. **Journey**: move a Formulation's current step forward.
3. **Natural chat** (Learning Aim only): keep the conversation flowing so the User opens up.

### D11. Journey steps

- Steps are fixed in code, one list per stage (like statuses). E.g. Reflect: meaning → origins → costs and gains → links to other Patterns → "what I see now". Act: choose a change → pick a practice → plan → try → check in → review and adjust.
- One record per step: Formulation, stage, step, status, goal, scheduled time, done time, outcome.
- The step's goal becomes a Learning Aim or a Curiosity with purpose Journey. The step is *what* Zeph wants to reach; the Curiosity is *how* it asks.
- At Conversation end the keeping step judges whether the step was reached; code moves to the next.
- The ERD's `moves`/`move_outcomes` are not built as tables (ADR-0041): Curiosities and their outcomes do that job. ERD `needs`, `intentions` and `goals` inform Act's Change Plan.

### D12. Today's Moves stay; they are not the ERD's moves

Today's Moves (Calm, Ground, Reframe, Mirror, Suggest, Plan steps, Push, Research, Get curious) are how Zeph helps in one reply; Move Outcomes say whether that style helped. They are kept for replies. Journey Steps (D11) are new and separate and are never called moves. "What helps you" is dropped from the Dashboard in the redesign. Whether Move Outcomes earn their own Conversation-end model call (step e) is checked later with real Reply Plan logs, as a separate task.

### D13. Concepts stay out of Understand (confirmed)

Understand answers "what am I like, and why?"; a concept answers "how could I see it differently?". With the split rule (D5) a concept's why is already a mechanism, so what is left is only the lens. Offering a lens before the User recognises the pattern is advice before understanding. Concepts wait for Reflect.

### D14. The knowledge schema matches what each stage does

Rule: **every field has a reader.** A column exists only if a Journey step reads it; a step that needs something has a column for it. (`type` was collected and never read; that must not happen again.)

- `knowledge_versions.content` is **not** used for this: it holds the loader's bookkeeping (`pipeline_file_hash`) on the 52 approved versions and `{}` on the 10 dev-seed ones.
- New **columns on `knowledge_versions`**, empty for types that don't use them. Starting list (final list settled when Reflect and Act are designed step by step):

| Column | Filled for | Read by |
|---|---|---|
| `origins` | construct, mechanism | Reflect: Origins (D28) |
| `reflection_questions` | concept | Reflect |
| `misreadings` | concept | Reflect |
| `steps` | practice | Act |
| `dose` | practice | Act |
| `not_when` | concept, practice | Reflect, Act (safety) |
| `signs_its_working` | practice | Act: review |
| `obstacles` | practice | Act: check-in |

- A small **link table between knowledge items**: a concept *pairs with* a construct/mechanism (Reflect), a practice *targets* a construct/mechanism (Act). Links are by item, so they survive new versions.
- How Zeph uses it: for a Journey step, code takes the Formulation's linked item, follows the link table to candidate concepts or practices (backed up by a meaning search filtered by type), and gives the step's prompt only the columns that step reads.

Example (Sam, Formulation linking Perfectionism, Supported):

| Step | Knowledge read | Zeph says |
|---|---|---|
| Reflect: Origins | Perfectionism `origins` ("often grows where approval felt tied to doing well") | "Growing up, did doing well feel like what got you noticed?" |
| Reflect: lens | Dichotomy of control (via link) `reflection_questions`, `misreadings`, `not_when` | "What part of how your boss sees you is actually yours to control?" (never "stop caring about outcomes") |
| Act: pick | Self-compassion (practice, via `targets`) `steps`, `dose`, `not_when` | "Want to try a 5-minute exercise when you catch yourself re-checking?" |
| Act: check-in | `obstacles` | "Was it hard to stop mid-check? Lots of people find that the hardest bit." |
| Act: review | `signs_its_working` | "Are you re-checking less, or feeling calmer when you stop?" |

### D15. Knowledge pipeline changes (land with the migration)

Changed together with the new columns, not before, so the pipeline never collects fields the loader can't store.

| File | Change |
|---|---|
| `templates/item.example.json` | Add the new fields under `version` and a `links` block (`pairs_with`, `targets`, by slug) |
| `scripts/item_rules.py` + `lint.py` | Required fields per type (e.g. practice needs `steps`, `dose`, `not_when`); fields not allowed for a type are refused; link slugs must exist in `items/` or the database |
| `scripts/knowledge_writer.py`, `load.py`, `approve.py` | Write the new columns and the links |
| `.claude/agents/researcher.md` | Research the per-type fields: development and origins (construct/mechanism); reflection questions and misreadings from primary texts (concept); steps, dose, safety, obstacles, signs of progress from protocols and trials (practice) |
| `.claude/agents/fact-checker.md` | Ledger entries for origins, safety (`not_when`) and dose, so they rest on sources |
| `.claude/agents/item-writer.md` | Fill the per-type fields and links from the ledger |
| `.claude/agents/item-critic.md` | Check each per-type field: steps followable, safety present, questions open (not leading), origins worded as possibilities |
| `.claude/skills/item-craft/SKILL.md` | Rules and good/bad examples for each new field |
| `.claude/skills/find-items/SKILL.md` | Propose links with each item (which concept pairs with it, which practice targets it) and fill gaps: every construct/mechanism should have at least one concept and one practice linked |
| `FLOW.md` | Owner review covers the new fields and links |

The pipeline's agents are Claude Code agents. Their instructions must work for one: one source of truth for field rules (`item-craft`, which the others point to rather than repeat), a concrete good/bad example for every field, an exact output shape, a checklist the critic can tick line by line, and commands to run rather than "make sure". No vague words like "appropriate" or "where relevant".

**Depth.** Each field must be elaborated enough for Zeph to act on it, never a vague one-liner. The rules give a minimum per field, e.g. `steps`: every step a person can follow without looking anything up (what to do, for how long, what to notice); `origins`: 2–4 common routes, each with what it looked like and the source behind it; `reflection_questions`: 4–6 open questions, each tied to a part of the concept; `obstacles`: each with what it feels like and one way through. The critic fails any field below its minimum.

Backend side: migration for the columns and the link table, `approved_knowledge.py` loader reads them, `KnowledgeEntry` and `published_versions()` carry them. The 50 existing items get new versions with the fields filled (a pipeline re-run per item).

### D16 (Q6). Reflect's steps

For one Supported and relevant Formulation:

| Step | Aim | Knowledge read |
|---|---|---|
| Meaning | where it shows up in their life | item's `applicability` + Life Map |
| Origins | where it came from | item's `origins` + Life Threads |
| Costs and gains | what it gives, what it takes | item's `mechanism` |
| Links | how it ties to their other Patterns | their other Formulations' items |
| What I see now | the User sums it up in their own words | a linked concept |

- Ordered, but taken as openings allow; a step the User reaches on their own is done early.
- Origins is optional: skipped if the User avoids it (history can be painful).
- A linked concept can come in at any step where it fits.
- Links is skipped when there is no other Formulation.
- **Done** when the User has said "what I see now" in their own words. Saved as a **Reflection**, in their words, shown on the Dashboard, deletable by them.

### D17 (Q7). Act's steps

Two ways in: from a Reflection (the journey), or straight from an Act tier User asking for help or naming a goal (D2 exception).

| Step | Aim | Knowledge read | Saved |
|---|---|---|---|
| Choose a change | what *they* want different, in their words | — | the goal |
| Pick a practice | 1–2 that fit; the User chooses | practices that `target` the Formulation's item: `steps`, `dose`, `not_when` | the chosen practice |
| Plan | when, where, how often | `dose` | the plan + Follow-up times |
| Try + follow up | Zeph follows up at the exact times agreed | `obstacles` | how each try went |
| Review | is it working? keep, adjust, swap | `signs_its_working` | the outcome |

- All of it lives in a **Change Plan** the User sees on the Dashboard, drawing on the ERD's `goals` and `intentions` (objective, success criteria, willingness).
- A direct goal with no Formulation picks practices by a meaning search over practices.
- Accountability partner = agreed-time Follow-ups + Zeph remembering the plan; no extra feature.
- Follow-ups after each agreed try time, and a Review about 2 weeks in. The User can change the times.

**Done is judged by meaning, never exact words.** At Conversation end the keeping step judges a Review as **made it part of life**, **needs adjusting** (back to Plan), **not working** (pick another practice) or **unsure** (Review stays open; Zeph asks, e.g. "sounds like it's sticking, is it?"). Like Formulation reactions today.

### D18. Journey Follow-ups are not Check-ins

| | Journey Follow-up (new) | Check-in (today) |
|---|---|---|
| Decided by | the Journey: an exact time the User agreed | the Check-in step, from Due Time and frequency |
| Sent | at that exact time | when the User is due |
| Priority | first | yields to Journey Follow-ups |
| Limits | not counted in Check-in limits | as today |

- The Check-in step sees recent Journey Follow-ups and what each covered, and never asks about the same thing.
- A regular Check-in is skipped when a Follow-up went out within an Admin-set window (e.g. 24 hours).
- Mid-conversation at the agreed time: woven into the reply, like Check-ins today.
- Check-in Pause on: the pause wins; the Follow-up is held and Zeph asks for a new time in the next Conversation.
- Quiet Hours: ignored (they chose that exact time).
- Check-ins Feature off: Follow-ups still go out; they belong to the tier.

### D19 (Q8). Knowledge in everyday replies: shared knowledge, tiered depth

- Every tier's replies can use every type. The reply is told each entry's type, with one rule per type: **construct** never a label ("you have perfectionism") unless it is a Formulation they were told; **mechanism** a possible why, offered as a question; **concept** shared as a way of seeing, never preached; **practice** offered as "want to try…?".
- **Columns are gated by tier, by code** (the model never sees what the tier doesn't include):

| Columns | Understand | Reflect | Act |
|---|---|---|---|
| Base: definition, explanation, mechanism, limitations, claims, sources | ✅ | ✅ | ✅ |
| Reflect: `origins`, `reflection_questions`, `misreadings` | ❌ | ✅ | ✅ |
| Act: `steps`, `dose`, `signs_its_working`, `obstacles` | ❌ | ❌ | ✅ |
| Safety: `not_when` | ✅ | ✅ | ✅ |

- Lower tiers get a generic answer, never the higher-tier experience. E.g. "how do I calm down when I spiral?": Understand gets "a body scan can help: slowly noticing each part of your body…"; Act gets exact steps, dose, a plan, a Follow-up and its obstacles.
- `not_when` is never gated: safety is never a Feature.
- No upsell in chat.

### Liked, details to come

- Ask before each stage starts ("want to look at what it means for you? now or another day?").
- Journey Check-ins at the exact date and time the User agreed.
- Each stage produces something the User keeps (recognised Formulation, Reflection, Change Plan); Dashboard Home and Memories redesigned around it (today's are noise).

### D20 (Q9). How the Life Map works

- Life areas (work and career, family, partner, friends, health, money, home, interests, goals and ambitions, values) are **fixed in code**, like Pattern types (ADR-0025). Admins can edit each area's name and description.
- Each area has a short checklist of "what a close friend would know" (e.g. Work: what they do, how they feel about it, the people there, what they want from their career). This makes "missing" concrete.
- One **Life Map step** at Conversation end, one model call, only for the areas the Conversation touched. Per area it writes **Known** (short summary) and **Missing** (checklist points still unknown).
- Memory Items and Life Threads get an area tag when saved.
- **Life Map Curiosities** come from Missing (the area with the biggest gaps), asked only at openings. They **replace Fill a gap**.

### Evidence from production (read-only, 5 Dec 2026)

- **10 of 15 Formulations link a practice or concept**: 8 practice (Behavioural activation ×4, Savouring ×2, Three-minute breathing space, Examining impressions), 2 concept (Equanimity, Eudaimonia). Only 5 link a construct or mechanism. All 15 are Hypothesised. The practice-linked hypotheses read as a description of what the User does, not a why (e.g. "they may reach for a short, structured pause with clear steps").
- Curiosities: 84 look-backs (6 with a Goal), 22 guesses (4 with a Goal), 14 next moves (2), 4 commitments, 3 fill a gap, 31 learning aims, 3 share a Formulation. Only the 3 share ones link a Formulation. Confirms D10.

### D21 (Q10). Existing data stays; new rules apply from release

No cleanup of existing Formulations or Curiosities, and no separate early fix. The type filter and everything else apply once this feature ships. The 10 practice/concept-linked Formulations and their 3 waiting Share Curiosities stay as they are.

### D22 (Q11). Every Curiosity has a purpose, a Goal and a target

| Today's aim | Purpose | Change |
|---|---|---|
| look-back | Life Map | names its area |
| commitment | Life Map | names its area |
| guess | Life Map | names its area and the missing point it fills |
| fill a gap | Life Map | replaced by Life Map gaps (D20) |
| next move | Life Map or Journey | names one, or it isn't saved |
| share / explore a Formulation | Journey | as today |
| learning aim (in-Conversation) | Life Map, Journey or Natural chat | names its purpose |
| new: Journey steps (Reflect, Act) | Journey | new |

- A saved Curiosity without a purpose, a Goal and a target (an area, or a Formulation step) isn't saved. Code checks it, not the prompt.
- Natural chat is for Learning Aims only, never a saved Curiosity.

### D23. Existing knowledge is filled before release

The release includes the new columns **filled** for the knowledge already in dev and production, not empty columns. Order:

1. Pipeline changes (D15) and the migration.
2. Review existing concepts for a "why" half to split out or retype (D5).
3. Re-run the pipeline on all existing items: each gets a new version with its per-type fields and its links. Owner reviews and approves each.
4. Approved knowledge ships with the app (ADR-0041, approved knowledge) and is published in production on deploy, with the code that reads it.

Release isn't ready until every published item has the fields its type requires.

### D24 (Q12). Invitation lines are Admin-edited examples

- One list per moment: Act ask with no Formulation, Act ask with open Formulations, start Reflect, start Act, pick a Follow-up time.
- In Platform Settings (where chat wording lives), each a list Admins can add to, edit and remove from.
- The lines are examples, not scripts: Zeph words the moment in its own voice, in their spirit.
- Each list starts with 3–5 lines written from the owner's examples.

### D25 (Q13). The Dashboard changes in this release, with today's design

No new design. Existing components and layout are reused; only what they show changes:

- **Home → "Your journey"**: active Journeys, each with its stage and next step; recognised Formulations; Reflections; Change Plans. The Plan card shows the tier.
- **Memories → the Life Map**: what Zeph knows in each life area, plus Patterns. "What helps you" is removed (D12).
- Users can see and delete their Reflections and Change Plans.
- The User Portrait and Memory Categories views are rethought in the same pass, using existing components.
- The design references in `web/design/reference/` get the new content so the pixel test (ADR-0018) still checks the pages.

### D26 (Q14). Pricing Copy

Same slots; plans renamed and lines rewritten. Prices stay placeholders (no billing). A migration reloads Copy only where an Admin hasn't edited it.

| | Understand | Reflect (badge: Most Popular) | Act |
|---|---|---|---|
| Line under name | Get to know yourself. | See what it means for your life. | Make the change you want. |
| Price | S$0 | S$12 | S$19 |
| Includes | Natural conversations that remember you · Patterns Zeph notices · Possible reasons why, explored together | Everything in Understand · Dig into where it comes from · Reflections in your own words · Links across your patterns | Everything in Reflect · Practices picked for you · Plans and follow-ups at times you choose · Reviews of what's working |
| Button | Get Started | Start Reflect | Start Act |

### D27 (Q15). Journey pacing

- **Openings only**: Zeph steps a Journey forward only at an opening, or in a Journey Follow-up the User agreed to.
- **Weekly cap** (Admin-set, e.g. 3): limits how often Zeph raises a Journey on its own in a week. Follow-ups the User agreed to and topics the User raises don't count. Over the cap, it waits for next week.
- **Never while the User is struggling** (fixed rule, like Curiosities). Crisis always wins.
- **Brush-offs**: 2 on a Journey step pause that Journey until the User brings the topic up again.
- **"Not now" is not a brush-off**: Zeph asks when and schedules a Follow-up (D2).
- **Stopping**: the first "no, I don't want to go on" pauses the Journey for an Admin-set time (e.g. 30 days), then Zeph brings it up once more, gently. A second "no" ends the Journey and deletes it and its steps. The Reflection or Change Plan it produced is kept (the User's own words); they can delete it on the Dashboard.
- **Origins (Reflect)** is high sensitivity: asked only when things are calm, dropped at the first sign they don't want to go there.

### D28. Where any knowledge finding goes, and how Journey steps carry it forward

Added 6 Dec 2026. **Applies to every item and every finding**, from any domain (psychology, philosophy, mindfulness; D6), not to one item.

Example that started it: the origins backfill found, for `personalisation`, from Nietzsche: a person in pain learns to look for the fault in themselves, and after that reads every new hurt as their own doing. Two scholars read it as the psychology of self-blame.

No new column or table. Any finding is placed by what it does:

| If the finding says… | Where it goes | In the example |
|---|---|---|
| Why it happens | `explanation` / `mechanism` on a construct or mechanism | — |
| How it tends to start | `origins` on the construct or mechanism (one route) | pain → looking inward for the fault → a habit |
| Who proposed it, and the sources | a claim of the item (`fact_check_id` for `origins`, `dose`, `not_when`); replies already see claims and sources | Nietzsche, two scholars |
| A way of seeing it | its own concept item, `pairs_with` the construct or mechanism (D5's split rule) | "not every hurt is a verdict on you" |
| Something to try | its own practice item, `targets` the construct or mechanism | e.g. self-compassion |
| What the User said at each step | `journey_steps.outcome` | — |

Rules (all items):

- **Any domain can back any field** (D6). A claim from a philosophical or contemplative text is worded as a proposal ("X proposed…; Y reads it as…"), never as proof.
- **A finding that does two jobs is split** (D5): a lens found while researching a construct or mechanism becomes a paired concept item; something to try becomes a targeting practice item. `find-items` proposes them.
- **The Origins step offers one route at a time**, as a question, never as a cause. Code picks the route closest in meaning to the User's Life Threads; with no close one, Zeph asks openly. A linked concept that fits can come in straight after, as the lens.
- **Step outcomes are kept in the User's words** on `journey_steps.outcome`. They are User Memory: removed with the Journey, Delete My Data and Account Deletion; Admins never see them.
- **Later steps read earlier outcomes**: "What I see now" reads the Reflect steps' outcomes; Act's "pick a practice" reads the Reflection and the Origins outcome, so Zeph can say why a practice fits what they found ("since hurts tend to point back at you, this one…").

## Open questions

None. Next: CONTEXT.md and ADR, then `/to-prd`.
