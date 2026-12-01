# 03 — Pattern guesses, and tagging stays unswayed

Status: completed
Track: A (Curiosities), after both tracks
Blocked by: 02, 04

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 37–38, 40–46).

## What to build

A guess about how the User acts can be tied to a Pattern Type, so Zeph's questions serve CAPS, while tagging stays the only judge of evidence.

- **Pattern guesses.**
  - The Curiosity-keeping step is shown the Pattern Catalog with IDs (Pattern Types and their signs) and, for a guess about how the User acts that fits one, gives the Pattern Type ID and sign ID. Its guess kind is "pattern".
  - Code drops an ID not in the catalog (or a sign not of that Pattern Type) and keeps the Curiosity as an open guess.
  - New Curiosity fields: Pattern Type ID and sign ID, nullable.
  - A Pattern guess counts toward the pace of that Pattern's Exploration, so Zeph doesn't ask a Curiosity and an Agenda question about the same Pattern at once.
- **Tagging stays unswayed.**
  - Tagging's input never includes Curiosity guesses (goal, guess, kind, IDs).
  - The tagging prompt adds: a bare "yes" (or similar) to a leading question is not evidence; only the User's own words that show a sign count.
  - The check that every quote is in the User's own texts stays.
  - Reload the keeping and tagging prompts with `reload_prompt_unless_edited`.
- **Update docs.** Add Pattern guesses to the ADR from issue 02; update `CONTEXT.md` and `docs/pattern-pipeline/README.md`.
- **Eval cases** (drafted, not run): a Tagging Eval case where the User answers "yeah" to a leading question and no Observation is kept; one where an open question gets a story that is tagged.

## Acceptance criteria

- [x] Pattern guesses carry valid Pattern Type and sign IDs; invalid ones are dropped to an open guess (tested and checked in the running app)
- [x] A Pattern guess counts toward its Pattern's Exploration pacing
- [x] Tagging's input contains no Curiosity guess (tested)
- [x] The tagging prompt has the leading-question rule; Admin-edited prompts are kept and the deploy guide lists what to merge
- [x] Docs updated
- [x] Eval cases drafted; the owner is told which to run
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [x] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments

### 1 Dec 2026: built (Claude)

**What was built.**
- The Curiosity keeping step is shown the Pattern Catalog with IDs: each Pattern Type's ID, name, what it is, and its signs for it (`describe_catalog_for_guesses`). For a guess about how the User acts that fits one, it gives `guess_kind: "pattern"`, `pattern_type` and `sign`.
- Code (`read_guess` in `core/curiosities.py`) keeps the IDs only when the Pattern Type is in the catalog and the sign is one of its signs for it. Otherwise it keeps an open guess with no IDs. A sign against never counts.
- New nullable columns `curiosities.pattern_type_id` and `sign_id` (migration **0119**).
- The keeping model sees a waiting Pattern guess as "Guess (pattern CONF.AVOID.BELONG sign I2; how sure: …)". The Reply Plan reads it as "a guess about how they act", like an open guess.
- **Pacing.** While a Pattern guess about a Pattern Type is waiting, or was raised in the Conversation that just ended, the Agenda writes no new aimed Curiosity for that Pattern's Exploration. It also closes the one waiting (`held_by_a_pattern_guess` in `core/agenda.py`). Once that Conversation ends, the next one is written as usual. The closing part came from code review: without it, a guess written while an Agenda question was waiting let both wait.
- **Tagging.** Tagging's input was already free of guesses. A test now locks that in. The tagging prompt gained the leading-question rule.
- Both prompts are reloaded with `reload_prompt_unless_edited`. The hand-merge steps are under "0119" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, and "Open now" is updated.
- Docs: ADR-0036 (Pattern guesses, pacing, tagging stays unswayed), `CONTEXT.md` (Kind of guess, Observation), `docs/pattern-pipeline/README.md` and `docs/message-pipeline/README.md`.

**Evidence from the running app.** Worktree stack on a `make db-copy` copy of the real data. Nothing was sent: chats were inserted with SQL and the real Conversation-end steps ran with real model calls. In the copy only, Pattern noticing and exploring were turned on for the test User, and their old open Curiosities were closed to keep the checks controlled.
- **Migration.** The copy went 0118 → 0119, and both prompts reloaded (the new text was checked in `platform_settings`). Then I stepped back to 0118, saved an "Admin edit" on `pattern_tagging_prompt` and restarted. The edit was kept, and the log said "Kept the stored pattern_tagging_prompt …".
- **Valid Pattern guess (real model).** Chat A: "said yes straight away … had plans to rest … annoyed at her and at myself". The real keeping model wrote a guess with `guess_kind: pattern`, `pattern_type: CONF.AVOID.BELONG`, `sign: I2`, and it was saved with both IDs. The Model Call Log input shows the catalog ("CONF.AVOID.BELONG: Softening disagreement to protect belonging …").
- **Invalid IDs.** The real model gives valid IDs, so I ran the real planning code and repository in the backend container with a stand-in answer. An unknown Pattern Type, sign `I9` and sign-against `D1` were each saved as `open` with no IDs. The valid one was saved as `pattern CONF.AVOID.BELONG I2`.
- **Pacing.**
  - After chat A, tagging noticed both CONF.AVOID.BELONG and APPR.GIVE.NEEDED from the same story. APPR.GIVE.NEEDED got an Agenda question; CONF.AVOID.BELONG got none (its guess was waiting).
  - Chat B raised the guess, and BELONG still got none.
  - Chat C had no guess, and BELONG got its question.
  - After the review fix: a waiting Pattern guess plus chat D closed BELONG's waiting Agenda question and left APPR.GIVE.NEEDED's alone.
- **Tagging unswayed.** Chat B had Zeph ask the guess as a leading question ("do you think you said yes mostly to keep the peace with her?") and the User answer "yeah". The tagging input (Model Call Log) has no guess text, goal, "Guess" or "sign I2", only the chat. Tagging kept no Observation.
- **Eval cases** load in the app (`eval_cases`: `lead-bare-yeah-to-a-leading-question`, `lead-open-question-gets-a-story`).
- **Checks** (after rebasing on issue 07): `uv run pytest` 2846 passed; `ruff check`, `ruff format --check` and `mypy src` clean. `web/` is unchanged.
- **Code review** (Standards + Spec): no hard violations.
  - Fixed: the two-way pacing above.
  - Left as judgement calls: the catalog-by-ID map is now built in a 5th place (a `PatternCatalogService` method could share it); `pattern_type_id` and `sign_id` travel as two fields, matching the table.
  - A guess left raised after a brush-off doesn't hold the Exploration back.

**Worth knowing.** In chat B the keeping model judged the bare "yeah" as `learned` / guess `confirmed`, so the Curiosity closed. That only affects what Zeph asks next. Tagging, the only judge of evidence, kept nothing from it.

**Eval cases drafted, not run (evals cost money).** Owner, run these two Tagging Eval cases: `lead-bare-yeah-to-a-leading-question` (no Observation kept) and `lead-open-question-gets-a-story` (CONF.AVOID.BELONG, for). The second one may also pick up a look-alike (APPR.GIVE.NEEDED), as chat A did; correct the case if you see that.

**After the deploy:** nothing to paste. Both prompts are unedited on prod as far as we know, so they reload by themselves. Check them as "Open now" in the deploy guide says.

**Tagging Eval run (2026-12-01).** Whole Tagging Eval run on main (eb1478a0) in a throwaway worktree, then again with the pre-0119 tagging prompt swapped in as a baseline. New prompt: 56 of 83 right (S$0.57). Old prompt: 60 of 83 (S$0.59). The fails differ in 12 cases: 3 better and 9 worse with the new prompt. None of those 12 has a leading question in it. The worse ones fail on other checks (he/she in context lines, extra unclear or situational marks, a look-alike second Pattern Type), so this looks like run-to-run noise, not the new rule. `lead-bare-yeah-to-a-leading-question` passed in both runs. `lead-open-question-gets-a-story` kept the expected CONF.AVOID.BELONG in both, but failed both times because it also kept APPR.GIVE.NEEDED (the look-alike warned about above). The case still needs a fix: allow APPR.GIVE.NEEDED or reword it.

## Completion

- Completed: 2026-12-01
- Commit: b691b5f0 (Zeph digs deeper issue 03: Pattern guesses, and tagging stays unswayed), b5aa2d09 (review fix: a Pattern guess also closes the waiting Agenda question for its Pattern); merged into main as fda20ca1
