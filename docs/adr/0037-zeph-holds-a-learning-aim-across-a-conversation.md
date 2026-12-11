# Zeph holds a Learning Aim across a Conversation

Status: accepted (the owner, 1 Dec 2026, zeph-more-intentional grill). Built in part: issue 01 (the Learning Aim held across a Conversation, `reply_plan_prompt` rebuilt on the owner's prod prompt, 1 Dec 2026), issue 02 (due Curiosities weighed, 1 Dec 2026), issue 03 (the aim carried over a break and into Check-ins, 1 Dec 2026) issue 04 (what an aim learns is kept at Conversation end and a learned Curiosity is never asked again, 2 Dec 2026) and issue 05 (the aim's word-free shape and the Conversation end's counts on the trace page, 2 Dec 2026). Amends ADR-0026 and ADR-0036. Every decision: `.scratch/zeph-more-intentional/grill-decisions.md`.

Changed by ADR-0049 (11 Dec 2026, built in moment-to-journey issue 04, migration 0180): the aim is no longer asked toward "only at an opening" and left to wait. At every Opening the reply asks toward it unless a listed reason holds, and code checks the plan. "Never chase" now means not again after a brush-off and never cutting in mid-story. A Life Map Curiosity that waited 3 Conversations gets the first free Opening.

Changed by ADR-0038 (4 Dec 2026): there are no Agenda aims any more. Due Curiosities are ordered last day today, then tomorrow, then guesses, then the rest, with Fill a gap ones last in their group. The rest stands.

Zeph is there to help Users understand themselves, and the conversation is how it comes to understand them: people open up in casual chat more than they realise. In production it learned almost nothing it could use: 4 Observations from about 2,400 messages, and after the Reply Plan prompt was rewritten to ask saved Curiosities, 31 were offered and 2 asked. Each reply was planned fresh, so Zeph held no aim between replies; with seven or eight due Curiosities to choose from and no sense of which mattered, the Reply Plan picked none, most often saying "sensitive and the moment is wrong" on evenings the Understanding did not read as struggling.

We give Zeph a **Learning Aim**: what it is trying to understand about the User right now, held across the replies of a Conversation. Casual and practical chat stays, task questions included; the aim runs underneath and Zeph asks toward it only at an opening, the way a friend would.

- **Per Conversation, and it shifts.** The Reply Plan's form gains `learning_aim` (aim, where it comes from, the Curiosity or Life Thread number, status learning / learned / set aside, learned so far, still missing, why it changed). It is saved with the Reply Plan (`reply_plans.form`) and each later Reply Plan of the Conversation sees it, so Zeph keeps it or changes it when the moment changes (they've calmed down, said all they had to say, or something richer came up). It is never announced.
- **Where it comes from**, picked by the model in this order: what their message opens up; the previous aim picked back up; a due Curiosity (Agenda aims are Curiosities); an open Life Thread due for news; or simply keeping the conversation going. Code shows each due Curiosity's last day to ask and orders them (last day today or tomorrow, then Agenda aims, then guesses, then the rest); relevance to what they're saying comes first. No numeric score.
- **A pointer, not a new store.** ADR-0026 keeps Curiosities as the one store of things to ask. An aim from a Curiosity points at it, and the keeping step still judges its outcome at Conversation end (ADR-0036), now with what was learned and what is still missing. An aim born in the Conversation or from a Thread lives only on the Reply Plans; if not learned by the end, code writes one Curiosity whose Goal is what is still missing.
- **Carried over a break.** A Conversation still ends after the quiet gap (unchanged). The first Reply Plan of the next Conversation sees the last aim of the previous one while it is within Recent Messages, and picks it back up when the User comes back to it. A Check-in is also given the last unfinished aim, and a reply to it picks it back up.
- **Never what was just answered.** A Curiosity the Reply Plan marks learned (already answered in Recent Messages) is taken off the due list for the rest of the Conversation, then closed at its end.
- **Counting and struggling.** Asking a Curiosity counts toward the Curiosity limits as before; asking toward an aim born in the Conversation doesn't (ADR-0017's in-the-moment question). Interrogation is stopped by manner (ADR-0034). While the Understanding reads them as struggling, Curiosities and the Agenda stay off as before, but an aim about what they are going through may be asked by listening questions only. A conversation aim they brush off is set aside and not saved as a Curiosity.

## Considered Options

- **An aim chosen fresh each reply.** Rejected: it is the current behaviour in another form; nothing carries, so the menu of Curiosities still wins.
- **Tagging and the Agenda run mid-Conversation, at quiet points.** Rejected: the Learning Aim already follows what just came up; it would add model calls, locking beside ADR-0032's queues, and a Conversation tagged twice.
- **A longer quiet gap so a Conversation survives a meeting.** Rejected: the aim carries over the break instead, and a longer gap delays learning and holds back Check-ins.
- **Search tools for the Reply Plan** (past conversations, Threads, goals). Deferred: Recall already brings these to mind by meaning, and tools add round trips to a 30–40 s reply and give the Reply Plan Recall's job (ADR-0021). Reopen if the aim's logs show Zeph missing what it should have known; widen Recall first.
- **A "story of the day" Check-in Kind.** Rejected: it reads like a journaling prompt, not a friend.
- **A Feature switch.** Rejected: every code part acts only on the form field, so taking the section out of the Reply Plan prompt turns it off with no deploy.
- **Targets such as stories per Conversation.** Rejected: Zeph never aims at numbers; counts are only for the owner to see whether it works.

## Consequences

- No extra model call and no new table: one more field on the Reply Plan form, a line in the Check-in's input and more input to the Curiosity keeping step.
- Admins see the full aim only in their own chats (ADR-0010); for other Users the Reply Plan's shape records where it came from, its status, whether it changed, and counts of what was learned and is missing.
- The Reply Plan prompt changes (a Learning Aim principle, tighter reasons to skip a Curiosity, the field), as does the Curiosity keeping prompt and the Check-in prompt; the owner's edited prod prompts are hand-merged (ADR-0029). Voice examples go in the Persona, read by the Reply and Check-ins.
- How well it works rests on the model: drafted Understanding Eval cases (`aim-…`) check it, run by the owner case by case.
