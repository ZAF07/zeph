# PRD: From one strong moment to a Journey, and Zeph never holds back without a reason

Status: ready-for-agent

Sources: `.scratch/moment-to-journey/grill-decisions.md` (Q1–Q15, 11 Dec 2026), ADR-0048, ADR-0049. Related: conversation-director issue 22 (ships first, on its own), understand-reflect-act issue 18, intelligence-engine issue 13 (part 2 moves here).

## Problem Statement

Zeph is for self-development, but it often lets the most important things slip by.

On 10 Dec 2026 (11:35–11:53 SGT) a testing User told Zeph that her daughter and twin never gave back the support she gave, that most people around her don't care, and that she was giving up on them. She asked to continue the next day, and Zeph agreed. The next morning Zeph never raised it, across a Check-in and three chats. It never became a Journey either:

- One Conversation can never start a Pattern. A new Pattern needs an Observation from an earlier Conversation, and she may never bring it up again.
- Nothing looks for a second situation before a Pattern exists.
- The Pattern step filed her moments as "unclear" under an existing Pattern ("Preferring their own company").
- She was at the cap of 5 open Formulations, so even a Pattern would have got no Formulation.
- At every calm moment the Due dog Journey won. The Check-in picked a lighter topic. A fixed gap between Curiosities hid the saved topic all morning.
- When a User is upset, one broad "struggling" flag makes Zeph go dull: Casual only, listening questions only, no ideas, no Journey work.

From the User's side, Zeph listens, says it will come back to something that matters, and then doesn't.

## Solution

Zeph treats a strong moment as a **Lead** and goes after it. Within a reply or two, it asks for one more **Occasion** ("Is it mostly them two, or has it happened with other people too?"), in the same chat when the moment allows, or the next day, a gentle Check-in included. Once two separate Occasions are found, even in one chat, code makes the Pattern, its Formulation is checked first, and its Journey starts at the next free slot.

A topic the User asked to come back to is a **Promised Topic**. It is raised first, at the time they chose, in their own time zone.

Zeph takes every **Opening**. Pain alone is not a reason to hold back: when a User is **Hurting**, Zeph acknowledges it and keeps going. It holds back only when they are **Overwhelmed**, say not now, raise something urgent, or a Promised Topic or Lead comes first.

Target behaviour (owner):

> F: Pancakes ate all his food today!
> Zeph: Love that 😄 How's his energy been?
> F: Better, he's following me around again.
> Zeph: That's a good sign. Can I go back to something from yesterday, about your daughter and twin?

> Check-in, next morning: "Morning Fauziah. Been thinking about what you said yesterday about your daughter and twin. How are you feeling about it today?"

## User Stories

**Leads**

1. As a User, I want Zeph to notice when I share a moment that matters to me, so that it doesn't slip by as small talk.
2. As a User, I want Zeph to ask whether what I told it has happened at other times or with other people, so that it learns whether it's a habit or a one-off.
3. As a User, I want that follow-up question within a reply or two of my telling it, so that it feels connected to what I said.
4. As a User who is mid-story, I want Zeph to wait until I've finished before asking, so that it doesn't cut me off.
5. As a User whose story already mentioned a second time it happened, I want Zeph to reflect that back instead of asking for it, so that I don't feel unheard.
6. As a User, I want Zeph to bridge back to the topic gently ("Can I go back to something you said earlier?") if no natural pause comes, so that it doesn't get lost.
7. As a User, I want Zeph to drop the topic when I brush it off, so that I'm not pushed.
8. As a User, I want Zeph to pursue only one such topic at a time in a chat, so that I'm not questioned on three things at once.
9. As a User, I don't want Zeph to treat small passing feelings ("traffic was bad, so annoyed") as something to dig into, so that chat stays natural.
10. As a User who states a belief with no example ("most people don't care"), I want Zeph to ask for a real moment, so that it understands what's behind it.
11. As a User, I want a moment that fits a pattern Zeph already knows about to count toward that pattern, not start a new topic, so that Zeph doesn't repeat itself.
12. As a User who didn't answer in the first chat, I want Zeph to try again at most in a couple of later chats, so that it doesn't chase forever.
13. As a User, I want the day-after Check-in to ask how I'm feeling about what I shared, not to probe cold, so that it feels like a caring friend.
14. As a User, I want a Lead to come up in a Check-in only the day after, so that a week-old topic doesn't appear out of nowhere.
15. As a User whose last word on a topic was a brush-off, I don't want a Check-in about it.

**Occasions and Patterns**

16. As a User who tells two separate times something happened in one chat, I want that to be enough for Zeph to see a pattern, so that I don't have to bring it up again another day.
17. As a User who tells the same moment twice in different words, I don't want it counted as two, so that Zeph doesn't see a pattern that isn't there.
18. As a User, I want two times with the same person to count (e.g. "she didn't come when I was sick" and "she ignored my birthday"), so that a habit with one person is seen.
19. As a User, I want a moment that showed up in a long story to count, even if Zeph never asked about it, so that what I said isn't wasted.
20. As a User, I want a topic Zeph followed up on to become a Pattern even if it also loosely fits an older Pattern, so that it isn't buried under it.
21. As an existing User, I want my older memories to keep working, so that I lose nothing.

**From Pattern to Journey**

22. As a User, I want a new topic I care about to get a possible reason and a Journey even when I already have several, so that it isn't blocked by older ones.
23. As a User, I want only a couple of Journeys running at once, so that Zeph stays focused.
24. As a User, I want a topic I asked to come back to, or one Zeph followed up on, to start before older ones Zeph never got to, so that what matters now comes first.
25. As a User, I don't want a stale topic from months ago to suddenly start, so that Journeys feel current.
26. As a User whose topic has no fitting knowledge yet, I still want Zeph to talk about it in normal chat, so that it isn't ignored.
27. As an Admin, I want topics with no fitting knowledge that came from a Lead marked on the gap list, so that the knowledge pipeline picks them first.
28. As an Admin, I want a Pattern that didn't get a Formulation for lack of room never marked as "checked, no fitting item", so that the gap list is true.

**Promised Topics**

29. As a User who says "let's continue tomorrow", I want Zeph to bring it up tomorrow, at my first chat or Check-in, whichever comes first.
30. As a User who names a time ("tomorrow morning", "tonight after work"), I want Zeph to message me at that time if I haven't written first.
31. As a User, I want a time I chose to be honoured even if it's inside my Quiet Hours, because I chose it.
32. As a User who says "talk tomorrow" at 1 am, I want that to mean later today, after I sleep.
33. As a User who travels, I want times to follow my current time zone.
34. As a User who brings the topic up myself first, I don't want Zeph to also send it.
35. As a User who says "not today", I want it moved to the next chat, and after a second "not now" to stop being pushed.
36. As a User who opens with something urgent, I want that handled first, and the promised topic to wait for a calm moment in the same chat.
37. As a User, I want a promised topic to come before Zeph's own Journeys and topics, so that Zeph keeps its word.

**Hurting and Overwhelmed**

38. As a User talking about something painful, I want Zeph to acknowledge it and still help me look at it, so that it doesn't go dull when it matters most.
39. As a User who is flooded ("I can't, this is too much"), I want Zeph to stay with me and not push anything.
40. As a User who has just had a shock (a death this morning), I want Zeph to be gentle even if I sound calm.
41. As a User who goes from hurting to overwhelmed mid-chat, I want Zeph to switch at once.
42. As a User who calms down, I want Zeph to pick back up where we were.
43. As a User who has asked for direct feedback, I want that kept while I'm hurting, so that Zeph doesn't soften into nothing.

**Openings and holding back**

