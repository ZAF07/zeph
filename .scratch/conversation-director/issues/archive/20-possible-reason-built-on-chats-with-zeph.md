# 20 — Research: a possible reason built mostly on chats with Zeph got shared

Status: completed
Track: B
Type: research
Blocked by: —

Read `docs/pattern-pipeline/README.md` first. Owner's prod data, read-only with `ssh zeph-deploy` (never write to prod).

## Question

Why was the possible reason on Journey `c63d62c5-de50-4a1b-86bc-c66c056a1cbe` (Formulation `3e97dec2-4cf5-45d0-97d4-1bc5540af4fe`, owner's User) ready to share, when most of its evidence is the User reacting to Zeph itself? And what should stop that?

## What we know

- The Formulation's reasoning cites "asshole", "what the fuck is wrong with you", "you brushing me off?", all said to Zeph about Zeph's short replies. Its own `missing_evidence` asks "whether the same sharp reaction appears with friends, their girlfriend, their mum… or whether it is mostly about Zeph."
- Explore was reached at 17:34:26 on 10 Dec, the same moment Share was planned, with no exploring in that Conversation. Explore is code's "ready to share" rule (`exit_criteria_explore`): at least 2 supporting Observations, none against newer, entry published, sharing limits.
- When shared, Zeph said "my own replies have been short at times… that'd annoy anyone", which muddled the theory.
- In the chat the User's life didn't show the sharp anger at all (issue 17).

## What to find

1. List the Formulation's supporting and against Observations (`formulation_evidence`, `observations`): their quotes, and whether each is about Zeph or about the User's life.
2. Is there anything today that tells an Observation about Zeph from one about their life? Where are Observations made (`core/observations.py`), and does the prompt allow reactions to Zeph as evidence?
3. Propose the smallest fix, with trade-offs. For example: Observations about how they react to Zeph don't count toward "ready to share"; or at least one supporting Observation must be from their life outside Zeph; or the Observation prompt stops making them. Note how many current prod Formulations (all Users, counts only) the rule would hold back.

## Output

Write the answer under `## Answer` in this file. If a fix is clear, draft it as a new issue file (next free number, `Status: needs-triage`) and link it. No code changes in this issue.

## Acceptance criteria

- [x] The evidence list, each marked about Zeph or about their life
- [x] Where Observations about Zeph come from, with file and prompt references
- [x] A proposed fix with trade-offs and prod counts, drafted as a `needs-triage` issue if clear
- [x] Only read-only queries run on prod

## Answer

**Short answer.** Every one of the 12 Observations behind this possible reason is the User talking to Zeph about Zeph. Nothing in the code or prompts tells "how they react to Zeph" apart from "their life", so code's "ready to share" rule (it only counts supporting vs against) saw 7 supporting and 0 against and said yes. The root starts one step earlier: the Pattern itself is about Zeph ("Sharp when the companion falls short"). Fix drafted as [issue 21](../21-reactions-to-zeph-dont-count-toward-ready-to-share.md).

### 1. The evidence, each marked

Formulation `3e97dec2` (status `exploring`, shared 10 Dec 09:35:59 UTC), Pattern `85e6f070` "Sharp when the companion falls short" (`established`). From `formulation_evidence` joined to `observations`, times in SGT:

| Stance | Said (SGT) | Quote | About |
|---|---|---|---|
| supports | 15 Nov 23:25 | "Then why are you not checking in on me??" | Zeph |
| supports | 18 Nov 17:48 | "Asshole" | Zeph |
| supports | 19 Nov 17:35 | "You brushing me off?" | Zeph |
| supports | 19 Nov 17:36 | "You haven't really been useful to me at all" | Zeph |
| unclear | 19 Nov 17:48 | "You're supposed to go deeper than that man" | Zeph |
| unclear | 22 Nov 19:25 | "I don't understand what you're trying to get at all all man" | Zeph |
| unclear | 23 Nov 00:24 | "I just don't like it when you talk so confusingly" | Zeph |
| supports | 24 Nov 00:42 | "Yeah I'd prefer if you at least seem interested you know" | Zeph |
| supports | 24 Nov 00:42 | "You're supposed to be my companion no?" | Zeph |
| unclear | 26 Nov 00:26 | "WHAT THE FUCK IS WRONG WITH YOU" | Zeph |
| unclear | 6 Dec 17:37 | "I told you already man" | Zeph |
| supports | 6 Dec 17:39 | "You going to shut me out?" | Zeph |

7 supporting, 0 against, 5 unclear. **12 of 12 about Zeph, 0 about their life.** The Pattern's own evidence (`pattern_evidence`) is the same 12 Observations.

The life parts in the Formulation's reasoning (climbing mentor, mum) don't come from evidence: they come from "what else Zeph knows" (Memory, Life Threads) that the Formulation prompt is shown. They count for nothing in code's rule. The Formulation's own `missing_evidence` names the gap ("…or whether it is mostly about Zeph"), but code never reads `missing_evidence`.

**Why Explore was reached at once.** The Formulation was made on 6 Dec with all 7 supporting links already in place, so it was "ready to share" from its first day. When the Journey (made 9 Dec) reached Explore on 10 Dec, `reach_explore_if_ready` ([understand_planner.py:444](src/companion/core/understand_planner.py#L444)) found it already ready, so Explore passed with no asking about their life, and Share was planned the same moment.

### 2. Where Observations about Zeph come from

- **Observation step** ([observations.py](src/companion/core/observations.py), `ObservationKeeper.keep_from`), prompt `observation_prompt` in [platform_settings.yaml:1966](src/companion/seed/platform_settings.yaml#L1966). It says "write Observations: the meaningful things they said about themselves" and "Never write an Observation from Zeph's lines". It excludes "questions to Zeph" as small talk, but **nothing excludes or marks their reactions to Zeph**. "Asshole" said to Zeph fits the "emotion" type ("something they felt"), so it is kept. `plan_observations` only checks the quote is word for word in their message.
- **Act ask** ([act_ask.py:488](src/companion/core/act_ask.py#L488), `new_observation`) keeps one Observation at once from the User's words; same gap, no mark.
- **Pattern step** (`pattern_prompt`, [platform_settings.yaml:2029](src/companion/seed/platform_settings.yaml#L2029)): "A Pattern is their own recurring situation and how they respond to it". Zeph's short replies were taken as the situation, so a Pattern about Zeph was started and became Established.
- **Ready to share** ([formulation_rules.py:393](src/companion/core/formulation_rules.py#L393), `ready_to_share`; Admin text `exit_criteria_explore`): Hypothesised, entry published, ≥2 supporting (`FEWEST_SUPPORTING_TO_SHARE`), no newer contradicting one. It counts stances only, so it cannot tell.
- `observations` has no column that could tell them apart (`type`, `description`, the five parts, `source_excerpt`). A word match on "Zeph/companion/AI" in descriptions is no good: it also catches the owner talking about building Zeph, which is their real life (Patterns like "Doing the big build themselves").

### 3. Proposed fix, trade-offs and prod counts

**Recommended (issue 21):** the Observation step marks each Observation `about_zeph` (true only for their reaction to Zeph or its replies in the chat; Zeph as a topic in their life, like building it, is false). Act ask's Observation is what they asked help with, so it likely needs no mark (triage to confirm). Code's "ready to share" rule counts only Observations **not** about Zeph toward the 2 supporting. The Pattern prompt sees the mark and never starts a Pattern from Observations that are all about Zeph.

| Option | Good | Bad |
|---|---|---|
| **A. Mark `about_zeph`, rule counts only life ones (recommended)** | Code keeps the hard rule (ADR-0045); keeps the signal (how they treat Zeph may later be tied to life once life evidence shows it); also stops Patterns about Zeph | A column, a migration, two prompt edits; the model can mislabel |
| B. Observation prompt stops making them | One prompt edit, no schema | Rests on the model only; loses the signal; Zeph never learns how it lands with them |
| C. At least 1 supporting from life (rest can be Zeph) | Softer, same work as A | A theory on 1 life quote + 6 Zeph quotes is still mostly about Zeph |
| D. Code reads `missing_evidence` or the Formulation model decides | No schema | Model-judged, free text; not a rule code can keep |

**Prod counts (read-only, 10 Dec 2026):** 16 Formulations, 15 open (13 Hypothesised, 2 Exploring) across 3 Users. There is no column to query, so I read each open Formulation's supporting Observations by hand (115 rows) and marked them: the rule holds back **1 of 15**: `3e97dec2`, the owner's, already shared. A and C give the same count today. The other 14 each have at least 2 supporting Observations about their life; a question to Zeph about their own life counts as life, not as a reaction to Zeph. 2 of 84 Patterns are about Zeph, both the owner's ("Sharp when the companion falls short", "Worried Zeph is shutting them out").

Existing Observations would start as not about Zeph (no backfill), so the one Formulation already shared is unchanged; issue 21 leaves backfill to triage.

**Stale text found on the way:** `exit_criteria_explore` and this issue's "What we know" list "sharing limits" in the ready-to-share rule, but code has none (`ready_to_share` docstring: "no limit on how many are shared, or how close together"). Issue 21 fixes the text while it edits it.

## Comments

**10 Dec 2026, agent (worktree `cd-issue-20`).** Done; no code changed, so no tests or `/run` apply (nothing in the running app changes). The prod reads are the evidence.

Prod reads, all through `ssh zeph-deploy … psql`, each wrapped as `set default_transaction_read_only = on; begin read only; <selects>; rollback;`, so Postgres refuses any write:

1. `\d formulation_evidence`, `\d observations`, `\d formulations`, `\d pattern_evidence`.
2. The Formulation row `3e97dec2`, its Pattern `85e6f070`, its `formulation_evidence` joined to `observations` (stance, quote, description, reasoning, time), and the Pattern's `pattern_evidence`.
3. Its Journey row (`journeys where formulation_id = …`).
4. Counts: `formulations` by status and Users; open Formulations' supporting Observations (115 rows, read by hand for the about-Zeph count); `observations` total (764) and a rough word match (55, discarded as unreliable); `patterns` total (84, 3 Users) and the two Patterns about Zeph; `users.role` for the 3 Users (to confirm which is the owner).

Spec review (sub-agent) found: the issue 21 build steps named the wrong place to filter (`count_evidence` also drives the Supported status), missed `AssessedObservation`/`list_assessed` and the second caller in `due_journeys.py`, Act ask likely needs no mark, and the stale "sharing limits" text. All fixed in issue 21 and the answer. It also flagged that naming other Users' topics went past "counts only"; removed.

## Completion

- Completed: 2026-12-10
- Commit: 310b97bc (merge "Merge conversation-director issue 20: research on a possible reason built on chats with Zeph"; work in e2e9931b and 60c3a358)
