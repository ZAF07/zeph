# PRD: Knowledge steers Zeph's thinking

Status: ready-for-agent

Decisions: `.scratch/knowledge-steering/GRILL.md` (D1–D9). ADR-0047, which sharpens ADR-0021 and ADR-0044 and keeps ADR-0042's Tier gating. Read `docs/message-pipeline/README.md` and `docs/pattern-pipeline/README.md` first.

## Problem Statement

Zeph has 63 fact-checked Knowledge Items (psychology, philosophy, mindfulness), but they barely reach the User.

- In prod from 6 to 10 Dec 2026, 75 Casual replies were shown knowledge entries and **1** used one.
- The entries were often off-topic. "the 'i' was just a typo" brought up Decentering, and Avoidant attachment was shown 27 times in one long chat about friends. The search runs over the User's last 8 texts joined together, so a long chat's topic keeps dragging the same items back.
- Every Planner sees only an item's name and definition, never "When it fits". So it can't judge fit. "Should" statements was skipped for "adults should handle conflict maturely", because its definition's example is about exam marks.
- The full item goes to the Response Composer as an "optional extra". So the Composer, not the Planner, decides whether and how to use knowledge.
- In Understand Journeys, the Formulation's own item is used well. But the extra entries come from the same noisy search (Avoidant attachment beside Rejection sensitivity, close to its opposite), and a fitting mechanism ("Should" statements for "I have high expectations of how friends should interact") was never shown, because the search looks at one message, not the Journey.
- Reflect's pick list is the Casual search kept to concepts, so it is usually empty.
- 84 Patterns were found for the one tester, and only 9 have a Formulation. Nothing tells the knowledge pipeline which missing items would close those gaps.

For the User, this means Zeph's questions and reads miss what psychology, philosophy and mindfulness already know about what they describe, and Journeys don't draw on the knowledge built for them.

## Solution

Knowledge becomes something each **Planner thinks with**, not text the Composer may paste in.

- **The Planner is the brain; the Response Composer only voices it.** Each Planner sees its candidates in full, including "When it fits", decides, and writes the point it wants made into the Reply Brief. The Composer turns that point into Zeph's voice without changing it. Its only knowledge input is the item's "never say" lines, as a safety net.
- **Casual chat: a silent lens.** Knowledge shapes Zeph's Read and next question without naming the idea. Zeph names it only when the User asks (why, about an idea, for help), or the fit is strong and they aren't struggling. The Read comes first, and knowledge never displaces it.
- **Casual search** uses the Understanding's "They mean" line plus the latest message, so a short "Hmm say more" still finds the right item and a typo finds nothing.
- **Journeys take knowledge from their anchor, then from the User's own Journey quotes:**
  - **Understand:** the Formulation's item, plus mechanisms matched to the Journey quotes. Silent in Explore; offered as "could it be…?" from Share on.
  - **Reflect:** the linked concepts, plus up to 2 matched to the Journey quotes.
  - **Act:** the linked practices, plus up to 2 matched to the Journey quotes and the change goal.
- **A gap list** of Patterns with no fitting item tells the owner's knowledge pipeline what to build next.
- **Free read-only prod counts** show whether it worked.

Example (prod, 10 Dec). The User said "Friends don't ask about my life, so they're not real friends." Today the Planner gets a one-line definition of "Should" statements and the Composer gets a 2,000-word item. After this change the Planner reads the item and writes: *"Ask whether 'friends should ask' feels like a rule to them, so it hurts more when it's broken. Don't call it a flaw."* The Composer sends: "Does 'friends should ask' feel like a rule for you? Like when they don't, it's not just a miss, it's a broken rule?"

## User Stories

**Casual chat**

