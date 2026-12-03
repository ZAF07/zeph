# Free Agenda places aim at parts of life and unmatched Patterns

Status: superseded by ADR-0038 (4 Dec 2026): the Intelligence Engine replaces the Pattern pipeline, and this was removed in intelligence-engine issue 01. Was: accepted (the owner, 1 Dec 2026, zeph-digs-deeper PRD). Built: zeph-digs-deeper issue 05. Amended the same day (issue 07): one place is always kept for a part of life, see below. Builds on ADR-0034; extends ADR-0024.

The Agenda only held Explorations of Patterns of a Pattern Type. A new User has none, and a User whose stories are all about one part of life only gets questions about that part. When a chat was practical (van electrics), Zeph never turned toward the person, so tagging had nothing to work with. Meanwhile unmatched Patterns ("chooses the hardest version of things") were real signals that only shaped the Read.

We now fill free Agenda places with two more kinds of aim, so Zeph still digs when it has little to dig on.

- **Kinds of aim.** Every Agenda entry has one: a noticed Pattern, a suspected Pattern, a part of life, or an unmatched Pattern. The Reply Plan's Agenda shows each entry's kind, and each Reply Plan's shape in the Model Call Log (kept for every User, never any words) lists the kinds of the entries it was given, so Admins see the Agenda working.
- **Pattern Explorations come first.** Free places are what is left after them, so free-place aims never push a Pattern of a Pattern Type off the Agenda. With all places taken by Patterns, nothing else is aimed at.
- **Part-of-life aims.** The parts of life are the catalog's Pattern Areas (conflict, approval, control, achievement, relationships), since Life Threads have no part-of-life field. The first free place goes to the area with the fewest Observations for this User (ties go by that list's order), then unmatched Patterns, then the other areas by the same count. The aim asks for a story about the User's own part in something real (what happened, who was there, what they did, how it felt), taken from an opening in what they are already saying, never by jumping topics. It is open while it holds a place; it moves on when another area has fewer Observations.
- **Unmatched-Pattern aims.** An unmatched Pattern may aim a question, but only as a kind of situation, never a claim about the User: "chooses the hardest version of things" becomes "how they choose when there's an easy way and a hard way". The Pattern keeping step writes that situation for each unmatched Pattern, next to its general description; one without a situation yet takes no place. Answers go through normal tagging, so a fit to the catalog gives a real Observation, and Pattern keeping adds a fitting story to the unmatched Pattern as evidence. Unmatched Patterns are still never scored, shared or told to the User (ADR-0024).
- **Same pacing.** Both kinds are aimed Curiosities like any other: the same wait after a try with nothing, a different Approach next (a story follow-up or "notice this week", never a "what if"), rest after the Admin-set tries with nothing, never two Conversations in a row, directness numbers, and never offered while the User is struggling or under a Need that never asks Curiosities, such as Be heard.
- **Wake and stop.** A resting part-of-life aim wakes on a new Observation in its area; a resting unmatched aim wakes when its Pattern gains evidence. "Please don't ask" (asked to drop) stops either kind for good: it never wakes and never takes a place again.
- **Asked last, never in a Check-in.** Their aimed Curiosities come after every other Curiosity code wrote (a Prediction follow-up or a Pattern's aimed question first), and a Check-in never asks one: starting a Conversation with one would be a topic jump.
- **Only stored when placed.** A part-of-life or unmatched aim is stored as an Exploration only once it gets a place, so Users don't collect rows for every area.

## Amendment: one place is always kept for a part of life (issue 07, 1 Dec 2026)

With part-of-life aims only in free places, a User whose Agenda size is filled by Patterns (the owner on prod has three noticed Patterns and an Agenda size of 3) never got one, so Zeph only asked about what its Patterns already covered and stopped getting to know the rest of their life. The owner decided that **besides the Agenda size, one more place always goes to a part-of-life aim**: the part of life with the fewest Observations, picked as above. Patterns keep every place they had. Unmatched Patterns and the other parts of life still take only places Patterns leave free within the Agenda size. If every part of life is resting or stopped, the kept place stays empty. Zeph still asks at most the Admin-set number of Curiosities per Conversation, so it doesn't ask more often. Rejected: taking the kept place out of the Agenda size, which would push a Pattern off the Agenda; and only raising the Agenda size, which leaves the gap for anyone with as many Patterns as places.

## Considered Options

- **A part of life from Life Threads.** Rejected: Life Threads have no part-of-life field, and adding one is a schema and prompt change for no gain over the catalog's Pattern Areas.
- **Show the unmatched Pattern itself to the Reply Plan as the aim.** Rejected: it is a claim about the User and would lead the question and hint at what Zeph suspects.
- **Have code turn an unmatched Pattern into a situation.** Rejected: rewording free text needs a model; the keeping step already writes a general description for each unmatched Pattern, so it writes the situation in the same answer.
- **Asked to drop rests these aims, like Pattern Explorations.** Rejected for these two kinds: they are Zeph's own digging, not something the User's stories raised, so "please don't ask" is final. Pattern Explorations keep resting on it (unchanged).

## Consequences

- An Exploration no longer always has a Pattern: a part-of-life one has a Pattern Area instead, and an unmatched one points at the unmatched Pattern (deleting it deletes the Exploration).
- An Exploration has a new state, stopped, used only by these two kinds.
- `pattern_keeping_prompt` asks for a situation for every unmatched Pattern it starts and for every one marked as needing one; it reloads from the seed only where no Admin edited it.
- With the starting Agenda size of 3, a User with three Patterns of a Pattern Type gets no unmatched-Pattern aims until one rests or closes; since issue 07 they still get a part-of-life aim in its kept place.
- Whether a reply turns a practical chat toward the person without jumping topics, and asks an unmatched aim without hinting at the Pattern, is checked by drafted Eval cases, not by code.
