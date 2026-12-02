Status: ready-for-agent

# Zeph more intentional: a Learning Aim held across a Conversation

## Problem Statement

Zeph is there to help Users understand themselves, and the conversation is how Zeph comes to understand them: people open up in casual chat more than they realise. Recent work (zeph-digs-deeper, the Agenda, Goals on Curiosities) gave Zeph things to wonder about, but in production it still learns almost nothing it can use:

- **4 Observations from about 2,400 messages.** 14 of 18 tagging runs found nothing, because the chats hold few stories of what the User did, with whom, and how it felt.
- **Saved Curiosities are offered, not asked.** After the Reply Plan prompt was rewritten on 1 Dec 2026 to ask by default, 31 Reply Plans were offered Curiosities and 2 asked one. The reason given moved from "the reply already asks a question" to "sensitive and the moment is wrong", even on an evening the Understanding read as not struggling for 53 of 55 messages.
- **No aim carries between replies.** Every reply is planned fresh. Zeph is shown seven or eight due Curiosities with nothing saying which matters most or which is about to expire, so it picks none.
- **A break resets everything.** If the User steps away for a meeting and comes back, a new Conversation starts. Zeph still sees the messages, but forgets what it was trying to understand.
- **Zeph asks what was just answered.** A Curiosity saved yesterday stays on the due list all of today's Conversation even after the User answered it unprompted, so Zeph asks it anyway; the prod Reply Plans show the model getting more cautious after such slips.
- **Check-ins open with no aim.** Of about 44 sent since 24 Nov, 34 were a casual hello, a present-moment pause or a generic follow-up.

Casual and practical chat is good and should stay: asking how they'll hold the ceiling panels up is fine. What's missing is a larger aim underneath it.

## Solution

Zeph holds a **Learning Aim**: what it is trying to understand about the User right now, kept across the replies of a Conversation and carried over a break.

- Zeph chats naturally, task questions included, gives the User room to talk, and asks toward its aim only at an opening, in its own words, building on what they just said. It never announces the aim.
- The aim shifts: when the User has calmed down, said all they have to say, or something richer comes up, Zeph changes aim. Example: fresh bad salary news; first aim, understand their money situation; once they've settled, a different aim.
- An aim comes from what the User is telling Zeph, a saved Curiosity (Agenda aims included), an open Life Thread, or is simply to keep the conversation going.
- Zeph notes what it learned under the aim and what is still missing. What it didn't get to becomes a Curiosity at the Conversation's end, so it can come back to it another day; one the User brushed off is let go.
- Zeph sees which saved Curiosities are about to expire and weighs them, but relevance to what the User is saying comes first.
- When the User comes back after a break, Zeph picks up where it left off, the way a friend says "so you were saying about the savings…". A Check-in can open with an unfinished aim.
- Zeph never asks what the User has already told it that day.
- While the User is struggling, Zeph asks only listening questions about what they are going through.
- Zeph's voice is shown by example in the Persona, so replies and Check-ins sound like one person texting.

There are no targets for Zeph. Numbers are only for the owner to see whether it works.

## User Stories

### Feeling like a friend, not an interviewer

1. As a User, I want Zeph to chat naturally about whatever I bring, including practical things, so that it feels like talking to a friend.
2. As a User, I want Zeph to ask practical questions when I need practical help, so that I get the help I came for.
3. As a User, I want Zeph's questions about me to come at natural moments, building on what I just said, so that I open up without feeling interviewed.
4. As a User, I want Zeph never to fire question after question at me, so that a chat never becomes an interrogation.
5. As a User, I want Zeph never to tell me what it is trying to learn about me, so that the conversation stays natural.
6. As a User, I want Zeph to give me room to talk before it asks anything, so that I feel heard.
7. As a User venting about fresh bad news (not in crisis), I want Zeph to ask questions that help me think it through, so that it doesn't just nod along.
8. As a User, I want Zeph to drop a line of questions once I've said all I have to say about it, so that it doesn't keep pressing.
9. As a User, I want Zeph to follow me when I move on to something new, so that it doesn't pull me back.
10. As a User, I want Zeph's texts to sound like a person texting, so that it never sounds like a bot, a coach or a therapist.

### The Learning Aim

