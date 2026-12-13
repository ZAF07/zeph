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
