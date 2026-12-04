# Noticed Patterns get Explorations, and missing Conditions are asked naturally

Status: superseded by ADR-0038 (4 Dec 2026): the Intelligence Engine replaces the Pattern pipeline, and this was removed in intelligence-engine issue 01. Was: accepted (the owner, 1 Dec 2026, zeph-digs-deeper PRD). Built: zeph-digs-deeper issue 04. Partly replaces ADR-0031; builds on ADR-0024 and ADR-0033.

In production the Agenda never started. An Exploration began only when a Pattern was suspected (seen in two situations), and nothing dug for that second situation, so nothing reached suspected: the owner's three Patterns of a Pattern Type each sat noticed with one Observation. ADR-0031 also said Zeph never asks about a Condition just because it is empty, except for a suspected Pattern with one-sided stories. With no suspected Patterns, Conditions were filled only when a User happened to mention them.

We now let Zeph dig, the way a curious friend does, and define interrogation by how Zeph asks, not by whether it asks.

- **Noticed Patterns get an Exploration.** The Agenda was limited to suspected Patterns on purpose; that limit is lifted. A noticed Pattern's need is a **second situation**: a story from another part of their life (another Life Thread). It is asked for only by a follow-up on a real story or "this week, notice…", never a "what if", since a "what if" answer never counts as a situation. The question is written by code in plain words and never names the Pattern.
- **Suspected comes first.** Places on the Agenda go to suspected Patterns before noticed ones, then by score, then oldest. The number of places, the wait, resting, waking, never two Conversations in a row, and directness are unchanged, so Zeph doesn't ask more often overall.
- **Missing Conditions for noticed and suspected Patterns.** The missing-Condition need (one value not seen yet while the stories so far all share another) applies to both.
- **Interrogation is a manner.** It is a run of direct questions one after another. Asking naturally builds on a specific moment the User told and mixes in Zeph's own thought ("Remember last week when your boss gave you those exact instructions and you felt brushed aside? I wonder why that one got to you…"). The Reply Plan prompt says so.
- **No "you tend to…" before sharing.** About a Pattern not yet told to the User, Zeph never says "you tend to…" or "you always…"; it points to one moment instead. Nothing is shared before the ready gate.

## What stays from ADR-0031

- A Condition is filled only from the User's own words, never guessed.
- Conditions never add to a Pattern's score or its situations.
- The narrowing rules are unchanged.
- Zeph never names a state the User hasn't said.

## Considered Options

- **Keep the Agenda for suspected Patterns and wait for stories to arrive.** Rejected: that is the chicken and egg seen in production.
- **Give noticed Patterns the same needs as suspected ones** (unclear stories, counter-test). Rejected: with one story there is little to test against; the honest next step is a second situation.
- **Ask for a second situation by "would it have gone differently if…" or a Thought Experiment.** Rejected: those answers are "what if" answers, which never make a situation.
- **Keep "never asked to fill a blank" and only soften the wording.** Rejected: the owner agreed that asking is fine; what makes it an interrogation is a chain of direct questions.

## Consequences

- Any Observation makes a noticed Pattern, including the second Pattern Type of an unclear story, so that one gets an Exploration too. It ranks below suspected Patterns.
- A noticed Pattern's need for a second situation stays open while it is noticed, even when it already has two situations but too few points.
- Two aimed Curiosities written at the same Conversation end are written in Agenda rank order, so a suspected Pattern's question is offered first. One written at an earlier Conversation end stays ahead of a newer one.
- Whether a reply asks naturally, and never says "you tend to…", is checked by drafted Eval cases, not by code.