1. As a User, I want Zeph's questions to reflect what is known about what I describe, so that they get to the heart of it faster.
2. As a User, I want Zeph not to lecture me about psychology or philosophy when I haven't asked, so that it feels like talking to a friend.
3. As a User, when I ask "why do I do this?", I want Zeph to explain a relevant idea in plain words, so that I understand myself better.
4. As a User, when I ask about an idea Zeph mentioned, I want it to tell me what the idea is and where it comes from, so that I can trust it.
5. As a User, when I ask where an idea comes from, I want Zeph to say how sure the evidence is, so that I am not misled.
6. As a User, I want Zeph's sharpest observation about me (e.g. a double standard) to stay in the reply, so that knowledge adds to Zeph's view rather than replacing it.
7. As a User, when knowledge would add a second point, I want it saved for the next turn, so that I'm not handed two ideas at once.
8. As a User, when I'm upset, I want Zeph not to name ideas or theories at me, so that I feel heard first.
9. As a User, when I send small talk or a correction ("it was a typo"), I want no knowledge involved, so that Zeph doesn't read meaning into nothing.
10. As a User, when I send a short follow-up ("hmm say more"), I want Zeph to keep using the idea we were on, so that the thread isn't lost.
11. As a User, I want Zeph never to label me ("you have perfectionism") unless it's a Formulation I've already been told, so that I'm not boxed in.
12. As a User, I want an idea that doesn't fit me never to be used, so that Zeph doesn't stretch theories onto my life.

**Understand Journey**

13. As a User in Explore, I want Zeph's questions shaped by the possible reason and related "whys" without them being said, so that I'm not told the reason before I agree to hear it.
14. As a User from Share on, I want Zeph to offer a related "why" as a question I can say no to ("could part of it be…?"), so that I can test it against my life.
15. As a User, I want the "whys" Zeph considers to come from everything I've said in this Journey, not just my last message, so that it connects what I said across the Journey.
16. As a User, I want Zeph never to bring in a different "what you're like" idea mid-Journey, so that the Journey stays about one pattern.
17. As a User at Validate who asks "am I wrong?", I want an answer grounded in the item's limits (e.g. "a mind-reading thought can be true"), so that the answer is honest and kind.

**Reflect Journey**

18. As a User in Reflect, I want Zeph to use the lens planned for my pattern, so that reflection builds on what I recognised.
19. As a User in Reflect, I want Zeph to bring in a lens that fits what I keep talking about (e.g. kinds of friendship), so that the reflection feels about my life.
20. As a User in Reflect, I want at most a couple of lenses at a time, so that I'm not overwhelmed.

**Act Journey**

21. As a User in Act, I want the practices offered to target my pattern, so that what I try is relevant.
22. As a User in Act, I want practices that fit my change goal and what I said, so that they suit my life.
23. As a User in Act, I want a practice whose "not right when" fits my situation never to be offered, so that I'm kept safe.

**Planners and the Composer**

24. As a Planner, I want each candidate's definition, "When it fits", mechanism and limitations, so that I can judge fit and use it as a lens.
25. As a Planner, I want to see only what my Tier allows of the Reflect and Act fields, so that ADR-0042 still holds.
26. As a Planner, I want to write the knowledge point I want made into the Reply Brief, so that my thinking reaches the User unchanged.
27. As a Planner, when the User asks where an idea comes from, I want to pass the exact claim, source and how sure it is, so that the Composer states it accurately.
28. As the Response Composer, I want only the Planner's point and the item's "never say" lines, so that I voice the Planner's decision and can't break an item's limits.
29. As the Response Composer, I want no raw knowledge items, so that I never decide what knowledge to use.
30. As a Planner on a Journey step, I want the Journey's recorded quotes used to find extra items, so that candidates match the whole Journey.

**Knowledge pipeline and the owner**

31. As the owner, I want a list of Patterns for which no item fits, so that I build the items Users actually need.
32. As the owner, I want `find-items` to read that list, so that its proposals come from real gaps.
33. As the owner, I want the gap list kept out of git and free of User identifiers, so that Users' private patterns don't leak.
34. As the owner, I want to still be the one who picks what gets built, so that I control the knowledge base.
35. As the owner, I want old Patterns re-checked against new items without doing anything myself, so that new items close old gaps. (Already built: re-checked 3 per Conversation end.)

**Admin**

36. As an Admin, I want the knowledge closeness bar to stay an Admin setting, so that I can tune how strict matching is.
37. As an Admin, I want each prompt change to keep my edits (`reload_prompt_unless_edited`), so that my wording isn't lost.
38. As an Admin, I want the Model Call Log to show which knowledge versions each Planner saw and picked, so that I can check its choices.