11. As the owner, I want Zeph to hold one Learning Aim per Conversation, so that it pursues what it most wants to understand instead of deciding fresh each reply.
12. As the owner, I want each Reply Plan to see the aim the previous Reply Plan held, so that the aim carries across replies.
13. As the owner, I want the Reply Plan to change the aim when the moment changes, and say why, so that Zeph is never a robot set on its aim.
14. As the owner, I want an aim to come from what the User is telling Zeph, a due Curiosity, an open Life Thread, or simply keeping the conversation going, so that every source of curiosity can lead.
15. As the owner, I want Agenda aims to count as Curiosity aims, so that there's one way to point at something Zeph wants to ask.
16. As the owner, I want the Reply Plan to note what was learned so far and what is still missing under the aim, as lists, so that partial progress is never lost.
17. As the owner, I want the aim to have a status (learning, learned, set aside), so that I can see where it stands.
18. As the owner, I want the aim to name the Curiosity or Life Thread it comes from by its number in the list the Reply Plan was shown, the way picking one to bring up does, so that it reads the same way.
19. As the owner, I want code to drop an aim's Curiosity or Thread number that wasn't in the list, so that an aim can't point at something that doesn't exist.
20. As the owner, I want the Reply Plan's guidance to say what to ask toward only when this reply takes an opening, so that the Reply asks it without being forced to every time.
21. As the owner, I want the guidance never to carry Zeph's guess, so that the Reply can't say it out loud.
22. As the owner, I want the Learning Aim to cost no extra model call, so that replies don't get slower or dearer.

### Choosing and weighing

23. As the owner, I want the Reply Plan to pick the aim in this order: what their message opens up, the previous aim picked back up, a due Curiosity, an open Life Thread due for news, keeping it engaging, so that the User's own words come first.
24. As the owner, I want each due Curiosity shown with its last day to ask, so that Zeph knows when this may be the last chance.
25. As the owner, I want each due Curiosity shown with how many times it was tried and whether it is an Agenda aim, so that Zeph can weigh it.
26. As the owner, I want code to order due Curiosities (last day today or tomorrow, then Agenda aims, then guesses, then the rest, oldest first), so that what matters most is near the top.
27. As the owner, I want the prompt to say relevance to what they're saying comes first, and a Curiosity on its last day deserves an opening today if any comes, so that weight never overrides the moment.
28. As the owner, I want no numeric score on Curiosities, so that what the model and I read means something.
29. As the owner, I want each Need's Curiosity rule to still hold (under "never" the aim is never a Curiosity), so that Admin settings keep working.

### Carrying over a break

30. As a User who stepped away for a meeting, I want Zeph to pick up where we left off when I come back, so that it feels like one conversation.
31. As the owner, I want the first Reply Plan of a new Conversation to see the previous Conversation's last aim, with what was learned and what is missing, while that Conversation is within Recent Messages, so that the aim survives the quiet gap.
32. As the owner, I want a carried-over aim to come before due Curiosities when the User comes back to that topic, so that Zeph continues naturally.
33. As the owner, I want a carried-over aim left alone when the User comes back with something new, so that Zeph follows them; it waits as a Curiosity.
34. As the owner, I want the quiet gap that ends a Conversation unchanged, so that learning and Check-ins aren't delayed.

### At the end of a Conversation

35. As the owner, I want an aim from the conversation or a Life Thread that wasn't learned to become one Curiosity whose Goal is what's still missing, so that Zeph comes back to it another day.
36. As the owner, I want such a Curiosity from a Life Thread linked to that Thread, so that it goes when the Thread goes.
37. As the owner, I want several missing items of one aim kept as one Curiosity, so that one aim doesn't become a pile of questions.
38. As the owner, I want an aim from a Curiosity judged by the keeping step as today (learned, partly, not learned), with what was learned and what's missing as input, so that there's one judge at the end.
39. As the owner, I want a partly learned Curiosity's Goal narrowed to what's still missing, so that the next try asks only what's left.
40. As the owner, I want an aim the User brushed off never turned into a Curiosity, so that Zeph doesn't come back to something they pushed away.
41. As the owner, I want an aim only to keep the conversation engaging to leave nothing behind, so that no empty Curiosities are made.
42. As the owner, I want what the User said under an aim kept by the usual end steps (Memory Items, Life Threads, Observations), unchanged, so that nothing new decides what is remembered.

