# The ERD's moves are Curiosities

Status: accepted (the owner, 3 Dec 2026, intelligence-engine PRD). Built: intelligence-engine issue 06 (4 Dec 2026). Updates ADR-0026 and ADR-0036.

The Detailed ERD has `moves` and `move_outcomes`: what Zeph plans to do with a Formulation, and how it went. Zeph already has a store of things to ask, with delivery in chat and by Check-in, outcomes, reactions, pacing and backing off: Curiosities. So the ERD's moves are built as Curiosities, and its move outcomes as Curiosity outcomes plus a reaction on the Formulation. No `moves` table is made.

- **Two new aims, written by code.** **Share a Formulation** offers its hypothesis as a possibility with a question; **Explore a Formulation** asks one of its exploration questions, then what it is missing. Each is linked to the Formulation and its knowledge version (`curiosities.formulation_id`, `knowledge_version_id`). The keeping model never writes them and isn't shown the waiting ones, so it can't reword them. At most one waits (or is out in a Check-in still awaiting a reply) per User, so only one possible reason is open to reflect on. Once a Conversation answered one, its job is done and it is closed; the next comes from the Formulation's state.
- **Share when code says it's ready.** At Conversation end the Curiosity step picks the strongest Formulation that is ready to share and not held back by brush-offs. It has no "ask by" day. The Formulation becomes Exploring only when the Curiosity is actually sent: a Check-in sent, or a reply the asked check says asked it. A waiting Share Curiosity whose Formulation is no longer ready to share (shared already, a newer contradiction, its knowledge no longer published) is closed at the next Conversation end.
- **Explore once told.** For an Exploring or Supported Formulation, an Explore Curiosity is due after the User's "wait before asking again" days. One whose Formulation is Set aside, held back or no longer sayable is closed.
- **Both go through the "something I've been wondering" Check-in Kind**, inside the existing Check-in limits, so Zeph reaches out first. In the due list they are weighed with guesses.
- **The next is shared after a reaction or 14 days.** On top of the share rules (ADR-0039, issue 04), the newest other shared Formulation must have had a reaction (recognised, rejected or unsure; a brush-off doesn't count), or been shared at least `formulation_next_share_days` (14) ago. With 1 Exploring at a time this only matters once an Admin allows more.
- **Reactions are judged in the Curiosity keeping call.** Each Formulation brought up in the Conversation (by a Curiosity raised there, a Check-in's Curiosity, or a said Read) is listed, and the model judges recognised, rejected, unsure or brushed off. The answer format is in the text code builds, so the prompt wasn't reloaded. Code applies them: recognised sets `recognised_at` (Supported with 3 supporting Observations), rejected sets `rejected_at` (Set aside for good), those two and unsure set `reacted_at`, and brush-offs are counted since the newest support. A Check-in's Formulation Curiosity left unanswered past the Check-in reply window counts as a brush-off. After 2 the Formulation is held back (no Curiosity, not sayable) until an Observation that supports it is said after the last brush-off.
- **A Formulation set aside by evidence that reopens comes back fresh**: shared, recognised, reacted and brush-offs are cleared, so it must be shared and recognised again.
- **The Read is built from Formulations.** The Reply Plan sees the sayable ones (Exploring, Supported, not held back), numbered, each naming its pinned knowledge entry, which is added to the entries it may choose; and the Hypothesised ones as silent. It names the ones its said Read draws on in `formulations_said`; code keeps only sayable ones, and only when the Read is said. When the User asks "why do I do that?", choosing the pinned entry puts its full text and claims in the reply; Research (Web Search) is the fallback.

## Considered Options

- **A `moves` table as in the ERD.** Rejected (PRD): a second queue of things to say would compete with Curiosities for the same reply, and delivery, pacing and outcomes would be built twice.
- **Let the keeping model write Share and Explore Curiosities.** Rejected: sharing is gated by code rules (readiness, limits, brush-offs), so code writes them; the model only words the moment when it asks.
- **A separate reaction model call.** Rejected: the keeping call already reads the Conversation and judges each raised Curiosity; one more list costs nothing extra.

## Consequences

- A Check-in or a reply may now carry a possible reason. It goes out only through the existing Curiosity and Check-in limits.
- The Understanding Eval cases cover a told Formulation said when asked why, an untold one kept silent, and a Share Curiosity asked when it fits (`formulation_said`, a Formulation in a case's memory, a Curiosity naming one).
- A Check-in's Formulation Curiosity a User never answers counts as a brush-off at their next Conversation end; until then nothing new is shared or explored.
- Only the prompt text keeps an untold (Hypothesised) Formulation out of the Read's own words; code only keeps it from being named. The Eval case `untold-formulation-kept-silent` checks it with the Judge.
