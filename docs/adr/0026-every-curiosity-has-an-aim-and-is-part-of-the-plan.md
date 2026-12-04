# Every Curiosity has an aim and, once picked, is part of the plan

Status: accepted. Amends ADR-0017. Built in part (24 Nov 2026): aims on the Curiosities a model writes, the per-Need field (ask by default, only if it fits, never) and a picked Curiosity as part of the plan. Testing lightly, pace, backing off and the Agenda are not built yet.

Changed by ADR-0038 (4 Dec 2026): the Agenda, Explorations, Approaches and Prediction aims are gone. Aims now are commitment, look-back, guess, next Move, Learning Aim and Fill a gap (a part of life Zeph knows little about, asked only when the User opens the topic). The rest stands.

Updated by ADR-0041 (4 Dec 2026): code also writes Share a Formulation and Explore a Formulation Curiosities from the User's Formulations, and they go through the "something I've been wondering" Check-in Kind.

Zeph was passive: with the live limits at 5 Curiosities per Conversation and 7 Curiosity Check-ins a week, it still raised almost nothing that mattered. The cause was not the budget. A Curiosity could be dropped twice (the Reply Plan was told to leave it out unless the moment was right, then the Reply got it as an optional extra), it lost to every other question, and a model wrote it with nothing to aim at. We keep Curiosities as the one store of things to ask, and change their standing: each has an aim, code writes and ranks the ones that serve a Pattern, each Need says how Curiosities are treated while it is picked, and one the Reply Plan picks is part of the plan the Reply follows.

## Considered Options

- **Separate "probe" tables for Pattern questions**, as the source design had. Rejected: two question queues would compete for the same reply. Curiosities already carry the state, sensitivity and how the User took it.
- **A separate budget for Pattern questions.** Rejected: one module, one budget.
- **Raising the limits.** Already tried in production; it changed nothing.

## Consequences

- An aim is something an Exploration needs (an unclear story, a counter-test, a missing Condition; until pattern-pipeline issue 43, a missing part of life), a Prediction or commitment to follow up, a look-back, or a guess to check. A Curiosity with no aim is never made.
- Zeph keeps an Agenda: a User's active Explorations, each remembering every try and what came back, so it can return to a need days or weeks later by a different Approach.
- Each Need gets an Admin-set field: Curiosities asked by default, tested lightly, only if they fit, or never. Just chatting starts as tested lightly, so banter stays banter.
- Pace and backing off are code with Admin-set numbers: a fewest replies between two Curiosities, a cap on follow-ups to a story being told, and a pause after brush-offs in a row that one engaged answer ends.
- ADR-0017 still holds: a guess about a single fact is a Curiosity and never User Memory.
- This part needs no Pattern Catalog, so it is built first.
