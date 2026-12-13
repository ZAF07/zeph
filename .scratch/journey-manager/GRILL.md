# Grill: Journey Manager and stage state machines

Started 13 Dec 2026, with the owner. Starts with Understand.

## Why

Prod, 11–12 Dec 2026 (owner's chats): 33 of 33 Understand plans asked a question, 2 of 33 used knowledge. Validate looped for about 30 replies; the Step Check and Conversation-end judging disagreed, and the one clear "it fits" (21:10) was thrown away by pre-0188 code. About 8 open Formulations on one theme. ADR-0050 already says "guide, never pin", but it kept step goals that ask for proof, and the goals won.

## Settled facts (before the grill)

1. A Journey helps the User see something about themselves they don't see yet: surface it, educate, reframe or challenge, explore it with them until they're aware of it. Reflect and Act build on that.
2. It is not collecting proof. Steps move because the User understands more.
3. Zeph goes with the flow, picking the Move that fits (owner's list: Ask, Observe, Synthesise, Explain, Challenge, Reframe, Guide, Conclude). No "every turn must give" rule.
4. Questions are for context and scope (which group, how others differ), using long-term memory and Life Threads.
5. What Zeph explains, and the options it names, come from shared knowledge, never the model's own reasoning. A real gap is the only exception; the owner fills it with the knowledge pipeline.
6. Understand names options that could fit; choosing and trying one is Act.
7. Share asks permission. A perspective may come first.
8. A Journey Manager plus a state machine per stage give Zeph memory and an aim, not rule lists.

## Decisions

### Q1. Understand states — decided: 4 states

| State | What Zeph does | Moves on when |
|---|---|---|
| 1. Get context | Learns the situation and scope; already gives perspectives and education from knowledge; the Formulation isn't said | Zeph knows enough of the scope to say the Formulation |
| 2. Share | Asks permission, then says the Formulation as a possibility | They said yes and heard it |
| 3. Explore it together | Explains why, reframes, challenges, names options that could fit, from knowledge | They show they see it in their own life, or it clearly doesn't fit (revised / rejected) |
| 4. Aware | Sums up what they now see, offers Reflect | Done |

Replaces Explore → Share → Validate → Recognise. Validate (testing) becomes Explore it together (helping). Recognise's 3 quoted points become "they show they see it", judged once, not hunted.

A state machine = states + Journey memory (Q2).

### Q2. Journey memory — decided

- **Journey questions: the Journey's own list (option B)**, not Curiosities. Each: question, why, asked at, answer, held reason. Curiosities surface at any Opening or Check-in and the keeping call rewrites them; Journey questions must move only with the Journey.
- Decided by Claude (obvious): **matching words** reuse the existing quote-with-context store (Formulation evidence / Journey quotes), each marked fits or doesn't fit. **Scope** is a short field on the Formulation ("this group of friends, not Kris"). **Knowledge offered** is a small per-Journey list: item, what Zeph said, how it landed.
- The planner sees it each turn as one "Journey so far" block.

### Q3. Who changes state, and when — decided

Matches the owner's draw.io diagram (`ai-chat-companion-assets/Zeph_Conversation_Flows.drawio`, "02 · Understand journey").

- **Before planning, every Journey turn:** one Journey Manager check reads the latest message plus Journey memory, updates memory (question answered, words that fit or don't, how knowledge landed) and proposes a state change. Code applies it; the planner plans from the new state.
- **After the reply is sent** (decided by Claude, from the diagram's "post-delivery"): code records what was actually sent. A question moves from queued to asked, knowledge offered is logged, and the Formulation is marked shared only once the Share reply went out.
- Gone: the planner's "check step exit" flag and the Step Check. Conversation-end judging stays only for Journey talk on Casual turns.
- Cost: about one call per Journey turn; it replaces the Step Check and feeds the planner its memory.

Example: "Same thing different ways I guess" → memory: the reaction part fits; state stays Explore it together; the planner doesn't ask it again.

### Q4. End states — decided

- **Paused** stays as today ("not now", brush-offs).
- **Inconclusive** is new: explored, the User still isn't sure, and the talk has stopped moving. Zeph says so plainly and rests it; it reopens only when something new about it comes up. The Journey Manager check judges it ("this has stopped moving"), never a fixed counter.
- With Revised and Rejected (Q1), the ways out of Explore it together are: Aware, Revised, Rejected, Inconclusive, Paused.

### Q5. Knowledge is required — decided

- **Moves that explain** (Explain, Reframe, Challenge, naming options) must be built on a chosen knowledge item; what Zeph says comes from it. **Moves that don't** (Ask, acknowledging) need none; Observe and Synthesise reuse the User's own words.
- **Code checks it:** an explaining reply with no item is sent back to be planned again (closes knowledge-led-replies issue 08).
- **No item fits:** code logs a gap (`gap_notes`, for the knowledge pipeline). Zeph may use **web search** (the Casual Planner's existing Tavily tool, same per-User daily limit) quietly for that reply, keeping the source; the gap is still logged so the pipeline makes a checked item. Without a usable result, Zeph asks for context or acknowledges; it never makes up an explanation.
- **Explain teaches the "why" openly** (decided by Claude: that is Understand's point). The idea's label ("Dichotomy of control") is said only when asked. Reverses part of ADR-0047 and ADR-0050 ("naming ideas reads as a lecture").

Example: "They listened, nothing changed." → Reframe from Dichotomy of control: "Telling them was yours to do, and you did it. What they do with it is theirs." The same line with no item chosen is sent back.

### Q6. Moves per state — decided

| State | Moves |
|---|---|
| Get context | Ask, Observe, Explain, Reframe |
| Share | Synthesise into the Formulation, then ask permission |
| Explore it together | Explain, Reframe, Challenge, Observe, Synthesise, Ask |
| Aware | Conclude |

Guide belongs to Reflect and Act. Challenge waits until the Formulation is shared. Today's Moves map: Get curious → Ask, Mirror → Observe, Offer a perspective → Explain, Reframe stays, Push → Challenge.

### Q7. Duplicate Formulations — decided

Prod, 13 Dec 2026: the owner has 21 open Formulations, about 9 on the friends theme across about 6 Patterns. Cause: up to 2 per Pattern, and the Formulation call sees only its own Pattern's.

- The Formulation call sees **all the User's open Formulations**. Same theme and scope → it adds to that one (evidence, sharper wording). New only when it's a different thing. Different scope (friend group vs girlfriend) stays separate, or becomes one with both scopes if the cause is the same.
- A one-off cleanup step merges today's duplicates when this ships.
- Duplicate Patterns are out of scope (pattern pipeline).

### Decided by Claude (obvious)

- **Exit criteria stay Admin-written**, one per state, as the Journey Manager check's guidance (ADR-0045 keeps them tunable without a release).
- **Recognition points retire**; "Aware" (they show they see it in their own life) replaces them, and sets the Formulation Supported and relevant.
- **Step Check and the planner's exit flag go** (Q3).

### Q8. Journey Manager vs Director — decided

| Owner | Owns |
|---|---|
| Director | Per message: Casual, Journey or safety. Nothing else. |
| Journey Manager | All Journey matters: the current Journey (one at a time per Conversation), its state and memory, starting and inviting, Paused and Inconclusive, the weekly cap |
| Casual Planner | Casual only; never asks Journey questions. Coming back to a Journey goes through the Director (Zeph still leads, ADR-0046). |

Example: "Morning, I'm sick today" → Casual, just care. "Nah I'm good to go on" → Journey; the Journey Manager loads state and memory and the planner carries on where it was.

### Decided by Claude (obvious)

- **Moving live Journeys:** Explore → Get context, Share → Share, Validate → Explore it together, Recognise → Aware. Quotes kept as matching words.
- **Models:** the Journey Manager check and the planner start on Sonnet (the owner chose Sonnet for the Understand planner by replay); try cheaper only by replay.
- **Success** is measured with free read-only prod counts and reading real turns (no evals unless the owner asks).

### Q9. Scope — decided

Build the Journey Manager and Understand first, shaped so Reflect and Act plug in with their own states, memory and Moves. Grill Reflect and Act after Understand has run in prod and real chats were read.

## Next

ADR-0051 and `CONTEXT.md` updated. Then `/to-prd`.

---

## Part 2: knowledge items that guide replies (grill 13 Dec 2026)

Why: issues 04 and 05 make Zeph build explaining replies on an item. How well it uses the item depends on what the planner sees. Today `format_knowledge_for_planner` leaves out `indicators`, `components` and the explore part of `explanation`, and items hold no examples of a good reply.

Ideas in: (1) the planner sees indicators, components and the explore part of explanation; (2) worked examples per item; (3) look-alike questions per item. Dropped: construct-to-construct links (`knowledge_links` already links concepts and practices for Reflect and Act).

### Decided by Claude (obvious)

- New issues after 05; 07 (replay) runs last so it measures these too.
- Only the planner sees the new fields. The reply still gets only the planner's point and the "never say" lines (ADR-0047).
- Look-alike questions come from what `limitations` already says ("often confused with…"); no new research.

### Q10. Where examples and look-alike questions live — decided: A, in the item

They are fields of the knowledge version, written by the knowledge pipeline, fact-checked and linted, shipped with the app (ADR-0039, ADR-0041). Not a separate Admin table: that splits an item in two and skips review.

Follows:
- **Pipeline:** `item-craft` gets the rules; `item-writer` writes and `item-critic` checks the new fields (a good reply never breaks a limitation or names a label unasked); `lint`/`item_rules` and the templates require them; `build-item` gets an "add to an existing item" mode so existing items gain the fields without new research or fact-checks. The fact-checker is unchanged; an example that states a fact is flagged by the critic.
- **New versions must not break Journeys:** the planner shows the **current** published version of a Formulation's item, not only the pinned one (today `published([formulation.knowledge_version_id])` returns nothing once the pin is retired). The pin stays as the record.
- **New versions must not re-check every Pattern:** `shows_newer_knowledge` counts a version as new only when what decides fit changed (definition, indicators, applicability, mechanism), not when only the new fields were added.

### Q11. Shape of an example — decided: 3 per item, each on a Move, with a bad reply

Each example: the Move (Explain, Reframe, Challenge, Observe…), a User line, a good reply, a bad reply, and why. Three per item, each a different Move and a different situation.

- The bad reply shows a real failure (labelling, lecturing, pinning, asking twice). Contrast teaches the line better than a rule (ADR-0051 rejected rule lists).
- Cost: about 200 words per item, about 800 more per Journey turn at 4 items. Accepted.
- Copying risk: varied situations, and the prompt says the examples show the shape, not the words.

Example (Avoidant attachment):
> Move: Explain. User: "When she wants to talk about us I just go quiet. I need space."
> Good: "A lot of people feel that pull when someone gets close: part of you tenses and wants room, as if leaning in is risky. What happens in you right when she starts that talk?"
> Bad: "That sounds like avoidant attachment."
> Why: teaches the why from the item and asks about their life; never labels them.

### Q12. Which items, which planner — decided: all 89, Understand Planner only

- All items of every type get examples and look-alike questions: the Fit Check picks any type for Understand (ADR-0050).
- Examples use only Understand Moves (Explain, Reframe, Challenge, Observe, Synthesise, Ask). A practice's examples only explain, never "try this". Reflect and Act examples wait for their own grill (Q9).
- Only the Understand Stage Planner sees the new fields. Casual stays out of scope (PRD); add it later if Understand shows they help.

### Q13. Who writes, how much the owner reviews — decided: agents write; calibrate, then skim batches

1. **Calibration batch (~6 mixed items):** e.g. Avoidant attachment, "Should" statements, Dichotomy of control, Rumination, Self-compassion, Impermanence. The owner reads every example and question; what they dislike becomes an `item-craft` rule, and those items are rewritten.
2. **The other ~83 in batches of ~10:** `item-writer` writes, `item-critic` checks; the owner sees only the new fields side by side and approves the batch or sends items back.
3. **No new research or fact-checks:** sources and claims don't change, so no Crossref calls.

Owner time: ~1 hour for calibration, ~10 minutes per batch.

### Q14. Issues, Tracks and what the replay waits for — decided

| # | Issue | Track | Blocked by |
|---|---|---|---|
| 08 | Versions store `examples` and `look_alike_questions`; the planner uses a Formulation's current item version; re-check only when fit fields change | B | — |
| 09 | Pipeline: rules, writer, critic, lint, "add to an existing item" mode, calibration batch | C (new) | 08 |
| 10 | Fill in the other ~83 items in batches | C | 09 |
| 11 | Understand Stage Planner sees indicators, components, explanation, examples and look-alike questions | A | 05, 08 |
| 07 | Replay and prod counts | either | 01–06, 09, 11 |

- **07 waits for calibration (09), not the full backfill (10).** The calibration batch includes the items the owner's 11–12 Dec friends chat uses. Backfill batches ship on each next deploy.
- Decided by Claude: the planner sees the whole `explanation`; two new JSON columns on `knowledge_versions` (like `origins`); Track C works only in `knowledge_pipeline/`.

### Q15. An Observe that interprets — decided (owner, 13 Dec 2026, during issue 07's replay)

The replay of the owner's 11 Dec chat (first run, 16:46–17:08 SGT) showed Observe replies reading into their words with no item behind them, though the planner was shown 3–4 items: "That sounds more like a rule you landed on than something you actually feel", "It looks like you stopped waiting on them, which might be how you keep these friendships going". That is explaining from the model's own reasoning, against ADR-0051.

- **Decided:** a reading of why they do or feel something, or of what it means ("sounds like", "looks like", "might be", a guess at what they feel underneath) explains, whatever the Move. It needs an item; issue 04's rule applies (asked once more, then a gap note and web search, then the fallback).
- **Observe stays the plain link:** "you said X before, and now Y", "that's the second time the effort only went one way".
- **How (decided by Claude):** the planner's form says `interprets` (true / false), and `explains_without_knowledge` counts an interpreting plan as explaining. It's a plan field, not a Move setting, so a reading slipped into Get curious is caught too. The fallback turns `interprets` off. Observe's "how to do it" and the planner prompt say so (migration 0197, reloaded unless edited; prod's prompt is Admin-edited, so hand-merge steps are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`).

### Q16. Replies to Journey talk going Casual — decided (owner, 13 Dec 2026, during issue 07's replay)

The second replay run (17:20 SGT) sent "What do you mean? / And yes of course / He's ALWAYS been like that / The few times he actually reaches out was during Covid", a reply to Zeph's Journey reply, to Casual: the Director read it as "mid-topic and waiting on Zeph, not an Opening… the Due Journey waits". The Casual plan used an item ("Three kinds of friendship"), but the reply added its own reading ("the part that seems to sting isn't really the shallow chat. It's the 'ALWAYS'… That's just my read"), and Casual has no knowledge rule.

- **Decided (owner):** fix the Director; the knowledge rule for Casual stays out of scope. While a Journey is current, a message that replies to or carries on Zeph's Journey talk (asks what Zeph meant, answers, adds to the same story) is Journey, never Casual. Casual is for a real change of topic, small talk or care (Q8: "Morning, I'm sick today" goes Casual; "Nah I'm good to go on" goes Journey).
- **How (decided by Claude):** the Director's answer names `leave_reason` when it goes Casual while on a Journey, one of: asked to stop, not now, said no, leaving (busy or going), urgent new topic, strong new moment, Lead waiting (the reasons its prompt already allowed; leaving added after review). `hold_on_journey_talk` keeps the current Journey when a Casual pick names none, except after a natural stop, on a Direct ask, or when the Journey is no longer listed. The prompt says Openings are only for starting a Journey (migration 0198; prod's Director prompt is the seed, so it reloads).

### Q17. On-topic talk counted as Drift, and bursts — decided (owner, 13 Dec 2026, during issue 07's final replay)

In the final run (17:45 SGT), the 7-text burst about the friends and the mentor ("I used to be very vocal… told them off jokingly… I've figured that I shouldn't change them… so I should not expect anything from them") was called a "light aside" Drift on 3 restarts of the same reply, went past the limit of 2, asked "go on now or later?", and the rest of the chat went Casual.

- **Decided (owner): fix both.** (1) Talk on the Journey's own topic is never a Drift: Director prompt lines, and a code check (decided by Claude): when the Journey check keeps an answer or new matching words from the message, or moves the state on their words, the Drift is taken back and the planner isn't told to pull back. Understand only: Reflect and Act have no Journey check yet. (2) A burst counts once: moved, with the Safeguard and the Understanding running once per Message, to issue 12 ("One Message, one run"), built right after 07. The wait for more texts stays as it is.

## Next (part 2)

ADR-0051, `CONTEXT.md`, the PRD and the issues README updated; issues 08–11 written; 07's Blocked by updated.