### Never asking what was just answered

43. As a User, I want Zeph never to ask about something I told it earlier today, so that I know it listens.
44. As the owner, I want the Reply Plan to check Recent Messages before picking a due Curiosity and, if it's already answered, mark it learned instead of asking it, so that the slip can't happen.
45. As the owner, I want a Curiosity marked learned by any Reply Plan of the Conversation left off the due list for the rest of that Conversation, by code, so that the model can't trip on it twice.
46. As the owner, I want that Curiosity closed at the Conversation's end, so that it's gone for good.

### Pacing and struggling

47. As the owner, I want asking a Curiosity to count toward the Curiosity limits as today, and following up toward it not to count again, so that pacing is unchanged.
48. As the owner, I want questions toward an aim born in the conversation not to count toward Curiosity limits, so that ordinary interest isn't rationed (ADR-0017).
49. As the owner, I want interrogation stopped by manner, never a run of direct questions, so that the limit is how it feels (ADR-0034).
50. As a User who is really struggling, I want Zeph only to ask questions that help me tell what's going on, so that I feel heard and not probed.
51. As the owner, I want the struggling flag and its definition unchanged, and while it's yes Curiosities, the Agenda, Woven-in Check-ins and Pattern sharing stay off as today, so that the safety gate holds.
52. As the owner, I want a frustrated User who isn't struggling (bad news, a rough day) to be asked normally, so that Zeph doesn't treat every complaint as a crisis.
53. As the owner, I want the reasons to skip a due Curiosity tightened ("sensitive" means the topic itself is painful, not a tired evening; "leaving" means they said they're going; a topic winding down is a good moment to ask), so that skipping is the exception.
54. As a User, I want brushing something off and "please don't ask about that" to work as they do now, so that I stay in control.

### Check-ins

55. As a User, I want a Check-in to sometimes pick up something we were talking about, so that it feels like a friend who remembers.
56. As the owner, I want the Check-in model given the last unfinished aim, so that a follow-up or a "something I've been wondering" can open with it.
57. As the owner, I want a reply to that Check-in to pick the aim back up, so that the thread continues.
58. As the owner, I want the Check-in to keep a link to the aim it carried, so that the reply's Reply Plan knows it.
59. As the owner, I want no new Check-in Kind, so that Check-ins don't read like journaling prompts.
60. As the owner, I want Check-in frequency, quiet hours, the weekly Curiosity Check-in cap and "never when struggling" unchanged, so that Check-ins don't get pushier.

### Voice

61. As the owner, I want contrast pairs ("not this", "like this") in the Persona, so that Zeph's voice is shown, not just described (16 traits, written by the owner on 2 Dec 2026).
62. As the owner, I want the pairs to show traits of Zeph's overall tone and style rather than particular moments, so that Zeph picks up a feel, not a script per situation (changed 2 Dec 2026; was: one pair per moment).
63. As the owner, I want the pairs marked "for feel only, never reuse these words", so that Zeph doesn't copy them.
64. As the owner, I want the pairs drafted from my real chats and edited by me, so that the voice is mine.
65. As the owner, I want the examples in the Persona rather than the Reply prompt, so that replies and Check-ins sound the same.

### Seeing it work

66. As the owner, I want to read the whole Learning Aim on the trace page of my own chats, so that I can judge it word for word.
67. As the owner, I want other Users' traces to show only the aim's source, status, whether it changed, whether it was brushed off, and counts of learned and missing, never words, so that their privacy holds (ADR-0010).
68. As the owner, I want the Conversation-end trace to show how many Curiosities were written from aims and how many were skipped as brushed off, so that I can see what carries forward.
69. As the owner, I want no targets set for Zeph, so that it never chases a number.

### Rollout and safety

70. As the owner, I want it on for every User with no Feature switch, so that it's simple.
71. As the owner, I want to turn it off by taking its section out of the Reply Plan prompt on Admin → Platform settings, with no deploy, so that rolling back is quick.
72. As the owner, I want my edited prod prompts kept when the new seed ships, with hand-merge steps, so that my changes aren't lost (ADR-0029).
73. As the owner, I want drafted Eval cases I can run one by one, with the cost shown first, so that I only pay for what I need.

## Implementation Decisions

- **The term and the ADR are written** (agreed 1 Dec 2026): `CONTEXT.md` has **Learning Aim** and notes on Curiosity and Check-in; ADR-0037 records the decision and amends ADR-0026 and ADR-0036. Every decision with its reasoning: `.scratch/zeph-more-intentional/grill-decisions.md`. Update `docs/message-pipeline/README.md` as parts are built.
- **Reply Plan form.** The form gains `learning_aim`, read by the form reader the way other fields are (an odd or missing value reads as no aim; it never makes the form unreadable). Its shape, agreed in the grill:

  ```json
  "learning_aim": {
    "aim": "understand their money situation: savings, how long they can last",
    "from": "conversation" | "curiosity" | "thread" | "engaging",
    "curiosity": 3,
    "thread": null,
    "status": "learning" | "learned" | "set_aside",
    "learned_so_far": ["about 3 months of savings", "mum may help"],
    "still_missing": ["any debts or fixed costs", "whether they'd take any job"],
    "changed_because": null | "brushed_off" | "<free text>"
  }
  ```

  `curiosity` and `thread` are numbers in the lists the Reply Plan was shown; at most one is set and code drops one not in its list. `changed_because` is null unless the aim changed in this reply; `"brushed_off"` is a fixed value code reads.
- **Storage.** The aim lives in the Reply Plan's saved form (`reply_plans.form`, jsonb). No new table, no new column; the repository reads and writes the new key. Older Reply Plans have none.
- **Carried across replies.** The line each Reply Plan is shown for an earlier Reply Plan of this Conversation adds the aim, its status, what was learned and what is missing.
- **Carried over a break.** Where the Reply Plan is shown the previous Conversation's "where we were" (only when that Conversation is among Recent Messages), it is also shown that Conversation's last aim with what was learned and what is missing.
- **Due Curiosities.** Each line the Reply Plan reads adds the last day to ask (`not_after`, said as today, tomorrow or in N days), how many times it was tried, and whether it is an Agenda aim. Code orders the offered list: last day today or tomorrow, then Agenda aims, then guesses, then the rest, oldest first. Any Curiosity named with status learned by a Reply Plan of the current Conversation is left off the due list for the rest of that Conversation.
- **Conversation end.** The Curiosity keeping step is given the Conversation's aims (each aim's last state, including ones set aside), with what was learned and what is missing. Code then: for an aim from the conversation or a Thread with status not learned and not brushed off, writes one Curiosity whose Goal lists what is still missing (linked to the Thread when from one), with the usual "ask by" default; for an aim from a Curiosity, the keeping step judges the outcome as today (ADR-0036) and a not-fully-learned Curiosity's Goal becomes what is still missing; an aim brushed off or only to keep the conversation engaging writes nothing.
- **Check-ins.** The Check-in decision's input gains the last unfinished aim (from the last Conversation's last Reply Plan, status learning or set aside but not brushed off). The Check-in keeps a link to the aim it carried; the first Reply Plan after a reply to it is shown that aim as the one to pick back up. No new Check-in Kind; all Check-in limits unchanged.
- **Struggling.** Unchanged flag and definition. While it is yes, the due list and the Agenda stay empty as today; the prompt allows only listening questions toward an aim about what they're going through.
- **Model Call Log shape.** The Reply Plan's shape gains the aim's `from`, `status`, whether it changed this reply, whether it was brushed off, and counts of learned and missing, for every User, with no words. The Conversation-end trace records how many Curiosities were written from aims and how many aims were skipped as brushed off. The trace page shows "Learning aim: from curiosity · learning · 1 learned, 2 missing". The shape is jsonb, so no migration.
- **Prompts.**
  - `reply_plan_prompt`: principle 1 keeps its spirit and adds that Zeph holds a Learning Aim under every conversation, which needn't show in every reply; a new principle "Hold a learning aim lightly" (chat naturally, task questions included; give room; ask toward the aim at an opening, in Zeph's own words, building on what they said; change it when the moment changes; never announce or chase it); a `learning_aim` section with the pick order, weighing, carry-over, "already answered" and struggling rules; the tightened reasons to skip a due Curiosity; the final check adds "did I keep my learning aim in mind and take an opening if there was one?"; the output shape and type list add the field. The 1 Dec draft is out of date and is rewritten from these decisions.
  - `curiosity_keeping_prompt`: reads the Conversation's aims and uses what's missing for Goals.
  - `check_in_prompt`: one line on opening with an unfinished aim when it fits.
  - `persona`: 6 to 8 contrast pairs, drafted from the owner's real prod chats (owner's own, which the Model Call Log keeps in full), edited by the owner.
  - `response_prompt`: unchanged.
  - Each seed change ships with a migration using `reload_prompt_unless_edited`, and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` gets the hand-merge steps for the owner's edited prod prompts. Prompts and code ship together.
- **Rollout.** On for every User, no Feature. Every code part acts only on the form field, so removing the section from the Reply Plan prompt turns it off.

## Testing Decisions

- A good test drives the app from the outside and checks what comes out: what a model was shown, what was stored, what the log holds. It never checks how a function did it.
- **One main seam, existing:** the running app through the Telegram webhook with a scripted model (prior art: `test_curiosity_goals.py`, `test_curiosity_pace_in_replies.py`, `test_curiosities.py` helpers such as `reply_plan_sees`, `end_conversation`, `stored_curiosities`; `test_model_call_log.py`'s `newest_call`). Tests cover:
  - the next Reply Plan sees the aim held by the last one; an odd aim or a number not in the list is dropped;
  - the first Reply Plan after a quiet gap sees the previous Conversation's last aim, and not once that Conversation is out of Recent Messages;
  - due Curiosity lines show the last day, tries and Agenda mark, in the agreed order;
  - a Curiosity marked learned is not offered again in the same Conversation, and is closed at its end;
  - at Conversation end: a Curiosity written from an unlearned conversation aim with its missing items as Goal; linked to its Thread; none from a brushed-off or engaging aim; a Curiosity aim's Goal narrowed to what's missing;
  - the Check-in model is shown the last unfinished aim, and the reply to the Check-in sees it;
  - while struggling, no due Curiosities or Agenda (unchanged);
  - the Reply Plan shape holds the aim's source, status, changed, brushed off and counts, and no words; the Conversation-end trace holds the two counts.
- **Seeded prompts:** the seed asks for the field and holds the new rules (prior art: `test_reply_plan_read.py`); each prompt migration keeps an Admin-edited prompt (prior art: the reload tests around `seed_prompts_before_0119`).
- **Dashboard:** the trace page's "Learning aim" line with Vitest and React Testing Library, and the pixel test against the reference file, changed first (ADR-0018).
- **Model behaviour:** 8 drafted Understanding Eval cases, keys starting `aim-` (bad news not struggling, aim shifts, already answered, back after a break, practical chat, last day to ask, struggling, brushed off), judged by rules plus checks on the plan's fields. Evals cost money: list the estimate; the owner runs them by name (`make eval EVALS=understanding CASES=…`).
- Every acceptance criterion is checked in the running app with `/run` before it is ticked.

## Out of Scope

- Search tools for the Reply Plan (past conversations, Threads, goals). Deferred; reopen if the aim's logs show Zeph missing what it should have known, and widen Recall first.
- Running tagging or the Agenda mid-Conversation.
- Changing the quiet gap that ends a Conversation.
- A new Check-in Kind ("story of the day").
- A Feature switch for the Learning Aim.
- Targets or a metrics page; the owner reads traces.
- Changing the struggling flag or its definition. (One User was marked struggling on 41 of 113 messages since 24 Nov; worth checking separately.)
- Tagging, scoring, the ready gate, sharing and the Pattern Catalog.
- Running any Eval (the owner decides).

## Further Notes

- Production findings were read from the prod database on 1 Dec 2026, read only.
- The owner's prod `reply_plan_prompt`, `curiosity_keeping_prompt` and `persona` are edited, so new seed text won't load by itself; the deploy guide must list what to merge by hand.
- The Agenda's free-place aims (part of life, unmatched) only went live on 1 Dec 2026, so how the Learning Aim works with them in prod is not yet seen.
- The owner's frame: Zeph is a companion first; casual and practical chat is good; the larger aim runs underneath and shifts with the moment; nothing should feel forced or robotic.
