# The Intelligence Engine replaces the Pattern pipeline

Status: accepted (the owner, 3 Dec 2026, intelligence-engine PRD). Built in part: the removal (intelligence-engine issue 01, 4 Dec 2026). Observations, Patterns, Formulations and the knowledge base come in the next issues. Supersedes ADR-0024, ADR-0025, ADR-0030, ADR-0031, ADR-0034 and ADR-0035.

Zeph is live and feels passive. It chats, remembers and asks follow-ups, but rarely tells a User anything new about themselves. When it noticed a Pattern it couldn't say why it might happen, and it waited for the right moment in chat to share it, so it mostly shared nothing. Two attempts (Tested Patterns, Zeph digs deeper) tried to fix this with many moving parts at once: a Pattern Catalog, scoring, a ready gate, an Agenda, Explorations, Thought Experiments, Conditions and Predictions. They had no clear direction, and Zeph stayed passive.

We replace the Pattern pipeline with the **Intelligence Engine**, which runs at every Conversation end: Observations (things a User said that matter, each with its exact quote) → Patterns (the User's own situation → response, from at least 2 Observations) → Formulations (a possible reason why, grounded in a curated knowledge base, never a diagnosis) → Curiosities that share or explore a Formulation. It is the core product, not a Feature.

What replaces what:

- **Pattern Catalog and Pattern Types** → each User's own Patterns, built from their Observations; the knowledge base holds the general ideas.
- **Tagging, scoring, the ready gate, Familiarity** → Observation and Pattern steps with simple status rules set by code (Emerging, Established, Faded).
- **The Agenda, Explorations, Approaches, Conditions** → Formulations (what is missing, questions to explore) and Curiosities with their outcomes.
- **The Agenda's part-of-life places** → the **Fill a gap** Curiosity aim: code writes one for the Memory Category Zeph knows least about, asked only when the User's own message opens the topic, never in a Check-in.
- **Predictions, Thought Experiments, Pattern sharing and the "something I've noticed" Check-in Kind** → sharing a Formulation as a question, through a Curiosity, the Read or the "something I've been wondering" Check-in Kind.
- **The Tagging and Whole-pipeline Evals** → an Observation Eval and a Formulation Eval, to come.

## Considered Options

- **Run both side by side.** Rejected (PRD): two pipelines would compete for the same replies and Check-ins, and the old one was never shown to work.
- **Keep the Pattern Catalog as the knowledge behind Patterns.** Rejected: the knowledge base replaces it. It covers why something happens, not only what, and it is versioned so every Formulation can be traced to the exact entry it used.

## Consequences

- The one testing User on production loses their old Patterns, Observations, Explorations, Predictions and the Curiosities those wrote. Accepted in the PRD.
- Until Formulations are built, Zeph tells Users nothing about Patterns. The Read works from the Outlook, the Understanding and memory, and the Reply Plan sees the User's open Curiosities instead of the Agenda.
- Fill a gap keeps Zeph asking about the parts of a User's life it knows little about, so it keeps digging without the Agenda.
- Removed prompts go through `remove_retired_prompt`: one an Admin edited is logged in full before it is removed (ADR-0029). Edited Understanding Eval cases about the Agenda are kept and logged; Tagging and Whole-pipeline cases and results are removed whatever an Admin changed.
- `observations`, `patterns` and `pattern_evidence` were made again, empty, in the new shape. `docs/pattern-pipeline/README.md` is kept only as history.