44. As a User who replies briefly ("For sure man", "One hundred percent"), I want Zeph to use the moment to lead somewhere, so that the chat doesn't stall.
45. As a User, I want Zeph to hold back only for a real reason: I'm overwhelmed, I said not now, something urgent came up, or a promised topic comes first.
46. As a User in a light mood or chatting late, I still want Zeph to lead.
47. As a User, I want Zeph to ask about my life areas too, so that it doesn't only talk about my patterns.
48. As a User, I want at most one push on a promised topic or Lead per chat, so that the rest of the chat can be about anything.
49. As a User, I want a life area Zeph has wanted to ask about for several chats to come up at the next free moment.
50. As a User who brushed off two saved questions in a row, I want Zeph to stop asking saved questions for the rest of that chat.
51. As a User, I want Zeph to ask saved questions whenever there's a natural moment, not wait a fixed number of replies.
52. As a User, I want Check-ins to know when Zeph chose not to send one, so that it doesn't think I ignored it.

**Admins and the owner**

53. As an Admin, I want each held-back turn logged with its reason, or "held back without a valid reason", so that I can see when Zeph is passive.
54. As the owner, I want prod numbers per User per week (Openings taken, Promised Topics raised on time, Leads finding a 2nd Occasion, Leads becoming Journeys, invalid hold-backs, Life Map aims waiting), so that I can see it working.
55. As the owner, I want Evals for Lead signs, Occasions, Hurting vs Overwhelmed and Openings, so that model judgements follow our rules, and I want to be asked before any Eval runs because they cost money.
56. As an Admin, I want an edited prompt kept on deploy, with hand-merge steps for prod, so that my edits aren't lost.

## Implementation Decisions

**Understanding**
- The single struggling flag becomes a level: none, Hurting or Overwhelmed. Overwhelmed needs clear signs (says it's too much, panic, can't think, or a recent shock such as a death that morning, even if they sound calm). When unclear, it's Hurting. The prompt carries examples of each, borderline ones included.
- Every place that reads struggling today maps to Overwhelmed: the Director's no-call Casual, the Held Journey, listening-only Learning Aims, dropped named ideas, no practices, directness left out, no Check-in offer. Hurting gets none of these. The prompts tell the planners to acknowledge it in a line, then carry on.
- The Safeguard is unchanged.

