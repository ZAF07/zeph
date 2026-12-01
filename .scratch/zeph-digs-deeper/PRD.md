Status: ready-for-agent

# Zeph digs deeper: Curiosities with goals, and an Agenda that presses for more

## Problem Statement

Zeph is meant to understand each User and help them understand themselves through the CAPS framework (and later SDT and implementation intentions). The chat is how Zeph learns about the User; it is not the product. In production Zeph is still passive, so it learns almost nothing it can use:

- **Curiosities are saved but not asked.** Since 24 Nov 2026, Curiosities were offered in about 116 Reply Plans and asked in 2. The top reason the Reply Plan gave was "the reply already asks a question": Zeph writes its own follow-up, then uses it as the reason to skip the saved one. The next most common reason was "none fit the topic".
- **Curiosities never expire.** Almost none has an "ask by" date, so stale ones pile up (some ask about things already done), which makes the Reply Plan even less willing to ask them.
- **Curiosities have no goal.** The "why" saved with each one is backstory ("the conversation ended before…"), not what Zeph wants to learn. Once asked, a Curiosity counts as done, even if the answer was vague. Only "guess" Curiosities carry a guess, and those are small facts ("Is your girlfriend Malaysian?").
- **The Agenda never starts.** An Exploration starts only when a Pattern is suspected (100 points from 2 situations). The owner's three Patterns of a Pattern Type are noticed, with one Observation each, and there are 4 Observations in the whole database. Nothing digs for evidence, so nothing reaches suspected. It's chicken and egg.
- **Practical chats stay practical.** Tagging works as built, but when a chat is about van electrics, Zeph never turns toward the person ("did you say anything to the crew about it?"), so tagging has nothing to work with.
- **Conditions stay empty.** ADR-0031 forbids asking about a Condition just because it is empty, except for a suspected Pattern with one-sided stories. With no suspected Patterns, Conditions are filled only when a User happens to mention them, so what Zeph could later say about a Pattern is less accurate.
- **Unmatched Patterns sit unused.** Eight unmatched Patterns (for example "chooses the hardest version of things") are real signals, but they only shape the Read and wait for an Admin to act.

(A separate bug blocks tagging entirely for two of the three Users: `.scratch/pattern-pipeline/issues/45-pattern-noticing-notice-blocks-tagging-for-users.md`. It is fixed on its own, not in this PRD.)

## Solution

Zeph presses for more, the way a curious friend does: it asks what it has been wondering about, keeps going until it learns it, and turns everyday chat toward the person, without becoming an interview.

1. **Zeph asks its saved Curiosities.** The Reply Plan prompt describes how a curious friend behaves instead of counting questions. "I already asked my own question" is no longer a reason to skip a due Curiosity. An off-topic Curiosity is fine at a natural pause.
2. **Curiosities expire.** Every Curiosity has an "ask by" date beside "ask not before".
3. **Every Curiosity has a goal and, where there is one, a guess.** Zeph saves what it wants to learn and its guess. The Reply works toward the goal and keeps following up, naturally, until it is learned or the User shows they don't want to go on. At the end of the Conversation, code records whether the goal was learned and whether the guess held.
4. **Three kinds of guess.** A fact guess (kept as context), a Pattern guess (tied to a Pattern Type and one of its signs) and an open guess (how the User acts, fitting no Pattern Type).
5. **Tagging stays unswayed.** Guesses decide what Zeph asks, never what counts as evidence. The User's own words are the evidence.
6. **Noticed Patterns get onto the Agenda**, below suspected ones, to find a second situation.
7. **Zeph digs when the Agenda is thin**: for stories from parts of life it knows little about, and for missing Conditions on noticed or suspected Patterns, always asked naturally.
8. **Unmatched Patterns aim the digging** at a kind of situation, never a claim about the User, and stay hidden.

## User Stories

### Asking saved Curiosities

