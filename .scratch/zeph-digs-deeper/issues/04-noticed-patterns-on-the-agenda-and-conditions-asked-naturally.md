# 04 — Noticed Patterns get onto the Agenda, and Conditions are asked naturally

Status: ready-for-agent
Track: B (Agenda)
Blocked by: none

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 47–53, 58–62).

## What to build

Zeph digs for evidence on noticed Patterns instead of waiting, and asks about missing Conditions in a natural way.

- **ADR first.** A new ADR that:
  - replaces the "never asked for to fill a blank" part of ADR-0031. Zeph may aim at missing Conditions on noticed and suspected Patterns. Interrogation is defined by manner (a run of direct questions one after another), not by asking. Natural asking builds on a specific moment the User told and mixes in Zeph's own thought.
  - records that noticed Patterns get Explorations (the Agenda was deliberately limited to suspected).
  - keeps the rest of ADR-0031: a Condition is filled only from the User's own words, never guessed; Conditions never add to score or situations; narrowing rules unchanged.
  Mark ADR-0031 as partly replaced. Update `CONTEXT.md` (Agenda, Exploration, Condition) and `docs/pattern-pipeline/README.md`.
- **Agenda planning.**
  - A noticed Pattern of a Pattern Type gets an Exploration.
  - Ranking for Agenda places puts suspected before noticed.
  - A noticed Pattern's need is a second situation: a story from another Life Thread.
  - The missing-Condition need applies to noticed Patterns as well as suspected ones.
  - Agenda size, wait, rest, wake and directness rules are unchanged.
  - Nothing is shared before the ready gate.
- **Aimed Curiosities** for a second situation ask for another story in Zeph's own words, never naming the Pattern.
- **Reply Plan prompt.** Ask missing Conditions naturally: point to a specific moment the User told ("Remember last week when your boss gave you those exact instructions and you felt X? I wonder why that one got to you…"), never a run of direct questions. Never "you tend to…" or "you always…" about a Pattern not yet shared. Reload with `reload_prompt_unless_edited`; add hand-merge steps to the deploy guide.
- **Eval cases** (drafted, not run): a second-situation question that doesn't name the Pattern; a Condition asked naturally; no "you tend to…" before sharing.

## Acceptance criteria

- [ ] The ADR is written, ADR-0031 marked partly replaced, and `CONTEXT.md` and the pattern-pipeline doc updated
- [ ] A noticed Pattern gets an Exploration and ranks below suspected ones
- [ ] A noticed Pattern's first need is a second situation; missing Conditions apply to noticed and suspected
- [ ] In a `/run` check (with timestamps shifted rather than waited on), a noticed Pattern produces an aimed Curiosity that asks for another story without naming the Pattern
- [ ] The Reply Plan prompt has the natural-asking and no-"you tend to…" rules; an Admin-edited prompt is kept and the deploy guide lists what to merge
- [ ] Eval cases drafted; the owner is told which to run
- [ ] Tests cover Agenda planning: noticed Explorations, ranking, the second-situation need, missing Conditions for noticed
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [ ] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments
