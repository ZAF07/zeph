# PRD: A Journey Manager, and Understand as a state machine that helps

Status: ready-for-agent

Sources: `.scratch/journey-manager/GRILL.md` (Q1–Q14, 13 Dec 2026; Q10–Q14 add knowledge items that guide replies), ADR-0051. Changes ADR-0044, ADR-0045, ADR-0046, ADR-0047 and ADR-0050. Closes knowledge-led-replies issue 08 (ideas said without an item). Related: message-pipeline issue 22 (Life Thread filed under the wrong person), the same kind of scope slip.

## Problem Statement

On an Understand Journey, Zeph doesn't help. It asks question after question, as if it is trying to prove a point, and rarely gives the User anything back.

On 11–12 Dec 2026 the owner chatted with Zeph about a group of friends who don't reach out. Read-only checks on prod showed:

- **33 of 33** Understand plans asked a question. **2 of 33** used knowledge.
- Validate ran for about 30 replies. The User said "Didn't I already tell you this?", "Why are you grilling me like this" and "You didn't offer me a new perspective… OR EVEN USE YOUR … KNOWLEDGE BASE".
- The Step Check ran on only 2 replies (the planner must flag it). Once it said "not reached" because Zeph's own question in that reply was still unanswered. At 21:10 Conversation-end judging found a clear "it fits" ("It's what you said. When someone I count on falls short I react with sharp anger and expect more"), but the code then in prod threw it away.
- An earlier "revised" sent the Journey back to Explore and Share, so the User was walked through nearly the same theory twice in one day.
- The owner has **21 open Formulations**, about 9 on the same friends theme, spread across about 6 Patterns.
- Code knows only the step's name and status. It doesn't know what was asked, what was answered, what is still unclear, or which knowledge was offered. The model guesses all of that again every turn.

ADR-0050 already said "guide, never pin", but it kept step goals that ask for proof (gather, test, collect three quoted Recognition points). The goals won.

## Solution

A Journey helps the User see something about themselves they don't see yet. Zeph surfaces it, explains why people feel or act this way, reframes or challenges, and explores it with them until they are aware of it. Reflect and Act build on that later.

- **A Journey Manager** owns every Journey: which one is current, its state, its memory, starting, inviting, resting and the weekly cap. The Director only picks Casual, Journey or safety for each message.
- **Understand states** describe where the User is: **Get context → Share → Explore it together → Aware**, or it ends **Revised**, **Rejected**, **Inconclusive** or **Paused**.
- **Journey memory** means Zeph remembers the Formulation and its **scope** ("this group of friends, not Kris"), the User's words that fit or don't, the **Journey questions** (asked and answered, queued and not asked), and the knowledge it offered and how it landed.
- **One check before each Journey reply** reads the User's latest message, updates the memory and moves the state. The planner then plans from the state and memory, picking a Move that fits from that state's Moves.
- **What Zeph explains comes from shared knowledge**, never from the model's own reasoning. When nothing fits, Zeph may search the web quietly and the gap is logged for the knowledge pipeline.
- **One Formulation per theme and scope.**

Target (owner):

> User: I feel like I'm never good enough.
> Zeph: What makes you feel that way?
> User: I always compare myself to others.
> Zeph: I wonder if the problem isn't your performance, but the way you measure your worth. If someone else's success becomes your benchmark, even your own achievements might never feel sufficient.
> Zeph: (asks before sharing the full Formulation)

## User Stories

### Help, not proof

1. As a User, I want Zeph to give me a new way of seeing my situation, so that the chat is worth my time.
2. As a User, I want Zeph to explain why people may feel or act the way I do, so that I understand myself better.
3. As a User, I want Zeph to gently challenge an assumption once it has shared its thought, so that I can look at it from another side.
4. As a User, I want Zeph to acknowledge what I said without turning it into evidence, so that I feel heard, not tested.
5. As a User, I want Zeph to go with the flow instead of following a fixed script, so that it feels like a real conversation.
6. As a User, I want Zeph to ask only what it genuinely needs to know, so that I'm not interrogated.
7. As a User, I want Zeph never to ask me the same thing twice, so that I don't have to repeat myself.
8. As a User, I want Zeph to answer my direct question before anything else, so that it doesn't dodge me.

### Scope and context

9. As a User, I want Zeph to know which part of my life we're talking about (this group of friends, not all friends), so that what it says fits.
10. As a User, I want Zeph to use what it already knows about me (memory, Life Threads), so that it doesn't ask things I've told it before.
11. As a User, I want Zeph to notice when something only happens with one group, so that it doesn't make it sound like all of me.

### Understand states

12. As a User, I want Zeph to learn my situation first and already offer me perspectives, so that I get something back even before it has a theory.
13. As a User, I want Zeph to ask before sharing its theory about me, so that I stay in control.
14. As a User, I want Zeph to share its theory as a possibility, not a fact, so that I can disagree.
15. As a User, I want Zeph to explore the theory with me (explain, reframe, challenge, name options that could fit), so that I can see it in my own life.
16. As a User, I want Zeph to sum up what I now see once I see it, so that the insight is clear and kept.
17. As a User, I want Zeph to accept when part of its theory doesn't fit, and change only that part, so that we don't start over.
18. As a User, I want Zeph to drop a theory when I say it isn't me, so that it stops coming back.
19. As a User, I want Zeph to say "this is still a 'depends' for you, let's leave it here" when we're not getting anywhere, so that it doesn't go round in circles.
20. As a User, I want an Inconclusive theory to come back only when something new about it comes up, so that it isn't forced on me.
21. As a User, I want "not now" and brush-offs to rest a Journey as they do today, so that Zeph respects my timing.
22. As a User, I want Zeph to name options that could help (lower expectations, talk to them, step back) without pushing me to pick one, so that choosing stays for later (Act).

### Knowledge

23. As a User, I want what Zeph explains to come from real psychology, philosophy or mindfulness knowledge, so that I can trust it.
24. As a User, I want Zeph to say what an idea means for me in plain words, and to name the idea only when I ask, so that it doesn't feel like a lecture.
25. As a User, I want Zeph not to make up explanations when it doesn't know, so that I'm not misled.
26. As the owner, I want every reply that explains something to be built on a knowledge item, so that the knowledge base is actually used.
27. As the owner, I want a reply that explains with no item to be sent back and planned again, so that the rule holds in code, not just in a prompt.
28. As the owner, I want a gap logged whenever a reply needs knowledge and no item fits, so that I can fill it with the knowledge pipeline.
29. As a User, I want Zeph to look things up quietly when its knowledge has a gap, so that it can still help me.
30. As the owner, I want a web result used for that reply only, with its source kept, and the gap still logged, so that checked items replace it later.
31. As the owner, I want web searches in Journeys to count toward the same daily limit as Casual, so that costs stay bounded.
32. As the owner, I want to see which knowledge was offered on a Journey and how it landed, so that I can tell what helps.

### Knowledge items that guide replies

61. As a User, I want Zeph to use an idea the way a skilled guide would (explain, reframe, challenge) rather than reciting it, so that it helps.
62. As a User, I want Zeph to check which of two look-alike ideas fits me before running with one, so that it doesn't mix up, say, needing space with fear of closeness.
63. As Zeph's planner, I want each item's everyday signs, parts and full explanation, so that I can see which signs the User's words show and which are missing.
64. As Zeph's planner, I want 3 worked examples per item, each on a Move with a good and a bad reply, so that I know what using it well looks like.
65. As the owner, I want the knowledge pipeline to write the examples and look-alike questions, and to review a calibration batch closely and then the rest in batches, so that Zeph's voice stays mine without reviewing 89 items in depth.
66. As the owner, I want new item versions not to drop a Journey's own item or re-check every Pattern, so that filling in items breaks nothing.

### Journey memory

33. As Zeph, I want to see a short "Journey so far" (Formulation and scope, matching words, questions asked and answered, questions queued, knowledge offered) every Journey turn, so that I know where we are.
34. As Zeph, I want a question I planned but didn't send kept as queued with why it was held, so that I can ask it at a better time.
35. As Zeph, I want a question marked asked only once the reply was actually sent, so that memory matches what the User saw.
36. As Zeph, I want an answered question kept with the User's answer, so that I don't ask it again.
37. As a User, I want my words kept with their context, as today, so that Zeph quotes me correctly.
38. As a User, I want Journey memory removed with Delete My Data and Account Deletion, so that my data is mine.
39. As an Admin, I want to see counts only, never a User's Journey memory content, so that privacy holds.

### Who decides

40. As the owner, I want one check before each Journey reply to decide whether the state changes, so that the deciders don't disagree.
41. As the owner, I want code to apply every state change, against Admin-written Exit criteria for each state, so that the model never marks its own work.
42. As an Admin, I want to edit each Understand state's Exit criteria in Platform Settings, so that I can tune them without a release.
43. As the owner, I want the Step Check and the planner's "check step exit" flag removed, so that there is one path.
44. As the owner, I want Conversation-end judging to catch only Journey talk that happened on Casual turns, so that nothing the User settles is lost.
45. As the owner, I want the Formulation marked shared only once the Share reply was sent, so that state matches what happened.

### Journey Manager and Director

46. As the owner, I want the Director to pick only Casual, Journey or safety for each message, so that its job is small and clear.
47. As the owner, I want the Journey Manager to own the current Journey, starting, inviting, Paused, Inconclusive and the weekly cap, so that Journey logic lives in one place.
48. As a User, I want only one Journey worked on per Conversation, as today, so that I'm not pulled in two directions.
49. As a User, I want Casual replies never to ask Journey questions, so that a chat about being sick stays about being sick.
50. As a User, I want Zeph to come back to the Journey on its own at an Opening, as today, so that it still leads.
51. As a User, I want Zeph to carry on from where we were when it comes back, so that it doesn't start from scratch.
52. As a User, I want Zeph never to step a Journey forward while I'm Overwhelmed, as today, so that it's safe.

### Duplicates

53. As a User, I want Zeph to hold one theory per theme and part of my life, so that I don't get the same idea under different names.
54. As the owner, I want the Formulation call to see all of a User's open Formulations and add to a matching one, so that duplicates aren't made.
55. As the owner, I want two Formulations on the same theme but different scope (friends vs girlfriend) kept apart, or joined when the cause is the same, so that scope is right.
56. As the owner, I want today's duplicates merged once when this ships, so that live Users start clean.
57. As the owner, I want to be told what the friend testing in prod loses in that merge, so that I can decide.

### Moving live Journeys and measuring

58. As the owner, I want live Understand Journeys moved to the new states (Explore → Get context, Share → Share, Validate → Explore it together, Recognise → Aware), with their quotes kept as matching words, so that nobody starts over.
59. As the owner, I want read-only prod counts per User per week in their time zone, so that I can see if it works: replies that only asked, replies built on knowledge, explaining replies sent back, questions asked twice, Journeys ending in each way, turns spent in Explore it together.
60. As the owner, I want the Recognised summary and the Reflect invitation to keep working from Aware, so that Reflect still opens for Users whose Tier includes it.

## Implementation Decisions

**Understand state machine** (replaces Explore, Share, Validate, Recognise):

```
Get context ──(enough scope to say it)──▶ Share ──(yes, and heard it)──▶ Explore it together ──▶ Aware
     │                                     │                               ├──▶ Revised (rewrite the part that didn't fit; stay in Explore it together)
     └──── Paused (not now, brush-offs) ◀──┴──────────────────────────────├──▶ Rejected (Set aside for good; Journey ends)
                                                                           ├──▶ Inconclusive (rests; reopens only on new matching words)
                                                                           └──▶ Paused
```

- Each state has an Admin-written Exit criteria setting (Platform Settings, seeded, kept if an Admin edited it, ADR-0029). The old Validate and Recognise criteria and the Recognition points stop being used.
- **Aware** sets `recognised_at`, makes the Formulation Supported and relevant, and runs the existing summary reply and Reflect invitation. It no longer needs three points or an Observation floor.
- **Revised** rewrites the Formulation (the same or a new knowledge item, as today), but the Journey stays in Explore it together. It does not go back to Get context and Share.
- **Inconclusive** is a new Journey end. The Journey stops being Due and reopens only when new words matching the Formulation are kept.

**Journey memory** (new, User Memory):

- **Journey questions:** a new table owned by the Journey. Each row has the question, why, state, `queued` / `asked` / `answered` / `held`, held reason, asked at, the answer in the User's words with context. Not Curiosities.
- **Matching words:** reuse the existing quote-with-context store, each marked `fits` / `does_not_fit` / `unclear`, with the part it speaks to.
- **Scope:** a short text on the Formulation, written by the Formulation call and sharpened by the check.
- **Knowledge offered:** a per-Journey list of the item version, what Zeph said, landed / didn't / no reaction.
- All of it is removed with its Journey, by Delete My Data and by Account Deletion. Admins see counts only.

**Journey Manager** (a new core module behind a port, ports-and-adapters):

- It owns the current Journey (one per Conversation), the Due Journey pick (moved from today's code), starting, inviting, rests, Inconclusive and the weekly cap.
- **Before planning,** it runs the **Journey check**: one model call (Sonnet, its own prompt, model and Model Call Log step). It is shown the state, its Exit criteria, the Journey memory, the Formulation and the recent messages. It answers `{state_change, memory_updates}`. Code applies it. A quote is kept only when it is word for word in the User's messages, as today.
- **After the reply is sent,** it records what was sent: questions move from queued to asked, knowledge offered is logged, and Share is marked shared.
- The **Director** still picks Casual, Journey or safety. The Journey Manager tells it which Journey is current. While a Journey is current, a reply to its talk stays on it: the Director goes Casual only for a named reason (`leave_reason`: stop, not now, a no, leaving, something urgent, a strong new moment, a waiting Lead), else code keeps the Journey (grill Q16).

**Understand Stage Planner** (changed):

- Its input adds the "Journey so far" block and the current state's Moves. It drops "What Zeph doesn't know yet" as Recognition points, the exit flag and the Validate testing goal.
- Its form names the Move, the knowledge item(s) it built on, and any question, as queued or asked now.
- **Moves per state:** Get context (Ask, Observe, Explain, Reframe). Share (Synthesise, then ask permission). Explore it together (Explain, Reframe, Challenge, Observe, Synthesise, Ask). Aware (Conclude). New Move rows: Observe, Synthesise, Explain, Challenge, Conclude. Today's Get curious, Mirror, Offer a perspective and Push map to Ask, Observe, Explain and Challenge for Journeys. Casual Moves are unchanged.
- **The knowledge rule:**
  - A plan whose Move explains (Explain, Reframe, Challenge, naming options) with no item chosen is refused and asked once more. So is a plan that gives a reading of why or what it means in any Move, Observe included (the form's `interprets`; grill Q15). Observe stays the plain link.
  - Still none means a gap note, then the web search tool (the existing Tavily port, the same per-User daily limit). The source is kept on the plan.
  - Still nothing usable means the plan falls back to Ask or acknowledge.
- Explain may say what the idea means openly. The idea's label is said only when asked.

**The Formulation call** (changed): it is shown all of the User's open Formulations with their scope, not only its Pattern's. It may answer "adds to Formulation X" (new evidence, sharper wording or scope) instead of making a new one. The per-Pattern limit stays.

**Retired:** the Step Check for Understand (its prompt and call), the planner's exit flag for Understand, Recognition points as a gate, and the Casual Planner seeing or raising Journey asks. Reflect and Act keep their Step Check until their own grill.

**Conversation-end Journey judging:** for Understand, it judges only Journey talk on Casual turns in that Conversation, with the same check rules.

**Migrations:**

- New tables and columns, with the state rename on `journey_steps`.
- Live Journeys mapped: Explore → Get context, Share → Share, Validate → Explore it together, Recognise → Aware. Kept quotes become matching words.
- Prompts reloaded with `reload_prompt_unless_edited`. Prod's Understand planner prompt is Admin-edited, so hand-merge steps go in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- **Merging duplicates:** a one-off step merges each User's open Formulations with the same theme and scope. The merge itself is a model call run per User, after deploy, by the owner, not inside a migration. It keeps the stronger one, moves the evidence and ends the other Journeys.

**Knowledge items that guide replies** (Q10–Q14):

- **New version fields, every type:** `examples` (3 per item: `move`, `user`, `good`, `bad`, `why`; each a different Understand Move and situation; a practice's only explain) and `look_alike_questions` (`question`, `tells_apart_from`, drawn from the item's limitations). Two JSON columns on `knowledge_versions`, like `origins`. Loaded from approved knowledge.
- **The Understand Stage Planner sees** `indicators`, `components`, the whole `explanation`, `examples` and `look_alike_questions` for each item, beside what it sees today. The prompt says the examples show the shape, not the words, and to use look-alike questions when two ideas could fit. The reply still gets only the planner's point. Casual is unchanged.
- **Current version, not only the pin:** the planner shows a Formulation's item at its current published version; `formulations.knowledge_version_id` stays as the record.
- **Re-check only on fit changes:** `shows_newer_knowledge` counts a version as new only when its definition, indicators, applicability or mechanism differ from the version before.
- **Pipeline (`knowledge_pipeline/` only):** `item-craft` rules; `item-writer` writes and `item-critic` checks the new fields (a good reply never breaks a limitation or names a label unasked); `lint`/`item_rules` and the templates require them; `build-item` gets an "add to an existing item" mode with no new research or fact-checks. Calibration batch (~6 items, including those the owner's 11–12 Dec friends chat used), then the other ~83 in batches of ~10. Each approved batch ships on the next deploy.

**Measuring:** a read-only prod count script like `scripts/measure_moment_to_journey.py`, run over `ssh zeph-deploy`, per User per week in their time zone, with a baseline taken before release.

## Testing Decisions

- **Good tests check what a User or the owner would notice** through the public entry point: a message sent through the Telegram webhook with scripted model answers. Each test asserts what the planner was shown, what the reply was told, what's stored, and which model calls were made. Not internals. One test per behaviour; edge cases only where the code branches.
- **Main seam:** the webhook with fakes, as in `tests/test_understand_stage_planner.py` (`send_to_webhook`, `World`, scripted answers). Extend those tests where they already cover a behaviour. Delete the ones that test retired behaviour (Step Check flagging, Recognition points).
- **Conversation end** for Casual-turn judging and the Formulation call's "adds to X", as in `tests/test_journeys.py` and `tests/test_formulations.py`.
- **Prod count script** as in `tests/test_moment_to_journey_measures.py`.
- Behaviours to cover:
  - each state change, and each end (Aware, Revised staying in Explore it together, Rejected, Inconclusive, Paused)
  - questions moving from queued to asked only after the send
  - an answered question shown as answered
  - an explaining plan with no item refused, then a gap, then web search, then the fallback
  - Casual replies never seeing a Journey
  - the Formulation call adding to a match
  - live Journeys mapped by the migration (one test, since it rewrites rows)
  - Delete My Data removing Journey memory
  - the planner shown an item's examples, look-alike questions, indicators, components and explanation
  - a Formulation whose pinned version was retired still showing its item's current version
  - a version that only added examples not re-checking Patterns
  - pipeline lint refusing an item missing the new fields (in `tests/knowledge_pipeline/`)
- **No tests** for prompt wording, setting defaults or columns existing. No migration tests except the row-rewriting one. Pure rule functions get tested only where they branch.
- **No evals** unless the owner asks (they cost money). Quality is checked by replaying the owner's 11–12 Dec chat and by reading real turns after release.

## Out of Scope

- Reflect and Act state machines (a later grill, after Understand has run in prod).
- Duplicate Patterns underneath (the pattern pipeline).
- Cutting the number of model calls per Casual reply.
- A separate Response Composer call for Journeys.
- Changing Casual Moves or the Casual Planner beyond removing Journey asks.
- Worked examples for Reflect and Act Moves (their own grill), and for the Casual Planner.
- Dashboard changes beyond what Aware already shows on Home.

## Further Notes

- **Cost:** about one more model call per Journey turn (the check), with the Step Check removed. The planner's prompt grows by about 800 words at 4 items. Web search adds Tavily calls only on gaps, within the daily limit.
- **The friend testing in prod** (Fauziah) has live Understand Journeys. They're mapped, not wiped. The duplicate merge may end some of their Journeys; list them for the owner before running it.
- **Prod is at migration 0188.** Renumber migrations on each rebase (parallel agents).
- **Time zones:** every count and log is shown in the User's own zone, named.