1. As a User, I want Zeph to ask about things I mentioned before, so that it feels like a friend who remembers and cares.
2. As a User, I want Zeph's questions to feel like natural interest, not a checklist, so that chatting with it stays easy.
3. As a User, I want Zeph to ask what it has been wondering about instead of making up a smaller question on the spot, so that it follows up on what matters.
4. As a User who is upset, I want Zeph not to ask its saved questions, so that I feel heard first.
5. As a User who is signing off for bed or work, I want Zeph to let me go, so that it doesn't hold me back.
6. As a User who asked something that needs a full answer, I want Zeph to answer it, so that my question isn't pushed aside.
7. As a User, I want Zeph to bring up an off-topic question only at a natural pause, so that it doesn't yank the chat away mid-story.
8. As a User, I want Zeph not to stack question on question, so that it never feels like an interview.
9. As an Admin, I want the Reply Plan prompt to describe how a curious friend behaves rather than give fixed counts, so that Zeph's asking feels natural.
10. As an Admin, I want the per-reply Curiosity limit kept as a quiet safety cap I can raise or remove, so that I can stop interviewing behaviour if it appears.
11. As an Admin, I want the only valid reasons to skip a due Curiosity under "ask by default" to be: the User is upset, they're leaving, the reply must answer something big, or the moment is wrong for a sensitive one, so that skipping is the exception.
12. As an Admin, I want my edited Reply Plan prompt kept when the new seed text ships, so that my changes aren't lost (ADR-0029), and a clear note of what to merge by hand.

### Ask-by dates

13. As a User, I want Zeph not to ask about things that are long past, so that its questions feel current.
14. As a User, I want time-bound follow-ups (an interview on Friday) asked on or after the day and while still fresh, so that the timing feels right.
15. As an Admin, I want every Curiosity to have an "ask by" date, so that stale ones stop being offered.
16. As an Admin, I want the model to set "ask by" when timing matters, so that short-lived questions go stale quickly.
17. As an Admin, I want code to set a default "ask by" when the model gives none: the later of the created day and "ask not before", plus a number of days I set, so that nothing waits forever.
18. As an Admin, I want that number of days to be a Platform Setting (starting at 7), so that I can tune it.
19. As an Admin, I want existing waiting Curiosities given an "ask by" date by the same rule on deploy, so that the backlog clears without deleting anything.
20. As an Admin, I want existing waiting Curiosities whose new "ask by" date is already past on deploy to get a fresh 7 days from the deploy day, so that none are lost unasked.
21. As an Admin, I want no Curiosity deleted by this change, so that nothing is lost.

### Goals and guesses on every Curiosity

22. As a User, I want Zeph's questions to have a purpose, so that answering them helps it understand me.
23. As a User, I want Zeph to keep exploring an answer until it understands, so that I feel properly listened to.
24. As a User, I want Zeph's follow-ups to build on what I just said, so that they feel like interest and not a script.
25. As a User who gives a short answer once or twice, I want Zeph to follow up gently, since that may just be how I text; as a User who changes the subject, I want Zeph to go with me and come back to it at an easy moment; as a User who keeps brushing it off, I want Zeph to stop, so that I'm not pressed.
26. As a User, I want Zeph never to say its guess about me as a fact, so that I don't feel labelled.
27. As an Admin, I want each Curiosity to save what Zeph wants to learn (its goal), so that Zeph asks with a purpose.
28. As an Admin, I want each Curiosity to save Zeph's guess and how sure it is, when there is one, so that the reply knows what to steer toward.
29. As an Admin, I want the Reply to keep following up until the goal is learned, the User brushes it off, or the moment changes, so that one vague answer doesn't end it.
30. As an Admin, I want code to record at the end of the Conversation whether each asked Curiosity's goal was learned, partly learned or not, so that Zeph knows what's still open.
31. As an Admin, I want a learned Curiosity closed and its answer kept by the usual memory steps, so that it isn't asked again.
32. As an Admin, I want a partly learned or vague Curiosity kept open and asked later from a different angle, with the Agenda's wait and rest rules, so that Zeph comes back to it without repeating itself.
33. As an Admin, I want each guess marked confirmed, wrong or unclear, so that I can see how good Zeph's guesses are.
34. As an Admin, I want brush-offs and "please don't ask" to work as they do now, so that Users stay in control.

