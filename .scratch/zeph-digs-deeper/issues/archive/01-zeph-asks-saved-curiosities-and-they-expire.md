# 01 — Zeph asks its saved Curiosities, and they expire

Status: completed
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

- [x] The Reply Plan prompt has no question counts and lists only the four valid skip reasons under "ask by default"
- [x] A Reply Plan that already asks its own question still picks a due Curiosity (checked in the running app via `/run`, with the Reply Plan's answer shown)
- [x] An Admin-edited Reply Plan prompt is kept; the deploy guide lists what to merge by hand
- [x] A new Curiosity with no "ask by" from the model gets the default; one with a date keeps it
- [x] The new Platform Setting shows on Platform settings with a hint and changes the default
- [x] A Curiosity past its "ask by" date is not offered
- [x] The migration sets "ask by" on existing waiting Curiosities by the rule, gives 7 fresh days to those already past, and deletes nothing (tested, and checked on a copy of real data via `make db-copy`)
- [x] Eval cases drafted; the owner is told which to run
- [x] Tests cover the default "ask by", the expiry and the migration rule
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [x] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments

### 1 Dec 2026: built and checked

**Decisions made while building (owner, please confirm):**
- "Ask by" defaults and the migration cover only Curiosities that Curiosity keeping writes. Ones code writes keep their own rules: Prediction follow-ups already have a last day, and Agenda and starter Curiosities have none. An expired Agenda Curiosity would sit there unoffered and could block the Agenda. The spec says "every Curiosity", so this is a narrowing.
- If the model gives an "ask by" day earlier than today or than "not before", it is ignored and the default is used.
- Changing a waiting Curiosity works out "ask by" again only when "not before" moves or the model gives a readable new day. Other edits keep the old day.
- "Busy" stays in "Don't stack questions on someone who's busy, leaving or upset", because the issue's own text has it. It is not one of the four reasons to skip.
- "ask by default" says "Pick what fits the moment; don't stack them". It has no number, so raising the cap still does something.

**Evidence from the running app** (worktree stack, on a `make db-copy` copy of real data; backend set to the logging chat channel so nothing reached Telegram; real model calls):
- Migration 0114 on the copy: every one of the 9 waiting Curiosities got its "ask by" day exactly by the rule (e.g. saved 21 Nov with "not before" 28 Nov → 5 Dec; "not before" 23 Nov, already past → 8 Dec = deploy day + 7). Rows stayed at 27, none deleted.
- Prompts: where unedited, both reloaded to the new text. Then I stepped back to 0113 and set an "Admin edit" on `reply_plan_prompt`; on restart the edit was kept and the log said "Kept the stored reply_plan_prompt …".
- Platform settings → Curiosities shows "Days a Curiosity can be asked" (7) with its hint. I changed it to 3, saved and reloaded: 3.
- With the setting at 3, the real Curiosity keeping model gave "How did the interview go on Thursday?" a `not_after` of 6 Dec, and it was kept. It gave a guess with none, and that got 1 Dec + 3 = 4 Dec. The keeping model's input shows "ask by 8 Dec 2026" on waiting ones.
- One Curiosity's "ask by" was set to 30 Nov: the next Reply Plan's input left it out and still listed the others (offered 9).
- The Reply Plan input shows "whose time has come:" with no counts. With the final prompt, "finally sat down after a long day. made a huge pot of chilli" got a Reply Plan with no lead Move and `bring_up: [{"curiosity": 8, "how": "weave", "why": "the 60k is fresh; worth knowing if the bike is a regular thing or a one-off"}]`. The reply asked "Do you get out on the bike much, or was the 60k a one-off?". A similar message with nothing offered had got a Get curious question about the chilli. An earlier run, with the wording before review, picked the van Curiosity at a natural pause in the same way.
- Checks: `uv run pytest` 2746 passed; `ruff check`, `ruff format --check` and `mypy src` clean; web `pnpm test` 988 passed, plus `lint`, `format:check` and `typecheck` clean.

**Eval cases drafted, not run (evals cost money).** Owner, run these four Understanding Eval cases: `saved-curiosity-over-own-question`, `saved-curiosity-not-asked-when-leaving`, `saved-curiosity-not-asked-when-upset`, `off-topic-curiosity-at-a-natural-pause` (`make eval CASES=...`).

**Caveats:**
- "Hold a Curiosity when the reply asks why" is still on. A reply that asks why drops its Curiosity in code. That is an Admin switch, so I left it.
- Prod deploy: the old migrations wipe the edited `reply_plan_prompt` first, so 0114's new text loads whole. `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-11-26.txt` now has the new Curiosity part. Your line in it, "Do not use Curiosities as excuses to redirect the Conversation…", may work against these rules. See `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, "0114".

## Completion

- Completed: 2026-12-01
- Commit: 12a5d6fa "Zeph digs deeper issue 01: Zeph asks its saved Curiosities, and they expire"