**Measuring**

39. As the owner, I want a saved set of read-only prod counts (Casual replies that used an item, Journey plans that used one, gap list size), so that I can see whether this worked without paying for evals.
40. As the owner, I want to be able to read real turns that used an item and see the Planner's point and Zeph's reply side by side, so that I can check fit and that the Composer didn't change it.

## Implementation Decisions

**What a Planner sees of an item (D4)**
- The line each Planner chooses from grows from name, type and definition to: name, type, definition, "When it fits" (`applicability`), mechanism and limitations.
- Tier gating of the Reflect and Act fields stays in the one gating function. `not_when` is always shown.
- This is about 800 words per item, so about 2,500 per Planner call at 3 items.
- Knowledge version ids stay in the prompt, so the Model Call Log shows which versions were seen.

**What the Composer gets (D5)**
- The Reply Brief's knowledge field changes from formatted raw entries to:
  - the Planner's knowledge point (free text, written by the Planner)
  - the "never say" lines of each item behind it (limitations and `not_when`)
  - when the User asked where an idea comes from, the claim(s), source(s) and how sure each is, as the Planner chose them
- Every Planner form (Casual, Understand, Reflect, Act) gets a field for the knowledge point, next to the existing picked entry numbers. The numbers stay, so the version ids used are still recorded.
- The Composer's "Optional extras: Knowledge passages" goes. The knowledge point sits with today's guidance.
- The Composer is told to voice the point without changing what it says.
- Code drops the point when the User is struggling and the point names an idea (D1), the same way code already guards Journeys.

**Casual (D1, D6)**
- The `casual_planner_prompt` knowledge section is rewritten:
  - silent lens by default; name an idea only when asked or when the fit is strong and the User isn't struggling
  - the Read comes first; knowledge sharpens it or waits for `next_move`
  - the type rules (construct never a label, mechanism as a question, concept as a way of seeing, practice as an invitation) still hold
- Search text:
  - meaning search: the Understanding's "They mean" plus the latest message
  - word search: the latest message only
  - not the last 8 texts (the Life Threads setting is no longer used for knowledge)
- Closeness bar: the owner sets it from 55 back to 60 in the Dashboard. No code change.

**Understand (D2)**
- Candidates:
  - the Formulation's own item, always (as today)
  - plus **mechanisms only**, found by searching the Journey's recorded quotes (the step evidence) together with the latest message
  - never other constructs
- `understand_stage_planner_prompt`: in Explore, the mechanisms only shape questions and are never said (the existing "don't hint at the reason" rule). From Share on they may be offered as "could it be…?".
- Builds on conversation-director issue 18, which changes the same prompt and planner.

**Reflect (D3)**
- Candidates:
  - the concepts linked `pairs_with` to the Formulation's item, always, in full
  - plus up to 2 concepts found by searching the Journey quotes and the latest message
- The step's lens keeps coming from the links, as today.

**Act (D7, provisional)**
- Candidates:
  - the practices linked `targets` to the item, always
  - plus up to 2 practices found by searching the Journey quotes and the change goal (not the latest message, as D7 says: the Step Check and Conversation-end judging rebuild the same list to accept the practice the User picks, so it must stay the same for the whole step; issue 06)
- `not_when` rules unchanged.
- Revisit once a real Act Journey exists in prod.

**Candidate rules live in core**
- One pure function per stage decides its candidate list from: the anchor item, the linked items, the search results and the type filter. A second pure function builds the search text from "They mean", the latest message, and (for stages) the Journey quotes and change goal.
- The knowledge base port keeps its two searches (by meaning, by words) with a type filter. Stages call it with their own search text, instead of reusing the Casual candidates.
- "Up to 2" extras is a code constant, not a setting, unless an existing setting fits.