### Kinds of guess

35. As a User, I want Zeph to learn small facts about my life (who's who, where I live), so that it has context when we talk.
36. As an Admin, I want fact guesses kept as they are, with the User's answer kept as memory, so that later work on longitudinal memory (memory-from-papers) has context to build on.
37. As an Admin, I want a guess about how the User acts to be tied, where it fits, to a Pattern Type and one of its signs, so that Zeph's questions serve the platform's purpose.
38. As an Admin, I want the model to pick the Pattern Type and sign by ID from the catalog it is shown, and code to drop IDs that aren't in the catalog, so that a guess can't point at something that doesn't exist.
39. As an Admin, I want a guess about how the User acts that fits no Pattern Type kept as an open guess, so that it can still aim digging.
40. As an Admin, I want Pattern guesses counted toward the Agenda's pacing, so that Zeph doesn't ask a Curiosity and an Agenda question about the same Pattern at once.
41. As an Admin later adding SDT, I want the guess mechanism to work with any catalog, so that SDT needs can reuse it.

### Tagging stays unswayed

42. As a User, I want what Zeph tells me about my Patterns to rest on what I actually said, so that I can trust it.
43. As an Admin, I want tagging never shown Zeph's guesses, so that it can't be swayed toward them.
44. As an Admin, I want the check that every Observation quotes the User's own words to stay, so that Zeph's words never count as evidence.
45. As an Admin, I want the tagging prompt to say that a bare "yes" to a leading question is not evidence, so that leading questions can't make evidence.
46. As an Admin, I want Zeph's questions to stay open, so that the User's own words carry the meaning.

### Noticed Patterns on the Agenda

47. As a User, I want Zeph to notice when something about me shows up again, so that it can help me see it.
48. As an Admin, I want noticed Patterns to get an Exploration, so that Zeph looks for evidence instead of waiting.
49. As an Admin, I want noticed Patterns ranked below suspected ones for the Agenda's places, so that the strongest leads come first.
50. As an Admin, I want a noticed Pattern's need to be a second situation, so that it can reach suspected the honest way.
51. As an Admin, I want questions for a noticed Pattern to ask for another story, in Zeph's own words and never naming the Pattern, so that the User isn't primed.
52. As an Admin, I want the same Agenda size, pacing, wait and rest rules for noticed Patterns, so that Zeph doesn't ask more often overall.
53. As an Admin, I want nothing shared before the ready gate, so that Agenda work never becomes a claim about the User.

### Digging when the Agenda is thin

54. As a User, I want Zeph to take an interest in me even when I'm talking about practical things, so that it gets to know me.
55. As a User, I want Zeph to ask about my part in things that happened (what I did, who was there, how it felt), so that I get a chance to reflect.
56. As a User, I want Zeph never to jump topics to ask about me, so that the chat flows.
57. As an Admin, I want a free Agenda place to give the Reply Plan an aim for a part of life Zeph has few stories from, so that new Users get started.
58. As an Admin, I want missing Conditions on noticed or suspected Patterns to be an aim, so that what Zeph later says about a Pattern is as accurate as possible.
59. As an Admin, I want missing Conditions asked naturally: building on a specific moment the User told, mixing in Zeph's own thought, never a run of direct questions, so that it never feels like an interrogation.
60. As an Admin, I want Zeph never to say "you tend to…" about a Pattern not yet shared, pointing to a specific moment instead, so that the ready gate holds.
61. As an Admin, I want a Condition filled only from the User's own words, never guessed, so that the evidence stays honest.
62. As an Admin, I want Conditions still never to add to a Pattern's score or situations, so that richer tags don't make Patterns ready sooner on the same evidence.
63. As an Admin, I want digging paced like Curiosities and never done under "Be heard" or when the User is upset, so that it respects the moment.
64. As an Admin, I want a brushed-off dig to wait, then try a different angle, rest after repeated brush-offs until a new story wakes it, and stop for good on "please don't ask", so that Zeph comes back without nagging.

### Unmatched Patterns aim the digging

65. As an Admin, I want an unmatched Pattern turned into an aim for a kind of situation, never a claim about the User, so that real signals get tested.
66. As an Admin, I want answers to those digs tagged against the catalog as usual, so that a fit gives a real Observation.
67. As an Admin, I want those stories added as evidence to the unmatched Pattern, so that when I review it there are more real stories behind it.
68. As an Admin, I want unmatched Patterns never scored, shared or told to the User, so that ADR-0024's protection stays.
69. As a User, I want Zeph never to hint at what it suspects about me, so that my answers stay my own.

### Seeing it work

70. As an Admin, I want the Model Call Log to show the goal, guess, kind of guess and outcome of each Curiosity, so that I can check Zeph is pursuing them.
71. As an Admin, I want to see which Explorations are for noticed Patterns, Conditions, parts of life or unmatched Patterns, so that I can see the Agenda working.
72. As an Admin, I want eval cases for asking, following up, not leading and not interrogating, so that prompt changes can be checked before they ship.

## Implementation Decisions

- **Two ADRs are written before code.**
  - A new ADR replaces the "never asked for to fill a blank" part of ADR-0031: Zeph may aim at missing Conditions on noticed or suspected Patterns, and interrogation is defined by manner (a chain of direct questions), not by asking. ADR-0031's other rules stay: a Condition is filled only from the User's words, Conditions never add to score or situations, and the narrowing rules are unchanged.
  - A new ADR (or the same one) records that noticed Patterns get Explorations (the Agenda was deliberately limited to suspected), that the Agenda aims at parts of life and unmatched Patterns when places are free, and that unmatched Patterns may aim questions (extends ADR-0024). It also records the three kinds of guess, amending ADR-0017 and ADR-0026.
  - `CONTEXT.md` gets the new terms (goal, kinds of guess, ask-by date, Curiosity outcome) and updated Curiosity, Agenda, Exploration and Condition entries. `docs/pattern-pipeline/README.md` and `docs/message-pipeline/README.md` are updated.
- **Reply Plan prompt.** The Curiosity section is rewritten: no counts, a description of how a curious friend asks, the closed list of valid reasons to skip a due Curiosity under "ask by default", off-topic Curiosities allowed at natural pauses, keep following up toward a Curiosity's goal, ask Conditions naturally, never "you tend to…" before sharing. `curiosities_per_reply` stays as a safety cap. The seed is reloaded with `reload_prompt_unless_edited`; the deploy guide gets the hand-merge steps for the edited prod prompt.
- **Curiosity record.** Each Curiosity gains:
  - a goal (what Zeph wants to learn, text, required for new Curiosities),
  - a guess kind: fact, pattern, open or none,
  - for a Pattern guess, a Pattern Type ID and a sign ID,
  - an outcome after asking: learned, partly, not learned,
  - a guess result: confirmed, wrong, unclear.
  The existing guess and how-sure fields are used for every kind of guess. The existing "ask not before" and "ask by" fields stay; "ask by" is now always set.
- **Curiosity keeping.** The keeping prompt asks for the goal, the guess and its kind, Pattern Type and sign IDs for Pattern guesses (the catalog with IDs is given), and an "ask by" date when timing matters. For Curiosities raised in the Conversation, it judges the outcome and the guess result. Code drops unknown Pattern Type or sign IDs (keeping the Curiosity as an open guess), sets the default "ask by", closes learned Curiosities, and keeps partly or vague ones open with the Agenda's wait rule before they are due again.
- **New Platform Setting:** days added to make the default "ask by" (starting at 7).
- **Migration.** For existing waiting Curiosities: "ask by" = later of created day and "ask not before", plus 7 days; if that is before the deploy day, the deploy day plus 7 days. Nothing deleted. Columns for goal, guess kind, Pattern Type ID, sign ID, outcome and guess result are added and nullable for old rows.
- **Due Curiosities.** A Curiosity past its "ask by" date is not offered (code already supports this; it now always applies). Partly learned Curiosities come back due after the wait.
- **Agenda planning.**
  - Noticed Patterns of a Pattern Type get an Exploration. Ranking puts suspected before noticed.
  - A noticed Pattern's need is a second situation. Suspected Patterns keep today's needs.
  - The missing-Condition need applies to noticed and suspected Patterns.
  - When places are free after Pattern Explorations, the Agenda fills them with a part-of-life aim (the Pattern Areas from the catalog: conflict, approval, control, achievement, relationships; the area with the fewest Observations first) and with unmatched-Pattern aims.
  - Pattern guesses on Curiosities count toward the pace of their Pattern's Exploration.
  - Agenda size, wait, rest and directness rules are unchanged and apply to every kind of aim.
- **Unmatched-Pattern aims.** Code (or the keeping step) turns an unmatched Pattern into a situation aim worded as a kind of situation, never a claim about the User. Answers go through normal tagging; Pattern keeping adds the stories as evidence to the unmatched Pattern. Unmatched Patterns are never scored or shared.
- **Tagging.** Tagging's input never includes Curiosity guesses. The tagging prompt adds: a bare "yes" to a leading question is not evidence. The User's-own-words quote check is unchanged. The prompt is reloaded with `reload_prompt_unless_edited`.
- **Model Call Log and Admin views** show the new Curiosity fields and the kind of each Exploration's aim.

## Testing Decisions

- Good tests check what goes in and what comes out at an existing seam, not how it's done inside. No new seams.
- **Agenda planning** (Agenda in, changes out): noticed Patterns get Explorations and rank below suspected; a noticed Pattern's need is a second situation; missing Conditions for noticed and suspected; free places get part-of-life and unmatched aims; Pattern guesses count toward pacing; wait, rest and wake rules for each kind of aim. Prior art: `test_agenda.py`.
- **Curiosity keeping** (keeping answer in, changes out): goal and guess saved; kinds of guess; unknown Pattern Type or sign IDs dropped; default "ask by"; outcome handling (learned closes, partly stays open with a wait, brushed off as today); guess result recorded. Prior art: `test_curiosities.py`, `test_curiosity_guesses.py`.
- **Due Curiosities:** past "ask by" is not offered; partly learned comes back after the wait. Prior art: `test_curiosities.py`.
- **Tagging input:** never contains a guess. Prior art: `test_observation_checks.py`.
- **Migration:** the backfill rule, including the fresh 7 days for ones already past, and nothing deleted. Prior art: existing migration tests.
- **Prompt behaviour** (asking, following up until learned, not leading, natural not interrogating, never "you tend to…" early) is checked with new eval cases and `/run`. Evals cost money: list the cases and leave running them to the owner.
- Each criterion is checked in the running app with `/run` before it's ticked.

## Out of Scope

- The Pattern-noticing notice bug (issue 45, fixed separately).
- A wider "already answered" check against earlier talk and memory before offering a Curiosity.
- Running `make match-patterns` in prod (the owner decides separately; it writes to the prod database and costs model calls).
- Writing new Pattern Types or changing the catalog.
- SDT and implementation intentions (the guess mechanism is built so they can reuse it later).
- Longitudinal memory (`.scratch/memory-from-papers`).
- Scoring, the ready gate, sharing and narrowing rules (unchanged).

## Further Notes

- Production findings behind this PRD were read from the prod database on 1 Dec 2026 (read only).
- The owner's prod Reply Plan prompt is edited; the new seed text will not load by itself. The deploy guide (`docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`) must list what to merge by hand.
- The owner agreed on the definition of interrogation: a run of direct questions one after another. Natural asking builds on a specific moment the User told and mixes in Zeph's own thought.
- "Parts of life" uses the catalog's Pattern Areas because Life Threads have no part-of-life field; this needs no new schema.
