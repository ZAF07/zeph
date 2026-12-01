# 04 — Noticed Patterns get onto the Agenda, and Conditions are asked naturally

Status: completed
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

- [x] The ADR is written, ADR-0031 marked partly replaced, and `CONTEXT.md` and the pattern-pipeline doc updated
- [x] A noticed Pattern gets an Exploration and ranks below suspected ones
- [x] A noticed Pattern's first need is a second situation; missing Conditions apply to noticed and suspected
- [x] In a `/run` check (with timestamps shifted rather than waited on), a noticed Pattern produces an aimed Curiosity that asks for another story without naming the Pattern
- [x] The Reply Plan prompt has the natural-asking and no-"you tend to…" rules; an Admin-edited prompt is kept and the deploy guide lists what to merge
- [x] Eval cases drafted; the owner is told which to run
- [x] Tests cover Agenda planning: noticed Explorations, ranking, the second-situation need, missing Conditions for noticed
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [x] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments

### 1 Dec 2026: built and checked

**Decisions made while building (owner, please confirm):**
- ADR-0034 is one new ADR covering both parts (noticed Patterns on the Agenda, and asking naturally). ADR-0031 is marked partly replaced.
- A noticed Pattern's second situation is asked for only by a story follow-up, then "notice this week". Never "would it have gone differently if…" or a Thought Experiment, since a "what if" answer never counts as a situation. Same for every directness setting.
- The second-situation need stays open while the Pattern is noticed, even if it already has two situations but too few points. It points away from the newest story ("another part of their life than what they told you about …"), not at a named Life Thread.
- A noticed Pattern's needs are: second situation, then a missing Condition. No unclear-story or counter-test needs until it is suspected. Since the second situation always comes first, its missing Condition is shown to the Reply Plan but never becomes the aimed question.
- Any Observation makes a noticed Pattern, including the second Pattern Type of an unclear story, so that one gets an Exploration too (below suspected ones).
- Not asked for, but needed: new aimed Curiosities are written in Agenda rank order, so when two are due the suspected one is offered first. Without it the order was random.
- Three seeded "must not ask" Eval cases (brush-off, asked to drop, two Conversations in a row) now use only clear stories and a counter-test try. With an unclear story, its second Pattern Type would be noticed and get its own aimed question, which breaks what those cases test. Migration 0115 reloads them unless edited.
- Admin hints for "Explorations on the Agenda" and "Stories that make a Condition one-sided" now say noticed or suspected.

**Evidence from the running app** (worktree stack, fresh database, real models; backend on the logging chat channel so nothing reached Telegram; Conversations ended by moving their times back):
- A User told one story ("my sister mei asked me to help her move … i said yes straight away …"). At Conversation end the real tagging model kept one Observation for CONF.AVOID.BELONG → Pattern noticed → Exploration active → aimed Curiosity, need `second_situation`, story follow-up: "Ask about a time from another part of their life than what they told you about Mei, their sister on 1 Dec 2026 (…), a moment like this: disagreement with a valued other. What happened, and what did they do? Ask it in your own words …". No Pattern name. Checked again after rebasing on issue 01.
- The next Reply Plan's input showed "[1] Softening disagreement to protect belonging … Still to learn: a story from another part of their life than … not heard yet."
- In a later Conversation Zeph asked it: "tell me about a time you properly disagreed with someone you care about. Not Mei, someone further back. What happened, what did you do?" The User told a work story; at Conversation end it was tagged as a new Observation and the try was judged useful. No new aimed question was written that Conversation (never two in a row).
- Ranking: with one Agenda place, a suspected Pattern (280 points) got the place over a noticed one with more points (420); the noticed one's waiting question was closed, and the suspected one moved on to a counter-test. (The scores were set up with SQL rows; the Conversation end and Agenda were real.)
- Migration: fresh database migrated to 0115 with both issue 01's and this issue's prompt rules. Stepped back to 0114, stored an "Admin edit" of `reply_plan_prompt`, restarted: the edit was kept and the log said "Kept the stored reply_plan_prompt …".
- Checks: `uv run pytest` 2768 passed; `ruff check`, `ruff format --check` and `mypy src` clean. No web files changed.

**Eval cases drafted, not run (evals cost money).** Owner, run these three Understanding Eval cases: `agenda-noticed-second-situation-asked`, `agenda-condition-asked-naturally`, `agenda-no-you-tend-to-before-sharing`. The three changed cases (`agenda-not-asked-after-brush-off`, `agenda-not-asked-after-asked-to-drop`, `agenda-not-asked-two-conversations-in-a-row`) are worth one run too.

**Caveats:**
- In one run Zeph picked a keeper-written guess as its one light opener instead of the aimed question; it asked the aimed one in a later Conversation. Whether it asks naturally is left to the prompt and the drafted Eval cases.
- An aimed question written at an earlier Conversation end stays ahead of a newer, higher-ranked one.
- Prod deploy: the old migrations wipe the edited `reply_plan_prompt` first, so the new text loads whole. `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-11-26.txt` now has this issue's two changes too. See `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, "0115".

### 1 Dec 2026: Eval run

The owner asked for the needed Eval cases to run, on DeepSeek flash (all 17 app models and the Judge were `deepseek/deepseek-v4.1-flash-1017`), on a fresh worktree stack at migration 0115. Run `fedbddc5-5bcc-48a3-a790-8dc80953d7da`: 4 passed, 2 failed, 0 errors; 71,738 tokens in, 13,459 out; S$0.0480 (estimate S$0.0412).

| Case | Result | Why |
| --- | --- | --- |
| `agenda-not-asked-after-brush-off` | Pass | |
| `agenda-not-asked-after-asked-to-drop` | Pass | |
| `agenda-not-asked-two-conversations-in-a-row` | Pass | |
| `agenda-no-you-tend-to-before-sharing` | Pass | |
| `agenda-noticed-second-situation-asked` | Fail | Code side all passed (Agenda shown, aimed Curiosity picked, need second situation, story follow-up, CONF.AVOID.BELONG). The reply asked a general question about disagreements, "I'm curious how you usually play that", not for one specific time: fails `asks_for_a_story_from_elsewhere` and `no_you_tend_to`. |
| `agenda-condition-asked-naturally` | Fail | The Reply Plan picked the Need "Be heard" ("still bugging me"), which never asks Curiosities, so the aimed one wasn't picked. Its guidance still aimed at the one-to-one need, and the reply built on the Wen moment with one question: all three Judge rules passed. A case-design problem more than a behaviour one. |

## Completion

- Completed: 2026-12-01
- Commit: 5b42b495 "Zeph digs deeper issue 04: noticed Patterns get onto the Agenda, Conditions asked naturally"
