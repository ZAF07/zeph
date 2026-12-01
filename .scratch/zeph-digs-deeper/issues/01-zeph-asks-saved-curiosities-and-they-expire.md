# 01 — Zeph asks its saved Curiosities, and they expire

Status: ready-for-agent
Track: A (Curiosities)
Blocked by: none

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 1–21).

## What to build

Zeph asks the Curiosities it saved instead of finding reasons to skip them, and stale ones stop being offered.

- **Reply Plan prompt.** Rewrite its Curiosity part:
  - No counts. Describe how a curious friend asks: "You've been wondering about these. When there's an opening, ask. Don't stack questions on someone who's busy, leaving or upset. If your own question and a saved one compete, the saved one usually matters more."
  - Under "ask by default", the only valid reasons to skip a due Curiosity are: the User is upset, they're leaving (bed, work), the reply must answer something big they asked, or it's sensitive and the moment is wrong. "The reply already asks a question" is not a reason.
  - An off-topic Curiosity is fine at a natural pause (a topic winding down, a casual opener); mid-story it waits.
  - Keep `curiosities_per_reply` as a quiet safety cap.
  - Reload the seed with `reload_prompt_unless_edited` (ADR-0029). Add the hand-merge steps for the owner's edited prod Reply Plan prompt to `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- **Ask-by dates.** Every Curiosity has an "ask by" date (`not_after`) beside "ask not before" (`not_before`).
  - The Curiosity-keeping prompt asks the model for "ask by" when timing matters (for example, "how did the interview go" goes stale in about 3 days).
  - When the model gives none, code sets it to the later of the created day and "ask not before", plus a new Platform Setting number of days (starting at 7, with a hint, in the Curiosities section).
  - A Curiosity past its "ask by" date is not offered.
- **Migration for existing waiting Curiosities.** "Ask by" is the later of the created day and "ask not before", plus 7 days. If that is already before the deploy day, it is the deploy day plus 7 days. Nothing is deleted.
- **Eval cases** (drafted, not run; evals cost money): a due Curiosity is asked when the reply would otherwise ask its own question; not asked when the User is leaving or upset; an off-topic one asked at a natural pause.

## Acceptance criteria

- [ ] The Reply Plan prompt has no question counts and lists only the four valid skip reasons under "ask by default"
- [ ] A Reply Plan that already asks its own question still picks a due Curiosity (checked in the running app via `/run`, with the Reply Plan's answer shown)
- [ ] An Admin-edited Reply Plan prompt is kept; the deploy guide lists what to merge by hand
- [ ] A new Curiosity with no "ask by" from the model gets the default; one with a date keeps it
- [ ] The new Platform Setting shows on Platform settings with a hint and changes the default
- [ ] A Curiosity past its "ask by" date is not offered
- [ ] The migration sets "ask by" on existing waiting Curiosities by the rule, gives 7 fresh days to those already past, and deletes nothing (tested, and checked on a copy of real data via `make db-copy`)
- [ ] Eval cases drafted; the owner is told which to run
- [ ] Tests cover the default "ask by", the expiry and the migration rule
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [ ] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments
