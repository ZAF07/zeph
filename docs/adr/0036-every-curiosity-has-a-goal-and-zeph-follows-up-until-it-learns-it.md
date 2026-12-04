# Every Curiosity has a goal, and Zeph follows up until it learns it

Status: accepted (the owner, 1 Dec 2026, zeph-digs-deeper PRD). Built: zeph-digs-deeper issues 02 and 03 (Pattern guesses). Amends ADR-0017 and ADR-0026.

Changed by ADR-0038 (4 Dec 2026): Pattern guesses and the Agenda are gone (old Pattern guesses became open guesses), and partly or not learned waits `curiosity_wait_again_days` (the renamed `exploration_wait_days`). The rest stands.

Updated by ADR-0041 (4 Dec 2026): the keeping step also judges how the User took each Formulation brought up (recognised, rejected, unsure, brushed off), and code applies it to the Formulation.

In production a Curiosity's "why" was backstory ("the conversation ended before…"), not what Zeph wanted to learn, and once asked it counted as done, even when the answer was vague. Only "guess" Curiosities carried a guess, and those were small facts ("Is your girlfriend Malaysian?"). A short answer or a change of subject counted as a brush-off, so two of them made Zeph back off from someone who may just text briefly.

We now give every Curiosity a goal and, where Zeph has one, a guess, and Zeph keeps following up until it learns the goal, the User brushes it off, or the moment changes.

- **Every Curiosity has a goal:** what Zeph wants to learn, in plain words ("whether they took on the build because they enjoy the challenge"). The keeping step writes one for every new Curiosity; one without a goal is not saved. Curiosities code writes (Exploration tries, starters, Predictions) carry their goal in their question and why.
- **Three kinds of guess.** A **fact guess** is about their life (who, where, what) and is kept as context, as ADR-0017 says. A **Pattern guess** is tied to a Pattern Type and one of its signs. An **open guess** is about how they act and fits no Pattern Type. The existing guess and how-sure fields hold the guess for every kind. Zeph never says a guess out loud.
- **Pattern guesses.** The keeping step is shown the Pattern Catalog with IDs (each Pattern Type's name, what it is and its signs for it) and, for a guess about how the User acts that fits one, gives the Pattern Type ID and sign ID. Code keeps them only when the Pattern Type is in the catalog and the sign is one of its signs for it; otherwise the Curiosity is kept as an open guess. The catalog is whatever is loaded, so a later catalog (such as SDT needs) works the same way.
- **A Pattern guess counts toward its Pattern's pace.** While a Pattern guess about a Pattern Type is waiting, or was raised in the Conversation that just ended, the Agenda writes no new aimed Curiosity for that Pattern's Exploration and closes the one waiting, so Zeph doesn't ask a Curiosity and an Agenda question about the same Pattern at once. Once the guess is asked and that Conversation ends, the Agenda writes the next one as usual. A guess left raised after a brush-off no longer holds the Exploration back.
- **Tagging stays unswayed.** Tagging is never shown a Curiosity's goal, guess, kind or Pattern IDs; it sees only the Conversation, where Zeph's words never count. Its prompt says a bare "yes" (or similar) to a leading question is not evidence: only the User's own words that show a sign count. The check that every quote is in the User's own texts stays. A guess decides what Zeph asks, never what counts as evidence.
- **A vague answer no longer closes a Curiosity.** At the end of the Conversation the keeping step judges each one raised in it: its **outcome** (learned, partly, not learned) and, with a guess, its **guess result** (confirmed, wrong, unclear). Code then decides: learned closes it (the answer is kept by the usual memory steps); partly or not learned keeps it open and due again after the Agenda's wait for the User's directness, to be asked from a different angle.
- **How the User took it has four meanings.** **Engaged**: they talked about it; a short answer once or twice is engaged, since it may just be how they text. **Changed the subject**: its own reaction, not a brush-off; the Curiosity stays open and is due again at the next opening (a pause, the chat winding down, or while it stays light), in this Conversation or a later one. **Brushed off**: they kept going short after Zeph followed up, or said they'd rather not talk about it. **Asked to drop**: unchanged. Only brush-offs and asks to drop count toward backing off; a changed subject neither counts nor ends a run of brush-offs.
- **Following up within a Conversation.** The Reply Plan is shown the Curiosity Zeph is following up in this Conversation, with its goal and guess, and says whether this reply follows up (after a vague or short answer, or circling back at an opening after a change of subject). The Reply then builds on what the User just said. Following up and circling back are the same Curiosity, not a new one: they don't count again toward "Most Curiosities raised per Conversation" or the spacing between Curiosities. They are held by the same rules as asking one: never while the User is struggling, never under a Need that never asks Curiosities, and never in a reply that shares a Pattern.

## Considered Options

- **Keep "asked means done" and write a new Curiosity after a vague answer.** Rejected: the keeping step would have to notice the vagueness and restate the goal, and the history of tries would be split across rows.
- **Count a circle-back as a new raise.** Rejected: with the live limit of one per Conversation, Zeph could never come back to a Curiosity after a change of subject, which is what the owner asked for.
- **Let the keeping step decide what happens to a raised Curiosity.** Rejected: code holds the rules (close, wait, due again), as it does for the Agenda; the model only judges what happened.
- **A separate reaction list for Curiosities.** Rejected for now: Life Threads and Curiosities share the reactions, and the new "changed the subject" means nothing harmful for a Thread.

## Consequences

- A Curiosity that goes back to waiting keeps when it was last raised, so the pace and backing off still count it.
- The Agenda's own judging of aimed Curiosities is unchanged: a changed subject reads as vague there, so the try is tried again after the wait by a different Approach.
- Old Curiosities have no goal, guess kind, outcome or guess result; they work as before.
- Following up costs no extra model call: it is a field on the Reply Plan's form and a section in the Reply's instructions.
- The keeping step's input grows by the catalog's names, definitions and signs (no look-alikes or exclusions).
- A Pattern guess holds back its Pattern's Exploration until it is asked, closed or past its "ask by" day, so a guess left waiting can slow that Exploration by up to the default "ask by" wait.
