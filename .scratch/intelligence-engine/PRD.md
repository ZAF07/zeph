# PRD: Intelligence Engine: Zeph helps Users understand themselves

Status: ready-for-agent

## Problem Statement

Zeph is live and feels passive. It behaves like an AI chat companion, not a tool for self-awareness and personal development. Even its owner gets no real value from it.

From the User's side:

- Zeph chats, remembers and asks follow-ups, but rarely tells them anything new about themselves.
- When it does notice something (a Pattern), it can't explain *why* it might happen. It has nothing grounded to offer when the User asks "why do I do that?".
- It waits for the right moment in chat to share what it noticed, so most of the time it shares nothing.
- Two earlier attempts (Tested Patterns, Zeph digs deeper) tried to fix this with many moving parts at once: a Pattern Catalog, scoring, an Agenda, Explorations, Thought Experiments, Conditions and Predictions. They had no clear direction, and Zeph stayed passive.

## Solution

Zeph becomes a tool for Users to understand themselves and to work on something within themselves. Casual chat stays: Zeph is still a companion, and can just chat whether or not it has anything to share.

The change is what happens behind the scenes, in a new **Intelligence Engine** that runs at every Conversation end:

- From what the User says, it extracts **Observations** (grounded in their exact words).
- From recurring Observations, it builds **Patterns** (situation → response).
- For each Pattern, it writes **Formulations**: hypotheses on *why* it happens, always grounded in a curated **knowledge base** of psychology, philosophy and mindfulness, never in Zeph's own guesses, and never a diagnosis.
- It plans **Curiosities** to share or explore a Formulation. Zeph reaches out first through a Check-in, or brings it up in chat (through a Curiosity or the Read), as a possibility with a question, never as a fact. It doesn't wait for a Formulation to be confirmed: the User is the one who reflects on it.
- When the User wants to know more, Zeph answers from the knowledge base (or Web Search), in natural conversation.
- How the User reacts is recorded, and moves the Formulation forward or sets it aside.

This makes a continuous loop: conversation → Observation → Pattern → Formulation → Curiosity → outcome → both Zeph and the User learn something about the User.

The old Pattern pipeline, Thought Experiments and Knowledge Documents are replaced. User Memory becomes always on, because Zeph can't work without it.

## User Stories

### Being understood

1. As a User, I want Zeph to keep chatting with me casually, so that it still feels like a companion and not a questionnaire.
2. As a User, I want Zeph to ask about parts of my life it knows little about when I bring them up, so that it gets a full picture of me, not a generic one.
3. As a User, I want what Zeph learns about me to come from what I actually said, so that it never builds on things I didn't say.
4. As a User, I want small talk to be left out of what Zeph learns, so that only things that matter are used.
5. As a User, I want Zeph to notice when I react the same way in similar situations, so that it can point out things I haven't put into words.
6. As a User, I want a one-off story not to be treated as a pattern, so that Zeph doesn't over-read a single moment.

### Formulations

7. As a User, I want Zeph to offer a possible reason why I do something, so that I can understand myself, not just see what I do.
8. As a User, I want every possible reason Zeph offers to be based on established psychology, philosophy or mindfulness knowledge, so that it isn't made up.
9. As a User, I want Zeph never to diagnose me, so that I'm treated as a person exploring themselves, not a patient.
10. As a User, I want Zeph to share a possible reason as a question, not a fact, so that I'm the one who decides whether it fits.
11. As a User, I want Zeph to reach out first when it has something worth reflecting on, so that I don't have to wait for the right moment in chat.
12. As a User, I want Zeph to bring a possible reason up naturally in chat when it fits what I'm talking about, so that it feels like part of the conversation.
13. As a User, I want only one possible reason to be open for me to reflect on at a time, so that I'm not overwhelmed.
14. As a User, I want Zeph to wait before sharing another one, so that it doesn't feel like it's analysing me all the time.
15. As a User, when I ask "why?" or "tell me more", I want Zeph to explain the idea behind it from the knowledge base in plain words, so that I learn something real.
16. As a User, I want Zeph to search the web when the knowledge base doesn't cover my question, so that I still get an answer.
17. As a User, I want Zeph to consider other explanations, not just the first one, so that it doesn't lock onto the wrong reason.
18. As a User, when I say "that's not me", I want Zeph to drop it for good, so that it respects what I know about myself.
19. As a User, when I say "yes, that's me", I want Zeph to remember that, so that we can build on it.
20. As a User, when I ignore or brush off a possible reason, I want Zeph not to keep pushing it, so that I don't feel nagged.
21. As a User, when I'm unsure, I want Zeph to keep exploring it gently with me, so that I can think it over.
22. As a User, I want what I say in response to become new evidence, so that Zeph's understanding gets sharper over time.
23. As a User, I want Zeph to drop a possible reason when later evidence goes against it, so that it doesn't hold onto wrong ideas.
24. As a User, I want Zeph's honest view (the Read) in chat to draw on the possible reasons I've already been told, so that its view of me is consistent.
25. As a User, I want Zeph to bring up possible reasons I haven't been told yet only in its thinking, never out loud before they've been shared, so that nothing lands on me without care.

### Memory and privacy

26. As a User, I want to be told plainly at Onboarding and in the AI Notice that Zeph remembers what I share, so that I know what to expect.
27. As a User, I want to still be able to delete single memories, Delete My Data, or delete my account, so that I stay in control.
28. As a User, I want Delete My Data and Account Deletion to remove my Observations, Patterns and Formulations too, so that nothing about me is left.
29. As a User, I want my exact words kept as evidence even after Message Retention deletes the message, so that Zeph's understanding stays grounded (as ADR 0027 already decided).
30. As a User, I want to keep seeing and deleting my Patterns on the Memories page, as today.

### Admins

31. As an Admin, I want to see only counts per User (Observations, Patterns, Formulations per status), never their content, so that Users' privacy is kept.
32. As an Admin, I want the limits and timings (share gap, open limits, Formulation calls per Conversation end, knowledge search size, Pattern fade time) to be Platform Settings, so that I can tune them without a deploy.
33. As an Admin, I want each new model call to have its prompt in Platform Settings, editable and kept on migration, so that I can improve it.
34. As an Admin, I want the new model calls to show in the Model Call Log as today, so that I can debug them in my own traces.
35. As an Admin, I want an Observation Eval and a Formulation Eval, so that I can check model quality before changing prompts or models.

### Knowledge base

36. As the owner, I want my own one-time pipeline to write the knowledge base straight into Postgres, so that I can fill it without building an import tool.
37. As the owner, I want only published knowledge versions to be used, so that drafts never reach Users.
38. As the owner, I want a published version never to change under an existing Formulation, so that every Formulation can be traced to the exact knowledge it used.
39. As a developer, I want a small seed of knowledge entries in the dev, worktree and Eval databases, so that the loop can be built and tested before the real knowledge lands.

## Implementation Decisions

### What is replaced

- **The Pattern pipeline is replaced**, not run alongside. Removed: the Pattern Catalog and Pattern Types, Pattern tagging, scoring and the Ready gate, Familiarity, the Agenda and Explorations, Conditions, Predictions, Starter Thought Experiments, Thought Experiments and their Admin pages, the "something I've noticed" Check-in Kind, and the Tagging and Whole-pipeline Evals. What Explorations did moves to Formulations (`missing_evidence`, `exploration_questions`) and Curiosity outcomes (each try and how it went).
- **Knowledge Documents are replaced** by the new knowledge base, for both Formulations and replies. The upload page and its tables are removed.
- **The User Memory off setting is removed.** User Memory is always on. Onboarding and AI Notice wording say plainly that Zeph remembers.
- **Not a Feature.** The Intelligence Engine is the core product: no Admin on/off switch.

### Unchanged

- The reply path: Safeguard → wait → reply gate → Understanding → Recall → Reply Plan → Reply.
- The per-reply Need and Move, and Move Outcomes (ADR 0016).
- Day Summaries (one per User per day), Memory Items, Memory Categories (Goals stays one of them), Life Threads, the User Portrait.

### Conversation-end order

Day Summary + Memory Items + Shared Photos → Life Threads → **Observations** → **Patterns** → **Formulations** → Curiosities (with Curiosity outcomes, including reactions to Formulations) → Move Outcomes → User Portrait.

Patterns and Formulations are skipped when the Conversation produced no new Observations.

### Observations

- One model call reads the User's messages from the ended Conversation and extracts only meaningful things. Small talk produces none.
- Types: experience, behaviour, emotion, belief, value, preference, intention.
- Each Observation comes from one message, with the exact quote (`source_excerpt`) and, where present, situation, behaviour, thought, emotion and outcome. It is embedded for search by meaning.
- Code drops any Observation whose quote doesn't appear word for word in its message.
- `message_id` becomes empty when Message Retention deletes the message. The quote stays (ADR 0027).

### Patterns

- A User's own situation → response, linked to Observations through `pattern_evidence` (supports, contradicts, unclear, with reasoning). No Pattern Catalog.
- Created when the model links at least 2 Observations with a similar situation and response.
- Statuses, set by code: **Emerging** (2–3 supporting Observations), **Established** (4 or more, from at least 2 different situations or Life Threads), **Faded** (no new supporting Observation in 90 days, Admin-set).
- Never shared on their own. Users meet them through Formulations. Users still see and delete them on the Memories page.

### Formulations

- A hypothesis on why a Pattern (or an Observation) happens, linked to exactly one published `knowledge_version`. The link is pinned until step 6 updates the Formulation.
- **Statuses:** Hypothesised, Exploring, Supported and relevant, Set aside. Code decides every change:

  | Status | How it gets there |
  |---|---|
  | Hypothesised | created; not shared yet |
  | Exploring | shared with the User. Sharing requires: a published knowledge link, at least 2 supporting Observations, no contradicting Observation newer than the newest supporting one, and no other share in the last 7 days (Admin-set) |
  | Supported and relevant | the User recognised it **and** it has at least 3 supporting Observations |
  | Set aside | the User rejected it, **or** contradicting Observations outnumber supporting ones |

  Set aside reopens to Hypothesised if new supporting evidence comes in, but never after a direct rejection by the User.
- **Limits (Admin-set):** at most 2 open Formulations per Pattern (a stronger third replaces the weakest Hypothesised one), at most 5 open per User, at most 1 Exploring at a time. The next is shared only after a reaction or after 14 days. "Open" means not Set aside.
- **The seven steps**, run for every Formulation touched by new Observations:
  1. Load the existing Formulation (hypothesis, missing evidence). *Code.*
  2. Retrieve personal evidence: Observations, Patterns, Memory Items, Life Threads, Day Summaries, raw messages within retention. *Code.*
  3. Retrieve knowledge: the Pattern (and its Observations) is matched against **published** `knowledge_versions` by meaning (embedding) and by keyword (search vector). The top 5 (Admin-set) are shown to the model. *Code.*
  4. Consider competing explanations. *Model.*
  5. Assess evidence into `formulation_evidence` (supports, contradicts, unclear, with reasoning). *Model.*
  6. Update the hypothesis, `missing_evidence` and `exploration_questions`. *Model.* Status changes are done by code.
  7. Prepare moves: done by the Curiosity step, which gets the updated Formulations.
- Steps 4–6 are **one model call per Formulation**, with thinking on and the past-day tool. New Formulations get one call per Pattern that has none yet.
- **Knowledge matching is by meaning, not wording.** The model may reason with what it already knows, but the link must be one of the entries it was shown, and code checks this. If no entry fits, no Formulation is made; the Pattern is checked again when new Observations arrive or new knowledge is published. A strong competing explanation becomes its own Formulation (within the limits).
- **Cap:** at most 3 Formulation calls per Conversation end (Admin-set). The Formulations with the most new evidence go first; the rest wait for the next Conversation end.

### Curiosities (the ERD's `moves`)

- The ERD's `moves` and `move_outcomes` are built as Curiosities and Curiosity outcomes. Delivery (in chat and as a Check-in) already works.
- `curiosities` gets nullable `formulation_id` and `knowledge_version_id`.
- New list of aims:

  | Aim | Can go as a Check-in? |
  |---|---|
  | Share a Formulation | yes |
  | Explore a Formulation (one of its `exploration_questions` / `missing_evidence`) | yes |
  | Fill a gap (a Memory Category or part of life Zeph knows little about) | no, only when the User's own message opens the topic |
  | Follow up (a commitment, a look-back, progress on a Goal) | yes |
  | Check a guess | yes |
  | Next Move never made | yes |

  Dropped: the Exploration and Prediction aims.
- Share and explore Curiosities go through the existing "something I've been wondering" Check-in Kind.
- **Reactions to a Formulation**, judged at Conversation end for each Formulation brought up (through a Curiosity, a Check-in or the Read):
  - Recognised → counts toward Supported
  - Rejected → Set aside, never reopened
  - Unsure → stays Exploring
  - Brushed off → stays Exploring; after 2 brush-offs it isn't brought up again until a new supporting Observation arrives

  Anything the User says about it also becomes Observations as usual.

### Reply path changes

- **Read:** built from Formulations instead of Patterns. Exploring and Supported ones can be said as Zeph's view. Hypothesised ones only shape the Read silently.
- **Reply Plan:** sees the User's open Curiosities instead of the Agenda.
- **Knowledge in replies:** when the User asks about a Formulation, the reply draws on its pinned knowledge version and claims, with Web Search as fallback. Otherwise the Reply Plan picks knowledge by meaning from published versions, as it does today with Knowledge Documents. Web results never ground a Formulation.

### Schema

| ERD | Plan |
|---|---|
| `users`, `conversations`, `messages` | keep the existing tables, no changes |
| `observations`, `patterns`, `pattern_evidence` | drop the current ones and recreate them to the ERD shape |
| `formulations`, `formulation_evidence` | new |
| `frameworks`, `knowledge_items`, `knowledge_versions`, `knowledge_claims`, `sources`, `claim_evidence` | new; they replace the Knowledge Document tables |
| `goals`, `needs`, `intentions`, `moves`, `move_outcomes` | not built |
| `curiosities` | add nullable `formulation_id`, `knowledge_version_id` |

- Embeddings are 384-wide (fastembed `BAAI/bge-small-en-v1.5`, as today). `knowledge_versions.search_vector` is generated by Postgres from `search_text`.
- At most one `published` version per knowledge item. Published versions are never edited.
- All personal links are same-User only.
- Enum values for the knowledge tables are as set in the knowledge pipeline note (kept with the schema diagram in the assets folder).
- Migrations that reload a seed prompt use `reload_prompt_unless_edited`.

### Knowledge base loading

- The owner's one-time pipeline writes straight into Postgres (local first). Getting it to production is a separate step, decided later.
- A small hand-written seed (about 10 entries, e.g. avoidance, perfectionism, people-pleasing) goes into the dev, worktree and Eval databases.

### Admin visibility

- Admins see counts per User only: Observations, Patterns, Formulations per status. Content shows only in an Admin's own traces and the Eval database (ADR 0010).

### Data

- The one testing User on prod loses their current Patterns and Observations, and Zeph stops using the uploaded Knowledge Documents. Accepted.

### ADRs and docs to update

- New ADRs: the Intelligence Engine replaces the Pattern pipeline (overrides ADR 0024, 0025, 0030, 0031, 0034, 0035); Formulations ground in a versioned knowledge base; the ERD's moves are Curiosities (updates ADR 0026, 0036); User Memory is always on.
- Update `CONTEXT.md` (Observation, Pattern, Formulation, Knowledge, Curiosity, Read, Check-in Kind, User Memory; remove Pattern Catalog, Pattern Type, Exploration, Agenda, Condition, Prediction, Familiarity, Thought Experiment, Approach, Knowledge Document), `docs/message-pipeline/README.md`, and mark `docs/pattern-pipeline/README.md` as replaced.

### Build order

1. Migration for the new tables, plus the dev knowledge seed (this unblocks the owner's pipeline)
2. Observations at Conversation end
3. Patterns (new rules)
4. Formulations (seven steps, status rules, limits)
5. Curiosities and the Read using Formulations; sharing through Check-ins; recording reactions
6. Remove the old Pattern pipeline, Thought Experiments and their Evals
7. Replace Knowledge Documents in replies with the new knowledge base, then remove them
8. Remove the User Memory off setting; update Onboarding and AI Notice wording

Steps 7 and 8 don't depend on 2–6 and can run in parallel.

## Testing Decisions

- **Good tests check behaviour from the outside**: what is stored, what a model call was shown, and what reaches the chat. They don't check internal function calls.
- **Main seam: the whole app through the Telegram webhook.** Send texts, move the fake clock past the quiet gap so the Conversation ends, then check the Observations, Patterns, Formulations and Curiosities stored, the model inputs, and the Check-ins sent. Uses the existing fakes: scripted chat model, fake clock, fake chat channel, fake embedder. Prior art: `test_post_conversation.py`, `test_curiosity_check_in.py`.
- **Plain code rules, tested exhaustively on their own:** Formulation and Pattern status changes, share readiness, the open and Exploring limits, the brush-off rule, the Observation quote check, and the "knowledge link must be one shown" check. Prior art: `test_pattern_states.py`, `test_pattern_scoring.py`.
- **Migrations:** tested as today (data and prompt reloads kept). Prior art: the existing `*_migration.py` tests.
- **Evals (lean, run only on demand, cost money):** an Observation Eval (a made-up Conversation → right types and quotes, nothing made up, no small talk), a Formulation Eval (a made-up User with Observations, a Pattern and the seed knowledge → the right knowledge entry or none, the evidence assessment, a competing explanation, no diagnostic wording), and the Understanding Eval updated for Formulations in the Read and Curiosities.
- **Every issue is checked in the running app (`/run`) before it's ticked.**

## Out of Scope

- A Dashboard page for Users to see their Formulations.
- The `goals` table (Goals stays a Memory Category), and `needs` and `intentions`.
- Building the knowledge base content and the pipeline that makes it (the owner does this separately).
- Loading the knowledge base into production.
- An import tool or Admin pages for the knowledge base.
- Changes to the Safeguard, the reply gate, the per-reply Need and Move, Move Outcomes, or Check-in scheduling beyond the new aims.

## Further Notes

- Nothing reaches Users until published knowledge exists: `formulations.knowledge_version_id` is required.
- The knowledge pipeline must embed with the same model as Zeph (fastembed `BAAI/bge-small-en-v1.5`, passages), or search by meaning won't work.
- Sources: `zeph_highlevel_architecture.drawio` and `Zeph_database_schema.drawio` (Detailed ERD page) in the assets folder; this PRD came from the 3 Dec 2026 grilling session.
