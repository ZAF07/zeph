# Zeph probes single strong moments, and a Pattern comes from 2 Occasions

Status: accepted (11 Dec 2026, `.scratch/moment-to-journey/grill-decisions.md`, Q1 to Q3, Q5 to Q8, Q12 to Q14). Changes ADR-0038 (a new Pattern needed Observations from 2 Conversations) and ADR-0046 (a Due Journey won an Opening over every Curiosity except a commitment follow-up). Partly built (11 Dec 2026, moment-to-journey issue 01): 2 Occasions from any Conversations, Established by Occasions, the per-User Formulation cap removed, and the window skipping Faded Patterns. Promised Topics in chats: built 11 Dec 2026 (moment-to-journey issue 03, migration 0179): a Curiosity marked `promised` with `raise_from` on the User's own clock, caught by the Curiosity keeping step and put in the Casual plan by code before any Journey. Still to build: Leads, a Promised Topic in Check-ins and at a named time (issue 07).

On 10 Dec 2026 a testing User told Zeph, in one chat, that her daughter and twin never gave back the support she gave, that most people don't care, and that she was giving up on them. She asked to continue the next day. It never became a Journey, and Zeph never raised it again. One Conversation can't start a Pattern, nothing looked for a second situation (the Agenda that did was removed by ADR-0038), she was at the 5-Formulation cap, and a Due Journey and the Curiosity pace kept the saved topic out of every reply. A User may never bring a topic up again, so waiting loses the chance for a Journey that matters. We decided:

- **A Lead, not a Journey, from one moment.** A real moment plus a sign it matters (strong feeling, a belief about themselves or people, a big decision or reaction, they say it matters, or they ask to continue) becomes a **Lead**. Zeph actively looks for one more Occasion: in the same chat within a reply or two, or later through a Curiosity, a feeling-first Check-in the next day included. It doesn't build a possible reason from one story, because one big betrayal is not a habit.
- **A Pattern needs 2 Occasions, from any Conversations.** An Occasion is one separate time it happened. The same occasion told twice is one; a belief or a vague line is none. The model judges Occasions and code counts them. This replaces comparing situation words.
- **Code carries a Lead through to a Journey.** With 2 Occasions, code makes the Pattern from the Lead, its Formulation is checked first, and the per-User Formulation cap is removed. The started-Journey limit is the only window; when a slot frees, a Promised Topic's Journey starts first, then one born from a Lead, then the one with most evidence.
- **A Promised Topic comes first.** A topic the User asked to come back to is raised at the time they chose, in their time zone, before everything else at an Opening, a Check-in included. Order at an Opening: Promised Topic, a Journey with an agreed time or Overdue, a Lead, the Due Journey.
- **Leads and Promised Topics are Curiosities.** They reuse a Curiosity's dates, state, reactions and tries, with a new purpose `lead` and a `promised` mark, rather than a new store.

## Considered Options

- **A Journey straight from one moment** (its Explore step does the digging). Rejected: Share and Validate would then offer a possible reason built on one story, which is often wrong.
- **Keep the 2-Conversation rule** and wait for the User to raise it again. Rejected: passive, and the chance may never come.
- **A new "Probe" Direction with its own planner.** Rejected: more steps, and the same Director → planner split that held back in conversation-director issue 22. A Learning Aim with the purpose Lead does the job in the Casual Planner.
- **Replace the oldest unstarted Formulation when a User is full.** Rejected for the owner's sliding window: Formulations pile up freely and only started Journeys are limited.

## Consequences

- More Formulation work per User. Cost stays bounded by the per-Conversation-end check limit, but re-checks after new knowledge (intelligence-engine issue 13, part 1) now compete with Lead-born Patterns and need a bounded wait.
- Old Observations have no Occasion. Each old Conversation counts as one Occasion, so old data still works but can't pair two moments from one old chat. No backfill.
- At most one Lead or Promised Topic push per chat, and a Life Map aim that has waited 3 chats gets the first free Opening, so Zeph still learns the User's life areas.
- Lead signs and Occasions are model judgements. The prompts carry examples of each, with borderline cases, and Evals check them.