**Openings (shared)**
- One Opening definition with examples from prod ("For sure man", "One hundred percent", "Haha right?! Love that guy", "He does yeah", a complete answer to Zeph's question) is used by both the Director and the Casual Planner prompts. Mid-story (telling something unfinished, or waiting for Zeph to answer it), Overwhelmed, busy and leaving are never Openings.
- Builds on conversation-director issue 22, which adds the fixed list of reasons to hold back, the Director's reason passed to Stage Planners, and the retry-once rule. This PRD adds Overwhelmed and "a Promised Topic or Lead comes first" to that list.

**Casual Planner and Learning Aim**
- New Learning Aim purpose: `lead`, with the moment as a situation → response guess and what has been learned so far, including Occasions a story already gave.
- The Lead signs (Q8) go in the prompt with yes, no and borderline examples. At most one Lead per chat. No Lead while Overwhelmed (it is kept as waiting). No Lead when an existing Pattern covers the same situation → response.
- "Ask toward the aim only at an opening… never chase" is replaced. At an Opening the plan asks toward the aim unless it has a listed reason. For a Lead or Promised Topic, the plan makes an opening within 2 replies with a gentle bridge. "Never chase" now means not again after a brush-off and never cutting in mid-story.
- Code check: if a Lead or Promised Topic has not been asked toward within 2 replies and no listed reason was given, the planner is asked once more. If it still holds back, the turn is logged as held back without a valid reason.
- At most one Lead or Promised Topic push per chat. After it's asked, later Openings in that chat go to other aims. A Life Map aim that has waited 3 chats gets the first free Opening.

**Order at an Opening (code)**
- 1. Promised Topic, 2. a Journey with an agreed time or Overdue (exists), 3. a Lead, 4. the Due Journey (exists).
- The Director is shown a waiting Promised Topic or Lead, and goes Casual for it, keeping the Due Journey waiting. Code puts a Promised Topic in the Casual plan; the model can't skip it.
- A strong new moment during a stage reply counts as a Drift, so the Director goes Casual and the Casual Planner can set the Lead.

**Curiosities (store and keeping step)**
- New purpose `lead`, with `moment` (situation → response guess) and `occasion_ids` (Observations found so far). The existing `times_raised` gives the 2-chat limit.
- New `promised` mark and `raise_from` (a date-time in the User's time zone) on any Curiosity. The keeping step sets them when the chat shows the User asked to continue or Zeph agreed, with the time they named, if any. "Tomorrow" said before 4 am local means the same date. A vague time means the next chat's first calm Opening.
- A Promised Topic skips the pace. "Not today" moves it to the next chat; a second "not now" clears `promised`, making it an ordinary Curiosity. Raised by the User first → counts as raised.
- The fixed gap between Curiosities (`replies_between`) is removed. Backing off after brush-offs in a row stays (no saved Curiosities for the rest of that chat). Directness no longer sets how often.
- A schema migration adds the new columns. No backfill: old Curiosities are unchanged.

**Promised Topic sending**
- A Promised Topic with a named time, not raised by then, is sent at that time like a Journey Follow-up (outside Check-in limits, sent even in Quiet Hours), in the User's current time zone. It reuses the Journey Follow-up scheduling.

**Check-ins**
- A Promised Topic opens the day's Check-in when one is due before the User writes.
- A Lead may open the Check-in the day after its chat, feeling-first only (never a probing question), and not after a brush-off. It counts as one of the Lead's 2 tries.
- The Check-in input describes a Check-in Zeph chose not to send as "Zeph didn't send one (<reason>)", never a bare "skipped".

**Observations step**
- Each Observation gets an `occasion` (when or which event, e.g. "when she was sick in March"), or none for a belief or a vague line. A schema migration adds the column. Old Observations stay without one.

**Pattern step**
- The 2-Conversation rule is replaced: a new Pattern needs Observations from at least 2 separate Occasions, from any Conversations. An old Observation with no Occasion counts as one Occasion per Conversation.
- Established uses the same test: 4+ supporting Observations from 2+ Occasions. This replaces comparing situation words.
- The step is shown the open Leads, and says which new Observations are Occasions of each. It reads the whole chat, not only replies to Zeph's question.
- Code counts separate Occasions per Lead. With 2 or more, code makes the Pattern from the Lead (an `unclear` link to another Pattern never blocks it), and the Lead Curiosity closes as learned. With fewer, the Lead is saved or updated as a `lead` Curiosity.

**Formulation step and Journeys**
- `formulations_open_per_user` is removed. The per-Conversation-end check limit stays. A Pattern made from a Lead is checked first.
- A Pattern is never marked "checked" unless a model check really ran on it (intelligence-engine issue 13, part 2).
- No fitting knowledge → no Formulation (ADR-0039). The gap list marks it "from a Lead".
- `journeys_active_at_once` (Admin setting, 2) is the sliding window. When a slot frees, the next Journey to start is: Promised Topic, then one born from a Lead, then most supporting evidence. Waiting ones whose Pattern has Faded are skipped. This changes the Due Journey order for unstarted Understand Journeys.

**Logs and measures**
- The model call log shows, per turn: the Understanding level, the Director's reason, the hold-back reason or "held back without a valid reason", the Learning Aim purpose, and whether a Lead or Promised Topic was asked toward.
- Prod numbers (Q15) come from read-only selects on these logs and the Curiosity, Pattern and Journey tables.

**Prompts**
- Changed seed prompts ship with migrations using `reload_prompt_unless_edited`. The deploy notes list hand-merge steps for prompts Admins edited in prod (the Understand Stage Planner prompt is edited there).

## Testing Decisions

- **A good test checks what a User or Admin would see:** what Zeph sent, what each step was shown, and what was saved. It never checks how a function did it.
- **Main seam: whole-app "World" tests.** A Telegram update goes into the webhook, the scripted chat model gives fixed answers, and a controlled clock moves time. Prior art: the drift tests, the observations-and-patterns tests, and the journey follow-up tests (moving the clock, Singapore time zone). Scenarios:
  - Fauziah's chat: Lead set → bridge asked in the same chat → chat ends with 2 Occasions → Pattern made from the Lead → Formulation checked first → Journey waits for a slot.
  - One Occasion only → `lead` Curiosity → next morning's Check-in opens feeling-first → second chat finds the Occasion → Pattern.
  - A story that already gave the 2nd Occasion → no ask; the Occasion counts at chat end.
  - Promised Topic "tomorrow" → raised at the first chat or Check-in next day; named time → sent at that time when the User is quiet; raised by the User first → nothing sent; "not today" twice → ordinary Curiosity.
  - Order: a Promised Topic beats the Due Journey at an Opening; something urgent from the User comes first.
  - Hurting → reply carries on with the Lead or Journey; Overwhelmed → Casual, Journey and Lead held; calm again → picks back up.
  - Pancakes example: two Openings, two questions, then the bridge, with no pace gap.
  - Brush-offs in a row → no saved Curiosities for the rest of the chat.
  - A Life Map aim that waited 3 chats gets the first free Opening after the Lead push.
  - A User with 5+ Formulations gets a new one; a full-window User's new Journey waits and starts first when a slot frees.
  - A held-back plan with no listed reason → retry → logged.
- **Pure rule functions, for rules with many edge cases.** Prior art: the Curiosity pace tests and the direction rules tests. Cases:
  - Counting Occasions: same occasion twice, two people, same person twice, vague line, belief, old Observations by Conversation.
  - The Q5 order.
  - Promised Topic timing: "tomorrow" at 1 am, travel across time zones, Quiet Hours, vague time.
  - Valid hold-back reasons.
  - Sliding-window pick, including skipping Faded.
  - Lead tries limit.
  - Check-in input wording for skipped vs unanswered.
- **Evals:** cases for Lead signs (with borderline), Occasions, Hurting vs Overwhelmed (incl. calm-sounding fresh grief, sliding mid-chat), and Openings from prod replies, added to the Understanding, Observation and Director Evals and the planner Evals. Ask the owner before running any.
- **/run in the running app:** replay Fauziah's chat, then shift timestamps to the next morning for the Check-in, and replay the Pancakes example.
- Checks: `uv run pytest` (related tests while working), `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src`.

## Out of Scope

- Conversation-director issue 22 (Openings at the Stage Planner, the reason list, the retry). It ships first, on its own; this PRD builds on it.
- Understand-reflect-act issue 18 (Validate never closes).
- Intelligence-engine issue 13 parts 1 and 3 (re-checks after new knowledge, publish time). Note that a Lead-born Pattern going first makes part 1 more urgent.
- An Admin view of Leads and Promised Topics per User (later).
- Backfilling Occasions on old Observations, or making Leads or Promised Topics from old chats.
- Changing `journeys_active_at_once` (stays an Admin setting at 2).
- Writing new knowledge items for topics with no fitting knowledge (the knowledge pipeline's job).

## Further Notes

- The testing User loses nothing. Old data keeps working under the old per-Conversation rule.
- Design for many Users at once: the new per-reply checks read from the existing per-User snapshot, and the named-time sends reuse the Journey Follow-up scheduler. No single-process assumptions.
- Times are always in the User's own time zone, and logs and reports name the zone.
- Prompt changes must keep Admin edits (ADR-0029). Prod's Understand Stage Planner prompt is Admin-edited and needs a hand-merge.
- Evals cost money: ask the owner before each run.