**Gap list (D8)**
- A read-only command lists Patterns that were checked against the current knowledge and got no Formulation: the Pattern's name and description only, never User ids or quotes.
- It runs against prod read-only (over `ssh zeph-deploy`) and writes a local file that is git-ignored.
- `find-items` reads that file when it exists and says which gap each proposed item would close. The owner still picks.
- Re-checking old Patterns needs nothing new: code already re-checks a Pattern when knowledge is published after it was checked, 3 per Conversation end.

**Measuring (D9)**
- A saved set of read-only SQL queries for the counts below, documented next to the knowledge pipeline docs:
  - Casual plans that used an item, out of those shown candidates
  - stage plans that used one
  - the gap list size
- Plus a way to pull 5 recent turns that used an item: the Planner's point next to the sent reply.
- No evals are run.

**Migrations**
- One migration per prompt change, using `reload_prompt_unless_edited`. Prod's stored copies are checked read-only first, with hand-merge steps written where they were edited.

**Docs**
- `docs/message-pipeline/README.md` (Reply Brief, Casual search)
- `docs/pattern-pipeline/README.md` (stage knowledge)
- `knowledge_pipeline/README.md` ("How Zeph uses it", gap list)
- the Knowledge entries in `CONTEXT.md` (built notes)

## Testing Decisions

- A good test checks behaviour the User or a prompt can see: what a Planner's prompt contains, what the Composer's prompt contains, what reply goes out. Never how the code inside is arranged.
- **Seam 1, the running app (main seam):** post a Telegram update to the webhook, real Postgres with real published knowledge, and `ScriptedChatModel` scripting each model call by its prompt. Prior art: the Journey, Formulation sharing, held-Journey (issue 19) and Validate-revise (issue 17) tests. Cases:
  - Casual: the Planner prompt shows "When it fits" for each candidate. The Composer prompt has the Planner's point and the "never say" lines, and no raw item text (definition, claims).
  - Casual: "the 'i' was just a typo" after a long chat about friends → no candidates shown.
  - Casual: "Hmm say more" with "They mean" about a standard they don't meet → "Should" statements shown.
  - Casual: a struggling message with a scripted point that names an idea → the point doesn't reach the Composer.
  - Understand at Validate, with Journey quotes like the 10 Dec chat → the Planner sees the Formulation's item and a matched mechanism (e.g. Mind-reading), and no other construct.
  - Understand at Explore → the prompt says the mechanisms are not to be said.
  - Reflect → the linked concept is shown, plus a concept matched to Journey quotes, and no more than 2 extras.
  - Act → the linked practices are shown, plus at most 2 matched to the change goal.
  - The User asks where an idea comes from → the Composer gets the chosen claim, source and how sure it is.
- **Seam 2, pure core rules:** unit tests with no I/O, as the existing Journey rules tests do:
  - candidate lists per stage (anchor first, links, mechanisms only for Understand, the cap of 2, each item once, unpublished items left out)
  - search text building
  - which fields go to the Planner and which to the Composer, per Tier
- **Existing knowledge base Postgres tests:** add cases for searching with Journey quotes and a type filter.
- **Migrations:** each prompt reload gets its own test that it reloads where unedited and keeps an Admin edit. Prior art: the issue 17 migration test.
- Eval cases may be added for the new prompt rules, but **not run**, because evals cost money.
- Every change is checked in the running app (`/run`, worktree stack) before an issue is ticked.

## Out of Scope

- New Knowledge Items. The gap list feeds the pipeline; building items stays the owner's separate work.
- Changing the knowledge item format or the pipeline's fact-check gate.
- Conversation-director issue 18 (Understand Planner answers first, wrapped JSON) and issue 20 (evidence about Zeph). The Understand work here builds on issue 18.
- The 5 old Formulations that rest on practices, against ADR-0042. To be filed separately if the owner wants.
- Web search in replies.
- Paid evals.

## Further Notes

- Prod evidence was gathered read-only on 10 Dec 2026 from the one tester's data. It's a small sample, but 1 in 75 is clear.
- Planner prompts grow by about 2,500 words; the Composer's prompt shrinks. Watch token cost in the Model Call Log after release.
- Act decisions are provisional, since no Act Journey exists in prod yet.
- Nothing here changes Tiers: every Tier still uses every knowledge type, and only the Reflect and Act fields are gated.
