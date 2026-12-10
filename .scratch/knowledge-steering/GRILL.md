# Grill: how Knowledge steers Zeph

Started 10 Dec 2026. Builds on ADR-0039, ADR-0042 (D19), ADR-0044.

## Evidence (prod, read-only, 6–10 Dec 2026)

- Casual: 161 replies, 75 were shown knowledge candidates, 1 used one.
- Candidates often off-topic: "it was a typo" → Decentering; "stop asking about the van" → Tuning your feed. Avoidant attachment shown 27 times.
- Every planner sees only an item's name and definition when choosing.
- Understand: 15 Journeys, all in Understand. 5 of 24 stage plans picked knowledge, always the Formulation's own item.
- Reflect: not reached in prod. Its pick list is the casual search's top 3 kept to concepts, so often empty.

## Decisions

### D1. Casual: knowledge is a silent lens, named only when asked

- Knowledge mainly shapes Zeph's Read and its next question, without naming the idea.
- Zeph names an idea only when the User asks (why, about an idea, for help), or the fit is strong and they aren't struggling.
- **The Read comes first; knowledge never displaces it.** Knowledge sharpens the same point, or waits for the next turn (`next_move`).
- Example (7 Dec): Zeph called out the double standard ("the standard you hold her to, you don't meet yourself"). That stays; "Should" statements sharpens it or comes next turn.
- Owner: knowledge matters most in Journeys, especially Understand and Reflect.

### D2. Understand: the Journey's item, plus small "whys" from their words

- Always the Formulation's own item, in full (not just its definition).
- Plus mechanisms only, found from the User's words, as "may be part of it".
- Never other constructs: the Journey already has its "what you're like" answer.
- Example (10 Dec): "they seem uninterested, so they aren't my friends" → Rejection sensitivity + Mind-reading. Never Avoidant attachment or People-pleasing.
- Mechanisms are matched against the User's quotes **across the Journey** (its recorded evidence), plus the latest message, not the latest message alone.
- By step: **Explore** silent only (shapes questions, never named; the existing "don't hint at the reason" rule). **Share and later** may be offered as "could it be…?".
- Example (Validate, 10 Dec): quotes "friends don't ask, so they're not real friends", "they seem uninterested", "high expectations of how friends should interact" → Rejection sensitivity + Mind-reading + "Should" statements. Today "Should" statements was never shown.

### D3. Reflect: linked concepts, plus concepts that match the Journey

- The concepts linked to the Formulation's item (`pairs_with`), always, in full.
- Plus up to 2 concepts matched to the User's quotes across the Journey.
- Example (built from real Understand quotes; no Reflect in prod yet): Rejection sensitivity → Unconditional self-acceptance (linked) + Three kinds of friendship (matches "friends should…", "not real friends").
- Owner: "exactly how I envisioned Zeph to be."

### D4. Planners see the full item, including "When it fits"

- Every planner (Casual and each stage) gets each candidate's definition, "When it fits" (`applicability`), mechanism and limitations, not just name and definition.
- Why it was missing: the choosing line was written in intelligence-engine issue 02, when items had only a definition; nobody updated it when `applicability` was added.
- Example (7 Dec): "adults should handle conflict maturely" — "Should" statements was skipped because its definition's example is about exam marks; its "When it fits" says "when they hold someone close to an unspoken rule…".
- Cost: ~800 words per item, ~2,500 per planner call at 3 items.

### D5. The planner is the brain; the Response Composer only voices it

- Each Planner (Casual and each stage) does all the thinking and decides what to say. The Response Composer turns that into Zeph's persona and voice, **without changing what the planner wants to say**.
- Knowledge reaches the Composer only as the planner's point in the Reply Brief (e.g. "Ask whether 'friends should ask' feels like a rule to them… Don't call it a flaw."), plus the item's "never say" lines (limitations, `not_when`) as a safety net.
- If the User asks where an idea comes from, the planner passes the exact claim, source and how sure it is.
- The Composer never gets the raw item and never decides about knowledge (today it does, under "Optional extras").
- ADR candidate: sharpens ADR-0021 and ADR-0044.

### D6. Casual search: "They mean" plus the latest message

- Today it searches the User's last 8 texts joined (`life_threads_texts_to_search`), so a long chat's topic drags the same items back every turn.
- Meaning search: the Understanding's "They mean" line plus the latest message.
- Word search: the latest message only.
- Closeness bar: Admin raises it from 55 (prod) to 60 in the Dashboard; no code change.
- Examples (10 Dec): "the 'i' was just a typo 😁" → today Decentering, Negative visualisation; proposed nothing. "Hmm say more" → "They mean" (holding their girlfriend to a standard they don't meet) still finds "Should" statements.

### D7. Act: linked practices, plus practices that match the Journey and the goal (provisional)

- The practices linked to the item (`targets`), always.
- Plus up to 2 practices matched to the User's Journey quotes and their change goal, not the latest message.
- Example (imagined; no Act in prod): Rejection sensitivity → Self-compassion (linked); goal "tell a friend when something bugs me" → Behavioural experiments, Affect labelling.
- Owner: agreed for now; revisit once a real Act Journey exists in prod.

### D8. The gap list drives what the knowledge pipeline builds next

- A Pattern the Formulation step finds no fitting item for goes on a gap list; `find-items` reads it and the owner picks what to build.
- Evidence (prod): 84 Patterns, 9 with a Formulation. Real misses: "Giving until there's nothing left", "Turning shortfalls into verdicts on themselves", "Asking for a verdict before starting", "Expecting no one will want it", "Feeling like an alien among people", "Declaring they've had enough and withdrawing". Some misses are right ("Anchored by routine tasks").
- Not needed: re-checking old Patterns. `formulation_rules.py` already re-checks a Pattern when knowledge is published after it was checked, 3 per Conversation end (`formulation_calls_per_conversation_end`); 39 are waiting.
- Side finding, not in scope: 5 old Formulations rest on practices (Behavioural activation ×4, Savouring), against ADR-0042.

### D9. Measure with free prod counts and reading, no evals

- Read-only prod counts, about weekly: Casual replies that used an item (today 1 of 75); Understand/Reflect plans that used one (today 5 of 24); clearly unfitting items shown (today many); gap list size (today ~74).
- Read 5 real turns that used an item: does it fit, and does the planner's point reach the reply unchanged (D5)?
- No evals: they cost money.
